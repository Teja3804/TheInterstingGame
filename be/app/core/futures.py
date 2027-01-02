"""Long/short stock-futures PAPER engine. Pure: no network, no DB, no I/O.

One completed session at a time; the backtest and the paper account run this same code.

- Decisions use the close; orders fill at the next open, with slippage against us.
- A long gains when the price rises, a short when it falls. Positions are marked to market.
- Margin (a share of the contract value, per stock) is limited to `margin_cap`; the contract
  value of all positions is limited to `notional_cap`. The rest of the account is backup that
  absorbs losses.
- Stops and targets work on the day's range. If the open is already past the stop the exit is at
  the open (a gap loses more than planned). If both are touched in one day, the stop counts.
- Risk limits: after losing `month_loss_limit` in a calendar month everything is closed and no
  new trade opens until the next month; after losing `total_loss_limit` in total, trading stops.
- Prices are the shares' own prices: exchange futures prices are not available from the free data
  source. A futures contract normally costs a little more than the share and closes that gap by
  expiry, so longs are charged, and shorts credited, that premium for every session held.
"""

from __future__ import annotations

import datetime as dt
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from typing import Any

LONG, SHORT = "long", "short"
BASE_BPS = 3.0  # half the usual gap between buyers and sellers, 0.01%
EXPIRING = "contract about to expire"
GONE = "no longer traded: settled at the last price"
GONE_AFTER = 3  # sessions without a price before that happens
ENDED = "contract ended: settled at the last price"


@dataclass(frozen=True)
class Costs:
    """Charges on one futures order, as fractions of traded value unless stated."""

    brokerage_pct: float
    brokerage_max: float  # currency per order
    stt_sell_pct: float
    exchange_pct: float
    sebi_pct: float
    stamp_buy_pct: float
    gst_pct: float  # on brokerage + exchange + SEBI charges
    slippage_bps: float
    carry_pct_per_year: float  # futures premium over the share price: longs pay it, shorts earn it
    # The owner's flat rates. When set they replace every percentage charge above: paid once, on
    # entry; leaving is free.
    first_lot: float | None = None
    extra_lot: float = 0.0

    def entry(self, value: float, lots: int, selling: bool) -> float:
        if self.first_lot is None:
            return self.charges(value, selling)
        return self.first_lot + max(0, lots - 1) * self.extra_lot

    def leaving(self, value: float, selling: bool) -> float:
        return self.charges(value, selling) if self.first_lot is None else 0.0

    def charges(self, value: float, selling: bool) -> float:
        brokerage = min(value * self.brokerage_pct / 100.0, self.brokerage_max)
        exchange = value * self.exchange_pct / 100.0
        sebi = value * self.sebi_pct / 100.0
        tax = value * (self.stt_sell_pct if selling else self.stamp_buy_pct) / 100.0
        return (
            brokerage + exchange + sebi + tax + (brokerage + exchange + sebi) * self.gst_pct / 100.0
        )


@dataclass(frozen=True)
class Params:
    capital: float
    margin_cap: float
    notional_cap: float
    max_positions: int
    max_per_side: int
    max_per_sector: int
    month_loss_limit: float
    total_loss_limit: float
    costs: Costs
    margin_share: float = 1.25  # one trade's margin, in equal shares of the margin limit, at most


@dataclass(frozen=True)
class Quote:
    """One stock on one session. `lot` is shares per contract, `margin_pct` the margin rate."""

    open: float
    high: float
    low: float
    close: float
    atr: float
    lot: float
    margin_pct: float
    sector: str | None = None
    dividend: float = 0.0  # ex-dividend per share today (futures prices already allow for it)
    traded: bool = True  # nobody traded it today: valued at the settlement price, nothing fills
    slippage_bps: float | None = None  # cost of trading one such contract; None = the usual one


@dataclass(frozen=True)
class Play:
    """A strategy as the account trades it: its exits and its place in the queue."""

    key: str
    name: str
    stop_atr: float
    target_r: float | None
    max_hold: int  # sessions
    priority: float = 0.0  # higher is served first


@dataclass(frozen=True)
class Signal:
    symbol: str
    side: str
    strength: float  # larger = picked first within a play
    play: Play
    reason: str = ""


