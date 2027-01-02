"""Paper-trading account engine (PAPER: simulated money). Pure: no network, no DB, no I/O.

The account is processed one completed session at a time, with the same execution model as
the backtest simulator (app.core.backtest), so paper results and backtests are comparable:

1. Open: splits and dividends with that ex-date are applied to holdings. Orders decided at
   the previous close fill at this session's open (sells first, then buys), with slippage
   and costs.
2. During the session: a holding whose stop or target is touched exits there. An open
   already through the stop (or target) fills at the open. Stop before target if both.
3. Close: the account is valued at the close. The risk level is set, the strategy is
   re-chosen once a week, and orders for the next open are decided: exit signals, time
   exits, trims of holdings above the weight cap, defensive cuts, then new entries.

Allocation rules (config/paper.yaml): 5 to 10 holdings; each new position is 10 to 20% of
the account when bought; a holding that drifts above the cap is trimmed; a holding that
drifts below 10% is NOT topped up (no averaging down); free cash is brought to at most 25%
by each close's decisions. Positions are never leveraged and never short.

The risk desk (app.core.riskdesk) overrules the allocation rules: each session carries a
directive that can block fill-ins (then the holdings minimum and the cash limit are
suspended and cash may sit idle), shrink new strategy entries to the minimum size, or halt
them. Exits are never blocked.
"""

from __future__ import annotations

import datetime as dt
import math
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, field
from typing import Any

from app.core.riskdesk import ENTRIES_HALTED, ENTRIES_MINIMUM, Directive

NORMAL = "Normal"
DEFENSIVE = "Defensive"


@dataclass(frozen=True)
class EngineParams:
    start_capital: float
    min_positions: int
    max_positions: int
    min_weight_pct: float
    max_weight_pct: float
    trim_above_pct: float
    trim_to_pct: float
    max_cash_pct: float
    max_sector_pct: float
    risk_per_position_pct: float
    defensive_regimes: tuple[str, ...]
    defensive_drawdown_pct: float
    drawdown_window_sessions: int
    normal_invested_pct: float
    filler_min_score: float
    stop_atr_multiple: float
    target_r_multiple: float
    max_holding_sessions: int
    slippage_bps: float
    cost_bps_per_side: float
    # Fill-ins: "any" unrejected stock (best score first), "min_score_only" (score at or above
    # filler_min_score), or "off" (cash stays uninvested when signals are short).
    filler_mode: str = "any"
    # Several approved strategies at once: each new one trades at the minimum size until it has
    # this many closed PAPER trades with a positive total; after this many with a total at or
    # below zero it takes no new entries (suspended).
    probation_trades: int = 20
    # Idle cash in an index fund (None = off): cash above `park_keep_cash_pct` of the account
    # that no strategy position uses is held in this symbol. It has no stop, target or time
    # limit, is outside the holdings and size rules, and is sold only as far as strategy buys
    # need the cash. A rebalance waits until the gap is `park_min_trade_pct` of the account.
    park_symbol: str | None = None
    park_keep_cash_pct: float = 2.0
    park_min_trade_pct: float = 3.0


@dataclass
class Holding:
    symbol: str
    shares: int
    entry_date: str
    entry_price: float  # fill price including slippage
    stop: float
    target: float
    strategy: str
    filler: bool
    sector: str | None
    entry_cost: float  # value paid including costs
    entry_weight_pct: float  # share of the account at the fill
    sessions_held: int = 0
    est_sessions_to_target: int | None = None
    max_holding_sessions: int | None = None  # the buying strategy's own limit (None = params)
    park: bool = False  # idle cash held in the index fund (no stop, target or time limit)


PARK_KEY = "index_park"
PARK_NAME = "Idle cash in the index fund"

PROBATION = "probation"
FULL = "full"
SUSPENDED = "suspended"


@dataclass(frozen=True)
class ApprovedStrategy:
    """A strategy the risk desk approved for the paper account, with its own exits."""

    key: str
    name: str
    stage: str = PROBATION  # probation | full (as approved; PAPER results can change it)
    priority: float = 0.0  # when several signal the same stock, the highest wins
    stop_atr_multiple: float | None = None
    target_r_multiple: float | None = None
    max_holding_sessions: int | None = None


