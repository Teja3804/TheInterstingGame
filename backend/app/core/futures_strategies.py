"""Long/short signal families for the futures plan. Pure: no network, no DB, no I/O.

Each family reads price panels (one column per stock, known at each day's close) and returns a
signed strength panel: above zero = long candidate, below zero = short candidate, zero or NaN =
nothing. The size only orders candidates. Every family treats rises and falls the same way, so a
falling stock is as usable as a rising one.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class Panels:
    open: pd.DataFrame
    high: pd.DataFrame
    low: pd.DataFrame
    close: pd.DataFrame
    volume: pd.DataFrame
    atr: pd.DataFrame
    index: pd.Series  # benchmark close, same dates
    sectors: Mapping[str, str | None]

    @classmethod
    def build(
        cls,
        frames: Mapping[str, pd.DataFrame],
        index_close: pd.Series,
        sectors: Mapping[str, str | None],
    ) -> Panels:
        def panel(column: str) -> pd.DataFrame:
            return (
                pd.DataFrame({s: f[column] for s, f in frames.items()}).sort_index().astype(float)
            )

        close = panel("close")
        return cls(
            panel("open"),
            panel("high"),
            panel("low"),
            close,
            panel("volume"),
            panel("atr"),
            index_close.reindex(close.index).ffill(),
            dict(sectors),
        )


Params = Mapping[str, float]
Family = Callable[[Panels, Params], pd.DataFrame]


def _ranks(values: pd.DataFrame) -> pd.DataFrame:
    """Row-wise rank scaled to -1 (lowest) .. +1 (highest)."""
    count = values.notna().sum(axis=1)
    return (values.rank(axis=1) - 1).div((count - 1).where(count > 1), axis=0) * 2 - 1


def _extremes(ranks: pd.DataFrame, share: float) -> pd.DataFrame:
    """Keep only the top and bottom `share` of stocks."""
    return ranks.where(ranks.abs() >= 1 - 2 * share, 0.0)


def _rsi(close: pd.DataFrame, period: int) -> pd.DataFrame:
    change = close.diff()
    up = change.clip(lower=0).ewm(alpha=1 / period, min_periods=period).mean()
    down = (-change.clip(upper=0)).ewm(alpha=1 / period, min_periods=period).mean()
    return 100 - 100 / (1 + up / down.where(down > 0))


def momentum(p: Panels, a: Params) -> pd.DataFrame:
    """Long the strongest and short the weakest stocks over `lookback` sessions."""
    return _extremes(_ranks(p.close.pct_change(int(a["lookback"]), fill_method=None)), a["share"])


def momentum_skip(p: Panels, a: Params) -> pd.DataFrame:
    """Momentum over `lookback` sessions leaving out the latest 21."""
    past = p.close.shift(21)
    return _extremes(_ranks(past / past.shift(int(a["lookback"]) - 21) - 1), a["share"])


def reversal(p: Panels, a: Params) -> pd.DataFrame:
    """Long the biggest losers and short the biggest winners of the last `lookback` sessions."""
    return _extremes(-_ranks(p.close.pct_change(int(a["lookback"]), fill_method=None)), a["share"])


def sector_spread(p: Panels, a: Params) -> pd.DataFrame:
    """Stocks far from their sector peers over `lookback` sessions: long the laggard, short the
    leader, when the gap is at least `gap_pct` points."""
    ret = p.close.pct_change(int(a["lookback"]), fill_method=None) * 100
    out = pd.DataFrame(0.0, index=ret.index, columns=ret.columns)
    groups: dict[str, list[str]] = {}
    for symbol in ret.columns:
        sector = p.sectors.get(symbol)
        if sector:
            groups.setdefault(sector, []).append(symbol)
    for members in groups.values():
        if len(members) < 2:
            continue
        for symbol in members:
            peers = ret[[m for m in members if m != symbol]].mean(axis=1)
            out[symbol] = peers - ret[symbol]
    return out.where(out.abs() >= a["gap_pct"], 0.0)


def breakout(p: Panels, a: Params) -> pd.DataFrame:
    """Long a close above the previous `window`-session high, short a close below the low."""
    n = int(a["window"])
    high = p.high.shift(1).rolling(n, min_periods=n).max()
    low = p.low.shift(1).rolling(n, min_periods=n).min()
    up, down = (p.close - high) / p.atr, (low - p.close) / p.atr
    return up.where(up > 0, 0.0) - down.where(down > 0, 0.0)


def trend_pullback(p: Panels, a: Params) -> pd.DataFrame:
    """In an uptrend (above the `trend`-session average) long a short-term dip; in a downtrend
    short a short-term bounce. Dips and bounces are read from the 3-session RSI."""
    n = int(a["trend"])
    average = p.close.rolling(n, min_periods=n).mean()
    rsi = _rsi(p.close, 3)
    dip = (a["dip"] - rsi).where((p.close > average) & (rsi < a["dip"]), 0.0)
    bounce = (rsi - (100 - a["dip"])).where((p.close < average) & (rsi > 100 - a["dip"]), 0.0)
    return dip - bounce


def strong_dip(p: Panels, a: Params) -> pd.DataFrame:
    """Strong stocks (over `lookback`) that dipped in 5 sessions long; weak ones that bounced
    short."""
    trend = _ranks(p.close.pct_change(int(a["lookback"]), fill_method=None))
    recent = _ranks(p.close.pct_change(5, fill_method=None))
    score = trend - recent
    ok = (trend * recent < 0) & (trend.abs() >= 1 - 2 * a["share"])
    return score.where(ok, 0.0)


def macd_turn(p: Panels, a: Params) -> pd.DataFrame:
    """The session the MACD histogram (12, 26, 9) turns positive (long) or negative (short)."""
    fast = p.close.ewm(span=12, min_periods=26).mean()
    slow = p.close.ewm(span=26, min_periods=26).mean()
    line = fast - slow
    hist = line - line.ewm(span=9, min_periods=9).mean()
    side = (hist > 0).astype(float) - (hist < 0).astype(float)
    turn = (side != side.shift(1)) & hist.shift(1).notna()
    return (side + hist / p.atr).where(turn, 0.0)


def shock_follow(p: Panels, a: Params) -> pd.DataFrame:
    """A one-day move of at least `atrs` ATR on at least twice the usual volume (often company
    news): trade in its direction."""
    move = (p.close - p.close.shift(1)) / p.atr.shift(1)
    usual = p.volume.shift(1).rolling(20, min_periods=20).mean()
    return move.where((move.abs() >= a["atrs"]) & (p.volume >= 2 * usual), 0.0)


def market_direction(p: Panels, a: Params) -> pd.DataFrame:
    """Follow the Nifty: above its `window`-session average only longs in the strongest stocks,
    below it only shorts in the weakest."""
    n = int(a["window"])
    up = p.index > p.index.rolling(n, min_periods=n).mean()
    ranks = _extremes(_ranks(p.close.pct_change(63, fill_method=None)), 0.2)
    return ranks.where(ranks.gt(0).mul(up, axis=0) | ranks.lt(0).mul(~up, axis=0), 0.0)


def blend(p: Panels, a: Params) -> pd.DataFrame:
    """Average rank of momentum (63 and 126 sessions) and one-week reversal."""
    parts = [
        _ranks(p.close.pct_change(63, fill_method=None)),
        _ranks(p.close.pct_change(126, fill_method=None)),
        -_ranks(p.close.pct_change(5, fill_method=None)),
    ]
    total = sum(parts[1:], parts[0]) / 3
    return _extremes(_ranks(total), a["share"])


FAMILIES: dict[str, Family] = {
    "momentum": momentum,
    "momentum_skip": momentum_skip,
    "reversal": reversal,
    "sector_spread": sector_spread,
    "breakout": breakout,
    "trend_pullback": trend_pullback,
    "strong_dip": strong_dip,
    "macd_turn": macd_turn,
    "shock_follow": shock_follow,
    "market_direction": market_direction,
    "blend": blend,
}
