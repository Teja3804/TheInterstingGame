"""Ranks every liquid stock future each evening. Pure apart from scikit-learn.

Two layers, both honest about time:
1. **Per-stock strategies** (`stock_scores`). For each stock, every condition and every pair of
   conditions (about 20,000) is tried with 3 holding times. For each year the 200 that worked best
   for THAT stock in earlier years are followed; what they say together is the stock's own score.
2. **The model** (`model_scores`). Gradient-boosted trees read all conditions, the market's state
   and the per-stock score. The scores of a year come from trees trained only on earlier years.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.core.nse_panels import INDEXES, Nse

VERSION = "2026-12-22.1"  # change when conditions, targets or settings change
FIRST_YEAR = 2012
HORIZONS = (3, 5, 10)
SEEDS = (1, 2)
RULE_HOLDS = (5, 10, 20)
RULES_KEPT = 200
MIN_CASES = 60
USUAL_SWING = 0.02  # a typical stock's daily swing

Array = np.ndarray

# How far from normal a condition must be to count as "on" in a stock's own strategies. Ranked
# conditions use the top and bottom fifth; these few are in their own units.
_CUTS = {
    "dist5": 0.4,
    "gap510": 0.3,
    "cross": 0.5,
    "season": 0.25,
    "closepos": 0.4,
    "night1": 0.12,
    "day1": 0.2,
    "build5": 0.15,
}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")


@dataclass(frozen=True)
class Rule:
    """One strategy a stock follows this year."""

    first: str
    second: str
    hold: int
    effect: float  # average result in the stock's usual swings; below zero = short
    cases: int
    strength: float  # t-like score on earlier years


def target(data: Nse, horizon: int) -> pd.DataFrame:
    """Next open to the close `horizon` sessions later, against the average stock, in units of
    the stock's own usual swing."""
    entry = data.open.shift(-1).where(data.traded.shift(-1, fill_value=False))
    raw = data.close.shift(-horizon) / entry - 1
    average = raw.where(data.universe).mean(axis=1)
    out: pd.DataFrame = raw.sub(average, axis=0) / (data.volatility * horizon**0.5)
    return out.clip(-3, 3)


# -- per-stock strategies ------------------------------------------------------------------------


def _switches(data: Nse) -> tuple[list[str], Array]:
    """Every condition as on/off: (names, days x stocks x conditions)."""
    days, symbols = data.days, data.close.columns
    live = (data.close.notna() & data.volatility.notna()).to_numpy()
    names, layers = ["any"], [live]
    for key, frame in data.stock.items():
        values = frame.reindex(columns=symbols).to_numpy(float)
        cut = _CUTS.get(key, 0.3)
        with np.errstate(invalid="ignore"):
            layers += [(values > cut) & live, (values < -cut) & live]
        names += [key + "+", key + "-"]
    width = len(symbols)

    def whole(name: str, flags: Array) -> None:
        names.append(name)
        layers.append(np.repeat(flags[:, None], width, axis=1) & live)

    for key, series in data.market.items():
        s = series.astype(float)
        past = s.rolling(750, min_periods=120)
        whole("*" + key + "+", (s > past.quantile(0.67)).to_numpy())
        whole("*" + key + "-", (s < past.quantile(0.33)).to_numpy())
    for i, name in enumerate(WEEKDAYS):
        whole("*" + name, np.asarray(days.dayofweek == i))
    for i, name in enumerate(MONTHS):
        whole("*" + name, np.asarray(days.month == i + 1))
    return names, np.stack(layers, axis=2).astype(np.float32)


