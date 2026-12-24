"""Looks back at closed trades. Pure: no network, no DB, no I/O.

Three questions: what did the stock do after we left it, did the stock that replaced it do
better, and do exits as a whole come too early? Moves are always seen from the trade's side:
plus means that staying in would have made money."""

from __future__ import annotations

import datetime as dt
import math
import statistics
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from app.core.futures import LONG, Fill

SAME_SIDE_FIRST_DAYS = 7  # a place left empty longer than this was not replaced
STOPPED = "stop"  # reasons starting with this close during the day, after the open


@dataclass
class Trade:
    """One trade, open or closed, from its fills."""

    symbol: str
    side: str
    shares: float
    lots: int
    opened: str
    entry: float
    contract: str
    strategy: str
    closed: str | None = None
    exit: float | None = None
    pnl: float | None = None
    reason: str = ""
    estimate: bool = False  # closed today; the evening file sets the final price

    @property
    def sign(self) -> int:
        return 1 if self.side == LONG else -1

    @property
    def key(self) -> str:
        return f"{self.symbol}|{self.opened}|{self.side}"


def trades_from(fills: Iterable[Mapping[str, Any]]) -> list[Trade]:
    """Every trade in the order it was opened."""
    out: list[Trade] = []
    running: dict[str, Trade] = {}
    for f in fills:
        if f["action"] == "open":
            trade = Trade(
                f["symbol"],
                f["side"],
                f["shares"],
                f["lots"],
                f["date"],
                f["price"],
                f.get("contract") or "",
                f["strategy"],
            )
            running[trade.symbol] = trade
            out.append(trade)
            continue
        found = running.pop(f["symbol"], None)
        if found is not None:
            found.closed, found.exit, found.pnl = f["date"], f["price"], f["pnl"]
            found.shares, found.reason = f["shares"], f["reason"]
            found.contract = f.get("contract") or found.contract
            found.estimate = bool(f.get("estimate"))
    return out


def replacements(trades: Sequence[Trade]) -> dict[str, str]:
    """New trade -> the closed trade whose place it took. Places are refilled oldest first, by a
    trade on the same side when there is one. A stop hit during a day is replaced later."""
    opened: dict[str, list[Trade]] = {}
    closed: dict[str, list[Trade]] = {}
    for t in trades:
        opened.setdefault(t.opened, []).append(t)
        if t.closed:
            closed.setdefault(t.closed, []).append(t)
    out: dict[str, str] = {}
    waiting: list[Trade] = []
    for day in sorted({*opened, *closed}):
        late = [t for t in closed.get(day, []) if t.reason.startswith(STOPPED)]
        waiting += [t for t in closed.get(day, []) if t not in late]
        waiting = [t for t in waiting if _days(t.closed or day, day) <= SAME_SIDE_FIRST_DAYS]
        fresh = opened.get(day, [])
        left = []
        for new in fresh:
            match = next((t for t in waiting if t.side == new.side), None)
            if match is None:
                left.append(new)
            else:
                waiting.remove(match)
                out[new.key] = match.key
        for new in left:
            if waiting:
                out[new.key] = waiting.pop(0).key
        waiting += late
    return out


def _days(a: str, b: str) -> int:
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


Gain = Callable[[Trade, Trade], float | None]


def rivals(trades: Sequence[Trade], links: Mapping[str, str], gain: Gain) -> dict[str, list[str]]:
    """Which sold stocks each new trade is compared with (the owner's rule): always the one it
    replaced, and also every earlier rival that did better than that one while it was held.

    `gain(sold, held)` is what `sold` would have made while `held` was in the account."""
    by_key = {t.key: t for t in trades}
    out: dict[str, list[str]] = {}
    for t in trades:  # in the order opened, so a rival's own rivals are known
        before = by_key.get(links.get(t.key, ""))
        if before is None:
            continue
        chosen = [before.key]
        for older in out.get(before.key, []):
            made = gain(by_key[older], before)
            if made is not None and before.pnl is not None and made > before.pnl:
                chosen.append(older)
        out[t.key] = chosen
    return out


# -- the verdict -----------------------------------------------------------------------------


def judge(move_pct: float | None, sessions: int, wait: int, band: float) -> str:
    """One exit, `wait` sessions later. Inside the band it made no real difference."""
    if move_pct is None or sessions < wait:
        return "waiting"
    if move_pct > band:
        return "too early"
    return "right" if move_pct < -band else "no difference"


def mean_and_t(values: Sequence[float], groups: Sequence[str]) -> tuple[float | None, float | None]:
    """The average and how many standard errors it is from zero. Exits in one group (a month or
    a week) share the same market, so each group counts as one observation."""
    if not values:
        return None, None
    mean = statistics.fmean(values)
    sums: dict[str, float] = {}
    for value, group in zip(values, groups, strict=True):
        sums[group] = sums.get(group, 0.0) + value - mean
    n = len(sums)
    if n < 3:
        return mean, None
    error = math.sqrt(sum(v * v for v in sums.values()) * n / (n - 1)) / len(values)
    return mean, mean / error if error > 0 else None


