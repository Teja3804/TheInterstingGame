"""New strategy families and cross-sectional features on hand-built SYNTHETIC series."""

from __future__ import annotations

import datetime as dt
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from app.core import families
from app.core.features import _pct_rank, add_features


def days(n: int) -> list[dt.date]:
    return [d.date() for d in pd.bdate_range("2024-01-01", periods=n)]


def test_pct_rank_by_row() -> None:
    frame = pd.DataFrame(
        {"a": [1.0, 5.0, np.nan], "b": [2.0, 1.0, 3.0], "c": [3.0, np.nan, np.nan]}
    )
    ranks = _pct_rank(frame)
    assert ranks.loc[0].tolist() == [0.0, 0.5, 1.0]
    assert ranks.loc[1, "a"] == 1.0 and ranks.loc[1, "b"] == 0.0
    assert ranks.loc[2, "b"] == 1.0 and np.isnan(ranks.loc[2, "a"])  # lone value -> 1


def test_features_returns_ranks_sector_ranks_and_rs() -> None:
    idx = days(4)
    frames = {
        "A": pd.DataFrame({"close": [100.0, 110.0, 121.0, 133.1]}, index=idx),  # +10% a day
        "B": pd.DataFrame({"close": [100.0, 100.0, 100.0, 100.0]}, index=idx),
        "C": pd.DataFrame({"close": [100.0, 90.0, 81.0, 72.9]}, index=idx),  # -10% a day
    }
    nifty = pd.Series([1000.0, 1010.0, 1020.1, 1030.301], index=idx)  # +1% a day
    out = add_features(frames, {"A": "Tech", "B": "Tech", "C": "Banks"}, nifty, lookbacks=(1,))
    assert out["A"]["ret_1"].iloc[1] == pytest.approx(0.10)
    assert out["A"]["rank_1"].iloc[1] == 1.0 and out["C"]["rank_1"].iloc[1] == 0.0
    assert out["B"]["rank_1"].iloc[1] == 0.5
    # Tech average +5% beats Banks -10%.
    assert out["A"]["sector_rank_1"].iloc[1] == 1.0 and out["C"]["sector_rank_1"].iloc[1] == 0.0
    assert out["A"]["rs_1"].iloc[1] == pytest.approx(9.0)  # 10% - 1% = 9 points
    assert np.isnan(out["A"]["ret_1"].iloc[0])
    assert "ret_1" not in frames["A"]  # inputs untouched


def test_features_have_no_look_ahead() -> None:
    idx = days(30)
    rng = np.random.default_rng(1)
    frames = {
        s: pd.DataFrame({"close": 100 * np.exp(np.cumsum(rng.normal(0, 0.02, 30)))}, index=idx)
        for s in "ABC"
    }
    full = add_features(frames, {"A": "x", "B": "y", "C": "x"}, None, lookbacks=(5,))
    cut = add_features(
        {s: f.iloc[:20] for s, f in frames.items()},
        {"A": "x", "B": "y", "C": "x"},
        None,
        lookbacks=(5,),
    )
    for s in "ABC":
        pd.testing.assert_series_equal(
            full[s]["rank_5"].iloc[:20], cut[s]["rank_5"], check_names=False
        )
        pd.testing.assert_series_equal(
            full[s]["sector_rank_5"].iloc[:20], cut[s]["sector_rank_5"], check_names=False
        )


def uptrend_with_dip(n: int = 260, dip_at: int = 240) -> pd.Series:
    close = pd.Series(100 + 0.2 * np.arange(n), index=days(n), dtype=float)
    close.iloc[dip_at] = close.iloc[dip_at - 1] - 6.0  # one sharp drop, still above SMA 200
    return close


def test_bollinger_reversion_enters_on_dip_and_exits_at_middle() -> None:
    close = uptrend_with_dip()
    entries, exits = families.bollinger_reversion(close, 20, 2.0)
    assert bool(entries.iloc[240]) and entries.sum() == 1
    assert not exits.iloc[240] and exits.iloc[245:].any()
    assert not entries.iloc[:200].any()  # no SMA 200 yet


