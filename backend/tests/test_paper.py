"""Paper-trading engine (pure) and service. Prices are hand-built and synthetic."""

from __future__ import annotations

import datetime as dt
import json

import pytest

from app.core import paper
from app.core.paper import Bar, Engine, EngineParams, SessionInput, State, SymbolDay

PARAMS = EngineParams(
    start_capital=5_000_000,
    min_positions=5,
    max_positions=10,
    min_weight_pct=10.0,
    max_weight_pct=20.0,
    trim_above_pct=20.0,
    trim_to_pct=18.0,
    max_cash_pct=25.0,
    max_sector_pct=40.0,
    risk_per_position_pct=0.75,
    defensive_regimes=("Bearish", "Uncertain"),
    defensive_drawdown_pct=6.0,
    drawdown_window_sessions=20,
    normal_invested_pct=90.0,
    filler_min_score=55.0,
    stop_atr_multiple=2.0,
    target_r_multiple=2.0,
    max_holding_sessions=21,
    slippage_bps=0.0,
    cost_bps_per_side=0.0,
)
NAMES = [f"S{i:02d}" for i in range(12)]
DAY0 = dt.date(2026, 1, 5)  # a Monday


def day(n: int) -> dt.date:
    return DAY0 + dt.timedelta(days=n)


def sym(
    price: float = 100.0,
    *,
    o: float | None = None,
    h: float | None = None,
    lo: float | None = None,
    atr: float = 2.0,
    score: float | None = 60.0,
    entry: bool = False,
    exit_: bool = False,
    rejected: bool = False,
    split: float | None = None,
    dividend: float | None = None,
) -> SymbolDay:
    return SymbolDay(
        bar=Bar(
            o if o is not None else price,
            h if h is not None else price,
            lo if lo is not None else price,
            price,
        ),
        atr=atr,
        score=score,
        rejected=rejected,
        entries={"s": entry, "score_model": False},
        exits={"s": exit_, "score_model": False},
        split_ratio=split,
        dividend=dividend,
    )


def session(
    n: int,
    symbols: dict[str, SymbolDay],
    *,
    regime: str | None = "Bullish",
    choose: bool = False,
    sectors: dict[str, str | None] | None = None,
) -> SessionInput:
    return SessionInput(
        date=day(n),
        symbols=symbols,
        regime=regime,
        strategy_choice=("s", "test choice") if choose else None,
        sectors=sectors or {s: f"sector-{s}" for s in symbols},
        est_sessions={"s": 8, "score_model": 10},
    )


def flat(n: int, **kw: object) -> SessionInput:
    """Every symbol at 100 with no signals and score below the fill-in minimum."""
    return session(n, {s: sym(score=10.0) for s in NAMES}, **kw)  # type: ignore[arg-type]


def started(signals: int = 6) -> tuple[Engine, State]:
    """An account that bought `signals` positions on day 1 (decided at the day-0 close)."""
    engine = Engine(PARAMS)
    state = paper.new_state(PARAMS)
    symbols = {s: sym(entry=i < signals, score=80.0 - i) for i, s in enumerate(NAMES)}
    engine.step(state, session(0, symbols, choose=True))
    engine.step(state, flat(1))
    return engine, state


def weights(state: State, price: float = 100.0) -> dict[str, float]:
    equity = state.cash + sum(h.shares * price for h in state.holdings.values())
    return {s: h.shares * price / equity * 100.0 for s, h in state.holdings.items()}


# -- entries, sizing and the allocation rules ----------------------------------------------


def test_signals_fill_at_next_open_sized_between_ten_and_twenty_percent() -> None:
    engine = Engine(PARAMS)
    state = paper.new_state(PARAMS)
    symbols = {s: sym(entry=i < 6, score=80.0 - i) for i, s in enumerate(NAMES)}
    first = engine.step(state, session(0, symbols, choose=True))
    # Decided at the close, not filled. Five reach the 90% aim, so the sixth is not needed.
    assert not first.fills and len(state.pending) == 5
    assert state.strategy == "s" and first.decisions[0].kind == "strategy"
    # Stop 2 x ATR 2 = 4% below; 0.75% risk / 4% = 18.75% of the account each.
    shares = {o.symbol: o.shares for o in state.pending}
    assert shares["S00"] == 9375  # 18.75% of 5,000,000 / 100

    result = engine.step(state, session(1, {s: sym(101.0, o=100.5) for s in NAMES}))
    buys = [f for f in result.fills if f.side == "buy"]
    assert len(buys) == 5
    assert all(f.price == 100.5 for f in buys)
    held = state.holdings["S00"]
    assert held.stop == pytest.approx(100.5 - 4.0) and held.target == pytest.approx(100.5 + 8.0)
    assert held.est_sessions_to_target == 8
    assert all(10.0 <= h.entry_weight_pct <= 20.0 for h in state.holdings.values())
    assert state.cash / result.point.equity * 100.0 <= 25.0  # type: ignore[union-attr]