@dataclass
class Position:
    symbol: str
    side: str
    lots: int
    shares: float
    entry_date: str
    entry_price: float
    stop: float
    target: float | None
    margin: float
    strategy: str
    reason: str
    max_hold: int
    sessions: int = 0
    mark: float = 0.0  # last price settled
    paid: float = 0.0  # charges and carry so far
    dividends: float = 0.0
    contract: str = ""
    best: float = 0.0  # best close so far from the trade's side; 0 = none yet
    missing: int = 0  # sessions in a row without any price
    high: float = 0.0  # best and worst price of the day ranges so far, from the trade's side
    low: float = 0.0  # 0 = none yet

    def reach(self, price: float) -> None:
        """Remember how far the price went for and against the trade."""
        s = self.sign
        if self.high == 0 or s * (price - self.high) > 0:
            self.high = price
        if self.low == 0 or s * (price - self.low) < 0:
            self.low = price

    def pct(self, price: float) -> float:
        """A price as percent gained since the entry."""
        return round(100 * self.sign * (price / self.entry_price - 1), 2) + 0.0  # never -0.0

    @property
    def sign(self) -> int:
        return 1 if self.side == LONG else -1


@dataclass
class Order:
    symbol: str
    action: str  # open | close
    side: str
    lots: int
    lot: float
    risk: float  # planned stop distance per share
    target_r: float | None
    max_hold: int
    strategy: str
    reason: str
    contract: str = ""


@dataclass
class Fill:
    date: str
    symbol: str
    action: str  # open | close
    side: str  # the position's side
    lots: int
    shares: float
    price: float
    charges: float
    pnl: float | None  # net of all charges and carry, on closing fills
    strategy: str
    reason: str
    contract: str = ""
    r_multiple: float | None = None
    # On closing fills, percent from the entry price: at best, at worst, and what was taken.
    best_pct: float | None = None
    worst_pct: float | None = None
    made_pct: float | None = None


@dataclass
class State:
    cash: float  # account value at the last settlement: capital plus all settled profit/loss
    positions: dict[str, Position] = field(default_factory=dict)
    pending: list[Order] = field(default_factory=list)
    month: str = ""
    month_start: float = 0.0
    halted_month: str = ""  # month in which the monthly loss limit was hit
    stopped: bool = False  # total loss limit hit

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_json(cls, raw: Mapping[str, Any]) -> State:
        data = dict(raw)
        data["positions"] = {k: Position(**v) for k, v in data.get("positions", {}).items()}
        data["pending"] = [Order(**o) for o in data.get("pending", [])]
        return cls(**data)


@dataclass
class DayPoint:
    date: str
    equity: float
    margin: float
    notional: float
    longs: int
    shorts: int


@dataclass
class StepResult:
    fills: list[Fill] = field(default_factory=list)
    notes: list[tuple[str, str]] = field(default_factory=list)  # (title, detail)
    point: DayPoint | None = None


def new_state(params: Params) -> State:
    return State(cash=params.capital)


def lots_for(params: Params, price: float, lot: float, margin_pct: float) -> int:
    """Whole contracts for an equal share of the contract-value limit, rounded to the nearest."""
    if price <= 0 or lot <= 0:
        return 0
    value = price * lot
    wanted = params.notional_cap / params.max_positions
    lots = max(1, round(wanted / value))
    share = params.margin_share * params.margin_cap / params.max_positions
    while lots > 0 and lots * value * margin_pct / 100.0 > share:
        lots -= 1
    return lots


