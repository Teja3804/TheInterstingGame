"""The past test of the accounts that sell options (BACKTEST): app.core.options, the engine the
accounts run on, over NSE's own option prices since 2012.

Prices: `strikes_<year>.parquet` and `far_<year>.parquet` on branch `nse-options` (d, sym, exp, k, call, o, c, n): every
option of a ranked stock that traded, up to 48 days to expiry, within 15.5% of the nearest future or
near a price the stock had in the 45 sessions before: an account can still hold such a strike."""

from __future__ import annotations

import datetime as dt
import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.core import options as core
from app.core.futures_contracts import Contracts
from app.services.option_prices import SAME

Array = np.ndarray


class PastPrices:
    """One day at a time, as app.core.options.Chains wants them."""

    def __init__(self, contracts: Contracts, folder: Path) -> None:
        self._c, self._folder = contracts, folder
        self._column = {s: j for j, s in enumerate(contracts.symbols)}
        self._rows = {d.isoformat(): i for i, d in enumerate(contracts.days)}
        self._year, self._i = 0, 0
        self._table: dict[str, Array] = {}
        self._at: dict[tuple[int, str], tuple[int, int]] = {}
        self._ladders: dict[tuple[str, dt.date, str], dict[float, core.Bar]] = {}

    def move_to(self, i: int) -> None:
        self._i, self._ladders = i, {}
        year = self._c.days[i].year
        if year != self._year:
            self._read(year)

    def _read(self, year: int) -> None:
        parts = [self._folder / f"{name}_{year}.parquet" for name in ("strikes", "far")]
        x = pd.concat([pd.read_parquet(p) for p in parts if p.exists()], ignore_index=True)
        day = x["d"].map(self._rows)
        x = x[day.notna()].assign(i=day[day.notna()].astype(int))
        x = x.sort_values(["i", "sym"], kind="stable").reset_index(drop=True)
        self._table = {n: x[n].to_numpy() for n in ("exp", "k", "call", "o", "c", "n")}
        groups: Any = x.groupby(["i", "sym"], observed=True).indices
        self._at = {(int(k[0]), str(k[1])): (int(g[0]), int(g[-1]) + 1) for k, g in groups.items()}
        self._year = year

    def months(self, symbol: str) -> list[dt.date]:
        ends = self._c.expiry[self._i, self._column[symbol]]
        return sorted(dt.date.fromordinal(int(e)) for e in ends if e)

    def _place(self, symbol: str, expiry: dt.date) -> int | None:
        return self._c.pick(self._i, self._column[symbol], expiry.toordinal())

    def future(self, symbol: str, expiry: dt.date) -> tuple[float, float, int] | None:
        k = self._place(symbol, expiry)
        if k is None:
            return None
        j = self._column[symbol]
        first, last = (float(self._c.price[self._i, j, k, n]) for n in (0, 3))
        lot = float(self._c.lot[self._i, j, k])
        if not (math.isfinite(first + last) and last > 0 and lot > 0):
            return None
        return first if first > 0 else last, last, round(lot)

    def ladder(self, symbol: str, expiry: dt.date, kind: str) -> dict[float, core.Bar]:
        key = (symbol, expiry, kind)
        if key not in self._ladders:
            out: dict[float, core.Bar] = {}
            found, t = self._at.get((self._i, symbol)), self._table
            month = expiry.strftime("%Y-%m")  # NSE moves an expiry by a day for a late holiday
            for r in range(*found) if found else ():
                if t["call"][r] == (kind == core.CALL) and str(t["exp"][r])[:7] == month:
                    first, last = float(t["o"][r]), float(t["c"][r])
                    out[float(t["k"][r])] = core.Bar(
                        first, max(first, last), min(first, last), last, float(t["n"][r])
                    )
            self._ladders[key] = out
        return self._ladders[key]

    def share(self, symbol: str) -> float | None:
        """On a contract's last day NSE's settlement price is the share's close."""
        today, j = self._c.days[self._i].toordinal(), self._column[symbol]
        for k, end in enumerate(self._c.expiry[self._i, j]):
            if end == today and self._c.settlement is not None:
                found = float(self._c.settlement[self._i, j, k])
                return found if math.isfinite(found) and found > 0 else None
        return None

    def bar(self, symbol: str, expiry: dt.date, strike: float, kind: str) -> core.Bar | None:
        """None when nobody traded it: then it is not a price anybody could have had."""
        options = self.ladder(symbol, expiry, kind)
        near = min(options, key=lambda k: abs(k - strike), default=None)
        return options[near] if near is not None and abs(near / strike - 1) < SAME else None