def test_fill_ins_meet_min_holdings_and_cash_limit_without_signals() -> None:
    engine = Engine(PARAMS)
    state = paper.new_state(PARAMS)
    symbols = {s: sym(score=70.0 - i) for i, s in enumerate(NAMES)}  # no entry signals
    engine.step(state, session(0, symbols, choose=True))
    assert all(o.filler for o in state.pending)
    engine.step(state, flat(1))
    w = weights(state)
    assert len(w) >= 5 and all(10.0 - 1e-6 <= v <= 20.0 for v in w.values())
    assert state.cash / (state.cash + sum(h.shares * 100 for h in state.holdings.values())) <= 0.25
    assert all(h.strategy == "score_model" for h in state.holdings.values())


def test_rejected_stocks_are_never_bought_and_low_scores_only_when_needed() -> None:
    engine = Engine(PARAMS)
    state = paper.new_state(PARAMS)
    symbols = {s: sym(entry=True, rejected=True) for s in NAMES}
    symbols["S11"] = sym(score=40.0)  # below the usual fill-in minimum
    engine.step(state, session(0, symbols, choose=True))
    assert [o.symbol for o in state.pending] == ["S11"]
    assert "below the usual 55" in state.pending[0].reason


def test_never_more_than_ten_positions() -> None:
    params = EngineParams(**{**PARAMS.__dict__, "normal_invested_pct": 100.0})
    engine = Engine(params)
    state = paper.new_state(params)
    # ATR 10 -> stop 20% away -> sized at the 10% floor, so 10 positions use everything.
    symbols = {s: sym(entry=True, atr=10.0) for s in NAMES}
    engine.step(state, session(0, symbols, choose=True))
    assert len(state.pending) == 10


def test_sector_cap_limits_one_sector() -> None:
    engine = Engine(PARAMS)
    state = paper.new_state(PARAMS)
    symbols = {s: sym(entry=True) for s in NAMES}
    sectors: dict[str, str | None] = {s: "Banks" for s in NAMES}
    engine.step(state, session(0, symbols, choose=True, sectors=sectors))
    assert len(state.pending) == 2  # 18.75% each; a third would pass 40%


def test_holdings_and_cash_rules_come_before_the_sector_cap() -> None:
    engine = Engine(PARAMS)
    state = paper.new_state(PARAMS)
    symbols = {s: sym(score=70.0) for s in NAMES}  # no signals: fill-ins only
    sectors: dict[str, str | None] = {s: "Banks" for s in NAMES}
    engine.step(state, session(0, symbols, choose=True, sectors=sectors))
    assert len(state.pending) >= 5


# -- exits -------------------------------------------------------------------------------


def test_stop_target_and_gap_exits() -> None:
    engine, state = started()
    symbols = {s: sym() for s in NAMES}
    symbols["S00"] = sym(97.0, lo=95.0)  # stop at 96 touched
    symbols["S01"] = sym(90.0, o=90.0)  # opens through the stop: fills at the open
    symbols["S02"] = sym(105.0, h=109.0)  # target at 108 touched
    result = engine.step(state, session(2, symbols))
    sells = {f.symbol: f for f in result.fills}
    assert sells["S00"].price == 96.0 and sells["S00"].reason == "stop"
    assert sells["S01"].price == 90.0 and sells["S01"].reason == "stop (gap)"
    assert sells["S02"].price == 108.0 and sells["S02"].reason == "target"
    assert sells["S02"].realized_pnl == pytest.approx(8.0 * sells["S02"].shares)
    assert {"S00", "S01", "S02"}.isdisjoint(state.holdings)


def test_exit_signal_and_time_limit_sell_at_next_open() -> None:
    engine, state = started()
    symbols = {s: sym() for s in NAMES}
    symbols["S00"] = sym(exit_=True)
    engine.step(state, session(2, symbols))
    assert [(o.symbol, o.reason) for o in state.pending if o.side == "sell"] == [
        ("S00", "exit signal")
    ]
    engine.step(state, flat(3))
    assert "S00" not in state.holdings
    for n in range(4, 30):
        engine.step(state, flat(n))
        if not any(h.entry_date == day(1).isoformat() for h in state.holdings.values()):
            break
    # Bought day 1; held 21 sessions at day 21's close; sold at the next open.
    assert n == 22