@dataclass
class Order:
    symbol: str
    side: str  # buy | sell
    shares: int
    reason: str
    strategy: str
    decided_on: str
    filler: bool = False
    atr: float | None = None  # buys: ATR at the decision close, for the stop
    sector: str | None = None
    est_sessions_to_target: int | None = None
    stop_atr_multiple: float | None = None  # buys: the strategy's own exits (None = params)
    target_r_multiple: float | None = None
    max_holding_sessions: int | None = None
    park: bool = False  # buys and sells of the index fund for idle cash


@dataclass
class Fill:
    date: str
    symbol: str
    side: str
    shares: int
    price: float
    value: float
    costs: float
    realized_pnl: float | None  # sells only, net of both sides' costs
    reason: str
    strategy: str


@dataclass
class Decision:
    date: str
    kind: str  # start | strategy | risk | note
    title: str
    detail: str


@dataclass
class DayPoint:
    date: str
    cash: float
    holdings_value: float
    equity: float
    invested_pct: float
    positions: int
    strategy: str | None
    risk_level: str


@dataclass
class State:
    cash: float
    holdings: dict[str, Holding] = field(default_factory=dict)
    pending: list[Order] = field(default_factory=list)
    strategy: str | None = None
    strategy_since: str | None = None
    strategy_reason: str | None = None
    risk_level: str = NORMAL
    risk_reasons: list[str] = field(default_factory=list)
    # The risk desk's directive in force: fillins_allowed, entries, reasons.
    directive: dict[str, Any] | None = None
    peak_equity: float = 0.0
    realized_pnl: float = 0.0
    dividends: float = 0.0
    last_session: str | None = None
    recent_equity: list[float] = field(default_factory=list)  # closes, newest last
    # Per strategy: closed positions, wins and realised P/L (PAPER), and its current stage.
    strategy_stats: dict[str, dict[str, float]] = field(default_factory=dict)
    strategy_stage: dict[str, str] = field(default_factory=dict)
    approved_keys: list[str] | None = None  # None until the first multi-strategy session

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_json(body: Mapping[str, Any]) -> State:
        data = dict(body)
        data["holdings"] = {k: Holding(**v) for k, v in data.get("holdings", {}).items()}
        data["pending"] = [Order(**o) for o in data.get("pending", [])]
        return State(**data)


@dataclass(frozen=True)
class Bar:
    open: float
    high: float
    low: float
    close: float


@dataclass(frozen=True)
class SymbolDay:
    """What is known about one symbol at one session's close."""

    bar: Bar
    atr: float | None
    score: float | None
    rejected: bool
    entries: Mapping[str, bool]  # strategy key -> entry signal at this close
    exits: Mapping[str, bool]  # strategy key -> exit signal at this close
    split_ratio: float | None = None  # ex-date this session
    dividend: float | None = None  # per share, ex-date this session


@dataclass(frozen=True)
class SessionInput:
    date: dt.date
    symbols: Mapping[str, SymbolDay]
    regime: str | None
    # (strategy key, reason) when the strategy is (re)chosen at this close, else None.
    strategy_choice: tuple[str, str] | None
    sectors: Mapping[str, str | None]
    est_sessions: Mapping[str, int | None]  # strategy key -> median sessions to target
    directive: Directive = Directive()  # the risk desk's directive at this close
    # Several strategies at once (None = the single weekly strategy above).
    approved: tuple[ApprovedStrategy, ...] | None = None
    park: SymbolDay | None = None  # the index fund's day, when idle cash is parked


@dataclass
class StepResult:
    fills: list[Fill] = field(default_factory=list)
    decisions: list[Decision] = field(default_factory=list)
    point: DayPoint | None = None


def new_state(params: EngineParams) -> State:
    return State(cash=params.start_capital, peak_equity=params.start_capital)


def _finite(value: float | None) -> bool:
    return value is not None and math.isfinite(value)


def _rank(score: float | None) -> float:
    return float(score) if score is not None and math.isfinite(score) else -1.0


def on_pre_split_scale(entry_price: float, open_price: float, ratio: float) -> bool:
    """True when a holding's prices are on the scale from before a split, so the split must
    be applied to it.

    Yahoo's stored prices are split-adjusted for all history, back-filled when a split is
    fetched. A holding bought on prices fetched before the split was known is on the old
    scale (about `ratio` times today's price); one bought on already adjusted prices (any
    replay over stored history, or a holding bought after the re-fetch) is not. The entry
    price is compared with the ex-date open on a log scale: nearer to `ratio` x open means
    the old scale. Holdings last at most a few weeks, so a genuine move that large is not
    expected; the decision is logged either way.
    """
    if not (entry_price > 0 and open_price > 0 and ratio > 0) or ratio == 1:
        return False
    relative = math.log(entry_price / open_price)
    return abs(relative - math.log(ratio)) < abs(relative)


