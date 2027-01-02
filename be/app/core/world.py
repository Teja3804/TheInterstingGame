"""What other markets say about NSE stocks: US, Asia, Europe, commodities, currencies and bonds.

Pure: no network, no DB, no I/O. Three questions, kept apart:
1. **Links** (`links`): how a stock's own move (the part the Nifty does not explain) goes with each
   market, from the past only, refreshed every month.
2. **What it means now** (`conditions`): the move those links imply. Most of it is in the price by
   the evening. What happens abroad between India's close and the next open is not: stocks go on
   moving that way after the open. So these conditions are read in the morning, before the open.
3. **Which links are real** (`connections`): far beyond luck, and the same way in most years.

Timing: a price counts for an Indian session only when that market had closed before it. Asian
markets close before India does, so their day is known the same evening; Europe, America,
commodities and currencies are known the next morning."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from app.core.nse_panels import INDEXES, Nse

Array = np.ndarray
MEMORY = 750  # sessions a link is learned from
REFRESH = 21  # sessions between two readings of the links
SHRINK = 0.5  # pulls weak links toward zero
MAX_AGE = 12  # calendar days a price may be old (long holidays)
BIGGEST = 0.15  # a larger move in one step is treated as this


@dataclass(frozen=True)
class Market:
    key: str
    symbol: str
    name: str
    group: str
    same_day: bool = False  # closes before India does
    rate: bool = False  # a yield in percent: its change counts in points


def _known(prices: pd.Series) -> pd.Series:
    out: pd.Series = prices[prices > 0].dropna()
    return out


def _spikes(known: pd.Series) -> Array:
    """One-day spikes that came straight back (bad prints of the free source). A spike can only be
    told from a real move by the price after it: nobody knows on the day itself."""
    step = np.log(known).diff()
    usual = step.rolling(250, min_periods=50).std().shift(1)
    back = step.shift(-1)
    wrong = (step.abs() > 6 * usual) & (back * step < 0) & ((step + back).abs() < 0.25 * step.abs())
    flags: Array = wrong.to_numpy(bool)
    return flags


def _before(prices: pd.Series, moments: pd.DatetimeIndex) -> tuple[Array, Array]:
    """The last price of a day before each moment, and its place in `prices`."""
    at = prices.index.searchsorted(moments, side="left") - 1
    safe = np.maximum(at, 0)
    age = (moments - pd.DatetimeIndex(prices.index)[safe]).days.to_numpy()
    values: Array = prices.to_numpy(float)[safe]
    return np.where((at >= 0) & (age <= MAX_AGE), values, np.nan), at


@dataclass
class Levels:
    """Prices of every market as known at the close of each session and before the next open.

    `evening` and `morning` hold the last price of that moment, spike or not. `*_fixed` hold the price
    before it where it was a spike, and `*_at` say which price it was: a later reading may use the
    fixed one, but only once a newer price has shown the spike."""

    markets: list[Market]
    evening: pd.DataFrame
    morning: pd.DataFrame
    evening_fixed: pd.DataFrame
    morning_fixed: pd.DataFrame
    evening_at: pd.DataFrame
    morning_at: pd.DataFrame

    def _change(
        self,
        later: tuple[pd.DataFrame, pd.DataFrame],
        earlier: tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame],
    ) -> pd.DataFrame:
        out = {}
        for m in self.markets:
            k = m.key
            shown = later[1][k] > earlier[2][k]
            a, b = later[0][k], earlier[1][k].where(shown, earlier[0][k])
            out[k] = (a - b) / 100 if m.rate else np.log(a / b)
        return pd.DataFrame(out, self.evening.index)

    def night(self) -> pd.DataFrame:
        """From India's close to the next open."""
        before = (self.evening, self.evening_fixed, self.evening_at)
        return self._change((self.morning, self.morning_at), before).clip(-BIGGEST, BIGGEST)

    def day(self) -> pd.DataFrame:
        """From India's close to its next close."""
        before = (self.evening, self.evening_fixed, self.evening_at)
        moved = self._change(
            (self.evening, self.evening_at),
            (before[0].shift(1), before[1].shift(1), before[2].shift(1)),
        )
        return moved.clip(-BIGGEST, BIGGEST)

    def over(self, sessions: int) -> pd.DataFrame:
        return self._change(
            (self.morning, self.morning_at),
            (
                self.morning.shift(sessions),
                self.morning_fixed.shift(sessions),
                self.morning_at.shift(sessions),
            ),
        )