def test_fill_ins_ignore_exit_signals() -> None:
    engine = Engine(PARAMS)
    state = paper.new_state(PARAMS)
    engine.step(
        state, session(0, {s: sym(score=70.0 - i) for i, s in enumerate(NAMES)}, choose=True)
    )
    engine.step(state, flat(1))
    filler = next(iter(state.holdings))
    every_exit = {s: sym(exit_=True) for s in NAMES}
    for symbol in every_exit:
        every_exit[symbol] = SymbolDay(
            **{**every_exit[symbol].__dict__, "exits": {"s": True, "score_model": True}}
        )
    engine.step(state, session(2, every_exit))
    assert not any(o.symbol == filler and o.side == "sell" for o in state.pending)


def test_trim_above_cap_but_no_top_up_below_floor() -> None:
    engine, state = started()
    state.holdings["S00"].target = 1000.0  # keep the target out of the way
    symbols = {s: sym() for s in NAMES}
    symbols["S00"] = sym(160.0)  # 18.75% grows past 20%
    symbols["S04"] = sym(97.0)  # drifts down, still above its stop at 96
    engine.step(state, session(2, symbols))
    trims = [o for o in state.pending if o.side == "sell"]
    assert [o.symbol for o in trims] == ["S00"] and trims[0].reason.startswith("trim")
    assert not any(o.symbol == "S04" and o.side == "buy" for o in state.pending)
    before = state.holdings["S04"].shares
    engine.step(state, session(3, {**symbols, "S00": sym(160.0)}))
    assert state.holdings["S04"].shares == before  # never averaged down
    equity = state.cash + sum(
        h.shares * (160.0 if s == "S00" else 97.0 if s == "S04" else 100.0)
        for s, h in state.holdings.items()
    )
    assert state.holdings["S00"].shares * 160.0 / equity * 100.0 == pytest.approx(18.0, abs=0.1)


def test_defensive_regime_cuts_exposure_to_the_cash_limit() -> None:
    engine, state = started()
    result = engine.step(state, flat(2, regime="Bearish"))
    assert state.risk_level == paper.DEFENSIVE
    assert any(d.kind == "risk" for d in result.decisions)
    cuts = [o for o in state.pending if o.side == "sell"]
    assert cuts and all(o.reason.startswith("risk cut") for o in cuts)
    engine.step(state, flat(3, regime="Bearish"))
    w = weights(state)
    invested = sum(w.values())
    assert 74.0 <= invested <= 76.0  # down to 100 - 25%, not below
    assert all(v >= 10.0 - 0.01 for v in w.values())  # each kept at or above the floor
    for n in (4, 5, 6):  # no further cuts or rebuys while nothing changes
        result = engine.step(state, flat(n, regime="Bearish"))
        assert not result.fills and not state.pending
    engine.step(state, flat(4, regime="Bullish"))
    assert state.risk_level == paper.NORMAL


def test_drawdown_alone_triggers_defensive() -> None:
    engine, state = started()
    symbols = {s: sym(99.0, lo=98.0) for s in NAMES}
    for n in (2, 3):
        engine.step(state, session(n, {s: sym(97.0, lo=96.5) for s in NAMES}))
    assert state.risk_level == paper.NORMAL
    state.recent_equity[-1] *= 1.10  # as if the account had closed 10% higher recently
    engine.step(state, session(4, symbols))
    assert state.risk_level == paper.DEFENSIVE
    assert any("highest close of the last 20" in r for r in state.risk_reasons)
    # The window moves on: an old high no longer counts once it is 20 sessions back.
    for n in range(5, 26):
        engine.step(state, session(n, symbols))
    assert state.risk_level == paper.NORMAL


def test_split_and_dividend_on_ex_date() -> None:
    engine, state = started()
    shares = state.holdings["S00"].shares
    cash = state.cash
    symbols = {s: sym() for s in NAMES}
    symbols["S00"] = sym(50.0, split=2.0)
    symbols["S01"] = sym(dividend=3.0)
    engine.step(state, session(2, symbols))
    held = state.holdings["S00"]
    assert held.shares == 2 * shares and held.stop == pytest.approx(48.0)
    dividend = 3.0 * state.holdings["S01"].shares
    assert state.dividends == pytest.approx(dividend)
    assert state.cash >= cash + dividend - 1e-6 or state.pending  # credited (maybe re-used)