def holdings_value(state: State, prices: Mapping[str, float]) -> float:
    return sum(h.shares * prices.get(s, h.entry_price) for s, h in state.holdings.items())


class Engine:
    def __init__(self, params: EngineParams) -> None:
        self.p = params
        self._slip = params.slippage_bps / 10_000.0
        self._cost = params.cost_bps_per_side / 10_000.0

    # -- fills ---------------------------------------------------------------------------

    def _sell(
        self, state: State, day: str, holding: Holding, shares: int, raw: float, reason: str
    ) -> Fill:
        price = raw * (1 - self._slip)
        value = shares * price
        costs = value * self._cost
        basis = holding.entry_cost * shares / holding.shares
        pnl = value - costs - basis
        state.cash += value - costs
        state.realized_pnl += pnl
        holding.entry_cost -= basis
        holding.shares -= shares
        stats = state.strategy_stats.setdefault(
            holding.strategy, {"closed": 0.0, "wins": 0.0, "pnl": 0.0, "open_pnl": 0.0}
        )
        stats["pnl"] += pnl
        stats["open_pnl"] += pnl  # this position's P/L so far
        if holding.shares <= 0:
            stats["closed"] += 1
            if stats["open_pnl"] > 0:
                stats["wins"] += 1
            stats["open_pnl"] = 0.0
            del state.holdings[holding.symbol]
        return Fill(
            day, holding.symbol, "sell", shares, price, value, costs, pnl, reason, holding.strategy
        )

    def _buy(self, state: State, day: str, order: Order, raw: float, equity: float) -> Fill | None:
        price = raw * (1 + self._slip)
        affordable = math.floor(state.cash / (price * (1 + self._cost)))
        shares = min(order.shares, affordable)
        if shares <= 0 or (order.atr is None and not order.park):
            return None
        value = shares * price
        costs = value * self._cost
        state.cash -= value + costs
        if order.park:
            held = state.holdings.get(order.symbol)
            if held is not None:  # adding to the index fund holding
                held.entry_price = (held.entry_price * held.shares + price * shares) / (
                    held.shares + shares
                )
                held.shares += shares
                held.entry_cost += value + costs
            else:
                state.holdings[order.symbol] = Holding(
                    symbol=order.symbol,
                    shares=shares,
                    entry_date=day,
                    entry_price=price,
                    stop=0.0,
                    target=0.0,
                    strategy=PARK_KEY,
                    filler=False,
                    sector=None,
                    entry_cost=value + costs,
                    entry_weight_pct=value / equity * 100.0 if equity > 0 else 0.0,
                    park=True,
                )
            return Fill(
                day, order.symbol, "buy", shares, price, value, costs, None, order.reason, PARK_KEY
            )
        assert order.atr is not None
        stop_multiple = order.stop_atr_multiple or self.p.stop_atr_multiple
        target_multiple = order.target_r_multiple or self.p.target_r_multiple
        risk = stop_multiple * order.atr
        state.holdings[order.symbol] = Holding(
            symbol=order.symbol,
            shares=shares,
            entry_date=day,
            entry_price=price,
            stop=raw - risk,
            target=raw + target_multiple * risk,
            strategy=order.strategy,
            filler=order.filler,
            sector=order.sector,
            entry_cost=value + costs,
            entry_weight_pct=value / equity * 100.0 if equity > 0 else 0.0,
            est_sessions_to_target=order.est_sessions_to_target,
            max_holding_sessions=order.max_holding_sessions,
        )
        return Fill(
            day,
            order.symbol,
            "buy",
            shares,
            price,
            value,
            costs,
            None,
            order.reason,
            order.strategy,
        )

    def _park(
        self,
        state: State,
        day: str,
        price: float,
        symbol: str,
        equity: float,
        strategy_after: float,
        closes: Mapping[str, float],
    ) -> None:
        """Order index-fund shares so that idle cash (above the reserve) is invested, selling
        only as far as the planned strategy buys need the cash. `strategy_after` is the value
        of strategy positions after the orders planned at this close."""
        if price <= 0 or any(o.park for o in state.pending):
            return  # an index-fund order is still waiting for its bar
        held = state.holdings.get(symbol)
        held_shares = held.shares if held is not None else 0
        sells = sum(
            o.shares * closes.get(o.symbol, 0.0)
            for o in state.pending
            if o.side == "sell" and not o.park
        )
        buys = sum(o.shares * closes.get(o.symbol, 0.0) for o in state.pending if o.side == "buy")
        buffer = 1 + 2 * (self._slip + self._cost)
        reserve = self.p.park_keep_cash_pct / 100.0 * equity
        cash_after = state.cash + sells - buys * buffer  # before any index-fund order
        target_value = max(0.0, equity - strategy_after - reserve)
        gap = target_value - held_shares * price
        step = self.p.park_min_trade_pct / 100.0 * equity
        if cash_after < 0 or gap <= -step:  # strategy buys need the cash, or far too much held
            need = max(-cash_after, -gap if gap < 0 else 0.0)
            shares = min(held_shares, math.ceil(need / (price * (1 - self._slip - self._cost))))
            if shares > 0:
                why = (
                    "index fund: sold to pay for strategy buys"
                    if cash_after < 0
                    else "index fund: holding more than the idle cash"
                )
                state.pending.append(Order(symbol, "sell", shares, why, PARK_KEY, day, park=True))
        elif gap >= step:
            spare = max(0.0, cash_after - reserve)
            shares = math.floor(min(gap, spare) / (price * buffer))
            if shares > 0:
                state.pending.append(
                    Order(
                        symbol,
                        "buy",
                        shares,
                        "index fund: idle cash (no approved strategy needs it)",
                        PARK_KEY,
                        day,
                        park=True,
                    )
                )

    def _stage(self, state: State, item: ApprovedStrategy) -> str:
        """Probation until `probation_trades` closed PAPER trades; then full if their total is
        positive, else suspended."""
        stats = state.strategy_stats.get(item.key, {})
        if stats.get("closed", 0) >= self.p.probation_trades:
            return FULL if stats.get("pnl", 0.0) > 0 else SUSPENDED
        return item.stage if item.stage in (PROBATION, FULL) else PROBATION

    def _filler_reason(self, score: float | None) -> str:
        text = "fill-in to meet the cash and holdings rules"
        if score is None or not math.isfinite(score):
            return text + " (no score)"
        if score < self.p.filler_min_score:
            return text + f" (score {score:.0f}, below the usual {self.p.filler_min_score:g})"
        return text + f" (score {score:.0f})"

    # -- one session -------------------------------------------------------------------

    def step(self, state: State, session: SessionInput) -> StepResult:
        day = session.date.isoformat()
        out = StepResult()
        syms = session.symbols
        park_symbol = self.p.park_symbol if session.park is not None else None
        # Prices (and corporate actions) include the index fund; strategy decisions do not.
        priced = {**syms, park_symbol: session.park} if park_symbol and session.park else syms

        # 1. Corporate actions with this ex-date.
        for symbol, holding in list(state.holdings.items()):
            info = priced.get(symbol)
            if info is None:
                continue
            if (
                _finite(info.split_ratio)
                and info.split_ratio
                and info.split_ratio > 0
                and info.split_ratio != 1
            ):
                ratio = float(info.split_ratio)
                if on_pre_split_scale(holding.entry_price, info.bar.open, ratio):
                    holding.shares = int(round(holding.shares * ratio))
                    holding.entry_price /= ratio
                    holding.stop /= ratio
                    holding.target /= ratio
                    out.decisions.append(
                        Decision(day, "note", f"Split in {symbol}", f"{ratio:g}-for-1 applied.")
                    )
                else:
                    out.decisions.append(
                        Decision(
                            day,
                            "note",
                            f"Split in {symbol}",
                            f"{ratio:g}-for-1 on this date. Not applied: the holding was bought "
                            "on prices already adjusted for it.",
                        )
                    )
            if _finite(info.dividend) and info.dividend:
                amount = holding.shares * float(info.dividend)
                state.cash += amount
                state.dividends += amount

        # 2. Orders from the previous close fill at this open: sells, then buys.
        opening = {s: i.bar.open for s, i in priced.items()}
        equity_open = state.cash + holdings_value(state, opening)
        still_pending: list[Order] = []
        for order in [o for o in state.pending if o.side == "sell"]:
            to_sell = state.holdings.get(order.symbol)
            if to_sell is None:
                continue
            if order.symbol not in priced:
                still_pending.append(order)
                continue
            shares = min(order.shares, to_sell.shares)
            out.fills.append(
                self._sell(state, day, to_sell, shares, opening[order.symbol], order.reason)
            )
        bought_today: set[str] = set()
        for order in [o for o in state.pending if o.side == "buy"]:
            if order.symbol in state.holdings and not order.park:
                continue
            if order.symbol not in priced:
                still_pending.append(order)
                continue
            fill = self._buy(state, day, order, opening[order.symbol], equity_open)
            if fill:
                out.fills.append(fill)
                bought_today.add(order.symbol)
        state.pending = still_pending

        # 3. Stops and targets during the session (the index fund has none).
        for symbol, holding in list(state.holdings.items()):
            info = syms.get(symbol)
            if info is None or holding.park:
                continue
            bar, old = info.bar, symbol not in bought_today
            raw: float | None = None
            reason = ""
            if old and bar.open <= holding.stop:
                raw, reason = bar.open, "stop (gap)"
            elif bar.low <= holding.stop:
                raw, reason = holding.stop, "stop"
            elif old and bar.open >= holding.target:
                raw, reason = bar.open, "target (gap)"
            elif bar.high >= holding.target:
                raw, reason = holding.target, "target"
            if raw is not None:
                out.fills.append(self._sell(state, day, holding, holding.shares, raw, reason))

        # 4. Close: value the account.
        closes = {s: i.bar.close for s, i in priced.items()}
        for holding in state.holdings.values():
            holding.sessions_held += 1
        held_value = holdings_value(state, closes)
        equity = state.cash + held_value
        state.peak_equity = max(state.peak_equity, equity)
        state.recent_equity = [*state.recent_equity, equity][-self.p.drawdown_window_sessions :]
        recent_high = max(state.recent_equity)
        drawdown = (1 - equity / recent_high) * 100.0 if recent_high > 0 else 0.0

        # 5. Risk level.
        reasons: list[str] = []
        if session.regime in self.p.defensive_regimes:
            reasons.append(f"market regime is {session.regime}")
        if drawdown >= self.p.defensive_drawdown_pct:
            reasons.append(
                f"account is {drawdown:.1f}% below its highest close of the last "
                f"{self.p.drawdown_window_sessions} sessions "
                f"(limit {self.p.defensive_drawdown_pct:g}%)"
            )
        level = DEFENSIVE if reasons else NORMAL
        if level != state.risk_level:
            out.decisions.append(
                Decision(
                    day,
                    "risk",
                    f"Risk level: {level}",
                    (
                        "; ".join(reasons).capitalize() + ". Invest down to "
                        f"{100 - self.p.max_cash_pct:g}% and use the smallest new sizes."
                    )
                    if reasons
                    else "No risk warning is active. Back to normal sizing.",
                )
            )
        state.risk_level, state.risk_reasons = level, reasons

        # 6. Strategy (re)choice.
        if session.strategy_choice is not None:
            key, why = session.strategy_choice
            if key != state.strategy:
                title = (
                    f"Strategy chosen: {key}"
                    if state.strategy is None
                    else f"Strategy switched: {state.strategy} -> {key}"
                )
                out.decisions.append(Decision(day, "strategy", title, why))
                state.strategy, state.strategy_since = key, day
            state.strategy_reason = why
        strategy = state.strategy

        # 6b. The risk desk's directive for this close.
        rule = session.directive
        current = {
            "fillins_allowed": rule.fillins_allowed,
            "entries": rule.entries,
            "reasons": list(rule.reasons),
        }
        previous = state.directive
        if previous is None or (previous["fillins_allowed"], previous["entries"]) != rule.key():
            out.decisions.append(
                Decision(
                    day,
                    "risk",
                    f"Risk desk: {rule.headline()}",
                    " ".join(rule.reasons) or "No risk-desk restriction is active.",
                )
            )
        state.directive = current

        # 6c. Several approved strategies: stages follow their own PAPER results.
        multi = session.approved is not None
        active: dict[str, ApprovedStrategy] = {}
        if multi:
            approved = session.approved or ()
            keys = [a.key for a in approved]
            if keys != state.approved_keys:
                out.decisions.append(
                    Decision(
                        day,
                        "strategy",
                        "Approved strategies: " + (", ".join(a.name for a in approved) or "none"),
                        "Set by the risk desk. A stock is bought when any of them gives an entry "
                        "signal; that strategy's own stop, target, holding limit and size apply."
                        if approved
                        else "No strategy is approved: no strategy entries until one is.",
                    )
                )
                state.approved_keys = keys
            for item in approved:
                stage = self._stage(state, item)
                before = state.strategy_stage.get(item.key)
                if before is not None and before != stage:
                    stats = state.strategy_stats.get(item.key, {})
                    out.decisions.append(
                        Decision(
                            day,
                            "strategy",
                            f"{item.name}: {stage}",
                            f"{int(stats.get('closed', 0))} closed PAPER trades, realised "
                            f"{stats.get('pnl', 0.0):,.0f}. "
                            + (
                                "Full size from now on."
                                if stage == FULL
                                else "No new entries: its PAPER total is not positive."
                            ),
                        )
                    )
                state.strategy_stage[item.key] = stage
                if stage != SUSPENDED:
                    active[item.key] = item
            if state.strategy is not None:  # leaving the single weekly strategy
                state.strategy, state.strategy_since = None, day
                state.strategy_reason = "Several risk-approved strategies trade at once."
            strategy = None

        # 7. Orders for the next open.
        state.pending = [o for o in state.pending]  # carried-over orders (missing bars)
        selling: dict[str, int] = {o.symbol: o.shares for o in state.pending if o.side == "sell"}

        def plan_sell(symbol: str, shares: int, reason: str) -> None:
            holding = state.holdings[symbol]
            shares = min(shares, holding.shares - selling.get(symbol, 0))
            if shares <= 0:
                return
            selling[symbol] = selling.get(symbol, 0) + shares
            state.pending.append(Order(symbol, "sell", shares, reason, holding.strategy, day))

        for symbol, holding in list(state.holdings.items()):
            info = syms.get(symbol)
            if info is None or holding.park:
                continue
            # Fill-ins have no exit signal (they were bought for the allocation rules, often
            # without one); they leave by stop, target or time limit only.
            if not holding.filler and info.exits.get(holding.strategy, False):
                plan_sell(symbol, holding.shares, "exit signal")
            elif holding.sessions_held >= (
                holding.max_holding_sessions or self.p.max_holding_sessions
            ):
                plan_sell(symbol, holding.shares, "time limit")

        def value_after(symbol: str) -> float:
            h = state.holdings[symbol]
            return (h.shares - selling.get(symbol, 0)) * closes.get(symbol, h.entry_price)

        # Trim holdings that drifted above the cap.
        if equity > 0:
            for symbol, holding in state.holdings.items():
                price = closes.get(symbol)
                if price is None or symbol in selling or holding.park:
                    continue
                weight = value_after(symbol) / equity * 100.0
                if weight > self.p.trim_above_pct:
                    keep = math.floor(equity * self.p.trim_to_pct / 100.0 / price)
                    plan_sell(
                        symbol,
                        holding.shares - keep,
                        f"trim: {weight:.1f}% of the account is above the "
                        f"{self.p.trim_above_pct:g}% cap",
                    )

        def strategy_holdings() -> list[str]:
            return [s for s, h in state.holdings.items() if not h.park]

        def projected() -> tuple[float, int]:
            # Strategy positions only: the index fund holds idle cash and is sold as needed.
            invested = sum(value_after(s) for s in strategy_holdings())
            count = sum(1 for s in strategy_holdings() if value_after(s) > 0)
            return invested, count

        # Defensive: cut exposure toward the minimum invested level, weakest first, never
        # below the minimum weight. Only an excess of at least one minimum-size position is
        # cut, so fill-ins and cuts do not trade against each other day after day.
        invested, count = projected()
        floor_invested = (100.0 - self.p.max_cash_pct) / 100.0 * equity
        tolerance = self.p.min_weight_pct / 100.0 * equity
        if level == DEFENSIVE and invested > floor_invested + tolerance and equity > 0:
            excess = invested - floor_invested
            order_by = sorted(
                (s for s in strategy_holdings() if value_after(s) > 0 and s in closes),
                key=lambda s: (_rank(syms[s].score), s),
            )
            minimum = self.p.min_weight_pct / 100.0 * equity
            for symbol in order_by:
                if excess <= 0:
                    break
                room = value_after(symbol) - minimum
                if room <= 0:
                    continue
                cut = min(room, excess)
                shares = math.floor(cut / closes[symbol])
                if shares > 0:
                    plan_sell(symbol, shares, "risk cut: " + "; ".join(reasons))
                    excess -= shares * closes[symbol]

        # New entries.
        invested, count = projected()
        cash_after = equity - invested
        aim = floor_invested if level == DEFENSIVE else self.p.normal_invested_pct / 100.0 * equity
        sector_value: dict[str, float] = {}
        for symbol in strategy_holdings():
            sector = state.holdings[symbol].sector
            if sector:
                sector_value[sector] = sector_value.get(sector, 0.0) + value_after(symbol)

        buying = {o.symbol for o in state.pending if o.side == "buy"}

        def eligible(symbol: str, info: SymbolDay) -> bool:
            return (
                symbol not in state.holdings
                and symbol not in buying
                and not info.rejected
                and _finite(info.atr)
                and (info.atr or 0) > 0
                and info.bar.close > 0
            )

        picks: dict[str, ApprovedStrategy] = {}
        if multi:
            for s, i in syms.items():
                if not eligible(s, i):
                    continue
                candidates = [a for k, a in active.items() if i.entries.get(k, False)]
                if candidates:
                    picks[s] = max(candidates, key=lambda a: (a.priority, a.key))
            signals = sorted(picks, key=lambda s: (-picks[s].priority, -_rank(syms[s].score), s))
        else:
            signals = sorted(
                (
                    s
                    for s, i in syms.items()
                    if strategy
                    and rule.entries != ENTRIES_HALTED
                    and eligible(s, i)
                    and i.entries.get(strategy, False)
                ),
                key=lambda s: (-_rank(syms[s].score), s),
            )
        # Fill-ins: stocks at or above the usual minimum score first (best first), then,
        # only if the holdings and cash rules still need it, any unrejected stock.
        fillers = sorted(
            (
                s
                for s, i in syms.items()
                if eligible(s, i)
                and s not in signals
                and self.p.filler_mode != "off"
                and (
                    self.p.filler_mode != "min_score_only"
                    or _rank(i.score) >= self.p.filler_min_score
                )
            ),
            key=lambda s: (
                _rank(syms[s].score) < self.p.filler_min_score,
                -_rank(syms[s].score),
                s,
            ),
        )

        def weight_for(info: SymbolDay, chosen: ApprovedStrategy | None = None) -> float:
            if level == DEFENSIVE:
                return self.p.min_weight_pct
            if multi:
                if chosen is None or state.strategy_stage.get(chosen.key) != FULL:
                    return self.p.min_weight_pct
            elif rule.entries == ENTRIES_MINIMUM:
                return self.p.min_weight_pct
            multiple = (chosen.stop_atr_multiple if chosen else None) or self.p.stop_atr_multiple
            stop_pct = multiple * float(info.atr or 0) / info.bar.close * 100.0
            raw_weight = self.p.risk_per_position_pct / stop_pct * 100.0 if stop_pct > 0 else 0
            return min(self.p.max_weight_pct, max(self.p.min_weight_pct, raw_weight))

        def try_open(symbol: str, filler: bool, needed: float, sector_cap: bool = True) -> bool:
            nonlocal invested, count, cash_after
            info = syms[symbol]
            chosen = None if filler else picks.get(symbol)
            weight = weight_for(info, chosen)
            amount = weight / 100.0 * equity
            if filler or count >= self.p.min_positions:
                amount = min(amount, max(needed, self.p.min_weight_pct / 100.0 * equity))
            # Keep a small buffer for slippage and costs.
            amount = min(amount, cash_after / (1 + 2 * (self._slip + self._cost)))
            if amount < self.p.min_weight_pct / 100.0 * equity * 0.999:
                return False
            sector = session.sectors.get(symbol)
            if (
                sector_cap
                and sector
                and (sector_value.get(sector, 0.0) + amount) / equity * 100.0
                > (self.p.max_sector_pct + 1e-9)
            ):
                return False
            shares = math.floor(amount / info.bar.close)
            if shares <= 0:
                return False
            if filler:
                key = "score_model"
            elif chosen is not None:
                key = chosen.key
            else:
                key = strategy or "score_model"
            if filler:
                reason = self._filler_reason(info.score)
            elif chosen is not None:
                stage = state.strategy_stage.get(chosen.key, PROBATION)
                reason = f"{chosen.name} entry signal ({stage} size)"
            else:
                reason = f"{key} entry signal"
            state.pending.append(
                Order(
                    symbol,
                    "buy",
                    shares,
                    reason,
                    key,
                    day,
                    filler=filler,
                    atr=info.atr,
                    sector=sector,
                    est_sessions_to_target=session.est_sessions.get(key),
                    stop_atr_multiple=chosen.stop_atr_multiple if chosen else None,
                    target_r_multiple=chosen.target_r_multiple if chosen else None,
                    max_holding_sessions=chosen.max_holding_sessions if chosen else None,
                )
            )
            spent = shares * info.bar.close
            invested += spent
            cash_after -= spent
            count += 1
            if sector:
                sector_value[sector] = sector_value.get(sector, 0.0) + spent
            return True

        if equity > 0:
            for symbol in signals:
                if count >= self.p.max_positions or invested >= aim * 0.999:
                    break
                try_open(symbol, False, aim - invested)
            # Fill-ins respect the sector cap first. The holdings and cash rules come before
            # the sector cap, so a second pass may ignore it. None when the risk desk blocks
            # them: then the holdings minimum and the cash limit are suspended.
            for respect_sector in (True, False) if rule.fillins_allowed else ():
                for symbol in fillers:
                    short_count = count < self.p.min_positions
                    # With the index fund on, idle cash is held there, so the cash rule needs
                    # no fill-ins.
                    short_cash = (
                        not park_symbol and cash_after > self.p.max_cash_pct / 100.0 * equity
                    )
                    if count >= self.p.max_positions or not (short_count or short_cash):
                        break
                    if any(o.symbol == symbol and o.side == "buy" for o in state.pending):
                        continue
                    try_open(symbol, True, floor_invested - invested, respect_sector)

        if park_symbol and session.park is not None and equity > 0:
            self._park(state, day, session.park.bar.close, park_symbol, equity, invested, closes)

        out.point = DayPoint(
            date=day,
            cash=state.cash,
            holdings_value=held_value,
            equity=equity,
            invested_pct=held_value / equity * 100.0 if equity > 0 else 0.0,
            positions=len(state.holdings),
            strategy=(f"{len(active)} approved" if active else None) if multi else strategy,
            risk_level=level,
        )
        state.last_session = day
        return out


