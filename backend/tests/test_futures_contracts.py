"""The backtest on real past contracts: sizes, costs, dead stocks, and no way for new data to
change old trades."""

from __future__ import annotations

import datetime as dt
from dataclasses import replace
from typing import Any

import numpy as np
import pandas as pd
import pytest

from app.core import futures
from app.core.futures import LONG, Costs, Order, Params, Play, Quote
from app.core.futures_backtest import run
from app.core.futures_contracts import BASE_BPS, Contracts, build, contract_lots, usual_margin
from app.core.futures_strategies import Panels

DAYS = [d.date() for d in pd.bdate_range("2024-01-01", periods=90)]
ENDS = [dt.date(2024, 1, 25), dt.date(2024, 2, 29), dt.date(2024, 3, 28), dt.date(2024, 4, 25)]
ENDS += [dt.date(2024, 5, 30), dt.date(2024, 6, 27)]
NAMES = [f"S{n}" for n in range(8)]


def table(days: list[dt.date] = DAYS, stated: bool = False) -> pd.DataFrame:
    """Every stock in three contracts; the size is only visible through the turnover."""
    rows = []
    for s, name in enumerate(NAMES):
        rng = np.random.default_rng(s)
        price = 100 * (s + 1) * np.cumprod(1 + rng.normal(0, 0.02, len(DAYS)))
        for t, day in enumerate(days):
            open_ends = [e for e in ENDS if e >= day][:3]
            for i, end in enumerate(open_ends):
                c = float(price[t]) * (1 + 0.005 * i)
                n = [2000, 60, 0][i]
                h, low = c * 1.01, c * 0.99
                rows.append(
                    {"sym": name, "exp": pd.Timestamp(end), "d": pd.Timestamp(day), "i": i}
                    | {"o": c, "h": h, "l": low, "c": c, "s": c, "n": n, "oi": 1e6, "u": c}
                    | {"val": n * 50 * (h + low + c) / 3 / 1e5, "lot": 50 if stated else np.nan}
                )
    return pd.DataFrame(rows)


def contracts(fut: pd.DataFrame, days: list[dt.date] = DAYS) -> Contracts:
    index = pd.DatetimeIndex(days)
    flat = pd.DataFrame(1.0, index, NAMES)
    return build(fut, days, NAMES, flat, 0.02 * flat, 0.02 * flat)


def test_the_contract_size_is_read_from_the_turnover() -> None:
    lots = contract_lots(table())
    assert set(lots.dropna()) == {50.0}
    assert contract_lots(table(stated=True)).eq(50).all()


def test_margin_follows_volatility_and_costs_follow_liquidity() -> None:
    low, high = usual_margin(np.array([0.01, 0.04]))
    assert low == pytest.approx(17.65) and high == pytest.approx(36.6)
    book = contracts(table())
    busy, quiet = (book.slippage_bps(30, 0, k, 5000.0 * 50) for k in (0, 1))
    assert BASE_BPS < busy < quiet
    assert quiet - BASE_BPS == pytest.approx((busy - BASE_BPS) * (2000 / 60) ** 0.5, rel=0.05)


def test_a_new_trade_takes_the_nearest_contract_and_a_held_one_stays() -> None:
    book = contracts(table())
    far, near = DAYS.index(dt.date(2024, 1, 10)), DAYS.index(dt.date(2024, 1, 18))
    assert book.expiry_for(far, 0) == "2024-01-25" and book.expiry_for(near, 0) == "2024-02-29"
    held = book.quote(near, 0, dt.date(2024, 1, 25).toordinal())
    fresh = book.quote(near, 0, None)
    assert held is not None and fresh is not None and held.close < fresh.close
    # The exchange moved the expiry by a day: still the same contract.
    assert book.pick(near, 0, dt.date(2024, 1, 24).toordinal()) == 0
    assert book.pick(near, 0, dt.date(2023, 12, 28).toordinal()) is None
    idle = book.quote(far, 0, dt.date(2024, 3, 28).toordinal())
    assert idle is not None and not idle.traded


