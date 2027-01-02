"""One PAPER account on Nifty options, one session at a time, minute by minute.

The afternoon before an expiry it sells a call above and a put below the price when options are dear
(the gauge D, app/core/nifty_swings.py), with a far call and put bought as protection, and buys all back
on expiry day. Pure logic: prices come in through `Market`; the same code runs the account and its past test."""

from __future__ import annotations

import datetime as dt
import math
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol

from app.core import option_math as om
from app.core.nifty_swings import MINUTES

CALL, PUT = "call", "put"
ROOM = 4  # strikes each side of the price looked at for the at-the-money one
SETTLED = "settled by the exchange at expiry"


class Market(Protocol):
    """Prices of one session. Minute 0 ends at 9:16."""

    def index(self, minute: int) -> float | None: ...
    def price(self, expiry: dt.date, strike: float, kind: str, minute: int) -> float | None:
        """The last trade up to the end of the minute."""
        ...

    def fill(self, expiry: dt.date, strike: float, kind: str, minute: int) -> float | None:
        """The first trade after the end of the minute."""
        ...


@dataclass(frozen=True)
class Rules:
    capital: float
    margin_cap: float
    lots: int
    lot_size: int
    step: float  # between two strikes
    distance: float  # points from the at-the-money strike
    protect_pct: float
    sell_from: float  # D at least this to sell
    keep_from: float  # D below this the next morning: out
    shift_points: float
    stop_pct: float  # of the index, in a day
    check_minute: int
    close_minute: int  # sell, and on expiry day leave, at the end of this minute
    last_shift: int
    scan_pct: float
    volatility_step: float
    exposure_pct: float
    expiry_extra_pct: float
    gap_points: float
    gap_share: float
    fees: om.OptionFees


@dataclass
class Leg:
    kind: str
    strike: float
    shares: float  # below 0: sold
    entry: float
    mark: float


@dataclass
class State:
    value: float
    legs: list[Leg] = field(default_factory=list)
    expiry: str | None = None
    centre: float = 0.0
    margin: float = 0.0
    opened: str | None = None  # the day the running trade was sold
    gauge: float | None = None  # D when it was sold

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_json(cls, raw: dict[str, Any]) -> State:
        return cls(**{**raw, "legs": [Leg(**leg) for leg in raw["legs"]]})


@dataclass
class Fill:
    date: str
    minute: int
    action: str  # "sell" or "buy"
    kind: str
    strike: float
    expiry: str
    shares: float
    price: float  # after the gap
    costs: float  # gap and charges, INR
    reason: str
    gap: float = 0.0  # the gap's part of the costs


@dataclass(frozen=True)
class Plan:
    """What is known about a session before it is traded."""

    day: dt.date
    expiry: dt.date  # the nearest one, today included
    sessions_left: int  # to that expiry; 0 today
    dearness: Callable[[int, float, float], float | None]  # minute, straddle, index -> D


@dataclass
class Session:
    """What happened in it."""

    fills: list[Fill] = field(default_factory=list)
    gauges: list[tuple[int, float]] = field(default_factory=list)  # minute, D when a rule asked
    stopped: bool = False
    finished: bool = False  # nothing waits any more for a price
    minute: int = -1  # the last one seen
    notes: list[str] = field(default_factory=list)


def _years(expiry: str | dt.date, day: dt.date) -> float:
    end = dt.date.fromisoformat(expiry) if isinstance(expiry, str) else expiry
    return max((end - day).days, 0.25) / 365


def margin(
    rules: Rules, legs: list[Leg], index: float, day: dt.date, expiry: dt.date, expiring: bool
) -> float:
    """ESTIMATE of NSE's margin: the worst of its price and volatility cases over all legs together,
    an exposure part on every sold option and an extra one on expiry day."""
    if not legs:
        return 0.0
    years, scan = _years(expiry, day), rules.scan_pct / 100
    spread = [om.implied(x.mark, index, x.strike, years, x.kind == CALL) or 0.2 for x in legs]

    def worth(move: float, volatility: float) -> float:
        return sum(
            x.shares
            * om.value(
                index * (1 + move), x.strike, years, max(v + volatility, 0.03), x.kind == CALL
            )
            for x, v in zip(legs, spread, strict=True)
        )

    now = sum(x.shares * x.mark for x in legs)
    cases = [
        now - worth(sign * part * scan, v)
        for sign in (-1, 1)
        for part in (0, 1 / 3, 2 / 3, 1)
        for v in (-rules.volatility_step, rules.volatility_step)
    ]
    sold = -sum(x.shares for x in legs if x.shares < 0)
    extra = rules.exposure_pct + (rules.expiry_extra_pct if expiring else 0.0)
    return max(max(cases), 0.0) + sold * index * extra / 100 + max(-now, 0.0)