def levels(
    prices: Mapping[str, pd.Series],
    markets: Sequence[Market],
    days: pd.DatetimeIndex,
    next_open: pd.Timestamp,
) -> Levels:
    """`prices` per symbol by local date; `next_open` is the session after the last of `days`."""
    following = pd.DatetimeIndex([*days[1:], next_open])
    used = [m for m in markets if m.symbol in prices and len(prices[m.symbol].dropna()) > 250]
    made: list[dict[str, Array]] = [{} for _ in range(6)]
    for m in used:
        series = _known(prices[m.symbol])
        fixed = series.mask(_spikes(series)).ffill()
        # Asia has closed when India does, so its own day counts. When India rests and Asia does
        # not, that move belongs to the night.
        evening = days + pd.Timedelta(days=1) if m.same_day else days
        for n, moments in enumerate((evening, following)):
            made[n][m.key], made[4 + n][m.key] = _before(series, moments)
            made[2 + n][m.key], _ = _before(fixed, moments)
    return Levels(used, *(pd.DataFrame(x, days) for x in made))


# -- 1. links -------------------------------------------------------------------------------------


@dataclass
class Links:
    symbols: list[str]
    own: pd.DataFrame  # each stock's move the Nifty does not explain
    beta: Array  # days x stocks x markets: own move per move of the market

    def implied(self, moves: pd.DataFrame, only: Sequence[int] | None = None) -> pd.DataFrame:
        """The move of every stock that these moves abroad stand for."""
        values = moves.fillna(0.0).to_numpy(float)
        if only is not None:
            keep = np.zeros(values.shape[1], bool)
            keep[list(only)] = True
            values = np.where(keep, values, 0.0)
        out = np.einsum("tjk,tk->tj", np.nan_to_num(self.beta), values)
        known = np.isfinite(self.beta).any(axis=2)
        return pd.DataFrame(out, self.own.index, self.symbols).where(known)


def own_moves(data: Nse) -> pd.DataFrame:
    stocks = [str(s) for s in data.close.columns if s not in INDEXES]
    returns = data.close.pct_change(fill_method=None)
    nifty = returns["NIFTY"]
    mine = returns[stocks].clip(-0.2, 0.2)
    follows = (
        mine.rolling(250, min_periods=60)
        .cov(nifty)
        .div(nifty.rolling(250, min_periods=60).var(), axis=0)
    )
    return mine.sub(follows.shift(1).mul(nifty, axis=0))


def links(data: Nse, world: Levels) -> Links:
    """Learned on the sessions before each reading only. A session can answer to the night before
    it and to the same day abroad, so both are read and added up."""
    own = own_moves(data)
    step = world.over(1).fillna(0.0).clip(-BIGGEST, BIGGEST)
    count = step.shape[1]
    both = pd.concat([step.shift(1).add_suffix("<"), step], axis=1).to_numpy(float)
    moves = own.to_numpy(float)
    beta = np.full((*moves.shape, count), np.nan, np.float32)
    for start in range(260, len(moves), REFRESH):
        first = max(1, start - MEMORY)
        x = both[first:start]
        spread = x.std(axis=0) + 1e-9
        x = (x - x.mean(axis=0)) / spread
        for j in range(moves.shape[1]):
            y = moves[first:start, j]
            seen = np.isfinite(y)
            n = int(seen.sum())
            if n < 200:
                continue
            a, b = x[seen], y[seen] - y[seen].mean()
            fit = np.linalg.solve(a.T @ a + n * SHRINK * np.eye(2 * count), a.T @ b) / spread
            beta[start : start + REFRESH, j] = fit[:count] + fit[count:]
    return Links([str(s) for s in own.columns], own, beta)