def test_costs_and_margin_at_the_open_know_nothing_of_that_day() -> None:
    fut = table()
    calm = contracts(fut)
    today = pd.Timestamp(DAYS[30])
    wild = fut.copy()
    wild.loc[wild["d"] == today, ["n", "val"]] *= 50
    swing = pd.DataFrame(0.02, pd.DatetimeIndex(DAYS), NAMES)
    swing.loc[today:] = 0.2
    flat = pd.DataFrame(1.0, pd.DatetimeIndex(DAYS), NAMES)
    jumpy = build(wild, DAYS, NAMES, flat, 0.02 * flat, swing)
    a, b, later = calm.quote(30, 0, None), jumpy.quote(30, 0, None), jumpy.quote(31, 0, None)
    assert a is not None and b is not None and later is not None
    assert a.slippage_bps == pytest.approx(b.slippage_bps) and a.margin_pct == b.margin_pct
    assert later.margin_pct > b.margin_pct


def params(**k: Any) -> Params:
    plain = Costs(0, 0, 0, 0, 0, 0, 0, 5, 0, first_lot=0, extra_lot=0)
    base = dict(capital=1e6, margin_cap=4e5, notional_cap=1.5e6, max_positions=6, max_per_side=3)
    base |= {"max_per_sector": 9, "month_loss_limit": 1e9, "total_loss_limit": 1e9, "costs": plain}
    return Params(**(base | k))


def replay(days: list[dt.date]) -> list[tuple[Any, ...]]:
    fut = table(days)
    near = fut[fut["i"] == 0].pivot(index="d", columns="sym", values="c")
    near.index = pd.Index(days)
    strength = pd.DataFrame(0.0, near.index, NAMES)
    for t in range(len(days)):
        strength.iloc[t, t % 8], strength.iloc[t, (t + 3) % 8] = 0.02, -0.02
    panels = Panels(near, near, near, near, near, 0.02 * near, near["S0"], {})
    play = Play("p", "p", 3.0, None, 9)
    _, fills = run(params(), panels, [(play, strength)], contracts=contracts(fut, days))
    return [(f.date, f.symbol, f.action, f.lots, f.shares, f.price, f.contract) for f in fills]


def test_new_data_never_changes_an_earlier_trade() -> None:
    """The old test sized every past trade with today's contracts, so its past kept changing."""
    whole, cut = replay(DAYS), DAYS[55]
    before = [f for f in replay(DAYS[:56]) if f[0] <= cut.isoformat()]
    assert len(before) > 10
    assert before == [f for f in whole if f[0] <= cut.isoformat()]
    held: dict[str, str] = {}
    for day, symbol, action, *_, contract in whole:
        if action == "open":
            held[symbol] = contract
        else:
            assert contract == held.pop(symbol) and day <= contract


def quote(price: float = 100.0, **k: Any) -> Quote:
    return Quote(price, price, price, price, 2.0, 50, 20, **k)


def order(symbol: str = "A", lots: int = 1) -> Order:
    return Order(symbol, "open", LONG, lots, 50, 6.0, None, 20, "p", "", "2024-02-29")


def session(state: futures.State, day: int, quotes: dict[str, Quote], p: Params) -> Any:
    return futures.step(p, state, DAYS[day], quotes, [])


def test_a_stock_that_left_futures_does_not_block_its_place_for_ever() -> None:
    p, state = params(), futures.new_state(params())
    state.pending = [order()]
    session(state, 0, {"A": quote()}, p)
    assert "A" in state.positions
    for day in (1, 2):
        assert not session(state, day, {}, p).fills and "A" in state.positions
    fill = session(state, 3, {}, p).fills[0]
    assert fill.reason == futures.GONE and not state.positions
    assert fill.price == pytest.approx(100 * (1 - 0.0005))