def test_split_not_applied_twice_when_prices_are_already_adjusted() -> None:
    # Stored prices are split-adjusted for all history: the holding was bought at 100 on
    # that adjusted scale and the ex-date open is still about 100. Applying the 5-for-1
    # split again would multiply the shares by five and create a fake gain.
    engine, state = started()
    shares = state.holdings["S00"].shares
    value_before = state.cash + sum(h.shares * 100.0 for h in state.holdings.values())
    symbols = {s: sym() for s in NAMES}
    symbols["S00"] = sym(99.0, split=5.0)
    result = engine.step(state, session(2, symbols))
    assert state.holdings["S00"].shares == shares
    assert any("Not applied" in d.detail for d in result.decisions)
    assert result.point is not None
    assert result.point.equity == pytest.approx(value_before - shares * 1.0)


def test_pre_split_scale_check() -> None:
    assert paper.on_pre_split_scale(500.0, 101.0, 5.0)  # bought before, prices now 1/5
    assert not paper.on_pre_split_scale(100.0, 101.0, 5.0)  # already adjusted
    assert paper.on_pre_split_scale(100.0, 52.0, 2.0)
    assert not paper.on_pre_split_scale(100.0, 90.0, 2.0)  # a 10% fall is not a split
    assert paper.on_pre_split_scale(150.0, 101.0, 1.5)  # 3-for-2 bonus
    assert not paper.on_pre_split_scale(100.0, 100.0, 1.0)


def test_missing_bar_keeps_order_pending() -> None:
    engine = Engine(PARAMS)
    state = paper.new_state(PARAMS)
    engine.step(state, session(0, {s: sym(entry=True) for s in NAMES}, choose=True))
    pending = {o.symbol for o in state.pending}
    symbols = {s: sym(entry=True) for s in NAMES if s != "S00"}
    engine.step(state, session(1, symbols))
    assert "S00" in pending and "S00" not in state.holdings
    assert [o.symbol for o in state.pending].count("S00") == 1  # kept once, not re-ordered


def test_costs_and_slippage_are_charged() -> None:
    params = EngineParams(**{**PARAMS.__dict__, "slippage_bps": 10.0, "cost_bps_per_side": 10.0})
    engine = Engine(params)
    state = paper.new_state(params)
    engine.step(state, session(0, {s: sym(entry=True) for s in NAMES}, choose=True))
    result = engine.step(state, flat(1))
    fill = result.fills[0]
    assert fill.price == pytest.approx(100.1) and fill.costs == pytest.approx(fill.value * 0.001)


def test_state_round_trips_through_json() -> None:
    _, state = started()
    again = State.from_json(json.loads(json.dumps(state.to_json())))
    assert again == state


# -- strategy choice ---------------------------------------------------------------------


def test_choose_strategy_best_average_r_without_look_ahead() -> None:
    as_of = dt.date(2026, 6, 1)
    early = dt.date(2026, 3, 1)
    trades = {
        "a": [(early, early, 0.2)] * 30,
        "b": [(early, early, 0.5)] * 30,
        # Great results that close after as_of must be ignored.
        "c": [(early, as_of + dt.timedelta(days=1), 5.0)] * 40,
    }
    names = {"a": "A", "b": "B", "c": "C"}
    key, why = paper.choose_strategy(trades, as_of, None, "a", 365, 30, 0.05, names)
    assert key == "b" and "BACKTEST" in why and "C " not in why
    # A challenger that leads by less than the margin does not replace the current choice.
    trades["a"] = [(early, early, 0.47)] * 30
    assert paper.choose_strategy(trades, as_of, "a", "a", 365, 30, 0.05, names)[0] == "a"
    # Too few trades everywhere: keep the current (or default) strategy.
    few = {"a": [(early, early, 1.0)] * 5}
    assert paper.choose_strategy(few, as_of, None, "a", 365, 30, 0.05, names)[0] == "a"


def test_filler_modes_off_and_min_score_only() -> None:
    off = EngineParams(**{**PARAMS.__dict__, "filler_mode": "off"})
    state = paper.new_state(off)
    Engine(off).step(
        state, session(0, {s: sym(score=70.0 - i) for i, s in enumerate(NAMES)}, choose=True)
    )
    assert state.pending == []  # no signals and no fill-ins: the account stays in cash

    strict = EngineParams(**{**PARAMS.__dict__, "filler_mode": "min_score_only"})
    state = paper.new_state(strict)
    symbols = {s: sym(score=40.0) for s in NAMES}
    symbols["S0"] = sym(score=80.0)
    Engine(strict).step(state, session(0, symbols, choose=True))
    assert [o.symbol for o in state.pending] == ["S0"]