def enter(
    params: Params,
    state: State,
    day: dt.date,
    quotes: Mapping[str, Quote],
    signals: Sequence[Signal],
    contract_for: Callable[[dt.date, int], str] | None = None,
) -> None:
    """Fill the free places with orders for the next open: highest-priority strategy first, then
    the strongest signal, inside every limit."""
    leaving = {o.symbol for o in state.pending if o.action == "close"}
    staying = [p for p in state.positions.values() if p.symbol not in leaving]
    margin = sum(p.margin for p in staying)
    notional = sum(p.mark * p.shares for p in staying)
    sides = {
        LONG: sum(p.side == LONG for p in staying),
        SHORT: sum(p.side == SHORT for p in staying),
    }
    count = len(staying)
    sectors: dict[str, int] = {}
    for p in staying:
        q = quotes.get(p.symbol)
        if q is not None and q.sector:
            sectors[q.sector] = sectors.get(q.sector, 0) + 1
    # Orders already waiting for the next open count as if they were open.
    waiting = [o for o in state.pending if o.action == "open"]
    taken = {o.symbol for o in waiting}
    for o in waiting:
        q = quotes.get(o.symbol)
        value = o.lots * o.lot * q.close if q else 0.0
        margin += value * q.margin_pct / 100.0 if q else 0.0
        notional += value
        sides[o.side] += 1
        count += 1
        if q is not None and q.sector:
            sectors[q.sector] = sectors.get(q.sector, 0) + 1
    for signal in sorted(signals, key=lambda x: (-x.play.priority, -x.strength, x.symbol)):
        symbol, play = signal.symbol, signal.play
        if count >= params.max_positions:
            break
        quote = quotes.get(symbol)
        if (
            quote is None
            or symbol in state.positions
            or symbol in taken
            or sides[signal.side] >= params.max_per_side
            or not (math.isfinite(quote.atr) and quote.atr > 0)
            or (quote.sector and sectors.get(quote.sector, 0) >= params.max_per_sector)
        ):
            continue
        lots = lots_for(params, quote.close, quote.lot, quote.margin_pct)
        value = lots * quote.lot * quote.close
        need = value * quote.margin_pct / 100.0
        while lots > 0 and (
            margin + need > 0.98 * params.margin_cap or notional + value > params.notional_cap
        ):
            lots -= 1
            value = lots * quote.lot * quote.close
            need = value * quote.margin_pct / 100.0
        if lots <= 0:
            continue
        state.pending.append(
            Order(
                symbol,
                "open",
                signal.side,
                lots,
                quote.lot,
                play.stop_atr * quote.atr,
                play.target_r,
                play.max_hold,
                play.key,
                signal.reason,
                contract_for(day, play.max_hold) if contract_for else "",
            )
        )
        taken.add(symbol)
        count += 1
        sides[signal.side] += 1
        margin += need
        notional += value
        if quote.sector:
            sectors[quote.sector] = sectors.get(quote.sector, 0) + 1


def _slippage(params: Params, quote: Quote, lots: int) -> float:
    """Half the usual gap between buyers and sellers, plus the price impact of the whole order: it grows
    with the square root of the number of contracts."""
    if quote.slippage_bps is None:
        return params.costs.slippage_bps / 10_000.0
    impact = max(quote.slippage_bps - BASE_BPS, 0.0) * math.sqrt(max(lots, 1))
    return (min(quote.slippage_bps, BASE_BPS) + impact) / 10_000.0


def _open(
    params: Params,
    state: State,
    order: Order,
    today: str,
    raw: float,
    quote: Quote,
    worth: Mapping[str, float],
    out: StepResult,
) -> None:
    """Fill an opening order at `raw` plus slippage. `worth` holds the prices of the same moment,
    so the limit on all contracts counts what they are worth then, not at the last close."""
    if order.symbol in state.positions:
        return
    sign = 1 if order.side == LONG else -1
    price = raw * (1 + sign * _slippage(params, quote, order.lots))
    shares = order.lots * order.lot
    margin = price * shares * quote.margin_pct / 100.0
    if sum(p.margin for p in state.positions.values()) + margin > params.margin_cap:
        out.notes.append((f"{order.symbol}: order dropped", "not enough margin"))
        return
    held = sum(worth.get(p.symbol, p.mark) * p.shares for p in state.positions.values())
    if held + price * shares > params.notional_cap:
        out.notes.append((f"{order.symbol}: order dropped", "contracts would exceed the limit"))
        return
    charge = params.costs.entry(price * shares, order.lots, selling=order.side == SHORT)
    state.cash -= charge
    risk = order.risk
    state.positions[order.symbol] = Position(
        order.symbol,
        order.side,
        order.lots,
        shares,
        today,
        price,
        price - sign * risk,
        price + sign * order.target_r * risk if order.target_r else None,
        margin,
        order.strategy,
        order.reason,
        order.max_hold,
        mark=price,
        paid=charge,
        contract=order.contract,
    )
    out.fills.append(
        Fill(
            today,
            order.symbol,
            "open",
            order.side,
            order.lots,
            shares,
            price,
            charge,
            None,
            order.strategy,
            order.reason,
            order.contract,
        )
    )


def _point(state: State, today: str) -> DayPoint:
    held = list(state.positions.values())
    return DayPoint(
        today,
        state.cash,
        sum(p.margin for p in held),
        sum(p.mark * p.shares for p in held),
        sum(p.side == LONG for p in held),
        sum(p.side == SHORT for p in held),
    )


