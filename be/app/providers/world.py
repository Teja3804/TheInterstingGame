"""Daily prices of other markets from Yahoo Finance: free, unofficial and delayed."""

from __future__ import annotations

import datetime as dt
import logging
import time
from collections.abc import Sequence

import pandas as pd

logger = logging.getLogger(__name__)
TRIES = 3


def fetch_world(symbols: Sequence[str], since: dt.date) -> pd.DataFrame:
    """Rows of (sym, d, c): the closing price by each market's own date, dividends and splits
    taken out. A symbol that fails is left out; the caller keeps what it had."""
    import yfinance as yf

    parts = []
    for symbol in symbols:
        for attempt in range(TRIES):
            try:
                frame = yf.Ticker(symbol).history(start=since.isoformat(), auto_adjust=False)
            except Exception as error:  # noqa: BLE001 - any failure of the free source is the same
                logger.warning("%s: %s", symbol, type(error).__name__)
                frame = pd.DataFrame()
            if len(frame) > 250:
                price = frame["Adj Close"]
                index = pd.DatetimeIndex(frame.index).tz_localize(None).normalize()
                parts.append(
                    pd.DataFrame({"sym": symbol, "d": index, "c": price.to_numpy(float)})
                    .dropna()
                    .drop_duplicates("d", keep="last")
                )
                break
            time.sleep(2 * (attempt + 1))
        else:
            logger.warning("%s: no history", symbol)
        time.sleep(0.3)
    if not parts:
        return pd.DataFrame({"sym": [], "d": [], "c": []})
    return pd.concat(parts, ignore_index=True)