def if_moved(state: State, index: float, day: dt.date, move: float) -> float:
    """Profit or loss if Nifty opened `move` away now, volatility unchanged."""
    if not state.legs or state.expiry is None:
        return 0.0
    years = _years(state.expiry, day)
    total = 0.0
    for x in state.legs:
        v = om.implied(x.mark, index, x.strike, years, x.kind == CALL) or 0.2
        total += x.shares * (
            om.value(index * (1 + move), x.strike, years, v, x.kind == CALL)
            - om.value(index, x.strike, years, v, x.kind == CALL)
        )
    return total


def straddle(
    rules: Rules, market: Market, expiry: dt.date, index: float, minute: int
) -> tuple[float, float, float] | None:
    """The at-the-money strike (where call and put cost the same), the price of both together, and
    the level of Nifty they imply. That level is used for the sale: it is what the options trade on,
    also when the published index is late or stands still (as in the minute set of the past test after
    15:15 since August 2026)."""
    near = round(index / rules.step) * rules.step
    best: tuple[float, float, float, float] | None = None
    for i in range(-ROOM, ROOM + 1):
        k = near + i * rules.step
        c, p = (market.price(expiry, k, kind, minute) for kind in (CALL, PUT))
        if c is not None and p is not None and (best is None or abs(c - p) < best[0]):
            best = abs(c - p), k, c + p, k + c - p
    return None if best is None else best[1:]


def _trade(
    rules: Rules,
    state: State,
    session: Session,
    market: Market,
    plan: Plan,
    minute: int,
    wanted: list[tuple[str, float, float]],
    reason: str,
) -> bool:
    """Trades from what is held to `wanted` (kind, strike, shares), all at once or not at all."""
    expiry = state.expiry or plan.expiry.isoformat()
    end = dt.date.fromisoformat(expiry)
    have = {(x.kind, x.strike): x for x in state.legs}
    want = {(k, s): n for k, s, n in wanted if n}
    changes = [
        (key, want.get(key, 0.0) - (have[key].shares if key in have else 0.0))
        for key in {**have, **want}
    ]
    changes = [(key, n) for key, n in changes if n]
    prices = {key: market.fill(end, key[1], key[0], minute) for key, _ in changes}
    if any(p is None for p in prices.values()):
        return False
    for key, n in changes:
        raw = prices[key]
        assert raw is not None
        selling, size = n < 0, abs(n)
        gap = min(rules.gap_points + rules.gap_share * raw, raw if selling else math.inf)
        charge = rules.fees.order(raw * size, selling)
        if key in have:
            state.value += have[key].shares * (raw - have[key].mark)
        state.value -= gap * size + charge
        session.fills.append(
            Fill(
                plan.day.isoformat(),
                minute + 1,
                "sell" if selling else "buy",
                key[0],
                key[1],
                expiry,
                size,
                raw - gap if selling else raw + gap,
                gap * size + charge,
                reason,
                gap * size,
            )  # fmt: skip
        )
        left = want.get(key, 0.0)
        if key in have:
            have[key].mark = raw
            have[key].shares = left
        elif left:
            have[key] = Leg(key[0], key[1], left, raw, raw)
    state.legs = [x for x in have.values() if x.shares]
    if state.legs:
        state.expiry = expiry
    else:
        state.expiry, state.opened, state.gauge, state.margin = None, None, None, 0.0
    return True


def _sold(rules: Rules, strike: float, shares: float) -> list[tuple[str, float, float]]:
    return [(CALL, strike + rules.distance, -shares), (PUT, strike - rules.distance, -shares)]


def _opening(
    rules: Rules, market: Market, plan: Plan, strike: float, index: float, minute: int
) -> list[tuple[str, float, float]] | None:
    """The four legs at the size the margin limit allows; None when a price is missing."""
    far = max(round(index * rules.protect_pct / 100 / rules.step), 1) * rules.step
    one = [*_sold(rules, strike, 1.0), (CALL, strike + far, 1.0), (PUT, strike - far, 1.0)]
    legs: list[Leg] = []
    for kind, k, n in one:
        p = market.price(plan.expiry, k, kind, minute)
        if p is None:
            return None
        legs.append(Leg(kind, k, n * rules.lot_size, p, p))
    each = margin(rules, legs, index, plan.day, plan.expiry, True)  # the rate of expiry day
    lots = min(rules.lots, int(rules.margin_cap / each)) if each > 0 else rules.lots
    return [(kind, k, n * lots * rules.lot_size) for kind, k, n in one]


