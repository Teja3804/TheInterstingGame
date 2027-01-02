"""More strategy families for the strategy lab. Pure: no network, no DB, no I/O.

Same contract as app.core.strategies: each returns (entries, exits), booleans known at each
day's close; the simulator adds next-open fills, stops, targets, time limits and costs.
Cross-sectional families read columns made by app.core.features (`ret_L`, `rank_L`,
`sector_rank_L`, `rs_L`).
"""

from __future__ import annotations

import pandas as pd

from app.core import indicators as ind
from app.core.strategies import Signals


def _bool(series: pd.Series) -> pd.Series:
    return series.fillna(False).astype(bool)


def bollinger_reversion(close: pd.Series, window: int, num_std: float) -> Signals:
    """Mean reversion inside an uptrend: enter when the close is below the lower Bollinger band
    while above its 200-session average; exit when it is back at or above the middle band."""
    bands = ind.bollinger(close, window, num_std)
    trend = ind.sma(close, 200)
    return _bool((close < bands["lower"]) & (close > trend)), _bool(close >= bands["middle"])


def rsi_reversion(close: pd.Series, period: int, enter_below: float, exit_above: float) -> Signals:
    """Enter when the `period`-session RSI is below `enter_below` with the close above its
    200-session average; exit when the RSI is above `exit_above`."""
    value = ind.rsi(close, period)
    trend = ind.sma(close, 200)
    return _bool((value < enter_below) & (close > trend)), _bool(value > exit_above)


def volume_breakout(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    volume: pd.Series,
    enter: int,
    leave: int,
    volume_multiple: float,
) -> Signals:
    """Enter on a close above the previous `enter`-session high on volume at least
    `volume_multiple` times the previous 20 sessions' average; exit on a close below the
    previous `leave`-session low."""
    prior_high = high.shift(1).rolling(enter, min_periods=enter).max()
    prior_low = low.shift(1).rolling(leave, min_periods=leave).min()
    surge = ind.relative_volume(volume, 20) >= volume_multiple
    return _bool((close > prior_high) & surge), _bool(close < prior_low)


def near_high(high: pd.Series, close: pd.Series, within_pct: float, exit_window: int) -> Signals:
    """Enter when the close is within `within_pct`% of the previous 250-session high and above
    its 50-session average; exit when the close falls below its `exit_window`-session
    average."""
    prior_high = high.shift(1).rolling(250, min_periods=250).max()
    entries = (close >= prior_high * (1 - within_pct / 100.0)) & (close > ind.sma(close, 50))
    return _bool(entries), _bool(close < ind.sma(close, exit_window))


def volatility_squeeze(close: pd.Series, window: int, lookback: int, squeeze_pct: float) -> Signals:
    """Enter on a close above the upper Bollinger band (2 deviations) when the band width was in
    its lowest `squeeze_pct` share of the last `lookback` sessions at some point in the
    previous 5 sessions; exit on a close below the middle band."""
    bands = ind.bollinger(close, window, 2.0)
    width = (bands["upper"] - bands["lower"]) / bands["middle"]
    threshold = width.rolling(lookback, min_periods=lookback).quantile(squeeze_pct)
    squeezed = (width <= threshold).astype(float).shift(1).rolling(5, min_periods=1).max() > 0
    return _bool((close > bands["upper"]) & squeezed), _bool(close < bands["middle"])


def relative_strength(
    frame: pd.DataFrame, lookback: int, enter_above: float, exit_below: float
) -> Signals:
    """Relative strength against the Nifty 50: enter when the stock beat the index by more than
    `enter_above` percentage points over `lookback` sessions and the gap is wider than 5
    sessions ago; exit when the gap falls below `exit_below` points."""
    gap = frame[f"rs_{lookback}"]
    return _bool((gap > enter_above) & (gap > gap.shift(5))), _bool(gap < exit_below)


