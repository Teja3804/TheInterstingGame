"""One model that reads many conditions together and learns which matter in which market. Pure
apart from scikit-learn: no network, no DB, no I/O.

Conditions per stock and day: returns over 1 to 250 sessions, distance from the 5, 50 and
200-session averages, the 5/10-session average gap and fresh crosses, how unpredictable the stock
is and whether that is changing, beta, volume, a sudden move, the gap to sector peers, how the
stock did at this time of year in EARLIER years, and dividends (just paid, large, or expected
from last year's date). The market's volatility, trend and last month are inputs too, so a
condition can count in calm markets and not in jumpy ones.

Honesty rule: the scores for a year come from models trained only on data that ended before
that year began (`walk_forward`). Nothing later is used for any score.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.core.futures_strategies import Panels, season

VERSION = "2026-12-21.1"  # change when features, targets or model settings change
HORIZONS = (5, 10, 20)  # sessions ahead; the score is the average rank over the three
FIRST_YEAR = 2012
SEED = 1

# Plain names for the page: condition -> what it measures.
CONDITIONS: dict[str, str] = {
    "season": "Did well at this time of year in earlier years",
    "mom12": "Strong over the past year",
    "ret63": "Strong over three months",
    "ret5": "Rose this week",
    "dist5": "Far above its 5-day average",
    "below5pct": "5% or more below its 5-day average",
    "above5pct": "5% or more above its 5-day average",
    "gap510": "5-day average far above the 10-day",
    "cross": "5-day average just crossed above the 10-day",
    "vol60": "Unpredictable stock",
    "volself": "Swinging more than usual for itself",
    "beta": "Moves more than the market",
    "peer10": "Ahead of its sector over two weeks",
    "surge": "Heavy volume today",
    "hi250": "Near its one-year high",
    "exdiv": "Dividend just paid",
    "prediv": "Dividend expected soon (from last year's date)",
}


@dataclass(frozen=True)
class Dividend:
    symbol: str
    date: dt.date
    pct: float  # of the share price


@dataclass
class Features:
    stock: dict[str, pd.DataFrame]
    market: dict[str, pd.Series]
    ready: pd.DataFrame  # enough history for this stock on this day
    volatility: pd.DataFrame


def _rank(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.rank(axis=1, pct=True) - 0.5


def features(p: Panels, dividends: Sequence[Dividend], horizon: int) -> Features:
    # A single missing candle must not blank a 200-session average.
    close, high, atr = (f.ffill(limit=5) for f in (p.close, p.high, p.atr))
    volume, index = p.volume.fillna(0.0), p.index
    returns = close.pct_change(fill_method=None)
    market = index.pct_change(fill_method=None)
    x: dict[str, pd.DataFrame] = {}
    for n in (1, 3, 5, 10, 20, 63, 126):
        x[f"ret{n}"] = _rank(close / close.shift(n) - 1)
    x["mom12"] = _rank(close.shift(21) / close.shift(250) - 1)
    five, ten = close.rolling(5).mean(), close.rolling(10).mean()
    from_five, gap = close / five - 1, five / ten - 1
    x["dist5"] = from_five.clip(-0.15, 0.15) * 10
    x["gap510"] = gap.clip(-0.15, 0.15) * 10
    x["below5pct"] = (from_five < -0.05).astype(float)
    x["above5pct"] = (from_five > 0.05).astype(float)
    above = (gap > 0).astype(float)
    days_above = above.shift(1).rolling(10).sum()
    fell = ((above == 0) & (days_above >= 10)).astype(float).rolling(3).max().fillna(0)
    rose = ((above == 1) & (days_above == 0)).astype(float).rolling(3).max().fillna(0)
    x["cross"] = rose - fell
    for n in (50, 200):
        x[f"dist{n}"] = _rank(close / close.rolling(n).mean() - 1)
    vol20, vol60 = returns.rolling(20).std(), returns.rolling(60).std()
    x["vol60"] = _rank(vol60)
    x["volchg"] = _rank(vol20 / vol60)
    x["volself"] = vol20.rolling(500, min_periods=250).rank(pct=True) - 0.5
    x["beta"] = _rank(returns.rolling(250).cov(market).div(market.rolling(250).var(), axis=0))
    x["max20"] = _rank(returns.rolling(20).max())
    usual = volume.shift(1).rolling(20).mean()
    x["surge"] = _rank(volume / usual.where(usual > 0))
    x["hi250"] = _rank(close / high.rolling(250).max())
    move = ((close - close.shift(1)) / atr.shift(1)).clip(-5, 5) / 5
    x["shock"] = move.where(volume > 2 * usual, 0.0)
    ten_day = close / close.shift(10) - 1
    peers = pd.DataFrame(0.0, close.index, close.columns)
    groups: dict[str, list[str]] = {}
    for symbol in close.columns:
        sector = p.sectors.get(symbol)
        if sector:
            groups.setdefault(sector, []).append(symbol)
    for members in groups.values():
        if len(members) > 2:
            block = ten_day[members]
            others = block.count(axis=1) - 1
            for symbol in members:
                rest = (block.sum(axis=1) - block[symbol]) / others.where(others > 0)
                peers[symbol] = block[symbol] - rest
    x["peer10"] = peers.clip(-0.2, 0.2) * 5
    x["season"] = season(close, horizon).clip(-0.05, 0.05) * 20
    x |= _dividend_features(close, dividends)
    trend = ((index / index.rolling(100).mean() - 1) * 10).clip(-1, 1)
    calm = market.rolling(20).std().rolling(750, min_periods=250).rank(pct=True) - 0.5
    state = {
        "mvol": calm,
        "mtrend": trend,
        "m20": (index / index.shift(20) - 1).clip(-0.15, 0.15) * 5,
    }
    return Features(x, state, x["dist200"].notna(), vol60)


def _dividend_features(
    close: pd.DataFrame, dividends: Sequence[Dividend]
) -> dict[str, pd.DataFrame]:
    dates = pd.DatetimeIndex(pd.to_datetime(list(close.index)))
    paid, large, soon = (np.zeros(close.shape) for _ in range(3))
    column = {s: i for i, s in enumerate(close.columns)}
    for d in dividends:
        if d.symbol not in column:
            continue
        j = column[d.symbol]
        i = int(dates.searchsorted(pd.Timestamp(d.date)))
        if 0 < i < len(dates):
            paid[i : i + 10, j] = 1
            if d.pct > 1.5:
                large[i : i + 15, j] = 1
        # Next year's date is not known in advance; last year's date is.
        expected = pd.Timestamp(d.date) + pd.Timedelta(days=364)
        window = np.asarray((dates >= expected - pd.Timedelta(days=17)) & (dates < expected))
        soon[window, j] = 1

    def frame(values: np.ndarray) -> pd.DataFrame:
        return pd.DataFrame(values, close.index, close.columns)

    return {"exdiv": frame(paid), "bigdiv": frame(large), "prediv": frame(soon)}


def _target(p: Panels, volatility: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Return from the next open to the close `horizon` sessions later, against the average
    stock, in units of the stock's own usual swing."""
    raw = p.close.shift(-horizon) / p.open.shift(-1) - 1
    relative = raw.sub(raw.mean(axis=1), axis=0)
    out: pd.DataFrame = (relative / (volatility * horizon**0.5)).clip(-3, 3)
    return out


