"""Several approved strategies in the paper engine, on hand-built prices."""

from __future__ import annotations

import dataclasses

from app.core import paper
from app.core.paper import (
    FULL,
    PROBATION,
    SUSPENDED,
    ApprovedStrategy,
    Bar,
    Engine,
    SessionInput,
    SymbolDay,
)
from tests.test_paper import PARAMS, day

P = dataclasses.replace(PARAMS, filler_mode="off", probation_trades=2)
NAMES = ["X", "Y", "Z"]


def sd(
    price: float = 100.0,
    *,
    lo: float | None = None,
    h: float | None = None,
    entries: dict[str, bool] | None = None,
    exits: dict[str, bool] | None = None,
    atr: float = 2.0,
) -> SymbolDay:
    return SymbolDay(
        bar=Bar(price, h if h is not None else price, lo if lo is not None else price, price),
        atr=atr,
        score=60.0,
        rejected=False,
        entries=entries or {},
        exits=exits or {},
    )


def sess(
    n: int, symbols: dict[str, SymbolDay], approved: tuple[ApprovedStrategy, ...] | None
) -> SessionInput:
    return SessionInput(
        day(n), symbols, "Bullish", None, {s: f"sec-{s}" for s in symbols}, {}, approved=approved
    )


A = ApprovedStrategy("a", "Strategy A", PROBATION, priority=0.1)
B = ApprovedStrategy(
    "b",
    "Strategy B",
    PROBATION,
    priority=0.3,
    stop_atr_multiple=1.0,
    target_r_multiple=3.0,
    max_holding_sessions=3,
)


def test_any_approved_strategy_can_buy_and_priority_decides() -> None:
    state = paper.new_state(P)
    engine = Engine(P)
    result = engine.step(
        state,
        sess(
            0,
            {
                "X": sd(entries={"a": True}),
                "Y": sd(entries={"a": True, "b": True}),
                "Z": sd(entries={"c": True}),
            },
            (A, B),
        ),
    )
    orders = {o.symbol: o for o in state.pending}
    assert set(orders) == {"X", "Y"}  # Z's strategy is not approved
    assert orders["X"].strategy == "a" and orders["Y"].strategy == "b"  # B has the higher priority
    assert orders["Y"].stop_atr_multiple == 1.0 and orders["Y"].max_holding_sessions == 3
    assert "probation size" in orders["Y"].reason
    assert any(
        d.title.startswith("Approved strategies: Strategy A, Strategy B") for d in result.decisions
    )
    # Probation: minimum weight (10% of 50 lakh at 100 = 5,000 shares).
    assert orders["X"].shares == 5000


def test_own_stop_target_and_holding_limit_apply() -> None:
    state = paper.new_state(P)
    engine = Engine(P)
    engine.step(state, sess(0, {"Y": sd(entries={"b": True})}, (B,)))
    engine.step(state, sess(1, {"Y": sd(100.0)}, (B,)))  # fills at the open of 100
    holding = state.holdings["Y"]
    assert holding.stop == 98.0 and holding.target == 106.0  # 1 x ATR 2; 3R
    assert holding.strategy == "b" and holding.max_holding_sessions == 3
    for n in (2, 3):
        engine.step(state, sess(n, {"Y": sd(100.0)}, (B,)))
    assert any(o.reason == "time limit" for o in state.pending)  # 3 sessions, not the 21 default


def test_probation_then_full_or_suspended_and_stats() -> None:
    engine = Engine(P)
    for winning, expected in ((True, FULL), (False, SUSPENDED)):
        state = paper.new_state(P)
        decisions = []
        n = 0
        for _ in range(2):  # two round trips for strategy a
            price = 105.0 if winning else 97.0
            for symbols in (
                {"X": sd(entries={"a": True})},
                {"X": sd(100.0)},
                {"X": sd(price, exits={"a": True})},
                {"X": sd(price)},  # the exit fills at this open
            ):
                decisions += engine.step(state, sess(n, symbols, (A,))).decisions
                n += 1
        stats = state.strategy_stats["a"]
        assert (
            stats["closed"] == 2
            and (stats["pnl"] > 0) == winning
            and stats["wins"] == (2 if winning else 0)
        )
        engine.step(
            state, sess(n, {"X": sd(entries={"a": True}), "Y": sd(entries={"a": True})}, (A,))
        )
        assert state.strategy_stage["a"] == expected
        assert any(d.title == f"Strategy A: {expected}" for d in decisions)
        if expected == FULL:
            assert {o.symbol for o in state.pending} == {"X", "Y"}
            assert max(o.shares for o in state.pending) > 5000  # risk-based size, above the minimum
        else:
            assert state.pending == []  # suspended: no new entries


