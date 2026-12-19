"""Idle cash held in the index fund (paper engine), on hand-built prices."""

from __future__ import annotations

import dataclasses

from app.core import paper
from app.core.paper import PARK_KEY, PROBATION, ApprovedStrategy, Engine, SessionInput, State
from tests.test_paper import day
from tests.test_paper_multi import NAMES, P, sd

PK = dataclasses.replace(
    P, park_symbol="NIFTYBEES.NS", park_keep_cash_pct=2.0, park_min_trade_pct=3.0
)
A = ApprovedStrategy("a", "Strategy A", PROBATION, priority=0.1)


def ps(
    n: int,
    park: float,
    approved: tuple[ApprovedStrategy, ...] = (),
    entries: dict[str, dict[str, bool]] | None = None,
    prices: dict[str, float] | None = None,
    lo: dict[str, float] | None = None,
) -> SessionInput:
    entries = entries or {}
    prices = prices or {}
    lo = lo or {}
    symbols = {s: sd(prices.get(s, 100.0), lo=lo.get(s), entries=entries.get(s)) for s in NAMES}
    return SessionInput(
        day(n),
        symbols,
        "Bullish",
        None,
        {s: f"sec-{s}" for s in symbols},
        {},
        approved=approved,
        park=sd(park, lo=park * 0.5),  # a deep low never stops the index fund out
    )


def fund(state: State) -> paper.Holding | None:
    return state.holdings.get("NIFTYBEES.NS")


def test_idle_cash_goes_into_the_index_fund_and_stays_through_falls() -> None:
    engine, state = Engine(PK), paper.new_state(PK)
    engine.step(state, ps(0, 250.0))
    order = [o for o in state.pending if o.park]
    assert len(order) == 1 and order[0].side == "buy"
    # 98% of 50 lakh at 250 a share, after the cost buffer (costs are zero here).
    assert order[0].shares == 19_600
    engine.step(state, ps(1, 250.0))
    held = fund(state)
    assert held is not None and held.park and held.strategy == PARK_KEY
    assert held.shares == 19_600 and round(state.cash) == 100_000

    # A 40% fall: no stop, no target, no time limit, no trim and no defensive cut.
    for n in range(2, 30):
        engine.step(state, ps(n, 150.0))
    assert fund(state) is not None and fund(state).shares == 19_600  # type: ignore[union-attr]
    assert not [o for o in state.pending if o.side == "sell"]


def test_the_fund_is_sold_only_as_far_as_a_strategy_buy_needs() -> None:
    engine, state = Engine(PK), paper.new_state(PK)
    engine.step(state, ps(0, 250.0))
    engine.step(state, ps(1, 250.0))
    before = fund(state).shares  # type: ignore[union-attr]

    # Strategy A is approved and signals X: a minimum-size (10%) buy, funded by the fund.
    engine.step(state, ps(2, 250.0, (A,), {"X": {"a": True}}))
    sells = [o for o in state.pending if o.park and o.side == "sell"]
    buys = [o for o in state.pending if o.side == "buy" and not o.park]
    assert [b.symbol for b in buys] == ["X"]
    assert len(sells) == 1
    # Sold the 5 lakh buy's worth (2,000 at 250), so the 2% reserve (1 lakh) stays in cash.
    assert sells[0].shares == 2_000

    engine.step(state, ps(3, 250.0, (A,)))
    assert "X" in state.holdings and state.holdings["X"].strategy == "a"
    assert fund(state).shares == before - sells[0].shares  # type: ignore[union-attr]
    assert round(state.cash) == 100_000  # the reserve, not more


def test_cash_from_a_strategy_exit_goes_back_into_the_fund_once_it_is_worth_it() -> None:
    engine, state = Engine(PK), paper.new_state(PK)
    engine.step(state, ps(0, 250.0))
    engine.step(state, ps(1, 250.0))
    engine.step(state, ps(2, 250.0, (A,), {"X": {"a": True}}))
    engine.step(state, ps(3, 250.0, (A,)))
    assert "X" in state.holdings
    shares_with_x = fund(state).shares  # type: ignore[union-attr]

    # X is stopped out during the session: its cash is idle at the close and goes back in.
    engine.step(state, ps(4, 250.0, (A,), lo={"X": 90.0}))
    assert "X" not in state.holdings
    back = [o for o in state.pending if o.park and o.side == "buy"]
    assert len(back) == 1
    engine.step(state, ps(5, 250.0, (A,)))
    assert fund(state).shares == shares_with_x + back[0].shares  # type: ignore[union-attr]


def test_small_gaps_do_not_trade_and_the_fund_is_outside_the_holding_rules() -> None:
    engine, state = Engine(PK), paper.new_state(PK)
    engine.step(state, ps(0, 250.0))
    engine.step(state, ps(1, 250.0))
    # A 1% dividend-sized move in cash is below the 3% rebalance step: no order.
    state.cash += 50_000
    engine.step(state, ps(2, 250.0))
    assert not [o for o in state.pending if o.park]
    # The fund is about 98% of the account: never trimmed to the 20% holding cap.
    assert not [o for o in state.pending if o.side == "sell"]


def test_without_the_fund_nothing_changes() -> None:
    engine, state = Engine(P), paper.new_state(P)
    engine.step(state, ps(0, 250.0))
    assert not state.pending and fund(state) is None
    # A session with a fund bar but parking off ignores it.
    engine.step(state, ps(1, 250.0))
    assert fund(state) is None and state.cash == P.start_capital