def test_nothing_fills_when_nobody_trades() -> None:
    p, state = params(), futures.new_state(params())
    state.pending = [order()]
    assert not session(state, 0, {"A": quote(traded=False)}, p).fills
    state.pending = [order()]
    session(state, 1, {"A": quote()}, p)
    # Below the stop on a day without trades: valued there, closed when it trades again.
    assert not session(state, 2, {"A": quote(80, traded=False)}, p).fills
    assert state.positions["A"].mark == 80
    assert session(state, 3, {"A": quote(80)}, p).fills[0].reason == "stop (gap)"


def test_the_contract_limit_holds_at_the_open_and_costs_are_per_contract() -> None:
    p = params(notional_cap=9_000)
    state = futures.new_state(p)
    state.pending = [order("A"), order("B")]
    out = session(state, 0, {"A": quote(slippage_bps=20), "B": quote()}, p)
    assert [f.symbol for f in out.fills] == ["A"] and out.fills[0].price == pytest.approx(100.2)
    assert ("B: order dropped", "contracts would exceed the limit") in out.notes


def test_the_contract_limit_counts_what_held_contracts_are_worth_at_the_open() -> None:
    p = params(notional_cap=10_500)
    state = futures.new_state(p)
    state.pending = [order("A")]
    session(state, 0, {"A": quote()}, p)
    state.pending = [order("B")]  # 5,000 held + 5,000 new fits, but A opens 20% higher
    out = session(state, 1, {"A": quote(120), "B": quote()}, p)
    assert not out.fills and ("B: order dropped", "contracts would exceed the limit") in out.notes


def test_a_contract_nobody_trades_waits_and_is_settled_on_its_last_day() -> None:
    p, state = params(), futures.new_state(params())
    first = order()
    first.contract = DAYS[4].isoformat()
    state.pending = [first]
    session(state, 0, {"A": quote()}, p)
    gone = {"A": futures.EXPIRING}
    futures.step(p, state, DAYS[2], {"A": quote()}, [], leave=gone)
    assert not session(state, 3, {"A": quote(90, traded=False)}, p).fills  # no trade, no exit
    fill = session(state, 4, {"A": quote(88, traded=False)}, p).fills[0]
    assert fill.price == 88 and fill.reason == futures.EXPIRING  # the exchange settles: no slippage
    # Without any price on the last day it ends at the last known one, not three sessions later.
    state = futures.new_state(p)
    state.pending = [replace(first)]
    session(state, 0, {"A": quote()}, p)
    assert session(state, 4, {}, p).fills[0].reason == futures.ENDED


def test_a_closed_trade_says_how_far_it_went_both_ways() -> None:
    p, state = params(), futures.new_state(params())
    state.pending = [order()]
    session(state, 0, {"A": Quote(100, 104, 97, 103, 2.0, 50, 20, slippage_bps=0)}, p)
    futures.step(p, state, DAYS[1], {"A": quote(108, slippage_bps=0)}, [], leave={"A": "x"})
    fill = session(state, 2, {"A": quote(106, slippage_bps=0)}, p).fills[0]
    assert (fill.best_pct, fill.worst_pct, fill.made_pct) == (8, -3, 6)


def test_the_sector_limit_holds_in_the_test_too() -> None:
    fut = table()
    near = fut[fut["i"] == 0].pivot(index="d", columns="sym", values="c")
    near.index = pd.Index(DAYS)
    strength = pd.DataFrame(0.02, near.index, NAMES)
    play = Play("p", "p", 9.0, None, 9)
    for sectors, most in (({}, 3), (dict.fromkeys(NAMES, "bank"), 2)):
        panels = Panels(near, near, near, near, near, 0.02 * near, near["S0"], sectors)
        limits = params(max_per_sector=2)
        points, _ = run(limits, panels, [(play, strength)], contracts=contracts(fut))
        assert max(p.longs for p in points) == most