def enter_at_close(
    params: Params, state: State, day: dt.date, quotes: Mapping[str, Quote]
) -> StepResult:
    """Fill the waiting opening orders at `day`'s close, the close they were decided on. A real
    order could not get that price: the decision is made after the close."""
    out = StepResult()
    today = day.isoformat()
    closes = {s: q.close for s, q in quotes.items()}
    for order in [o for o in state.pending if o.action == "open"]:
        quote = quotes.get(order.symbol)
        if quote is None:
            continue  # stays an order for the next open
        _open(params, state, order, today, quote.close, quote, closes, out)
        state.pending.remove(order)
        position = state.positions.get(order.symbol)
        if position is not None:  # valued at the close, so slippage shows at once
            state.cash += position.sign * (quote.close - position.mark) * position.shares
            position.mark = quote.close
    out.point = _point(state, today)
    return out


def trade_session(
    params: Params, state: State, day: dt.date, quotes: Mapping[str, Quote], out: StepResult
) -> None:
    """Waiting orders fill at the open, stops and targets work on the day's range, and what is
    left is valued at the close (or at the latest price, while the session is still on)."""
    today = day.isoformat()

    def close(position: Position, raw: float, reason: str, settled: bool = False) -> None:
        """`settled`: the exchange ends the contract at its own price, so nobody has to trade."""
        quote = quotes.get(position.symbol)
        slip = (
            params.costs.slippage_bps / 10_000.0
            if quote is None
            else _slippage(params, quote, position.lots)
        )
        if settled:
            slip = 0.0
        price = raw * (1 - position.sign * slip)
        charge = params.costs.leaving(price * position.shares, selling=position.side == LONG)
        state.cash += position.sign * (price - position.mark) * position.shares - charge
        position.paid += charge
        gross = position.sign * (price - position.entry_price) * position.shares
        pnl = gross + position.dividends - position.paid
        risk = abs(position.entry_price - position.stop) * position.shares
        position.reach(position.entry_price)
        position.reach(price)
        out.fills.append(
            Fill(
                today,
                position.symbol,
                "close",
                position.side,
                position.lots,
                position.shares,
                price,
                charge,
                pnl,
                position.strategy,
                reason,
                position.contract,
                pnl / risk if risk > 0 else None,
                position.pct(position.high),
                position.pct(position.low),
                position.pct(price),
            )
        )
        del state.positions[position.symbol]

    if state.month != today[:7]:
        state.month, state.month_start = today[:7], state.cash

    # 1. Orders decided at the previous close fill at this open: closes first.
    def last_day(position: Position) -> bool:
        return bool(position.contract) and today >= position.contract

    waiting: list[Order] = []
    for order in [o for o in state.pending if o.action == "close"]:
        held, quote = state.positions.get(order.symbol), quotes.get(order.symbol)
        if held is None:
            continue
        if quote is not None and not quote.traded and last_day(held):
            close(held, quote.close, order.reason, settled=True)
        elif quote is None or not quote.traded:
            waiting.append(order)
        else:
            close(held, quote.open, order.reason)
    opens = {s: q.open for s, q in quotes.items()}
    for order in [o for o in state.pending if o.action == "open"]:
        quote = quotes.get(order.symbol)
        if quote is not None and quote.traded:  # nobody traded it that day: dropped
            _open(params, state, order, today, quote.open, quote, opens, out)
    state.pending = [o for o in waiting if o.symbol in state.positions]

    # 2. Stops and targets on the day's range, then settlement at the close.
    for position in list(state.positions.values()):
        quote = quotes.get(position.symbol)
        if quote is None:
            # A stock that left futures trading must not hold its place for ever.
            position.missing += 1
            if last_day(position):
                close(position, position.mark, ENDED, settled=True)
            elif position.missing >= GONE_AFTER:
                close(position, position.mark, GONE)
            continue
        position.missing = 0
        if quote.dividend and position.entry_date != today:
            amount = position.sign * quote.dividend * position.shares
            state.cash += amount
            position.dividends += amount
        s = position.sign
        if not quote.traded:
            if last_day(position):
                close(position, quote.close, ENDED, settled=True)
                continue
            state.cash += s * (quote.close - position.mark) * position.shares
            position.mark = quote.close
            position.sessions += 1
            continue
        worst, best = (quote.low, quote.high) if s > 0 else (quote.high, quote.low)
        if s * (quote.open - position.stop) <= 0:
            close(position, quote.open, "stop (gap)")
            continue
        if s * (worst - position.stop) <= 0:
            close(position, position.stop, "stop")
            continue
        if position.target is not None and s * (best - position.target) >= 0:
            through = s * (quote.open - position.target) >= 0
            close(position, quote.open if through else position.target, "target")
            continue
        position.reach(quote.high)
        position.reach(quote.low)
        state.cash += s * (quote.close - position.mark) * position.shares
        position.mark = quote.close
        position.sessions += 1
        if position.best == 0 or s * (quote.close - position.best) > 0:
            position.best = quote.close
        carry = s * quote.close * position.shares * params.costs.carry_pct_per_year / 100 / 252
        state.cash -= carry
        position.paid += carry


