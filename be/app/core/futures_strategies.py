"""Long/short signal families for the futures plan. Pure: no network, no DB, no I/O.

Each family reads price panels (one column per stock, known at each day's close) and returns a
signed strength panel: above zero = long candidate, below zero = short candidate, zero or NaN =
nothing. The size only orders candidates. Every family treats rises and falls the same way, so a
falling stock is as usable as a rising one.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable, Mapping
from dataclasses import dataclass

import numpy as np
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

    def until(self, day: dt.date) -> Panels:
        """Everything known at the close of `day`."""
        return self._cut(lambda frame: frame.loc[:day], self.index.loc[:day])

    def only(self, stocks: list[str]) -> Panels:
        return self._cut(lambda frame: frame[stocks], self.index)

    def _cut(self, cut: Callable[[pd.DataFrame], pd.DataFrame], index: pd.Series) -> Panels:
        return Panels(
            cut(self.open),
            cut(self.high),
            cut(self.low),
            cut(self.close),
            cut(self.volume),
            cut(self.atr),
            index,
            self.sectors,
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


def season(close: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Average market-relative return over the coming `horizon` sessions from the same dates in
    earlier years, smoothed over 11 sessions and shrunk towards zero when few years exist."""
    dates = pd.DatetimeIndex(pd.to_datetime(list(close.index)))
    log = pd.DataFrame(np.log(close.to_numpy(float)), close.index, close.columns)
    market = np.log1p(close.pct_change(fill_method=None).mean(axis=1).fillna(0)).cumsum()
    ahead: pd.DataFrame = (log.shift(-horizon) - log).sub(market.shift(-horizon) - market, axis=0)
    ahead = ahead.rolling(11, center=True, min_periods=6).mean()
    values = ahead.to_numpy()
    total, count = np.zeros(close.shape), np.zeros(close.shape)
    for years in range(1, 25):
        then = dates - pd.DateOffset(years=years)
        known = np.asarray(then >= dates[0])
        if not known.any():
            break
        row = values[np.clip(dates.searchsorted(then), 0, len(dates) - 1)]
        row = np.where(known[:, None], row, np.nan)
        good = np.isfinite(row)
        total += np.where(good, row, 0.0)
        count += good
    out = np.where(count >= 5, total / (count + 3), 0.0)
    return pd.DataFrame(out, close.index, close.columns)


def market_is(index: pd.Series, kind: float) -> pd.Series:
    """True on days of one kind of market: 0 any, 1 calm, 2 jumpy (20-session swings in the
    lowest or highest third of the last three years), 3 above the 100-session average, 4 below."""
    which = int(kind)
    if which in (1, 2):
        swings = index.pct_change(fill_method=None).rolling(20).std()
        place = swings.rolling(750, min_periods=250).rank(pct=True)
        return place <= 1 / 3 if which == 1 else place >= 2 / 3
    average = index.rolling(100, min_periods=100).mean()
    if which == 3:
        return index > average
    if which == 4:
        return index < average
    return pd.Series(True, index.index)


def _only(strength: pd.DataFrame, p: Panels, a: Params) -> pd.DataFrame:
    return strength.where(market_is(p.index, a["market"]), 0.0)


def _gap(p: Panels, window: int, a: Params) -> pd.DataFrame:
    away = (p.close / p.close.rolling(window, min_periods=window).mean() - 1) * 100
    return away.where(away.abs() >= a["gap_pct"], 0.0) * (1 if a["follow"] else -1)


def average_gap(p: Panels, a: Params) -> pd.DataFrame:
    """A stock at least `gap_pct` percent away from its `window`-session average."""
    return _only(_gap(p, int(a["window"]), a), p, a)


def average_cross(p: Panels, a: Params) -> pd.DataFrame:
    """The fast average crosses the slow one after at least 10 sessions on the other side."""
    fast, slow = int(a["fast"]), int(a["slow"])
    gap = (
        p.close.rolling(fast, min_periods=fast).mean()
        - p.close.rolling(slow, min_periods=slow).mean()
    )
    above: pd.DataFrame = (gap > 0).astype(float).where(gap.notna())
    before = above.shift(1).rolling(10, min_periods=10).sum()
    rose, fell = (above == 1) & (before == 0), (above == 0) & (before == 10)
    turn = rose.astype(float) - fell.astype(float)
    trend = p.close.pct_change(63, fill_method=None).abs().fillna(0.0)
    return _only(turn * (1 + trend) * (1 if a["follow"] else -1), p, a)


def season_picks(p: Panels, a: Params) -> pd.DataFrame:
    """The best and worst stocks at this time of year in earlier years."""
    past = season(p.close.ffill(limit=5), int(a["days"]))
    return _only(_extremes(_ranks(past.where(past != 0)), a["share"]).fillna(0.0), p, a)


def unpredictable(p: Panels, a: Params) -> pd.DataFrame:
    """The stocks that swing the most, when far from their 5-session average."""
    swings = p.close.pct_change(fill_method=None).rolling(60, min_periods=60).std()
    wild = swings.rank(axis=1, pct=True) > 1 - a["share"]
    return _only(_gap(p, 5, a).where(wild, 0.0), p, a)


FAMILIES: dict[str, Family] = {
    "average_gap": average_gap,
    "average_cross": average_cross,
    "season": season_picks,
    "unpredictable": unpredictable,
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