def _scores_for_horizon(
    p: Panels, dividends: Sequence[Dividend], horizon: int, years: Sequence[int], since: dt.date
) -> pd.DataFrame:
    from sklearn.ensemble import HistGradientBoostingRegressor

    f = features(p, dividends, horizon)
    rows, cols = p.close.shape
    parts = [frame.to_numpy(float).ravel() for frame in f.stock.values()]
    parts += [np.repeat(series.to_numpy(float), cols) for series in f.market.values()]
    inputs = np.nan_to_num(np.stack(parts, axis=1), posinf=0.0, neginf=0.0).astype(np.float32)
    target = _target(p, f.volatility, horizon).to_numpy(float).ravel()
    ready = f.ready.to_numpy().ravel()
    day = np.repeat(np.arange(rows), cols)
    dates = list(p.close.index)
    year = np.array([d.year for d in dates])[day]
    wanted = np.array([d >= since for d in dates])[day]
    out = np.full(rows * cols, np.nan)
    for this_year in years:
        cut = next((i for i, d in enumerate(dates) if d.year >= this_year), rows)
        # A training example must have finished before the year begins.
        train = ready & np.isfinite(target) & (day < cut - horizon - 1)
        use = ready & (year == this_year) & wanted
        if train.sum() < 5000 or not use.any():
            continue
        model = HistGradientBoostingRegressor(
            max_iter=150,
            learning_rate=0.04,
            max_leaf_nodes=15,
            min_samples_leaf=2000 if train.sum() > 100_000 else 50,
            l2_regularization=50,
            early_stopping=False,
            random_state=SEED,
        )
        model.fit(inputs[train][::2], target[train][::2])
        out[use] = model.predict(inputs[use])
    return pd.DataFrame(out.reshape(rows, cols), p.close.index, p.close.columns)


