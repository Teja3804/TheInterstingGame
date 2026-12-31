"""How far a stock's future stands from its share. Pure functions.

Live futures prices are estimated from live share prices. The gap at one close is a poor guide: since
Aug 2026 a share's closing price comes from an auction (15:15 to 15:35) while its future trades on, so
the two can end a day 1% to 3% apart and be back together the next morning."""

from __future__ import annotations

import statistics
from collections.abc import Mapping, Sequence
from typing import Any

ENOUGH = 5  # stocks a contract month needs for its own middle gap


def gaps_of_day(quotes: Mapping[str, Any]) -> dict[str, dict[str, float]]:
    """Contract -> stock -> the future's close against the share's close (0.005 = 0.5% above)."""
    out: dict[str, dict[str, float]] = {}
    for symbol, q in quotes.items():
        for contract, row in q["contracts"].items():
            traded = len(row) <= 5 or row[5]
            if traded and q.get("spot") and row[3]:
                out.setdefault(contract, {})[symbol] = row[3] / q["spot"] - 1
    return out


def usual_gaps(days: Sequence[Mapping[str, Any]], contract: str) -> dict[str, float]:
    """Each stock's usual gap for a contract, from the last sessions (oldest first): the middle gap of
    all stocks at the last close, plus how far this stock usually stands from the middle."""
    middles: list[float] = []
    apart: dict[str, list[float]] = {}
    for quotes in days:
        gaps = gaps_of_day(quotes).get(contract, {})
        if len(gaps) < ENOUGH:
            continue
        middles.append(statistics.median(gaps.values()))
        for symbol, gap in gaps.items():
            apart.setdefault(symbol, []).append(gap - middles[-1])
    if not middles:
        return {}
    return {symbol: middles[-1] + statistics.median(v) for symbol, v in apart.items()}