# -- 2. conditions for the ranking ----------------------------------------------------------------


def conditions(
    data: Nse, world: Levels, found: Links
) -> tuple[dict[str, pd.DataFrame], dict[str, pd.Series]]:
    """Per stock and for the whole market, as known before the next open."""
    live = data.universe[found.symbols]

    def rank(x: pd.DataFrame) -> pd.DataFrame:
        return x.where(live).rank(axis=1, pct=True) - 0.5

    where = {m.key: i for i, m in enumerate(world.markets)}
    groups: dict[str, list[int]] = {}
    for m in world.markets:
        groups.setdefault(m.group, []).append(where[m.key])
    night = world.night()
    stock: dict[str, pd.DataFrame] = {}
    tonight = found.implied(night)
    stock["w_night"] = rank(tonight)
    stock["w_nightsize"] = (tonight / data.volatility[found.symbols]).clip(-2, 2)
    for group, members in groups.items():
        if any(not world.markets[i].same_day for i in members):
            stock[f"w_night_{group}"] = rank(found.implied(night, members))
    for n in (1, 3, 5, 20, 60):
        meant = found.implied(world.over(n))
        stock[f"w_move{n}"] = rank(meant)
        if n <= 20:
            stock[f"w_gap{n}"] = rank(meant - found.own.rolling(n).sum())
    beta = pd.DataFrame(
        found.beta.reshape(len(live), -1),
        live.index,
    )
    width = len(world.markets)
    for key in ("oil", "copper", "gold", "ustech", "dollar", "inr", "us10y"):
        if key in where:
            one = beta.iloc[:, where[key] :: width]
            one.columns = pd.Index(found.symbols)
            stock[f"w_link_{key}"] = rank(one)
    market: dict[str, pd.Series] = {}

    def usual(x: pd.Series) -> pd.Series:
        return (x / x.rolling(500, min_periods=120).std()).clip(-4, 4)

    for key in ("us", "vix", "oil", "em"):
        if key in where:
            market[f"w_night_{key}"] = usual(night[key])
    long = world.over(20)
    for key in ("us", "vix", "oil", "copper", "gold", "dollar", "inr", "us10y", "china", "em"):
        if key in where:
            market[f"w_month_{key}"] = usual(long[key])
    return stock, market


def explain(
    found: Links, world: Levels, row: int, symbol: str, real: set[str], top: int = 3
) -> list[dict[str, Any]]:
    """The markets behind tonight's implied move of one stock, in percent of its price. Only
    markets whose link with this stock passed the test for real links are named."""
    j = found.symbols.index(symbol)
    night = world.night().iloc[row].fillna(0.0).to_numpy(float)
    parts = np.nan_to_num(found.beta[row, j]) * night * 100
    order = [i for i in np.argsort(-np.abs(parts)) if world.markets[i].key in real][:top]
    return [
        {
            "market": world.markets[i].key,
            "name": world.markets[i].name,
            "moved_pct": round(100 * float(night[i]), 2),
            "effect_pct": round(float(parts[i]), 2),
        }
        for i in order
        if abs(parts[i]) >= 0.02
    ]


# -- 3. which links are real ----------------------------------------------------------------------


def _correlation(a: Array, b: Array) -> tuple[Array, Array]:
    """Every column of `a` with every column of `b`, on the rows both have."""
    fa, fb = np.isfinite(a).astype(float), np.isfinite(b).astype(float)
    x, y = np.nan_to_num(a), np.nan_to_num(b)
    n = fa.T @ fb
    sx, sy = x.T @ fb, fa.T @ y
    with np.errstate(divide="ignore", invalid="ignore"):
        c = (n * (x.T @ y) - sx * sy) / np.sqrt(
            (n * ((x**2).T @ fb) - sx**2) * (n * (fa.T @ (y**2)) - sy**2)
        )
    return np.where(n >= 100, c, np.nan), n


def _weekly(close: pd.DataFrame, step: int) -> pd.DataFrame:
    filled = close.ffill(limit=3)
    out: pd.DataFrame = (filled / filled.shift(step)).apply(np.log)
    return out


