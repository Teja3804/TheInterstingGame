"""Backtest one idea on a universe of prepared frames. Pure: no network, files or database.

Development results (BACKTEST) only use sessions up to `end`; paper results (PAPER) only
count trades whose signal came after the date the idea was frozen.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

import pandas as pd

from app.core import stats
from app.core.backtest import Execution, Trade, simulate
from app.lab.specs import Idea, signals


@dataclass
class Universe:
    market: str
    frames: dict[str, pd.DataFrame]  # adjusted OHLC + atr + score + rejected, per symbol
    regime: pd.Series | None  # benchmark regime label per date
    execution: Execution
    risk_pct: float
    slots: int
    buy: float
    exit_below: float

    def last_date(self) -> dt.date:
        return _as_date(max(frame.index[-1] for frame in self.frames.values()))

    def first_date(self) -> dt.date:
        """Where the stored history starts (the earliest symbol)."""
        return _as_date(min(frame.index[0] for frame in self.frames.values()))

    def signature(self) -> str:
        """What the data covers; an idea tested on a different signature is re-tested."""
        return f"from {self.first_date().isoformat()}, {len(self.frames)} stocks"

    def dev_end(self, holdout_sessions: int) -> dt.date:
        """The last session the daily lab may use; the newest `holdout_sessions` are held back."""
        longest = max(self.frames.values(), key=len).index
        if holdout_sessions <= 0:
            return _as_date(longest[-1])
        if len(longest) <= holdout_sessions:
            raise ValueError("not enough history to hold back the requested sessions")
        return _as_date(longest[-holdout_sessions - 1])


def _as_date(value: object) -> dt.date:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    return pd.Timestamp(str(value)).date()


def _trades(
    idea: Idea, universe: Universe, end: dt.date | None, after: dt.date | None
) -> tuple[list[Trade], list[str]]:
    trades: list[Trade] = []
    signals_now: list[str] = []
    for symbol, full in sorted(universe.frames.items()):
        frame = full[[_as_date(d) <= end for d in full.index]] if end is not None else full
        if frame.empty:
            continue
        entries, exits = signals(idea, frame, universe.regime, universe.buy, universe.exit_below)
        execution = execution_for(idea, universe.execution)
        if after is not None:
            later = pd.Series([_as_date(d) > after for d in frame.index], index=frame.index)
            entries = entries & later
        trades.extend(simulate(symbol, frame, entries, exits, execution))
        if end is None and bool(entries.iloc[-1]):
            signals_now.append(symbol)
    return trades, signals_now


def execution_for(idea: Idea, base: Execution) -> Execution:
    """The idea's own stop / target / holding limit over the project's execution."""
    if not idea.execution:
        return base
    changes: dict[str, Any] = {
        k: (int(v) if k == "max_holding_sessions" else float(v)) for k, v in idea.execution.items()
    }
    return dataclasses.replace(base, **changes)


def _round(value: Any, digits: int = 3) -> Any:
    return round(value, digits) if isinstance(value, float) else value


def evaluate(
    idea: Idea,
    universe: Universe,
    end: dt.date | None = None,
    after: dt.date | None = None,
) -> dict[str, Any]:
    trades, signals_now = _trades(idea, universe, end, after)
    closed = [t for t in trades if t.closed and t.r_multiple is not None]
    summary = stats.summarise(trades, universe.risk_pct)
    capped, skipped = stats.apply_position_cap(trades, universe.slots)
    capped_summary = stats.summarise(capped, universe.risk_pct)

    by_symbol: dict[str, float] = defaultdict(float)
    by_year: dict[str, list[float]] = defaultdict(list)
    for trade in closed:
        r = float(trade.r_multiple or 0.0)
        by_symbol[trade.symbol] += r
        by_year[str(_as_date(trade.exit_date).year)].append(r)
    # Share of all profit made by the three best stocks (0..1); None if no stock made money.
    gains = sorted((r for r in by_symbol.values() if r > 0), reverse=True)
    top3_share = sum(gains[:3]) / sum(gains) if gains else None

    return {
        "trades": summary.trades,
        "win_rate": _round(summary.win_rate),
        "expectancy_r": _round(summary.expectancy_r),
        "profit_factor": _round(summary.profit_factor),
        "total_r": _round(summary.total_r, 2),
        "max_drawdown_pct": _round(summary.max_drawdown_pct, 2),
        "avg_holding_sessions": _round(summary.avg_holding_sessions, 1),
        "exit_reasons": summary.exit_reasons,
        "with_limits": {
            "slots": universe.slots,
            "trades": capped_summary.trades,
            "expectancy_r": _round(capped_summary.expectancy_r),
            "total_return_pct": _round(capped_summary.total_return_pct, 2),
            "max_drawdown_pct": _round(capped_summary.max_drawdown_pct, 2),
            "signals_skipped": skipped,
        },
        "top3_profit_share": _round(top3_share),
        "expectancy_by_year": {
            year: round(sum(rs) / len(rs), 3) for year, rs in sorted(by_year.items())
        },
        "symbols_traded": len(by_symbol),
        "open_trades": sorted(t.symbol for t in trades if not t.closed),
        "signals_on_last_candle": signals_now,
    }


def r_multiples(
    idea: Idea, universe: Universe, end: dt.date | None = None, after: dt.date | None = None
) -> list[float]:
    """Net R of every closed trade (signals after `after`, sessions up to `end`)."""
    trades, _ = _trades(idea, universe, end, after)
    return [float(t.r_multiple) for t in trades if t.closed and t.r_multiple is not None]


def r_and_weeks(
    idea: Idea, universe: Universe, end: dt.date | None = None, after: dt.date | None = None
) -> tuple[list[float], list[str]]:
    """Net R of every closed trade and the ISO year-week it entered (for grouped errors)."""
    trades, _ = _trades(idea, universe, end, after)
    values: list[float] = []
    weeks: list[str] = []
    for t in trades:
        if not t.closed or t.r_multiple is None:
            continue
        year, week, _ = _as_date(t.entry_date).isocalendar()
        values.append(float(t.r_multiple))
        weeks.append(f"{year}-{week:02d}")
    return values, weeks


def entry_weeks(idea: Idea, universe: Universe, end: dt.date | None = None) -> dict[str, set[str]]:
    """The (ISO year-week) of every entry signal per stock, for spotting near copies."""
    out: dict[str, set[str]] = {}
    for symbol, full in sorted(universe.frames.items()):
        frame = full[[_as_date(d) <= end for d in full.index]] if end is not None else full
        if frame.empty:
            continue
        entries, _ = signals(idea, frame, universe.regime, universe.buy, universe.exit_below)
        weeks = {
            f"{_as_date(d).isocalendar()[0]}-{_as_date(d).isocalendar()[1]:02d}"
            for d, flag in entries.items()
            if flag
        }
        if weeks:
            out[symbol] = weeks
    return out