def run(
    engine: Engine,
    state: State,
    sessions: list[SessionInput],
    on_step: Callable[[SessionInput, StepResult], None] | None = None,
) -> tuple[list[Fill], list[Decision], list[DayPoint]]:
    fills: list[Fill] = []
    decisions: list[Decision] = []
    points: list[DayPoint] = []
    for session in sessions:
        result = engine.step(state, session)
        fills.extend(result.fills)
        decisions.extend(result.decisions)
        if result.point:
            points.append(result.point)
        if on_step:
            on_step(session, result)
    return fills, decisions, points


def choose_strategy(
    trades: Mapping[str, list[tuple[dt.date, dt.date, float]]],
    as_of: dt.date,
    current: str | None,
    default: str,
    lookback_days: int,
    min_trades: int,
    margin_r: float,
    names: Mapping[str, str],
) -> tuple[str, str]:
    """Pick the strategy with the highest average net R over trades that entered within the
    lookback and had already closed by `as_of`. `trades`: key -> (entry, exit, R)."""
    start = as_of - dt.timedelta(days=lookback_days)
    rows: list[tuple[str, float, int]] = []
    for key, items in trades.items():
        rs = [r for entry, exit_, r in items if entry >= start and exit_ <= as_of]
        if len(rs) >= min_trades:
            rows.append((key, sum(rs) / len(rs), len(rs)))
    if not rows:
        keep = current or default
        return keep, (
            f"No strategy has {min_trades} closed trades in the last {lookback_days} days, "
            f"so {names.get(keep, keep)} is kept."
        )
    rows.sort(key=lambda r: (-r[1], r[0]))
    best_key, best_r, best_n = rows[0]
    table = "; ".join(f"{names.get(k, k)} {r:+.2f} R ({n} trades)" for k, r, n in rows)
    basis = (
        f"Average net R per trade, BACKTEST, trades entered in the last {lookback_days} days "
        f"and closed by {as_of.isoformat()}: {table}."
    )
    current_row = next((r for r in rows if r[0] == current), None)
    if current_row is not None and best_key != current and best_r - current_row[1] < margin_r:
        return current or default, (
            f"{basis} {names.get(best_key, best_key)} leads by less than {margin_r:g} R, so "
            f"{names.get(current or default, current)} is kept."
        )
    if best_r <= 0:
        return best_key, f"{basis} Even the best average is not positive."
    return best_key, f"{basis} Highest: {names.get(best_key, best_key)}."
