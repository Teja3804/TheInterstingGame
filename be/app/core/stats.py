"""Statistics on simulated trades (CONTEXT.md section 14) and resampling estimates. Pure.

Everything here describes BACKTEST results: what the rules would have done on past data.
None of it predicts the future.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from app.core.backtest import Trade


def wilson_interval(wins: int, total: int, z: float = 1.96) -> tuple[float, float] | None:
    """95% Wilson score interval for a proportion. None when there are no trades."""
    if total == 0:
        return None
    p = wins / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    margin = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return max(0.0, centre - margin), min(1.0, centre + margin)


def equity_curve(r_multiples: Sequence[float], risk_pct: float) -> list[float]:
    """Equity (start = 1.0) risking `risk_pct` of current equity per trade, in order."""
    equity, curve = 1.0, [1.0]
    for r in r_multiples:
        equity *= 1.0 + risk_pct / 100.0 * r
        curve.append(equity)
    return curve


def max_drawdown_pct(curve: Sequence[float]) -> float:
    peak, worst = -math.inf, 0.0
    for value in curve:
        peak = max(peak, value)
        worst = min(worst, value / peak - 1.0)
    return worst * 100.0


def longest_losing_streak(r_multiples: Iterable[float]) -> int:
    longest = current = 0
    for r in r_multiples:
        current = current + 1 if r <= 0 else 0
        longest = max(longest, current)
    return longest


@dataclass(frozen=True)
class Summary:
    trades: int
    wins: int
    win_rate: float | None
    win_rate_low: float | None
    win_rate_high: float | None
    avg_win_r: float | None
    avg_loss_r: float | None
    expectancy_r: float | None
    profit_factor: float | None
    total_r: float
    total_return_pct: float  # compounded, risking risk_pct per trade
    max_drawdown_pct: float
    avg_holding_sessions: float | None
    avg_cost_pct: float | None
    worst_r: float | None
    best_r: float | None
    longest_losing_streak: int
    gap_stops: int
    worst_gap_r: float | None
    exit_reasons: dict[str, int]

    def as_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)


def summarise(trades: Sequence[Trade], risk_pct: float) -> Summary:
    """Closed trades only, ordered by exit date for the equity curve."""
    closed = sorted((t for t in trades if t.closed), key=lambda t: (str(t.exit_date), t.symbol))
    rs = [float(t.r_multiple) for t in closed if t.r_multiple is not None]
    wins = [r for r in rs if r > 0]
    losses = [r for r in rs if r <= 0]
    interval = wilson_interval(len(wins), len(rs))
    curve = equity_curve(rs, risk_pct)
    gaps = [
        float(t.r_multiple) for t in closed if t.reason == "stop (gap)" and t.r_multiple is not None
    ]
    reasons: dict[str, int] = {}
    for trade in closed:
        reasons[trade.reason] = reasons.get(trade.reason, 0) + 1
    gross_loss = -sum(losses)
    return Summary(
        trades=len(rs),
        wins=len(wins),
        win_rate=len(wins) / len(rs) if rs else None,
        win_rate_low=interval[0] if interval else None,
        win_rate_high=interval[1] if interval else None,
        avg_win_r=float(np.mean(wins)) if wins else None,
        avg_loss_r=float(np.mean(losses)) if losses else None,
        expectancy_r=float(np.mean(rs)) if rs else None,
        profit_factor=sum(wins) / gross_loss if gross_loss > 0 else None,
        total_r=float(sum(rs)),
        total_return_pct=(curve[-1] - 1.0) * 100.0,
        max_drawdown_pct=max_drawdown_pct(curve),
        avg_holding_sessions=float(np.mean([t.holding_sessions for t in closed]))
        if closed
        else None,
        avg_cost_pct=float(np.mean([t.cost_pct for t in closed if t.cost_pct is not None]))
        if closed
        else None,
        worst_r=min(rs) if rs else None,
        best_r=max(rs) if rs else None,
        longest_losing_streak=longest_losing_streak(rs),
        gap_stops=len(gaps),
        worst_gap_r=min(gaps) if gaps else None,
        exit_reasons=reasons,
    )


def apply_position_cap(trades: Sequence[Trade], max_open: int) -> tuple[list[Trade], int]:
    """Portfolio view: take trades in entry-date order (ties by symbol) but never hold more
    than `max_open` at once. Returns (trades taken, signals skipped)."""
    taken: list[Trade] = []
    skipped = 0
    for trade in sorted(trades, key=lambda t: (str(t.entry_date), t.symbol)):
        entry = str(trade.entry_date)
        # A slot frees up on the exit day; the freed cash is usable from the next entry on.
        still_open = sum(1 for t in taken if t.exit_date is None or str(t.exit_date) > entry)
        if still_open < max_open:
            taken.append(trade)
        else:
            skipped += 1
    return taken, skipped