def test_rsi_reversion_levels() -> None:
    close = uptrend_with_dip()
    entries, exits = families.rsi_reversion(close, 2, 10.0, 70.0)
    assert bool(entries.iloc[240])
    assert bool(exits.iloc[239])  # steady rise: RSI(2) at 100


def test_volume_breakout_needs_the_surge() -> None:
    n = 40
    idx = days(n)
    high = pd.Series(10.0, index=idx)
    low = pd.Series(9.0, index=idx)
    close = pd.Series(9.5, index=idx)
    volume = pd.Series(1000.0, index=idx)
    close.iloc[30], high.iloc[30] = 11.0, 11.0
    close.iloc[35], high.iloc[35], volume.iloc[35] = 12.0, 12.0, 3000.0
    entries, exits = families.volume_breakout(high, low, close, volume, 20, 10, 2.0)
    assert not entries.iloc[30]  # breakout on normal volume
    assert bool(entries.iloc[35])  # breakout on 3x volume
    close.iloc[38] = 8.0
    _, exits = families.volume_breakout(high, low, close, volume, 20, 10, 2.0)
    assert bool(exits.iloc[38])


def test_near_high_and_exit() -> None:
    n = 300
    close = pd.Series(100 + 0.1 * np.arange(n), index=days(n), dtype=float)
    high = close + 0.5
    entries, exits = families.near_high(high, close, 2.0, 20)
    assert not entries.iloc[:250].any() and bool(entries.iloc[260])
    close.iloc[280] = 80.0
    _, exits = families.near_high(close + 0.5, close, 2.0, 20)
    assert bool(exits.iloc[280])


def test_volatility_squeeze_breakout() -> None:
    n = 200
    rng = np.random.default_rng(3)
    noise = np.r_[rng.normal(0, 2.0, 150), rng.normal(0, 0.05, 40), np.zeros(10)]
    close = pd.Series(100 + noise, index=days(n))
    close.iloc[192] = close.iloc[191] + 3.0  # break out of the quiet spell
    entries, exits = families.volatility_squeeze(close, 20, 100, 0.2)
    assert bool(entries.iloc[192]) and not entries.iloc[160:192].any()


def test_cross_sectional_families_read_feature_columns() -> None:
    idx = days(60)
    frame = pd.DataFrame(
        {
            "close": 100 + np.arange(60, dtype=float),
            "rs_20": np.r_[np.zeros(55), [3.0, 6.0, 8.0, 1.0, -2.0]],
            "rank_20": np.r_[np.full(55, 0.5), [0.9, 0.95, 0.3, 0.1, 0.9]],
            "sector_rank_20": np.r_[np.full(55, 0.2), [0.9, 0.9, 0.4, 0.2, 0.9]],
            "ret_20": np.r_[np.full(55, 0.01), [0.02, -0.01, 0.02, 0.02, 0.02]],
        },
        index=idx,
    )
    e, x = families.relative_strength(frame, 20, 5.0, 0.0)
    assert e.tolist()[-5:] == [False, True, True, False, False] and bool(x.iloc[-1])
    e, x = families.momentum_rank(frame, 20, 0.8, 0.4)
    assert e.tolist()[-5:] == [True, True, False, False, True] and bool(x.iloc[-3])
    e, x = families.sector_rotation(frame, 20, 0.3, 0.5)
    assert e.tolist()[-5:] == [True, False, False, False, True] and bool(x.iloc[-2])


def test_nr_breakout() -> None:
    n = 40
    idx = days(n)
    close = pd.Series(100 + 0.1 * np.arange(n), index=idx)
    high, low = close + 1.0, close - 1.0
    high.iloc[30], low.iloc[30] = close.iloc[30] + 0.2, close.iloc[30] - 0.2  # narrowest of 7
    close.iloc[31] = high.iloc[30] + 0.5
    high.iloc[31] = close.iloc[31] + 0.1
    entries, _ = families.nr_breakout(high, low, close, 7, 20)
    assert bool(entries.iloc[31]) and entries.sum() == 1


