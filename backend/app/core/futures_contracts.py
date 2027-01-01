"""The real contracts of the past: price, size and margin of every stock future on every session.

The backtest used to trade one continuous price per stock at today's contract sizes. The account
trades one real contract with that day's size, so the test now does the same. NSE's older files do
not state the contract size, but traded value / contracts / price gives it: checked against the
files that do state it, the two agree within about 0.3%. Pure."""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.core.futures import BASE_BPS, Quote

Array = np.ndarray
ROOM_DAYS = (
    9  # calendar days a contract must have left for a new trade. The nearest contract is the
)
# most traded, so it costs least; next month's was used too early before (BACKTEST: -0.25 a month)
LEAVE_DAYS = 2  # a trade closes when its contract has this many sessions left
MARGIN_FLOOR, MARGIN_BASE, MARGIN_SLOPE = 17.65, 9.4, 6.8


def contract_lots(fut: pd.DataFrame, factor: pd.DataFrame | None = None) -> pd.Series:
    """Shares per contract for every row: the stated size, or the one the turnover implies. `factor`:
    the split factors by day and stock, so a size seen before a split still counts after it."""
    middle = (fut["h"] + fut["l"] + fut["c"]) / 3
    seen = np.where((fut["n"] >= 5) & (fut["h"] > 0), fut["val"] * 1e5 / fut["n"] / middle, np.nan)
    frame = pd.DataFrame({"sym": fut["sym"], "exp": fut["exp"], "d": fut["d"], "seen": seen})
    # The size of a contract changes only with a split or a new rule, so nearby days agree.
    # Past and same-day values only.
    frame = frame.sort_values(["sym", "exp", "d"])
    scale = pd.Series(1.0, frame.index)
    if factor is not None:
        grown = factor.fillna(1.0).cumprod().stack()
        at = pd.MultiIndex.from_arrays([frame["d"], frame["sym"]])
        scale = pd.Series(grown.reindex(at).to_numpy(float), frame.index).fillna(1.0)
        frame["seen"] *= scale
    usual = frame.groupby(["sym", "exp"])["seen"].transform(
        lambda x: x.rolling(5, min_periods=1).median().ffill()
    )
    other = frame.assign(u=usual).groupby(["sym", "d"])["u"].transform("median")
    lots = (usual.fillna(other) / scale).round().reindex(fut.index)
    stated = fut["lot"].where(fut["lot"] > 0)
    out: pd.Series = stated.fillna(lots)
    return out


def usual_margin(volatility: Array) -> Array:
    """Margin rate in percent from a stock's daily volatility, where NSE's margin files have none: the
    pattern of the 197 rates read on 21 Dec 2026 (rank correlation 0.74)."""
    out: Array = np.maximum(MARGIN_FLOOR, MARGIN_BASE + MARGIN_SLOPE * 100 * volatility)
    return out


@dataclass
class Contracts:
    """days x symbols x the three nearest contracts."""

    days: list[dt.date]
    symbols: list[str]
    price: Array  # days x symbols x 3 x (open, high, low, close)
    traded: Array
    lot: Array
    expiry: Array  # as proleptic day numbers, 0 = none
    turnover: Array  # usual traded value a day of that place in the queue, INR
    factor: Array  # split factor of the morning
    atr_pct: Array
    volatility: Array
    margin_pct: Array
    room_days: int = ROOM_DAYS
    margin_known: Array | None = None  # where the rate is NSE's own, not the estimate
    settlement: Array | None = None  # days x symbols x 3; on the last day the share's close

    def sessions_left(self, i: int, end: dt.date) -> int:
        """Sessions after day `i` up to `end`; weekdays stand in for days not reached yet."""
        known = sum(d <= end for d in self.days[i + 1 : i + 60])
        if self.days[-1] >= end:
            return known
        return known + int(np.busday_count(self.days[-1], end))

    def pick(self, i: int, j: int, wanted: int | None) -> int | None:
        """Which of the three: the contract held, or the one a new trade would use."""
        expiries = self.expiry[i, j]
        if wanted is None:
            room = self.days[i].toordinal() + self.room_days
            fits = np.nonzero(expiries >= room)[0]
            return int(fits[0]) if len(fits) else None
        same = np.nonzero(expiries == wanted)[0]
        if len(same):
            return int(same[0])
        # NSE moved the expiry by a day or two for a holiday.
        month = dt.date.fromordinal(wanted).strftime("%Y-%m")
        for k, e in enumerate(expiries):
            if e and dt.date.fromordinal(int(e)).strftime("%Y-%m") == month:
                return k
        return None

    def expiry_for(self, i: int, j: int) -> str:
        """The contract a trade ordered this evening would use; empty when there is none."""
        k = self.pick(i, j, None)
        return "" if k is None else dt.date.fromordinal(int(self.expiry[i, j, k])).isoformat()

    def settled(self, i: int, j: int, wanted: int) -> float:
        """The day's last price of one contract, NaN when there is none."""
        k = self.pick(i, j, wanted)
        return float("nan") if k is None else float(self.price[i, j, k, 3])

    def quote(self, i: int, j: int, held: int | None) -> Quote | None:
        """The day's prices of the contract held, or of the one a new trade would use."""
        k = self.pick(i, j, held)
        if k is None:
            return None
        o, h, low, c = (float(v) for v in self.price[i, j, k])
        known = max(i - 1, 0)  # sizes of cost and margin at the open: only what was known then
        lot = float(self.lot[i, j, k])
        if not (np.isfinite(o + h + low + c) and c > 0 and lot > 0):
            return None
        return Quote(
            o,
            h,
            low,
            c,
            float(self.atr_pct[i, j]) * c,
            lot,
            float(self.margin_pct[known, j]),
            traded=bool(self.traded[i, j, k]),
            slippage_bps=self.slippage_bps(i, j, k, o * lot),
        )

    def usual_costs(self, value: float) -> pd.DataFrame:
        """Cost of one trade of `value` as a share of its price, in the stock's busiest contract."""
        busiest = np.maximum(self.turnover[:, :, 0], self.turnover[:, :, 1]).clip(1e5)
        swing = np.nan_to_num(self.volatility, nan=0.03)
        paid = BASE_BPS / 1e4 + swing * np.sqrt(value / busiest)
        index = pd.DatetimeIndex(self.days)
        return pd.DataFrame(paid.clip(max=0.03), index, self.symbols)

    def slippage_bps(self, i: int, j: int, k: int, value: float) -> float:
        """Half the usual spread plus the price impact of the order: the stock's daily swing times
        the square root of the order's share of a day's trading. Both as known the evening before."""
        i = max(i - 1, 0)
        daily = max(float(self.turnover[i, j, k]), 1e5)
        swing = float(self.volatility[i, j])
        if not np.isfinite(swing):
            swing = 0.03
        return float(BASE_BPS + 1e4 * swing * (value / daily) ** 0.5)


