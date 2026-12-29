"""Known company events in the ranking: how a stock reacted to its results, and funds selling in block
deals. Pure functions; the data comes from app.providers.events.

What the past showed (BACKTEST, docs/FUTURES_PLAN.md, "Known dates and big deals"): after a big reaction to
results a stock drifts the same way for about a month, and it lags after a fund sold a block."""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

LATE = 15 * 60 + 15  # minutes: results filed after this move the next session
HABIT = 6  # filing time unknown: judged by the company's last six
FAR = 9999
BIG = 3.0  # a reaction counts up to three usual daily ranges


@dataclass(frozen=True)
class Events:
    """Sessions by stocks. `age` counts the sessions since the reaction (0 on its day)."""

    results: pd.DataFrame  # sym, d, session (index of the reaction), move, z
    age: pd.DataFrame
    z: pd.DataFrame  # the reaction in usual daily ranges, against the market
    sold: pd.DataFrame  # funds' net selling in block deals that day, crore


def reaction_sessions(
    days: Sequence[dt.date], meetings: pd.DataFrame, filings: pd.DataFrame
) -> pd.DataFrame:
    """For each meeting on results, the first session whose close knows them. Filed during trading:
    that session; later: the next one. Without a filing time the company's own habit decides."""
    at = np.array([d.isoformat() for d in days], dtype="datetime64[D]")
    filed = {str(s): np.sort(g.to_numpy()) for s, g in filings.groupby("sym")["at"]}
    habit: dict[str, list[bool]] = {}
    rows = []
    announced: Any = meetings.sort_values(["d", "sym"]).itertuples()
    for m in announced:
        times = filed.get(str(m.sym))
        when = None
        if times is not None:
            k = int(np.searchsorted(times, np.datetime64(m.d)))
            if k < len(times) and times[k] < np.datetime64(m.d + pd.Timedelta(days=3)):
                when = pd.Timestamp(times[k])
        if when is None:
            day = m.d
            late = float(np.mean(habit.get(str(m.sym), [True])[-HABIT:])) >= 0.5
        else:
            day = when.normalize()
            late = when.hour * 60 + when.minute >= LATE
            # Filed after the meeting's own day counts as a late one when guessing next time.
            habit.setdefault(str(m.sym), []).append(late or day > m.d)
        i = int(np.searchsorted(at, np.datetime64(day, "D")))
        if late and i < len(at) and at[i] == np.datetime64(day, "D"):
            i += 1
        rows.append((str(m.sym), m.d, i if i < len(at) else -1))
    out = pd.DataFrame(rows, columns=["sym", "d", "session"])
    return out[out["session"] > 0].drop_duplicates(["sym", "session"], ignore_index=True)


def find(
    close: pd.DataFrame,
    atr_share: pd.DataFrame,
    ranked: pd.DataFrame,
    meetings: pd.DataFrame,
    filings: pd.DataFrame,
    blocks: pd.DataFrame,
) -> Events:
    """`close` and `atr_share` (the usual daily range, a share of the price) by session and stock;
    `ranked`: the stocks scored that day, whose average move is the market's."""
    days = [pd.Timestamp(d).date() for d in close.index]
    names = list(close.columns)
    column = {str(s): j for j, s in enumerate(names)}
    prices = close.to_numpy(float)
    move = np.full(prices.shape, np.nan)
    move[1:] = np.log(prices[1:] / prices[:-1])
    move = np.where(np.abs(move) < 0.4, move, np.nan)
    live = ranked.reindex(index=close.index, columns=close.columns).fillna(False).to_numpy(bool)
    shown = np.where(live, move, np.nan)
    count = np.isfinite(shown).sum(axis=1)
    market = np.where(count > 0, np.nansum(shown, axis=1) / np.maximum(count, 1), 0.0)
    usual = atr_share.reindex(index=close.index, columns=close.columns).to_numpy(float)

    table = reaction_sessions(days, meetings[meetings["sym"].isin(column)], filings)
    age = np.full(prices.shape, FAR)
    size = np.zeros(prices.shape)
    moves, sizes = [], []
    found: Any = table.itertuples()
    for r in found:
        i, j = int(r.session), column[str(r.sym)]
        own, unit = move[i, j] - market[i], usual[i - 1, j]
        z = own / unit if np.isfinite(own) and unit > 0 else np.nan
        moves.append(100 * own)
        sizes.append(z)
        if np.isfinite(z):
            age[i:, j] = np.arange(len(days) - i)
            size[i:, j] = z
    table = table.assign(move=moves, z=sizes)

    at = np.array([d.isoformat() for d in days], dtype="datetime64[D]")
    sold = np.zeros(prices.shape)
    deals: Any = blocks[blocks["sym"].isin(column)].itertuples()
    for b in deals:
        i = int(np.searchsorted(at, np.datetime64(b.d, "D")))
        if i < len(at):
            sold[i, column[str(b.sym)]] -= float(b.net)

    def frame(values: np.ndarray) -> pd.DataFrame:
        return pd.DataFrame(values, close.index, close.columns)

    return Events(table, frame(age), frame(size), frame(sold))


def push(
    events: Events,
    like: pd.DataFrame,
    results_sessions: int,
    block_sessions: int,
    block_crore: float,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The two marks on the scale of `like` (scores): the results' reaction, from full to half over its
    sessions, and -1 while a fund's block sale is recent."""
    age = events.age.reindex(index=like.index, columns=like.columns).fillna(FAR)
    z = events.z.reindex(index=like.index, columns=like.columns).fillna(0.0).clip(-BIG, BIG)
    fades = 1 - 0.5 * age.clip(upper=results_sessions) / results_sessions
    results = (z * fades).where(age < results_sessions, 0.0)
    recent = (events.sold > block_crore).rolling(block_sessions, min_periods=1).max()
    block = -recent.reindex(index=like.index, columns=like.columns).fillna(0.0)
    return results, block


def tilt(
    scores: pd.DataFrame,
    events: Events,
    results_weight: float,
    block_weight: float,
    results_sessions: int,
    block_sessions: int,
    block_crore: float,
) -> pd.DataFrame:
    """The scores with both marks added, each worth its weight in that day's usual spread of scores."""
    results, block = push(events, scores, results_sessions, block_sessions, block_crore)
    spread = scores.std(axis=1)
    return scores + (results_weight * results + block_weight * block).mul(spread, axis=0)