def exposures(
    data: Nse, world: Levels, stocks: Sequence[str], step: int = 5, memory: int = 150
) -> list[dict[str, Any]]:
    """What a bad week abroad did to each stock over the last three years, the Nifty's part
    included: percent of the price for a move of two standard deviations, up and down alike."""
    rows = np.arange(len(data.days) - 1, step, -step)[:memory][::-1]
    names = [s for s in stocks if s in data.close]
    moved = _weekly(data.close, step).iloc[rows][names].clip(-0.4, 0.4)
    week = world.over(step)
    abroad = week.shift(1).add(week).iloc[rows].div(2)
    out = []
    for m in world.markets:
        x = abroad[m.key]
        big = 2 * float(week[m.key].iloc[-250:].std())
        slope = moved.apply(lambda y, x=x: y.cov(x) / x.where(y.notna()).var())
        out.append(
            {
                "key": m.key,
                "name": m.name,
                "rate": m.rate,
                "move_pct": round(100 * big, 1 if not m.rate else 2),
                "effects": {
                    f"{s}.NS": round(100 * big * float(v), 2)
                    for s, v in slope.items()
                    if np.isfinite(v)
                },
            }
        )
    return out


def _without(y: pd.DataFrame, nifty: pd.Series, window: int = 104) -> pd.DataFrame:
    follows = y.rolling(window, min_periods=40).cov(nifty)
    follows = follows.div(nifty.rolling(window, min_periods=40).var(), axis=0)
    return y - follows.shift(1).mul(nifty, axis=0)


def connections(
    data: Nse, world: Levels, stocks: Sequence[str], tries: int = 200, step: int = 5
) -> dict[str, Any]:
    """Weekly moves of every stock against every market, both without the Nifty's part. A link counts
    as real when it is stronger than the strongest of all pairs in 95% of the tries with the
    calendar shifted (pure luck), goes the same way in at least three of four years, and still does
    over the last three years."""
    days = data.days
    rows = np.arange(len(days) - 1, 300, -step)[::-1]
    moved = _weekly(data.close, step).iloc[rows]
    nifty: pd.Series = moved["NIFTY"]
    # A week abroad, once ending the morning before the Indian close and once the morning after.
    week = world.over(step)
    abroad = week.shift(1).add(week).iloc[rows].div(2)
    abroad = abroad.clip(-5 * abroad.std(), 5 * abroad.std(), axis=1)
    names = [s for s in stocks if s in moved]
    own = _without(moved[names], nifty)
    a = own.where(own.abs() < 0.6).to_numpy(float)
    b = _without(abroad, nifty).to_numpy(float)
    corr, n = _correlation(a, b)
    z = np.arctanh(corr) * np.sqrt(np.maximum(n - 3, 1))
    rng = np.random.default_rng(0)
    luck, lucky = [], []
    for _ in range(tries):
        c, m = _correlation(a, np.roll(b, int(rng.integers(60, len(b) - 60)), axis=0))
        shifted = np.abs(np.arctanh(c) * np.sqrt(np.maximum(m - 3, 1)))
        luck.append(float(np.nanmax(shifted)))
        lucky.append(float(np.nanmean(shifted > 3)))
    bar = float(np.quantile(luck, 0.95))
    year = days[rows].year.to_numpy()
    found: list[dict[str, Any]] = []
    checked = 0
    for i, j in zip(*np.nonzero(np.abs(z) > bar), strict=True):
        checked += 1
        both = np.isfinite(a[:, i]) & np.isfinite(b[:, j])
        by_year = []
        for y in np.unique(year):
            use = both & (year == y)
            if use.sum() > 15:
                by_year.append(float(np.corrcoef(a[use, i], b[use, j])[0, 1]))
        sign = np.sign(corr[i, j])
        same = float(np.mean(np.sign(by_year) == sign)) if by_year else 0.0
        late = float(np.mean(by_year[-3:])) if by_year else 0.0
        if same < 0.75 or np.sign(late) != sign:
            continue
        x, y_ = b[both, j], a[both, i]
        market = world.markets[j]
        unit = 0.0025 if market.rate else 0.10  # a quarter point, or 10%
        found.append(
            {
                "stock": names[i],
                "market": market.key,
                "corr": round(float(corr[i, j]), 2),
                "z": round(float(z[i, j]), 1),
                "same_years": round(same, 2),
                "years": len(by_year),
                "last3": round(late, 2),
                "effect_pct": round(100 * unit * float(np.cov(x, y_)[0, 1] / x.var(ddof=1)), 1),
            }
        )
    found.sort(key=lambda r: -abs(r["z"]))
    whole: list[dict[str, Any]] = [
        {
            "market": m.key,
            "corr": _r(abroad[m.key].corr(nifty)),
            "last3": _r(_late(abroad, nifty, m)),
        }
        for m in world.markets
    ]
    whole.sort(key=lambda r: -abs(r["corr"] or 0))
    return {
        "from": days[int(rows[0])].date().isoformat(),
        "to": days[int(rows[-1])].date().isoformat(),
        "weeks": len(rows),
        "stocks": len(names),
        "pairs": int(np.isfinite(z).sum()),
        "bar": round(bar, 1),
        "strong_share": round(float(np.nanmean(np.abs(z) > 3)), 3),
        "strong_share_luck": round(float(np.mean(lucky)), 3),
        "unstable": checked - len(found),
        "links": found,
        "nifty": whole,
        "label": "BACKTEST",
    }