def stock_scores(
    data: Nse, first_year: int = 2010, kept: int = RULES_KEPT, shown: int = 3
) -> tuple[pd.DataFrame, dict[str, list[Rule]]]:
    """Each stock's own score per day, and the best rules each stock follows in the last year."""
    names, on = _switches(data)
    year = data.days.year.to_numpy()
    sessions, width, count = on.shape
    root = np.sqrt(np.array(RULE_HOLDS, np.float32))
    goals = []
    for hold in RULE_HOLDS:
        goal = target(data, hold)
        inside = np.zeros(sessions, bool)  # a case belongs to a year only if it ended in it
        inside[:-hold] = year[hold:] == year[:-hold]
        goals.append(goal.where(np.repeat(inside[:, None], width, axis=1)).to_numpy(np.float32))
    upper = np.triu_indices(count)
    size = len(upper[0])
    out = np.full((sessions, width), np.nan, np.float32)
    rules: dict[str, list[Rule]] = {}
    years = sorted(set(year.tolist()))
    for s, symbol in enumerate(data.close.columns):
        flags = on[:, s, :]
        if flags[:, 0].sum() < 250:
            continue
        cases = np.zeros((len(RULE_HOLDS), size), np.float32)
        gains = np.zeros((len(RULE_HOLDS), size), np.float32)
        for y in years:
            rows = np.where(year == y)[0]
            active = flags[rows]
            if y >= first_year and cases.max() >= 200 and active[:, 0].any():
                mean = gains / (cases + 40)
                strength = np.where(
                    cases >= MIN_CASES, mean * np.sqrt(cases + 40) / root[:, None], 0.0
                ).ravel()
                best = np.argpartition(-np.abs(strength), kept)[:kept]
                hold_at, rule_at = best // size, best % size
                weight = mean.ravel()[best] / root[hold_at]
                weight[strength[best] == 0] = 0.0
                table = np.zeros((count, count), np.float32)
                np.add.at(table, (upper[0][rule_at], upper[1][rule_at]), weight)
                out[rows, s] = np.einsum("ij,ij->i", active @ table, active)
                if y == years[-1]:
                    top = best[np.argsort(-np.abs(strength[best]))[:shown]]
                    rules[str(symbol)] = [
                        Rule(
                            names[upper[0][q % size]],
                            names[upper[1][q % size]],
                            RULE_HOLDS[q // size],
                            round(float(mean.ravel()[q]), 3),
                            int(cases.ravel()[q]),
                            round(float(strength[q]), 1),
                        )
                        for q in top
                    ]
            for h in range(len(RULE_HOLDS)):
                goal = goals[h][rows, s]
                ok = np.isfinite(goal)
                if not ok.any():
                    continue
                known = active[ok]
                cases[h] += (known.T @ known)[upper]
                gains[h] += ((known * goal[ok, None]).T @ known)[upper]
    live = data.close.notna() & data.volatility.notna()
    return pd.DataFrame(out, data.close.index, data.close.columns).where(live), rules


# -- the model -----------------------------------------------------------------------------------


def _inputs(data: Nse, own: pd.DataFrame) -> tuple[Array, Array, Array]:
    rows, cols = np.where(data.universe.to_numpy())
    symbols = data.close.columns
    mine = own.where(data.universe)
    usual = mine.shift(1).rolling(250, min_periods=100).mean()
    frames = {
        **data.stock,
        "own": mine.rank(axis=1, pct=True) - 0.5,
        "own_now": (mine - usual).rank(axis=1, pct=True) - 0.5,
    }
    parts = [f.reindex(columns=symbols).to_numpy(np.float32)[rows, cols] for f in frames.values()]
    parts += [s.to_numpy(np.float32)[rows] for s in data.market.values()]
    inputs = np.stack(parts, axis=1)
    inputs[~np.isfinite(inputs)] = np.nan
    return inputs, rows, cols


def model_scores(data: Nse, own: pd.DataFrame, since: dt.date | None = None) -> pd.DataFrame:
    """Expected move against the average stock, standardised per day, from `since` on."""
    from sklearn.ensemble import HistGradientBoostingRegressor

    start = pd.Timestamp(since or dt.date(FIRST_YEAR, 1, 1))
    inputs, rows, cols = _inputs(data, own)
    days = data.days
    year = days.year.to_numpy()
    wanted = np.asarray(days >= start)[rows]
    # Half the cases are enough. Each stock is used every other day: taking every second row
    # would skip the same stocks always.
    half = (rows + cols) % 2 == 0
    total = np.zeros(data.close.shape)
    for horizon in HORIZONS:
        goal = target(data, horizon).to_numpy(np.float32)[rows, cols]
        for seed in SEEDS:
            flat = np.full(len(rows), np.nan)
            for y in sorted(set(year[days >= start].tolist())):
                cut = int(np.argmax(year >= y))
                # A training case must have finished before the year begins.
                train = np.where(half & (rows < cut - horizon - 1) & np.isfinite(goal))[0]
                use = np.where((year[rows] == y) & wanted)[0]
                if len(train) < 5000 or not len(use):
                    continue
                seen = np.isfinite(inputs[train]).any(axis=0)
                model = HistGradientBoostingRegressor(
                    max_iter=200,
                    learning_rate=0.04,
                    max_leaf_nodes=15,
                    min_samples_leaf=1500 if len(train) > 50_000 else 50,
                    l2_regularization=50,
                    max_features=0.5,
                    early_stopping=False,
                    random_state=seed,
                )
                model.fit(inputs[train][:, seen], goal[train])
                flat[use] = model.predict(inputs[use][:, seen])
            grid = np.full(data.close.shape, np.nan)
            grid[rows, cols] = flat
            frame = pd.DataFrame(grid)
            spread = frame.std(axis=1).where(lambda v: v > 0)
            total += frame.sub(frame.mean(axis=1), axis=0).div(spread, axis=0).to_numpy()
    scores = total / (len(HORIZONS) * len(SEEDS))
    return pd.DataFrame(scores, data.close.index, data.close.columns).loc[start:]


# -- from scores to trades -----------------------------------------------------------------------


def allowed(data: Nse) -> pd.DataFrame:
    """The owner's rule: the 50 most traded names always; the rest only when their usual swing is
    moderate or high (not in the calmest third)."""
    usual = data.value.rolling(20, min_periods=10).median().where(data.universe)
    swing = data.volatility.where(data.universe).rank(axis=1, pct=True)
    return data.universe & ((usual.rank(axis=1, ascending=False) <= 50) | (swing > 1 / 3))


def ranks(scores: pd.DataFrame) -> pd.DataFrame:
    """0 (worst) to 1 (best) among the stocks scored that day."""
    return scores.rank(axis=1, pct=True)


def strengths(
    data: Nse,
    scores: pd.DataFrame,
    top: int = 8,
    tradable: Sequence[str] | None = None,
    costs: pd.DataFrame | None = None,
    swing_tilt: float = 0.0,
) -> pd.DataFrame:
    """Signed: the `top` best and worst by score, as an expected move after the cost of getting in
    and out (`costs`, a share of the price). With `swing_tilt` 1 the move is the score times the
    stock's own usual swing, which prefers jumpy stocks; 0 treats every stock alike."""
    swing = data.volatility.reindex(scores.index).clip(upper=0.06)
    usual = swing**swing_tilt * USUAL_SWING ** (1 - swing_tilt)
    size = (scores * usual).where(allowed(data).reindex(scores.index))
    if costs is not None:
        paid = 2 * costs.reindex(index=scores.index, columns=scores.columns)
        size = np.sign(size) * (size.abs() - paid).clip(lower=0)
    names = [s for s in size.columns if s not in INDEXES]
    if tradable is not None:
        names = [s for s in names if s in set(tradable)]
    size = size[names]
    best = (size.rank(axis=1, ascending=False, method="first") <= top) & (size > 0)
    worst = (size.rank(axis=1, method="first") <= top) & (size < 0)
    out: pd.DataFrame = size.where(best | worst, 0.0)
    return out
