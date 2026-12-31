"""Options sold on ranked stocks (PAPER): a put on the highest ranked, a call on the lowest, at the
money, bought back when the rank fades. One evening at a time, orders filled at the next open. Pure logic."""

from __future__ import annotations

import datetime as dt
import math
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol

from app.core import option_math as om

PUT, CALL = "put", "call"
OPEN, CLOSE = "open", "close"
FADED, EXPIRING = "no longer ranked well", "option about to expire"
MONTH_STOP, GONE = "monthly loss limit", "left options trading"
YEAR = 365.0


@dataclass(frozen=True)
class Bar:
    """One option's day. `contracts` 0 means nobody traded it and the prices mean nothing."""

    open: float
    high: float
    low: float
    close: float
    contracts: float


class Chains(Protocol):
    """One day's option prices of every stock."""

    def months(self, symbol: str) -> list[dt.date]: ...
    def future(self, symbol: str, expiry: dt.date) -> tuple[float, float, int] | None: ...
    def bar(self, symbol: str, expiry: dt.date, strike: float, kind: str) -> Bar | None: ...
    def ladder(self, symbol: str, expiry: dt.date, kind: str) -> dict[float, Bar]: ...


@dataclass(frozen=True)
class Rules:
    capital: float
    margin_cap: float
    trade_value: float  # contract value aimed at per trade
    largest: float  # a trade is never worth more than this times `trade_value`
    enter_rank: float  # 0.94: a put on the best 6%, a call on the worst 6%
    keep_rank: float
    month_loss_limit: float
    least_days: int  # calendar days to expiry for a new trade
    leave_days: int  # closed when fewer would be left
    least_contracts: int  # traded the evening before, or the strike is not used
    fees: om.OptionFees


@dataclass
class Position:
    symbol: str
    kind: str
    strike: float
    expiry: str
    lots: int
    shares: float
    entry_date: str
    entry_price: float  # premium received per share
    mark: float
    volatility: float
    margin: float
    charges: float
    future_entry: float
    entry_volatility: float
    future: float  # the future at the last close
    contracts: float  # traded on the last day, for the cost of closing
    reason: str
    sessions: int = 0
    missing: int = 0


@dataclass
class Order:
    symbol: str
    action: str
    kind: str
    strike: float
    expiry: str
    lots: int
    shares: float
    volatility: float
    contracts: float
    margin: float
    price: float  # last evening's price, for the page
    reason: str


@dataclass
class Fill:
    date: str
    symbol: str
    action: str
    kind: str
    strike: float
    expiry: str
    lots: int
    shares: float
    price: float
    first_trade: float | None  # the option's real first trade of the day
    charges: float
    gap_cost: float  # lost to the gap between buyers and sellers (estimate)
    time_pnl: float | None  # the part of the profit that only the passing days brought
    pnl: float | None
    reason: str


@dataclass
class DayPoint:
    date: str
    equity: float
    margin: float
    contract_value: float
    puts: int
    calls: int


@dataclass
class State:
    cash: float
    month: str = ""
    month_start: float = 0.0
    halted_month: str = ""
    positions: dict[str, Position] = field(default_factory=dict)
    pending: list[Order] = field(default_factory=list)

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_json(raw: Mapping[str, Any]) -> State:
        body = dict(raw)
        body["positions"] = {k: Position(**p) for k, p in raw["positions"].items()}
        body["pending"] = [Order(**o) for o in raw["pending"]]
        return State(**body)


def _years(expiry: str, day: dt.date) -> float:
    return max((dt.date.fromisoformat(expiry) - day).days, 0.7) / YEAR


def split(position: Position, factor: float) -> None:
    """A split or bonus before the open: prices and the strike are multiplied, shares divided."""
    position.shares /= factor
    for name in ("strike", "entry_price", "mark", "future_entry", "future"):
        setattr(position, name, getattr(position, name) * factor)


def _estimate(
    future: float, strike: float, expiry: str, day: dt.date, volatility: float, kind: str
) -> float:
    return max(om.value(future, strike, _years(expiry, day), volatility, kind == CALL), om.TICK)


def time_pnl(p: Position, day: dt.date) -> float:
    """What the passing days alone brought: the option's fall in value since the entry if the stock and
    its volatility had stood still."""
    start = dt.date.fromisoformat(p.entry_date)

    def at(when: dt.date) -> float:
        years = _years(p.expiry, when)
        return om.value(p.future_entry, p.strike, years, p.entry_volatility, p.kind == CALL)

    return (at(start) - at(day)) * p.shares


def _fill_price(
    chains: Chains, item: Position | Order, day: dt.date
) -> tuple[float, float | None, float] | None:
    """Price before costs, the real first trade, and the future's open. The first trade is used; an
    option nobody traded that day is valued from the future with its last volatility."""
    expiry = dt.date.fromisoformat(item.expiry)
    future = chains.future(item.symbol, expiry)
    if future is None:
        return None
    bar = chains.bar(item.symbol, expiry, item.strike, item.kind)
    if bar is not None and bar.contracts > 0 and bar.open > 0:
        return bar.open, bar.open, future[0]
    fair = _estimate(future[0], item.strike, item.expiry, day, item.volatility, item.kind)
    return fair, None, future[0]