def _late(abroad: pd.DataFrame, nifty: pd.Series, market: Market) -> float:
    return float(abroad[market.key].iloc[-150:].corr(nifty.iloc[-150:]))


def _r(value: float) -> float | None:
    return round(float(value), 2) if np.isfinite(value) else None


# -- 4. does it help? ------------------------------------------------------------------------------


def evidence(
    data: Nse, world: Levels, found: Links, plain: pd.DataFrame, scores: pd.DataFrame
) -> dict[str, Any]:
    """Rank correlation with what each stock did after the next open, against the average stock:
    what the evening knew, what the night added, and two checks that must show nothing."""
    from app.core.ranker import target

    live = data.universe[found.symbols]
    goals = {
        h: target(data, h)[found.symbols].where(live).loc[plain.index[0] :].rank(axis=1, pct=True)
        for h in (1, 3, 10)
    }

    def row(name: str, values: pd.DataFrame) -> dict[str, Any]:
        placed = values.reindex(columns=found.symbols).where(live).rank(axis=1, pct=True)
        cells = []
        for h, goal in goals.items():
            daily = placed.loc[goal.index].corrwith(goal, axis=1).dropna()
            monthly = daily.groupby(pd.PeriodIndex(daily.index, freq="M")).mean()
            t = monthly.mean() / monthly.std() * len(monthly) ** 0.5
            cells.append(
                {"sessions": h, "corr": round(float(daily.mean()), 4), "t": round(float(t), 1)}
            )
        return {"name": name, "cells": cells}

    night = world.night()
    evening = world.day()
    order = np.random.default_rng(1).permutation(len(found.symbols))
    wrong = Links(found.symbols, found.own, found.beta[:, order])
    groups: dict[str, list[int]] = {}
    for i, m in enumerate(world.markets):
        if not m.same_day:
            groups.setdefault(m.group, []).append(i)
    by_group = [row(g, found.implied(night, members)) for g, members in groups.items()]
    tonight = found.implied(night)
    daily = (
        tonight.where(live)
        .rank(axis=1, pct=True)
        .loc[goals[1].index]
        .corrwith(goals[1], axis=1)
        .dropna()
    )
    years = daily.groupby(pd.DatetimeIndex(daily.index).year).mean()
    return {
        "rows": [
            row("already known in the Indian evening", found.implied(evening)),
            row("moved abroad overnight", tonight),
            row("check: the night before that (old news)", found.implied(night.shift(1))),
            row("check: links of a wrong stock", wrong.implied(night)),
            row("the plain ranking", plain),
            row("the ranking with other markets", scores),
        ],
        "groups": by_group,
        "years": {str(y): round(float(v), 3) for y, v in years.items()},
        "label": "BACKTEST",
    }