def decide(
    params: Params,
    state: State,
    day: dt.date,
    quotes: Mapping[str, Quote],
    signals: Sequence[Signal],
    contract_for: Callable[[dt.date, int], str] | None = None,
    leave: Mapping[str, str] | None = None,
) -> None:
    """Orders for the next open: what closes, then what takes the free places."""
    blocked = state.stopped or state.halted_month == state.month

    # 4. Orders for the next open.
    leaving = {o.symbol for o in state.pending}
    for position in state.positions.values():
        if position.symbol in leaving:
            continue
        reason = "risk limit" if blocked else None
        if reason is None and position.sessions >= position.max_hold:
            reason = "time limit"
        if reason is None and leave:
            reason = leave.get(position.symbol)
        if reason is not None:
            leaving.add(position.symbol)
            state.pending.append(
                Order(
                    position.symbol,
                    "close",
                    position.side,
                    position.lots,
                    0.0,
                    0.0,
                    None,
                    0,
                    position.strategy,
                    reason,
                    position.contract,
                )
            )
    if not blocked:
        enter(params, state, day, quotes, signals, contract_for)


def step(
    params: Params,
    state: State,
    day: dt.date,
    quotes: Mapping[str, Quote],
    signals: Sequence[Signal],
    contract_for: Callable[[dt.date, int], str] | None = None,
    leave: Mapping[str, str] | None = None,
) -> StepResult:
    """Process one completed session. `signals` are read at this session's close; `leave` names
    held stocks to close at the next open, with the reason."""
    out = StepResult()
    today = day.isoformat()
    trade_session(params, state, day, quotes, out)

    # 3. Risk limits at the close.
    lost_month = state.month_start - state.cash
    if not state.stopped and params.capital - state.cash >= params.total_loss_limit:
        state.stopped = True
        out.notes.append(
            (
                "Trading stopped: total loss limit reached",
                f"down {params.capital - state.cash:,.0f} in total",
            )
        )
    if state.halted_month != state.month and lost_month >= params.month_loss_limit:
        state.halted_month = state.month
        out.notes.append(
            (
                "Paused for the rest of the month: monthly loss limit reached",
                f"down {lost_month:,.0f} this month",
            )
        )
    decide(params, state, day, quotes, signals, contract_for, leave)
    out.point = _point(state, today)
    return out


def held_tonight(state: State, quotes: Mapping[str, Quote]) -> dict[str, Position]:
    """The positions as they will stand at tonight's close, before the session is processed:
    those held, plus this morning's orders at their opening price."""
    out = dict(state.positions)
    for o in state.pending:
        if o.action != "open" or o.symbol in out:
            continue
        quote = quotes.get(o.symbol)
        price = quote.open if quote else 0.0
        sign = 1 if o.side == LONG else -1
        out[o.symbol] = Position(
            o.symbol,
            o.side,
            o.lots,
            o.lots * o.lot,
            "",
            price,
            price - sign * o.risk,
            None,
            0.0,
            o.strategy,
            o.reason,
            o.max_hold,
            mark=price,
        )
    return out


def split_order(order: Order, factor: float) -> None:
    """The same for an order that waits for this open: its contract has grown and its stop is closer."""
    order.lot /= factor
    order.risk *= factor


def split(position: Position, factor: float) -> None:
    """A split or bonus before the open: the price is multiplied by `factor`, shares divided."""
    position.shares /= factor
    for name in ("entry_price", "stop", "mark", "best", "high", "low"):
        setattr(position, name, getattr(position, name) * factor)
    if position.target is not None:
        position.target *= factor