def build(
    fut: pd.DataFrame,
    days: Sequence[dt.date],
    symbols: Sequence[str],
    factor: pd.DataFrame,
    atr_pct: pd.DataFrame,
    volatility: pd.DataFrame,
    margin_pct: pd.DataFrame | None = None,
) -> Contracts:
    """`fut` is NSE's table of futures (renamed symbols, `d` as dates); `margin_pct` its real margins."""
    f = fut.copy()
    f["lot"] = contract_lots(f, factor)
    where = {d: i for i, d in enumerate(days)}
    column = {s: j for j, s in enumerate(symbols)}
    f["r"], f["q"] = f["d"].dt.date.map(where), f["sym"].map(column)
    f = f[f["r"].notna() & f["q"].notna() & f["exp"].notna() & (f["i"] < 3)]
    # `i` can repeat after a renaming; number the contracts again.
    f = f.drop_duplicates(["sym", "d", "exp"]).sort_values(["sym", "d", "exp"])
    f["k"] = f.groupby(["sym", "d"]).cumcount()
    f = f[f["k"] < 3]
    r, q, k = (f[c].to_numpy(int) for c in ("r", "q", "k"))
    shape = (len(days), len(symbols), 3)
    traded = np.zeros(shape, bool)
    is_traded = ((f["n"] > 0) & (f["o"] > 0) & (f["c"] > 0)).to_numpy()
    traded[r, q, k] = is_traded
    price = np.full((*shape, 4), np.nan)
    for m, name in enumerate(("o", "h", "l", "c")):
        price[r, q, k, m] = np.where(is_traded, f[name], f["s"])
    settlement = np.full(shape, np.nan)
    settlement[r, q, k] = f["s"]
    lot, value = np.zeros(shape), np.zeros(shape)
    lot[r, q, k], value[r, q, k] = f["lot"].fillna(0), f["val"].fillna(0) * 1e5
    expiry = np.zeros(shape, int)
    expiry[r, q, k] = [x.toordinal() for x in f["exp"]]
    turnover = np.stack(
        [pd.DataFrame(value[:, :, n]).rolling(10, min_periods=1).median() for n in range(3)], axis=2
    )

    def panel(frame: pd.DataFrame) -> Array:
        return frame.reindex(columns=pd.Index(symbols)).to_numpy(float)

    swing = panel(volatility)
    margin = usual_margin(np.nan_to_num(swing, nan=0.03))
    known = np.zeros(margin.shape, bool)
    if margin_pct is not None:
        real = panel(margin_pct)
        known = np.isfinite(real)
        margin = np.where(known, real, margin)
    return Contracts(
        list(days),
        list(symbols),
        price,
        traded,
        lot,
        expiry,
        turnover,
        panel(factor.fillna(1.0)),
        panel(atr_pct),
        swing,
        margin,
        margin_known=known,
        settlement=settlement,
    )