@dataclass
class Replay:
    points: list[core.DayPoint]
    fills: list[core.Fill]


def replay(
    rules: core.Rules, contracts: Contracts, prices: PastPrices, ranks: pd.DataFrame
) -> Replay:
    """`ranks`: 0 to 1 per session and stock, as the account sees them in the evening."""
    days, column = contracts.days, {s: j for j, s in enumerate(contracts.symbols)}
    place = {d: i for i, d in enumerate(days)}
    names = [str(s) for s in ranks.columns if s in column]
    values = ranks[names].to_numpy(float)
    state, points, fills = core.State(cash=rules.capital), [], []
    extreme = max(rules.enter_rank, 1 - rules.enter_rank)
    for row, stamp in enumerate(ranks.index):
        day = pd.Timestamp(stamp).date()
        i = place[day]
        if i + 2 >= len(days):
            break
        prices.move_to(i)
        for p in state.positions.values():
            factor = float(contracts.factor[i, column[p.symbol]])
            if factor != 1.0:
                core.split(p, factor)
        for o in state.pending:
            factor = float(contracts.factor[i, column[o.symbol]])
            if factor != 1.0:
                core.split_order(o, factor)
        fills += core.trade_session(rules, state, day, prices)
        tonight = {
            names[j]: float(v)
            for j, v in enumerate(values[row])
            if v == v and (v >= extreme or v <= 1 - extreme or names[j] in state.positions)
        }
        rates = {s: float(contracts.margin_pct[i, column[s]]) for s in tonight}
        core.decide(
            rules, state, day, prices, tonight, rates, _ending(days[i + 2], rules.leave_days)
        )
        points.append(core.point(state, day))
    return Replay(points, fills)


def _ending(after: dt.date, leave_days: int) -> Callable[[dt.date], bool]:
    """Tomorrow is the last session with enough time left before this expiry."""
    return lambda expiry: (expiry - after).days < leave_days


def measure(made: Replay, rules: core.Rules, recent: str) -> dict[str, float]:
    equity = pd.Series(
        [p.equity for p in made.points], pd.DatetimeIndex([p.date for p in made.points])
    )
    daily = equity.diff().fillna(equity.iloc[0] - rules.capital)
    months = daily.groupby([p.date[:7] for p in made.points]).sum()
    short = [p.margin - min(rules.margin_cap, max(p.equity, 0.0)) for p in made.points]
    closed = [f.pnl for f in made.fills if f.pnl is not None]
    return {
        "avg_month": float(months.mean()),
        "recent_month": float(months[months.index >= recent].mean()),
        "worst_month": float(months.min()),
        "worst_fall": float((equity.cummax().clip(lower=rules.capital) - equity).max()),
        "months_up_pct": 100 * float((months > 0).mean()),
        "won_pct": 100 * float(np.mean([p > 0 for p in closed])) if closed else 0.0,
        "trades_per_month": len(closed) / max(len(months), 1),
        "margin_calls": float(sum(f.reason == core.MARGIN_CALL for f in made.fills)),
        # Evenings that needed more margin than the account could give.
        "short_evenings": float(sum(x > 0 for x in short)),
        "largest_shortage": max(0.0, *short),
        "settled": float(sum(f.reason in (core.SETTLED, core.GONE) for f in made.fills)),
    }