def run(rules: Rules, state: State, plan: Plan, market: Market, upto: int = MINUTES) -> Session:
    """Moves `state` through the session, as far as minute `upto`."""
    out = Session()
    start, first = state.value, None
    waiting: tuple[str, str] | None = None  # what, why: until every price is there
    expiring = plan.sessions_left == 0
    strike, level = 0.0, 0.0

    def mark(minute: int) -> None:
        if state.expiry is None:
            return
        end = dt.date.fromisoformat(state.expiry)
        for x in state.legs:
            p = market.price(end, x.strike, x.kind, minute)
            if p is not None:
                state.value += x.shares * (p - x.mark)
                x.mark = p

    def gauge(minute: int, index: float) -> tuple[float, float, float] | None:
        """(at-the-money strike, D, Nifty as the options see it)"""
        found = straddle(rules, market, plan.expiry, index, minute)
        d = plan.dearness(minute, found[1], found[2]) if found else None
        if found is None or d is None:
            return None
        return found[0], d, found[2]

    for minute in range(min(upto, MINUTES)):
        index = market.index(minute)
        if index is None:
            continue
        first = first or index
        out.minute = minute
        mark(minute)
        held = bool(state.legs)
        if held and (waiting is None or waiting[0] == "shift") and minute >= 1:
            if state.value - start < -rules.stop_pct / 100 * first * _size(state):
                waiting, out.stopped = ("close", "loss limit of the day"), True
            elif minute == rules.close_minute and expiring:
                waiting = "close", "expiry day, 15:20"
            elif minute == rules.check_minute and expiring:
                seen = gauge(minute, index)
                if seen is not None:
                    out.gauges.append((minute, seen[1]))
                    if seen[1] < rules.keep_from:
                        waiting = "close", f"options got cheap (D {seen[1]:.2f})"
            if (
                waiting is None
                and minute < rules.last_shift
                and abs(index - state.centre) >= rules.shift_points
            ):
                waiting = "shift", f"Nifty moved {index - state.centre:+.0f} points"
        elif not held and waiting is None and plan.sessions_left == 1:
            if minute == rules.close_minute or (minute > rules.close_minute and not out.gauges):
                seen = gauge(minute, index)
                if seen is not None:
                    out.gauges.append((minute, seen[1]))
                    strike, level = seen[0], seen[2]
                    if seen[1] >= rules.sell_from:
                        waiting = "open", f"options are dear (D {seen[1]:.2f})"
                    else:
                        out.notes.append(
                            f"No trade: D was {seen[1]:.2f}, below {rules.sell_from:g}"
                        )
        if waiting is None:
            continue
        what, why = waiting
        if what == "close":
            done = _trade(rules, state, out, market, plan, minute, [], why)
        elif what == "open":
            legs = _opening(rules, market, plan, strike, level, minute)
            done = legs is not None and _trade(rules, state, out, market, plan, minute, legs, why)
            if done:
                state.centre, state.opened = level, plan.day.isoformat()
                state.gauge = out.gauges[-1][1]
        else:
            found = straddle(rules, market, plan.expiry, index, minute)
            size = _size(state)
            keep = [(x.kind, x.strike, x.shares) for x in state.legs if x.shares > 0]
            done = found is not None and _trade(
                rules, state, out, market, plan, minute, _merge([*keep, *_sold(rules, found[0], size)]), why,
            )  # fmt: skip
            if done:
                state.centre = index
        if done:
            waiting = None
    out.finished = waiting is None
    return out


def _size(state: State) -> float:
    """Shares sold on one side."""
    return max((-x.shares for x in state.legs), default=0.0)


def _merge(legs: list[tuple[str, float, float]]) -> list[tuple[str, float, float]]:
    out: dict[tuple[str, float], float] = {}
    for kind, strike, shares in legs:
        out[kind, strike] = out.get((kind, strike), 0.0) + shares
    return [(kind, strike, shares) for (kind, strike), shares in out.items()]


def settle(rules: Rules, state: State, day: dt.date, final: float, reason: str) -> list[Fill]:
    """Whatever is left at expiry is worth only what it is in the money at Nifty's final price."""
    fills = []
    for x in state.legs:
        worth = max(final - x.strike if x.kind == CALL else x.strike - final, 0.0)
        state.value += x.shares * (worth - x.mark)
        fills.append(
            Fill(
                day.isoformat(),
                MINUTES,
                "buy" if x.shares < 0 else "sell",
                x.kind,
                x.strike,
                state.expiry or day.isoformat(),
                abs(x.shares),
                worth,
                0.0,
                reason,
            )  # fmt: skip
        )
    state.legs, state.expiry, state.opened, state.gauge, state.margin = [], None, None, None, 0.0
    return fills
