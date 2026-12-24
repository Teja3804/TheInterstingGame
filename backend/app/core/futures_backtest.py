"""Runs the futures engine over history and measures it by calendar month. Pure.

Results are BACKTEST. Sizes use today's contract values at every past date (contract sizes are
revised over the years and their history is not available), and profits are not reinvested, so
each month is comparable with the monthly goal on the full account.
"""

from __future__ import annotations

import datetime as dt
import math
import statistics
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
import pandas as pd

from app.core import futures
from app.core.exits import ExitRule, leaving, offers_from, resting
from app.core.futures import LONG, SHORT, DayPoint, Fill, Params, Play, Quote, Signal
from app.core.futures_strategies import Panels


def run(
    params: Params,
    panels: Panels,
    book: Sequence[tuple[Play, pd.DataFrame]],
    contract_values: Mapping[str, float],
    margins: Mapping[str, float],
    start: dt.date | None = None,
    end: dt.date | None = None,
    reset_loss_limits: bool = True,
    ranks: pd.DataFrame | None = None,
    exits: Mapping[str, ExitRule] | None = None,
) -> tuple[list[DayPoint], list[Fill]]:
    """`book` is each play with its signed strength panel. `contract_values` is one contract's value in currency. With `reset_loss_limits` the total
    loss limit does not end the test (the whole history is measured); the monthly one applies. With
    `ranks` and `exits`, trades close by their strategy's exit rule (app.core.exits)."""
    dates = [
        d for d in panels.close.index if (start is None or d >= start) and (end is None or d <= end)
    ]
    symbols = [s for s in panels.close.columns if s in contract_values]
    rows = panels.close.index.get_indexer(pd.Index(dates))
    cols = panels.close.columns.get_indexer(pd.Index(symbols))
    arrays = [
        getattr(panels, name).to_numpy()[np.ix_(rows, cols)]
        for name in ("open", "high", "low", "close", "atr")
    ]
    signs = [
        (play, np.nan_to_num(s.reindex(index=dates, columns=symbols).to_numpy(dtype=float)))
        for play, s in book
    ]
    where = {s: i for i, s in enumerate(symbols)}
    placed = None if ranks is None else ranks.reindex(index=dates, columns=symbols).to_numpy(float)
    if reset_loss_limits:
        params = Params(**{**params.__dict__, "total_loss_limit": math.inf})
    deepest = max([1, *(max(r.confirm, r.unranked) for r in (exits or {}).values())])
    state = futures.new_state(params)
    lost: dict[tuple[str, str], int] = {}  # last session each stock was closed at a loss
    points: list[DayPoint] = []
    fills: list[Fill] = []
    for i, day in enumerate(dates):
        signals = [
            Signal(symbols[j], LONG if values[i, j] > 0 else SHORT, abs(float(values[i, j])), play)
            for play, values in signs
            for j in np.nonzero(values[i])[0]
        ]
        needed = (
            {x.symbol for x in signals} | set(state.positions) | {o.symbol for o in state.pending}
        )
        quotes: dict[str, Quote] = {}
        for symbol in needed:
            j = where[symbol]
            o, h, low, c, atr = (float(a[i, j]) for a in arrays)
            if not (math.isfinite(o + h + low + c) and c > 0):
                continue
            quotes[symbol] = Quote(
                o,
                h,
                low,
                c,
                atr,
                contract_values[symbol] / c,
                margins[symbol],
                panels.sectors.get(symbol),
            )
        leave = None
        if placed is not None and exits:
            # Positions opened this morning are checked too, so look at the orders as well.
            held = futures.held_tonight(state, quotes)
            evenings = range(i, max(-1, i - deepest), -1)
            recent = [{s: float(placed[k, where[s]]) for s in held if s in where} for k in evenings]
            signals = [
                x for x in signals if not resting({k: i - at for k, at in lost.items()}, exits, x)
            ]
            now = {x.symbol: float(placed[i, where[x.symbol]]) for x in signals}
            closes = {s: q.close for s, q in quotes.items()}
            leave = leaving(held, recent, exits, closes, offers_from(signals, now, held))
        result = futures.step(params, state, day, quotes, signals, leave=leave)
        fills += result.fills
        for f in result.fills:
            if f.pnl is not None and f.pnl < 0:
                lost[(f.symbol, f.side)] = i
        assert result.point is not None
        points.append(result.point)
    return points, fills


def monthly_profit(points: Sequence[DayPoint], capital: float) -> dict[str, float]:
    """Settled profit or loss per calendar month, in currency."""
    out: dict[str, float] = {}
    previous = capital
    for point in points:
        out[point.date[:7]] = out.get(point.date[:7], 0.0) + point.equity - previous
        previous = point.equity
    return out


def summary(
    points: Sequence[DayPoint], fills: Sequence[Fill], capital: float, target: float
) -> dict[str, Any]:
    months = monthly_profit(points, capital)
    values = [100.0 * v / capital for v in months.values()]
    closed = [f for f in fills if f.pnl is not None]
    pnl = [float(f.pnl or 0.0) for f in closed]
    peak, worst = capital, 0.0
    for point in points:
        peak = max(peak, point.equity)
        worst = max(worst, peak - point.equity)
    n = len(values)
    mean = statistics.fmean(values) if n else None
    sd = statistics.stdev(values) if n > 1 else None
    by_side = {
        side: round(sum(p for f, p in zip(closed, pnl, strict=True) if f.side == side))
        for side in (LONG, SHORT)
    }
    return {
        "months": n,
        "avg_month_pct": round(mean, 3) if mean is not None else None,
        "month_sd_pct": round(sd, 3) if sd is not None else None,
        "t_stat": round(mean / (sd / math.sqrt(n)), 2) if mean is not None and sd else None,
        "months_positive": round(sum(v > 0 for v in values) / n, 3) if n else None,
        "months_at_target": round(sum(v >= 100 * target / capital for v in values) / n, 3)
        if n
        else None,
        "best_month_pct": round(max(values), 2) if n else None,
        "worst_month_pct": round(min(values), 2) if n else None,
        "worst_fall_pct": round(100.0 * worst / capital, 2),
        "trades": len(closed),
        "win_rate": round(sum(p > 0 for p in pnl) / len(pnl), 3) if pnl else None,
        "avg_trade": round(statistics.fmean(pnl)) if pnl else None,
        "profit_by_side": by_side,
        "charges": round(sum(f.charges for f in fills)),
    }