def trade_session(
    rules: Rules, state: State, day: dt.date, chains: Chains, settle: bool = True
) -> list[Fill]:
    """This morning's orders at the open, then the day's closing values. `settle=False` is for the page
    while the session runs: the month's limit is not judged yet."""
    today = day.isoformat()
    if state.month != today[:7]:
        state.month, state.month_start = today[:7], state.cash
    fills: list[Fill] = []
    waiting: list[Order] = []
    for order in [o for o in state.pending if o.action == CLOSE]:
        held = state.positions.get(order.symbol)
        if held is None:
            continue
        found = _fill_price(chains, held, day)
        if found is None:
            waiting.append(order)
            continue
        raw, first, future = found
        fills.append(_close(rules, state, held, today, raw, first, future, order.reason))
    used = sum(p.margin for p in state.positions.values())
    for order in [o for o in state.pending if o.action == OPEN]:
        found = _fill_price(chains, order, day)
        if found is None or found[1] is None or order.symbol in state.positions:
            continue  # nobody traded it that day: dropped
        raw, first, future = found
        price = max(raw - om.half_gap(order.contracts, future), om.TICK)
        margin = order.margin * order.shares
        if used + margin > rules.margin_cap:
            continue
        charges = rules.fees.order(price * order.shares, selling=True)
        state.cash -= charges
        used += margin
        years = _years(order.expiry, day)
        seen = om.implied(raw, future, order.strike, years, order.kind == CALL)
        state.positions[order.symbol] = Position(
            order.symbol, order.kind, order.strike, order.expiry, order.lots, order.shares, today,
            price, price, order.volatility, margin, charges, future, seen or order.volatility, future,
            order.contracts, order.reason,
        )  # fmt: skip
        fills.append(
            Fill(
                today,
                order.symbol,
                OPEN,
                order.kind,
                order.strike,
                order.expiry,
                order.lots,
                order.shares,
                price,
                first,
                charges,
                (raw - price) * order.shares,
                None,
                None,
                order.reason,
            )  # fmt: skip
        )
    state.pending = waiting
    for p in list(state.positions.values()):
        p.sessions += 1
        expiry = dt.date.fromisoformat(p.expiry)
        future_day = chains.future(p.symbol, expiry)
        if future_day is None:
            p.missing += 1
            if settle and (p.missing >= 3 or day >= expiry):
                fills.append(_close(rules, state, p, today, p.mark, None, p.future_entry, GONE))
            continue
        p.missing, p.future = 0, future_day[1]
        bar = chains.bar(p.symbol, expiry, p.strike, p.kind)
        if bar is not None and bar.contracts > 0:
            new = bar.close
            seen = om.implied(new, future_day[1], p.strike, _years(p.expiry, day), p.kind == CALL)
            p.volatility = seen or p.volatility
            p.contracts = bar.contracts
        else:
            new = _estimate(future_day[1], p.strike, p.expiry, day, p.volatility, p.kind)
        state.cash += (p.mark - new) * p.shares
        p.mark = new
    if settle and state.month_start - state.cash >= rules.month_loss_limit:
        state.halted_month = state.month
    return fills


def _close(
    rules: Rules,
    state: State,
    p: Position,
    today: str,
    raw: float,
    first: float | None,
    future: float,
    reason: str,
) -> Fill:
    price = raw + om.half_gap(p.contracts, future, first is not None)
    charges = rules.fees.order(price * p.shares, selling=False)
    state.cash += (p.mark - price) * p.shares - charges
    pnl = (p.entry_price - price) * p.shares - p.charges - charges
    del state.positions[p.symbol]
    return Fill(
        today, p.symbol, CLOSE, p.kind, p.strike, p.expiry, p.lots, p.shares, price, first,
        charges, (price - raw) * p.shares, time_pnl(p, dt.date.fromisoformat(today)), pnl, reason,
    )  # fmt: skip


def usual_volatility(chains: Chains, symbol: str, expiry: dt.date, day: dt.date) -> float | None:
    """The middle implied volatility of the options within 4% of the future."""
    future = chains.future(symbol, expiry)
    if future is None:
        return None
    seen = []
    for kind in (CALL, PUT):
        for strike, bar in chains.ladder(symbol, expiry, kind).items():
            if bar.contracts > 0 and abs(math.log(strike / future[1])) <= 0.04:
                found = om.implied(
                    bar.close, future[1], strike, _years(expiry.isoformat(), day), kind == CALL
                )
                if found is not None:
                    seen.append(found)
    if not seen:
        return None
    seen.sort()
    half = len(seen) // 2
    return seen[half] if len(seen) % 2 else (seen[half - 1] + seen[half]) / 2