def test_capitulation_reversal_needs_fall_and_volume() -> None:
    n = 30
    idx = days(n)
    close = pd.Series(100.0, index=idx)
    atr = pd.Series(2.0, index=idx)
    volume = pd.Series(1000.0, index=idx)
    close.iloc[25] = 96.0  # fell 2 ATR on normal volume
    close.iloc[27], volume.iloc[27] = 92.0, 2500.0  # fell 4 ATR on 2.5x volume
    entries, exits = families.capitulation_reversal(close, atr, volume, 1.5, 2.0)
    assert not entries.iloc[25] and bool(entries.iloc[27]) and not exits.any()


def test_sector_laggard_and_peer_returns() -> None:
    idx = days(3)
    frames = {
        s: pd.DataFrame({"close": c}, index=idx)
        for s, c in {
            "A": [100.0, 90.0, 99.0],
            "B": [100.0, 110.0, 110.0],
            "C": [100.0, 106.0, 108.0],
            "D": [100.0, 100.0, 100.0],
        }.items()
    }
    out = add_features(frames, {"A": "x", "B": "x", "C": "x", "D": "y"}, None, lookbacks=(1,))
    assert out["A"]["peer_ret_1"].iloc[1] == pytest.approx(0.08)  # B +10%, C +6%
    assert np.isnan(out["D"]["peer_ret_1"].iloc[1])  # no peers
    entries, exits = families.sector_laggard(out["A"], 1, 5.0)
    assert bool(entries.iloc[1])  # -10% vs peers +8% = -18 points
    assert bool(exits.iloc[2])  # +10% vs peers (0%, +1.9%): caught up


def test_turn_of_month_first_session_near_month_end() -> None:
    idx = [d.date() for d in pd.bdate_range("2024-01-22", "2024-02-12")]
    close = pd.Series(1.0, index=idx)
    entries, exits = families.turn_of_month(close, 4)
    assert [d for d, e in entries.items() if e] == [dt.date(2024, 1, 29)]  # 2 days before the 31st
    assert bool(exits.loc[dt.date(2024, 2, 5)]) and not exits.loc[dt.date(2024, 2, 1)]


def test_gap_continuation() -> None:
    idx = days(5)
    close = pd.Series([100.0, 100.0, 103.0, 99.0, 100.0], index=idx)
    open_ = pd.Series([100.0, 100.0, 102.5, 102.0, 100.0], index=idx)
    atr = pd.Series(2.0, index=idx)
    entries, _ = families.gap_continuation(open_, close, atr, 1.0)
    assert entries.tolist() == [False, False, True, False, False]  # day 4 gapped but did not hold


def test_wide_features_rank_across_the_research_list_and_keep_filters() -> None:
    from app.services.research import MarketResearch, SymbolResearch, feature_frames

    idx = days(60)

    def item(growth: float) -> SymbolResearch:
        close = pd.Series([100.0 * (1 + growth) ** i for i in range(60)], index=idx)
        frame = pd.DataFrame({"open": close, "high": close, "low": close, "close": close})
        data = SimpleNamespace(frame=frame.assign(volume=1000.0))
        return SymbolResearch(data, "Tech", None, False, frame, pd.DataFrame(), pd.DataFrame())  # type: ignore[arg-type]

    bench = SimpleNamespace(adjusted=pd.DataFrame())
    market = MarketResearch("IN", None, None, None, bench, pd.DataFrame())  # type: ignore[arg-type]
    market.symbols = {"A": item(0.001), "B": item(0.002)}
    narrow = feature_frames(market)
    assert narrow["B"]["rank_20"].iloc[-1] == 1.0  # best of two

    market.wide = {"C": item(0.004), "D": item(0.003)}
    wide = feature_frames(market, wide=True, keep=market.symbols)
    assert set(wide) == {"A", "B"}  # only the account's own stocks come back
    assert wide["B"]["rank_20"].iloc[-1] < narrow["B"]["rank_20"].iloc[-1]  # ranked among four
    assert set(feature_frames(market, wide=True)) == {"A", "B", "C", "D"}
