"""NSE Clearing's own margin files: one a week for the past, every session from now on. Kept
beside the other NSE tables (branch nse-data) as `margin_<year>.parquet`: sym, p (share price), scan
(the price scan range, INR per share) and d."""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Sequence
from pathlib import Path

import pandas as pd

from app.providers.nse import fetch_margins

logger = logging.getLogger(__name__)


def read(state: Path) -> pd.DataFrame:
    files = sorted(state.glob("margin_*.parquet"))
    if not files:
        return pd.DataFrame({"sym": [], "p": [], "scan": [], "d": []})
    return pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)


def add(state: Path, new: pd.DataFrame) -> None:
    for year, rows in new.groupby(new["d"].str[:4]):
        path = state / f"margin_{year}.parquet"
        old = pd.read_parquet(path) if path.exists() else None
        if old is not None:
            rows = pd.concat([old[~old["d"].isin(rows["d"])], rows], ignore_index=True)
        rows.sort_values(["d", "sym"]).to_parquet(path, compression="zstd", index=False)


def weekly(sessions: Sequence[dt.date]) -> list[list[dt.date]]:
    """The sessions of each week, the last one first: the next is tried when a file is missing."""
    weeks: dict[tuple[int, int], list[dt.date]] = {}
    for day in sessions:
        weeks.setdefault(day.isocalendar()[:2], []).append(day)
    return [sorted(days, reverse=True) for days in weeks.values()]


def fetch_past(sessions: Sequence[dt.date]) -> pd.DataFrame:
    """One file for each week of `sessions`."""
    parts = []
    for days in weekly(sessions):
        for day in days:
            found = fetch_margins(day)
            if found is not None:
                parts.append(found)
                logger.info("margins of %s: %d stocks", day, len(found))
                break
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