def timing(mean: float | None, t: float | None, count: int, enough: int) -> str:
    if count < enough or mean is None or t is None:
        return "too few exits"
    if t >= 2:
        return "too early"
    return "right" if t <= -2 else "no pattern"


# -- the same questions on the past (BACKTEST) --------------------------------------------------

HORIZONS = (1, 3, 5, 10, 15, 20)
SWAP_HORIZONS = (5, 10, 20)


def study(runs: Sequence[Sequence[Fill]], close: pd.DataFrame, recent: str) -> dict[str, Any]:
    """What stocks did after the exits of the backtest, and how their replacements did. `runs`
    are repeats of the test with slightly shaken scores; `recent` starts the recent period."""
    prices = close.to_numpy(dtype=float)
    row = {str(d): i for i, d in enumerate(close.index)}
    column = {str(s): j for j, s in enumerate(close.columns)}

    def move(t: Trade, start: float, day: str, ahead: int) -> float:
        i = row[day] + ahead
        if i >= len(prices):
            return math.nan
        return 100 * t.sign * (float(prices[i, column[t.symbol]]) / start - 1)

    after: list[dict[Any, Any]] = []
    swaps: list[dict[str, Any]] = []
    for fills in runs:
        trades = trades_from(vars(f) for f in fills)
        by_key = {t.key: t for t in trades}
        for t in trades:
            if t.closed is None or t.exit is None or t.closed not in row:
                continue
            after.append(
                {"reason": kind(t.reason), "won": (t.pnl or 0) > 0, "date": t.closed}
                | {h: move(t, t.exit, t.closed, h) for h in HORIZONS}
            )
        for new_key, old_key in replacements(trades).items():
            new, old = by_key[new_key], by_key[old_key]
            if old.exit is None or old.closed is None or old.closed != new.opened:
                continue
            entry: dict[str, Any] = {"reason": kind(old.reason), "date": new.opened}
            for h in SWAP_HORIZONS:
                entry[f"old{h}"] = move(old, old.exit, new.opened, h)
                entry[f"new{h}"] = move(new, new.entry, new.opened, h)
            swaps.append(entry)
    n = max(1, len(runs))
    a, s = pd.DataFrame(after), pd.DataFrame(swaps)
    if a.empty:
        return {"exits": 0}
    groups = [("every exit", a), *((str(k), g) for k, g in a.groupby("reason"))]
    groups += [("sold at a profit", a[a["won"]]), ("sold at a loss", a[~a["won"]])]
    groups += [(f"since {recent[:4]}", a[a["date"] >= recent])]
    out: dict[str, Any] = {
        "from": str(a["date"].min()),
        "to": str(a["date"].max()),
        "runs": n,
        "exits": round(len(a) / n),
        "after": [
            {"group": name, "exits": round(len(g) / n), "moves": [_cell(g, h) for h in HORIZONS]}
            for name, g in groups
            if len(g) >= 30
        ],
        "horizons": list(HORIZONS),
        "label": "BACKTEST",
    }
    if not s.empty:
        kinds = [("every swap", s), *((str(k), g) for k, g in s.groupby("reason"))]
        kinds += [(f"since {recent[:4]}", s[s["date"] >= recent])]
        out["swap_horizons"] = list(SWAP_HORIZONS)
        out["swaps"] = [
            {
                "group": name,
                "swaps": round(len(g) / n),
                "moves": [
                    _cell(g.assign(x=g[f"new{h}"] - g[f"old{h}"]), "x")
                    | {
                        "old": _round(g[f"old{h}"].mean()),
                        "new": _round(g[f"new{h}"].mean()),
                        "better": _round(float((g[f"new{h}"] > g[f"old{h}"]).mean()), 3),
                    }
                    for h in SWAP_HORIZONS
                ],
            }
            for name, g in kinds
            if len(g) >= 30
        ]
    return out


def kind(reason: str) -> str:
    """Exit reasons in a few plain groups."""
    if reason.startswith(STOPPED):
        return "stop reached"
    known = {
        "no longer ranked well": "rank faded",
        "left the ranking": "left the ranking",
        "time limit": "time limit",
        "gave back part of its best profit": "gave back profit",
        "target": "target reached",
    }
    return known.get(reason, "loss limit or contract end")


def _round(value: float, digits: int = 2) -> float | None:
    return round(float(value), digits) if np.isfinite(value) else None


def _cell(frame: pd.DataFrame, name: Any) -> dict[str, Any]:
    known = frame[[name, "date"]].dropna()
    mean, t = mean_and_t(known[name].tolist(), known["date"].str[:7].tolist())
    return {"mean": _round(math.nan if mean is None else mean), "t": _round(t or 0.0, 1)}