def momentum_rank(
    frame: pd.DataFrame, lookback: int, enter_rank: float, exit_rank: float
) -> Signals:
    """Cross-sectional momentum: enter when the stock's `lookback`-session return ranks at or
    above `enter_rank` (0..1, 1 = strongest of the list) and the close is above its 50-session
    average; exit when its rank falls below `exit_rank`."""
    rank = frame[f"rank_{lookback}"]
    above = frame["close"] > ind.sma(frame["close"], 50)
    return _bool((rank >= enter_rank) & above), _bool(rank < exit_rank)


def sector_rotation(
    frame: pd.DataFrame, lookback: int, top_share: float, exit_share: float
) -> Signals:
    """Sector rotation: enter when the stock's sector is in the strongest `top_share` of sectors
    by average `lookback`-session return and the stock's own return is positive; exit when the
    sector drops out of the strongest `exit_share`."""
    rank = frame[f"sector_rank_{lookback}"]
    own = frame[f"ret_{lookback}"]
    return _bool((rank >= 1 - top_share) & (own > 0)), _bool(rank < 1 - exit_share)


# -- added from the review council of 2026-12-17 (run 20261217T0429) ---------------------


def nr_breakout(
    high: pd.Series, low: pd.Series, close: pd.Series, n: int, trend_window: int
) -> Signals:
    """Narrow-range breakout: yesterday's range was the narrowest of the last `n` sessions and
    today's close is above yesterday's high, with the close above its `trend_window`-session
    average; exit when the close falls below that average."""
    day_range = high - low
    narrow = day_range < day_range.shift(1).rolling(n - 1, min_periods=n - 1).min()
    trend = ind.sma(close, trend_window)
    entries = narrow.shift(1, fill_value=False) & (close > high.shift(1)) & (close > trend)
    return _bool(entries), _bool(close < trend)


def capitulation_reversal(
    close: pd.Series, atr: pd.Series, volume: pd.Series, drop_atr: float, volume_multiple: float
) -> Signals:
    """Buy a large one-day fall on heavy volume: the close fell at least `drop_atr` times the
    previous ATR from the prior close, on volume at least `volume_multiple` times the previous
    20 sessions' average. No exit signal: the stop, target and time limit close it."""
    fall = close.shift(1) - close
    entries = (fall >= drop_atr * atr.shift(1)) & (
        ind.relative_volume(volume, 20) >= volume_multiple
    )
    return _bool(entries), pd.Series(False, index=close.index)


def sector_laggard(frame: pd.DataFrame, lookback: int, gap_pct: float) -> Signals:
    """Within-sector reversal: enter when the stock trails the average of its sector peers (at
    least two others in the list) by `gap_pct` points or more over `lookback` sessions while the
    peers are up; exit once it has caught up with them."""
    gap = (frame[f"ret_{lookback}"] - frame[f"peer_ret_{lookback}"]) * 100.0
    peers_up = frame[f"peer_ret_{lookback}"] > 0
    return _bool((gap <= -gap_pct) & peers_up), _bool(gap >= 0)


def turn_of_month(close: pd.Series, days_before: int) -> Signals:
    """Turn of the month: enter on the first session within `days_before` calendar days of the
    month's end; exit from the 5th calendar day of the next month (the time limit also
    applies). Uses only each candle's own date."""
    dates = pd.to_datetime(pd.Series(close.index, index=close.index))
    to_end = (dates + pd.offsets.MonthEnd(0) - dates).dt.days
    inside = to_end <= days_before
    first = inside & ~inside.shift(1, fill_value=False)
    return _bool(first), _bool(dates.dt.day >= 5) & _bool(dates.dt.day <= 20)


def gap_continuation(open_: pd.Series, close: pd.Series, atr: pd.Series, gap_atr: float) -> Signals:
    """Post-gap continuation: the session opened above the previous close by at least `gap_atr`
    times the previous ATR and closed above the previous close (the gap held). No exit signal:
    the stop, target and time limit close it."""
    gap = open_ - close.shift(1)
    entries = (gap >= gap_atr * atr.shift(1)) & (close > close.shift(1))
    return _bool(entries), pd.Series(False, index=close.index)