def test_no_approved_strategy_means_no_entries_and_single_mode_unchanged() -> None:
    state = paper.new_state(P)
    result = Engine(P).step(state, sess(0, {"X": sd(entries={"a": True})}, ()))
    assert state.pending == [] and any("none" in d.title for d in result.decisions)
    single = paper.new_state(P)
    Engine(P).step(
        single,
        SessionInput(
            day(0), {"X": sd(entries={"s": True})}, "Bullish", ("s", "test"), {"X": "x"}, {}
        ),
    )
    assert [o.strategy for o in single.pending] == ["s"]


def test_state_with_new_fields_round_trips() -> None:
    state = paper.new_state(P)
    Engine(P).step(state, sess(0, {"X": sd(entries={"b": True})}, (B,)))
    again = paper.State.from_json(state.to_json())
    assert again.pending[0].max_holding_sessions == 3 and again.approved_keys == ["b"]
    old = state.to_json()
    for key in ("strategy_stats", "strategy_stage", "approved_keys"):
        old.pop(key)
    assert paper.State.from_json(old).strategy_stats == {}  # states saved before this change load


# ---------- the paper service's list of approved strategies ----------


def test_approval_book_builtins_lab_dates_and_copies(tmp_path) -> None:  # noqa: ANN001
    import datetime as dt

    import pandas as pd

    from app.api.deps import get_research
    from app.config import get_settings
    from app.core import strategies
    from app.lab.specs import Idea
    from app.services.paper import PaperService

    settings = get_settings()
    strategy = settings.paper.strategy.model_copy(
        update={"lab_desk_file": str(tmp_path / "none.json")}
    )
    service = PaperService(
        settings.model_copy(
            update={"paper": settings.paper.model_copy(update={"strategy": strategy})}
        ),
        get_research(),
    )
    day = dt.date(2026, 6, 1)
    good = [
        (day - dt.timedelta(days=200 - i), day - dt.timedelta(days=190 - i), 0.6 + 0.1 * (i % 3))
        for i in range(60)
    ]
    weak = [(e, x, r - 0.7) for e, x, r in good]
    trades = {"macd_cross": good, "breakout": weak}
    idx = pd.Index([day - dt.timedelta(days=7 * k) for k in range(10)][::-1], dtype=object)
    on = pd.Series(True, index=idx)
    off = pd.Series(False, index=idx)
    signals = {
        "X": {
            "macd_cross": (on, off),
            "breakout": (off, off),
            "lab_T0001": (on, off),
            "lab_T0002": (off, off),
        }
    }
    spec = lambda key: strategies.StrategySpec(key, key, "rule", lambda f: (on, off))  # noqa: E731
    lab_entries = [
        (
            spec("lab_T0001"),
            {"id": "T0001", "approved_on": "2026-05-01", "stage": "probation", "priority": 0.2},
            Idea("sma_trend", {"window": 10.0}),
        ),
        (
            spec("lab_T0002"),
            {"id": "T0002", "approved_on": "2026-07-01", "stage": "probation", "priority": 0.9},
            Idea(
                "macd_cross", {}, execution={"stop_atr_multiple": 1.5, "max_holding_sessions": 8.0}
            ),
        ),
    ]
    approved_at = service._approval_book(trades, lab_entries, signals, {"macd_cross": "MACD turn"})
    keys = [a.key for a in approved_at(day)]
    # MACD clears the bar (mean about 0.7R over 60 trades); breakout does not. T0001 enters
    # exactly the same weeks as MACD, so the one with the higher priority (MACD, 0.7) is kept.
    assert keys == ["macd_cross"]
    later = {a.key: a for a in approved_at(dt.date(2026, 7, 2))}
    assert "lab_T0002" in later  # from its approval date on
    assert (
        later["lab_T0002"].stop_atr_multiple == 1.5 and later["lab_T0002"].max_holding_sessions == 8
    )
    assert "lab_T0002" not in {a.key for a in approved_at(day)}
