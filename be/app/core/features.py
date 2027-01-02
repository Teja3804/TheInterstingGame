"""Cross-sectional features for the strategy families that compare stocks with each other or
with the index. Pure: no network, no DB, no I/O.

Every value at a date uses only closes up to that date, so signals built from them are
known at that close (no look-ahead).

Added to each symbol's frame, for each lookback L:
- `ret_L`: the stock's return over the last L sessions (0.05 = +5%).
- `rank_L`: its percentile rank among the stocks with a value that day (1 = strongest,
  0 = weakest; a lone stock gets 1).
- `sector_rank_L`: the percentile rank of its sector's average `ret_L` among the sectors
  with a value that day (1 = strongest sector).
- `rs_L`: the stock's L-session return minus the index's, in percentage points.
- `peer_ret_L`: the average `ret_L` of the other stocks in its sector (NaN with fewer than
  two others).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import pandas as pd

LOOKBACKS: tuple[int, ...] = (5, 10, 20, 40, 63, 126)


def _pct_rank(frame: pd.DataFrame) -> pd.DataFrame:
    """Row-wise percentile rank in [0, 1] (1 = highest); NaN stays NaN; one value -> 1."""
    counts = frame.notna().sum(axis=1)
    ranks = frame.rank(axis=1, method="average")
    scaled = (ranks - 1).div((counts - 1).where(counts > 1), axis=0)
    single = counts == 1
    if single.any():
        scaled.loc[single] = (
            frame.loc[single].notna().astype(float).where(frame.loc[single].notna())
        )
    return scaled


def add_features(
    frames: Mapping[str, pd.DataFrame],
    sectors: Mapping[str, str | None],
    index_close: pd.Series | None,
    lookbacks: Sequence[int] = LOOKBACKS,
) -> dict[str, pd.DataFrame]:
    """New frames with the feature columns added (inputs are not modified)."""
    out = {symbol: frame.copy() for symbol, frame in frames.items()}
    if not out:
        return out
    closes = pd.DataFrame({s: f["close"] for s, f in frames.items()}).sort_index()
    for lookback in lookbacks:
        # A stock's own history decides its return: shift within each stock's own dates.
        returns = pd.DataFrame(index=closes.index, columns=closes.columns, dtype=float)
        for symbol in closes.columns:
            own = frames[symbol]["close"]
            returns[symbol] = (own / own.shift(lookback) - 1.0).reindex(closes.index)
        ranks = _pct_rank(returns)
        groups: dict[str, list[str]] = {}
        for symbol in closes.columns:
            sector = sectors.get(symbol)
            if sector:
                groups.setdefault(sector, []).append(symbol)
        sector_returns = pd.DataFrame(
            {sector: returns[members].mean(axis=1) for sector, members in groups.items()}
        )
        sector_ranks = _pct_rank(sector_returns) if not sector_returns.empty else sector_returns
        if index_close is not None and not index_close.empty:
            index_return = (index_close / index_close.shift(lookback) - 1.0).reindex(closes.index)
        else:
            index_return = None
        for symbol, frame in out.items():
            idx = frame.index
            frame[f"ret_{lookback}"] = returns[symbol].reindex(idx)
            frame[f"rank_{lookback}"] = ranks[symbol].reindex(idx)
            sector = sectors.get(symbol)
            frame[f"sector_rank_{lookback}"] = (
                sector_ranks[sector].reindex(idx)
                if sector and sector in sector_ranks
                else pd.Series(float("nan"), index=idx)
            )
            peers = [m for m in groups.get(sector or "", []) if m != symbol]
            frame[f"peer_ret_{lookback}"] = (
                returns[peers].mean(axis=1).reindex(idx)
                if len(peers) >= 2
                else pd.Series(float("nan"), index=idx)
            )
            frame[f"rs_{lookback}"] = (
                (returns[symbol] - index_return).reindex(idx) * 100.0
                if index_return is not None
                else pd.Series(float("nan"), index=idx)
            )
    return out