def walk_forward(
    p: Panels, dividends: Sequence[Dividend], since: dt.date | None = None
) -> pd.DataFrame:
    """Score per stock and day, 0 (worst) to 1 (best), from `since` (default: FIRST_YEAR)."""
    start = since or dt.date(FIRST_YEAR, 1, 1)
    years = sorted({d.year for d in p.close.index if d >= start})
    total: pd.DataFrame | None = None
    for horizon in HORIZONS:
        ranks = _scores_for_horizon(p, dividends, horizon, years, start).rank(axis=1, pct=True)
        total = ranks if total is None else total + ranks
    assert total is not None
    return total / len(HORIZONS)


def picks(p: Panels, scores: pd.DataFrame, top: int, tradable: Sequence[str]) -> pd.DataFrame:
    """Signed strength: the `top` best stocks as longs; the `top` worst as shorts, but only while
    the Nifty is below its 100-session average (shorts lose steadily in rising markets)."""
    held = scores[[s for s in scores.columns if s in set(tradable)]]
    held = held.reindex(p.close.index).where(p.close[held.columns].notna())
    best = held.rank(axis=1, ascending=False, method="first") <= top
    worst = held.rank(axis=1, method="first") <= top
    rising = p.index > p.index.rolling(100, min_periods=100).mean()
    strength = held.sub(held.median(axis=1), axis=0).abs() + 1e-6
    out = pd.DataFrame(0.0, p.close.index, p.close.columns)
    out[held.columns] = strength.where(best, 0.0) - strength.where(
        worst.mul(~rising, axis=0).astype(bool), 0.0
    )
    return out


def conditions(f: Features, symbol: str, day: dt.date) -> dict[str, float]:
    """One stock's conditions on a day, for the page."""
    return {name: float(f.stock[name][symbol].loc[day]) for name in CONDITIONS}


def stands_out(now: Mapping[str, float]) -> str:
    """The conditions that stand out for a stock, in plain words. They are what the model sees,
    not proof of why it chose the stock."""
    notes: list[tuple[float, str]] = []

    def add(size: float, text: str) -> None:
        notes.append((size, text))

    season = now["season"] / 20 * 100
    if abs(season) >= 0.4:
        word = "beaten" if season > 0 else "trailed"
        add(abs(season), f"has {word} the market at this time of year in the past")
    if now["below5pct"]:
        add(2, "is 5% or more below its 5-day average")
    if now["above5pct"]:
        add(2, "is 5% or more above its 5-day average")
    if now["cross"] < 0:
        add(1.2, "just saw its 5-day average fall below the 10-day after a long rise")
    if now["cross"] > 0:
        add(1.2, "just saw its 5-day average rise above the 10-day after a long fall")
    if now["exdiv"]:
        add(1, "just paid a dividend")
    if now["prediv"]:
        add(1, "usually pays a dividend about now")
    if now["mom12"] > 0.35:
        add(0.9, "is among the strongest stocks of the past year")
    if now["mom12"] < -0.35:
        add(0.9, "is among the weakest stocks of the past year")
    if abs(now["peer10"]) >= 0.3:
        word = "ahead of" if now["peer10"] > 0 else "behind"
        add(0.9, f"is {abs(now['peer10']) * 20:.0f} points {word} its sector over two weeks")
    if now["vol60"] > 0.35:
        add(0.6, "is one of the more unpredictable stocks")
    if now["beta"] < -0.35:
        add(0.5, "moves less than the market")
    if now["ret5"] < -0.4:
        add(0.7, "was one of this week's biggest fallers")
    if now["ret5"] > 0.4:
        add(0.7, "was one of this week's biggest risers")
    return ", ".join(text for _, text in sorted(notes, reverse=True)[:3])


def describe(now: Mapping[str, float], side: str) -> str:
    chosen = stands_out(now)
    place = "best" if side == "long" else "worst"
    return f"among the {place} scores today" + (f"; {chosen}" if chosen else "")
