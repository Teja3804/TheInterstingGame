"""NSE Clearing's own margin files: one a week for the past, every session from now on. Kept
beside the other NSE tables (branch nse-data) as `margin_<year>.parquet`: sym, p (share price), scan
(the price scan range, INR per share) and d."""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd

from app.core.nse_panels import RENAMED
from app.providers.nse import fetch_margins

logger = logging.getLogger(__name__)

# The exposure margin on top of the scan range, percent of the contract (NSE Clearing's circulars):
# 5, or 1.5 times the usual daily swing if that is more; both times the root of 2 since shares are
# delivered at expiry (7.07 in the lists of July and November 2019; the month of the change is taken
# as July 2018); 3.5 since June 2020.
DELIVERY_SINCE, FLAT_SINCE = "2018-07-01", "2020-06-01"
EXPOSURE, FLAT_EXPOSURE = 5.0, 3.5
SWINGS = 1.5
OLD = 15  # sessions a rate may be carried forward


def read(state: Path) -> pd.DataFrame:
    files = sorted(state.glob("margin_*.parquet"))
    if not files:
        return pd.DataFrame({"sym": [], "p": [], "scan": [], "d": []})
    out = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    return out.assign(sym=out["sym"].str.replace("&amp;", "&"))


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


def scan_rates(state: Path, days: pd.DatetimeIndex, symbols: Sequence[str]) -> pd.DataFrame:
    """The scan range in percent of the share price, as last published on each evening."""
    table = read(state)
    if table.empty:
        return pd.DataFrame(np.nan, days, list(symbols))
    table = table.assign(
        sym=table["sym"].replace(RENAMED),
        d=pd.to_datetime(table["d"]),
        r=100 * table["scan"] / table["p"],
    )
    wide = table.drop_duplicates(["d", "sym"]).pivot(index="d", columns="sym", values="r")
    every = wide.reindex(wide.index.union(days)).ffill(limit=OLD)
    return every.reindex(index=days, columns=list(symbols)).astype(float)


def rates(
    state: Path, days: pd.DatetimeIndex, symbols: Sequence[str], volatility: pd.DataFrame
) -> pd.DataFrame:
    """Margin of a stock future in percent of its value: scan range plus exposure margin. NaN where
    NSE's file has no such stock. Extra margins NSE asks for some stocks are not in these files."""
    swing = 100 * volatility.reindex(index=days, columns=list(symbols))
    usual = SWINGS * swing.rolling(120, min_periods=20).mean().fillna(0.0)
    exposure = usual.clip(lower=EXPOSURE)
    exposure.loc[days >= pd.Timestamp(DELIVERY_SINCE)] *= 2**0.5
    exposure.loc[days >= pd.Timestamp(FLAT_SINCE)] = FLAT_EXPOSURE
    return scan_rates(state, days, symbols) + exposure


def keep_today(state: Path, day: dt.date) -> bool:
    """Add one session's file. False when it is stored already or not published yet."""
    stored = read(state)
    if len(stored) and (stored["d"] == day.isoformat()).any():
        return False
    found = fetch_margins(day)
    if found is None:
        return False
    add(state, found)
    return True
