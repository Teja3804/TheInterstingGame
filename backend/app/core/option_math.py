"""Option arithmetic: Black's formula on the future, implied volatility, NSE's margin scan and the
estimated cost of a trade. Pure functions on single numbers."""

from __future__ import annotations

import math
from dataclasses import dataclass

RATE = 0.065  # a year; only discounts a premium by about half a percent
TICK = 0.05  # the smallest step of an option price
# NSE's margin scan (SPAN): 16 cases of price and volatility, plus an exposure margin on stocks.
VOLATILITY_STEP = 0.10
FAR_SHARE = 0.35  # share counted of a move twice as large as the scan
EXPOSURE = 0.035
SMALLEST_SCAN = 0.142


def _normal(x: float) -> float:
    return 0.5 * math.erfc(-x / math.sqrt(2))


def value(future: float, strike: float, years: float, volatility: float, call: bool) -> float:
    spread = max(volatility * math.sqrt(max(years, 1e-6)), 1e-9)
    d1 = math.log(future / strike) / spread + spread / 2
    w = 1 if call else -1
    raw = future * _normal(w * d1) - strike * _normal(w * (d1 - spread))
    return math.exp(-RATE * years) * w * raw


def implied(price: float, future: float, strike: float, years: float, call: bool) -> float | None:
    """The volatility that explains a price; None when none between 5% and 240% does."""
    low, high = 0.03, 2.5
    for _ in range(40):
        middle = (low + high) / 2
        if value(future, strike, years, middle, call) < price:
            low = middle
        else:
            high = middle
    found = (low + high) / 2
    return found if 0.05 < found < 2.4 else None


def margin_of_sale(
    future: float,
    strike: float,
    years: float,
    volatility: float,
    premium: float,
    call: bool,
    rate_pct: float,
) -> float:
    """Margin for one sold option, per share: the worst of NSE's cases plus the exposure margin.
    `rate_pct` is the stock future's margin rate."""
    scan = max(rate_pct / 100 - EXPOSURE, SMALLEST_SCAN)

    def loss(move: float, step: float) -> float:
        moved = value(
            max(future * (1 + move), TICK), strike, years, max(volatility + step, 0.05), call
        )
        return moved - premium

    cases = [
        loss(sign * share * scan, step)
        for sign in (-1, 1)
        for share in (0, 1 / 3, 2 / 3, 1)
        for step in (-VOLATILITY_STEP, VOLATILITY_STEP)
    ]
    cases += [FAR_SHARE * loss(sign * 2 * scan, 0.0) for sign in (-1, 1)]
    return max(max(cases), 0.0) + premium + EXPOSURE * future


# Half the gap between buyers and sellers, as a share of the stock's price, by the contracts traded the day
# before. Measured on NSE's prices from how far calls and puts of one strike stray from the future.
_GAP = ((0.0, 0.0025), (1.0, 0.0012), (2.0, 0.0006), (2.7, 0.00046), (3.3, 0.00039))


def half_gap(contracts: float, future: float, traded: bool = True) -> float:
    """What one fill costs per share against the traded price."""
    x = math.log10(max(contracts, 1.0))
    share = _GAP[-1][1]
    for (x0, y0), (x1, y1) in zip(_GAP, _GAP[1:], strict=False):
        if x <= x1:
            share = y0 + (y1 - y0) * (x - x0) / (x1 - x0)
            break
    return max(share * future * (1.0 if traded else 1.5), TICK)


@dataclass(frozen=True)
class OptionFees:
    """Taxes and fees on the premium, and the broker's fee per order."""

    sell_tax_pct: float
    exchange_pct: float
    stamp_pct: float  # buys only
    gst_pct: float
    per_order: float

    def order(self, premium: float, selling: bool) -> float:
        fee = premium * self.exchange_pct / 100
        tax = premium * (self.sell_tax_pct if selling else self.stamp_pct) / 100
        return tax + (fee + self.per_order) * (1 + self.gst_pct / 100)