def pick_option(
    rules: Rules,
    chains: Chains,
    symbol: str,
    kind: str,
    day: dt.date,
    ends: Callable[[dt.date], bool],
) -> tuple[dt.date, float, Bar, float] | None:
    """Month, strike, its day and volatility: the nearest month with time left and, in it, the well
    traded strike closest to the future. `ends(expiry)`: it would have to be closed right away."""
    for expiry in chains.months(symbol):
        if (expiry - day).days < rules.least_days or ends(expiry):
            continue
        future = chains.future(symbol, expiry)
        usual = usual_volatility(chains, symbol, expiry, day)
        if future is None or usual is None:
            continue
        years = _years(expiry.isoformat(), day)
        near = max(0.3 * usual * math.sqrt(years), 0.012)
        options = []
        for strike, bar in chains.ladder(symbol, expiry, kind).items():
            away = abs(math.log(strike / future[1]))
            if bar.contracts >= rules.least_contracts and away <= near:
                own = om.implied(bar.close, future[1], strike, years, kind == CALL)
                if own is not None:
                    options.append((away, strike, bar, own))
        if options:
            _, strike, bar, own = min(options, key=lambda x: x[:2])
            return expiry, strike, bar, own
    return None


def decide(
    rules: Rules,
    state: State,
    day: dt.date,
    chains: Chains,
    ranks: Mapping[str, float],
    margin_pct: Mapping[str, float],
    ends: Callable[[dt.date], bool],
    why: Callable[[str, float], str] = lambda _s, r: f"rank {100 * r:.0f}%",
) -> None:
    """The orders for the next open, from this evening's ranks. Safe to repeat: it replaces them."""
    state.pending = []
    halted = state.halted_month == day.isoformat()[:7]
    for p in state.positions.values():
        rank = ranks.get(p.symbol)
        good = None if rank is None else rank if p.kind == PUT else 1 - rank
        reason = None
        if halted:
            reason = MONTH_STOP
        elif good is None or good < rules.keep_rank:
            reason = FADED
        elif ends(dt.date.fromisoformat(p.expiry)):
            reason = EXPIRING
        if reason:
            state.pending.append(
                Order(
                    p.symbol,
                    CLOSE,
                    p.kind,
                    p.strike,
                    p.expiry,
                    p.lots,
                    p.shares,
                    p.volatility,
                    p.contracts,
                    0.0,
                    p.mark,
                    reason,
                )  # fmt: skip
            )
    if halted:
        return
    leaving = {o.symbol for o in state.pending}
    staying = {s: p for s, p in state.positions.items() if s not in leaving}
    used = sum(p.margin for p in staying.values())
    wanted = [(max(r, 1 - r), s, r) for s, r in ranks.items() if max(r, 1 - r) >= rules.enter_rank]
    for _, symbol, rank in sorted(wanted, key=lambda x: (-x[0], x[1])):
        if symbol in staying or symbol not in margin_pct:
            continue
        kind = PUT if rank > 0.5 else CALL
        found = pick_option(rules, chains, symbol, kind, day, ends)
        if found is None:
            continue
        expiry, strike, bar, own = found
        future = chains.future(symbol, expiry)
        assert future is not None
        worth = future[1] * future[2]
        lots = max(1, round(rules.trade_value / worth))
        if lots * worth > rules.largest * rules.trade_value:
            continue
        shares = float(lots * future[2])
        per_share = om.margin_of_sale(
            future[1], strike, _years(expiry.isoformat(), day), own, bar.close, kind == CALL,
            margin_pct[symbol],
        )  # fmt: skip
        if used + per_share * shares > rules.margin_cap:
            continue
        used += per_share * shares
        state.pending.append(
            Order(
                symbol,
                OPEN,
                kind,
                strike,
                expiry.isoformat(),
                lots,
                shares,
                own,
                bar.contracts,
                per_share,
                bar.close,
                why(symbol, rank),
            )  # fmt: skip
        )


def point(state: State, day: dt.date) -> DayPoint:
    held = list(state.positions.values())
    return DayPoint(
        day.isoformat(),
        state.cash,
        sum(p.margin for p in held),
        sum(p.strike * p.shares for p in held),
        sum(p.kind == PUT for p in held),
        sum(p.kind == CALL for p in held),
    )


def profit_if_moved(
    positions: Mapping[str, Position], day: dt.date, move: float, against: bool = False
) -> float:
    """What the open trades would gain or lose at once if every stock moved by `move`, or each one by
    that much `against` its trade. At unchanged volatility: in a real shock it rises, which costs more."""
    out = 0.0
    for p in positions.values():
        by = (-abs(move) if p.kind == PUT else abs(move)) if against else move
        moved = _estimate(p.future * (1 + by), p.strike, p.expiry, day, p.volatility, p.kind)
        still = _estimate(p.future, p.strike, p.expiry, day, p.volatility, p.kind)
        out += (still - moved) * p.shares
    return out
