"""Risk desk: edge verdicts, directives, alerts, the paper engine obeying them, and the
alert history. All numbers are hand-built and synthetic."""

from __future__ import annotations

import datetime as dt
import math
import statistics
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.core import paper, riskdesk
from app.core.paper import Engine
from app.core.riskdesk import Directive, Edge
from app.db import Base, make_engine
from app.models import RiskAlert
from app.services.riskdesk import RiskDeskService
from tests.test_paper import NAMES, PARAMS, session, sym

Z = 1.645


# -- edges ---------------------------------------------------------------------------------


def test_edge_statuses_by_hand() -> None:
    rs = [2.0, -1.0, 2.0, -1.0, 2.0, -1.0]  # mean 0.5, sample sd = 1.6432
    e = riskdesk.edge(rs, min_trades=5, z=Z)
    sd = statistics.stdev(rs)
    assert e.mean_r == pytest.approx(0.5)
    assert e.lower_r == pytest.approx(0.5 - Z * sd / math.sqrt(6))  # 0.5 - 1.1036 < 0
    assert e.status == riskdesk.UNPROVEN

    proven = riskdesk.edge([1.0, 1.2, 0.8, 1.1, 0.9], min_trades=5, z=Z)
    assert proven.status == riskdesk.PROVEN and (proven.lower_r or 0) > 0

    assert riskdesk.edge([-1.0, 0.5, -1.0, 0.4, 0.0], 5, Z).status == riskdesk.LOSING
    assert riskdesk.edge([0.0] * 5, 5, Z).status == riskdesk.LOSING  # zero is not an edge
    assert riskdesk.edge([3.0, 3.0], 5, Z).status == riskdesk.TOO_FEW
    empty = riskdesk.edge([], 5, Z)
    assert empty.status == riskdesk.TOO_FEW and empty.mean_r is None


def _edge(status: str, mean: float = 0.1) -> Edge:
    return Edge(50, mean, mean - 0.2 if status != riskdesk.PROVEN else 0.05, status)


def test_directive_rules() -> None:
    names = {"s": "Strategy S", "score_model": "Scoring model"}
    good = {"s": _edge(riskdesk.PROVEN), "score_model": _edge(riskdesk.PROVEN)}
    d = riskdesk.directive("s", good, "score_model", "proven", names)
    assert d.fillins_allowed and d.entries == riskdesk.ENTRIES_NORMAL and not d.reasons

    mixed = {"s": _edge(riskdesk.UNPROVEN), "score_model": _edge(riskdesk.LOSING, -0.3)}
    d = riskdesk.directive("s", mixed, "score_model", "proven", names)
    assert not d.fillins_allowed and d.entries == riskdesk.ENTRIES_MINIMUM
    assert "Scoring model" in d.reasons[0] and "Strategy S" in d.reasons[1]

    # An unproven filler source passes only when the config accepts unproven.
    soft = {"s": _edge(riskdesk.LOSING, -0.1), "score_model": _edge(riskdesk.UNPROVEN)}
    assert riskdesk.directive("s", soft, "score_model", "unproven", names).fillins_allowed
    assert not riskdesk.directive("s", soft, "score_model", "proven", names).fillins_allowed
    assert riskdesk.directive("s", soft, "score_model", "proven", names).entries == "halted"
    assert riskdesk.directive("missing", {}, "score_model", "proven", names).entries == "halted"
    assert riskdesk.directive(None, good, "score_model", "proven", names).entries == "halted"


# -- the engine obeys ----------------------------------------------------------------------

BLOCKED_MIN = Directive(False, riskdesk.ENTRIES_MINIMUM, ("test",))
HALTED = Directive(False, riskdesk.ENTRIES_HALTED, ("test",))


def _with(s: paper.SessionInput, rule: Directive) -> paper.SessionInput:
    return paper.SessionInput(
        s.date, s.symbols, s.regime, s.strategy_choice, s.sectors, s.est_sessions, rule
    )


def test_blocked_fillins_leave_cash_idle_and_minimum_size_entries() -> None:
    engine = Engine(PARAMS)
    state = paper.new_state(PARAMS)
    # Two signals; the other ten stocks have good scores and would be fill-ins.
    symbols = {s: sym(entry=i < 2, score=80.0 - i) for i, s in enumerate(NAMES)}
    result = engine.step(state, _with(session(0, symbols, choose=True), BLOCKED_MIN))
    buys = [o for o in state.pending if o.side == "buy"]
    assert [o.symbol for o in buys] == ["S00", "S01"] and not any(o.filler for o in buys)
    assert all(o.shares == 5000 for o in buys)  # 10% of 5,000,000 at 100: the minimum
    risk = [d for d in result.decisions if d.kind == "risk"]
    assert len(risk) == 1 and "fill-ins blocked" in risk[0].title
    engine.step(state, _with(session(1, {s: sym() for s in NAMES}), BLOCKED_MIN))
    assert len(state.holdings) == 2  # below the 5-stock minimum, allowed
    assert state.cash / 5_000_000 > 0.75  # above the 25% cash limit, allowed
    # Same directive again: no new decision is logged.
    again = engine.step(state, _with(session(2, {s: sym() for s in NAMES}), BLOCKED_MIN))
    assert not [d for d in again.decisions if d.kind == "risk"]


def test_halted_entries_buy_nothing_but_exits_still_work() -> None:
    engine = Engine(PARAMS)
    state = paper.new_state(PARAMS)
    symbols = {s: sym(entry=i < 2, score=80.0 - i) for i, s in enumerate(NAMES)}
    engine.step(state, _with(session(0, symbols, choose=True), BLOCKED_MIN))
    engine.step(state, _with(session(1, {s: sym() for s in NAMES}), HALTED))
    assert set(state.holdings) == {"S00", "S01"} and not state.pending
    # Entry signals everywhere, but halted: nothing new. An exit signal still sells.
    signals = {s: sym(entry=True, exit_=(s == "S00")) for s in NAMES}
    engine.step(state, _with(session(2, signals), HALTED))
    assert [(o.symbol, o.side) for o in state.pending] == [("S00", "sell")]
    engine.step(state, _with(session(3, {s: sym() for s in NAMES}), HALTED))
    assert set(state.holdings) == {"S01"}


def test_directive_survives_a_json_round_trip() -> None:
    engine = Engine(PARAMS)
    state = paper.new_state(PARAMS)
    engine.step(state, _with(session(0, {s: sym() for s in NAMES}, choose=True), HALTED))
    restored = paper.State.from_json(state.to_json())
    assert restored.directive == state.directive and restored.directive is not None
    assert restored.directive["entries"] == "halted"
    old = state.to_json()
    old.pop("directive")  # a state saved before the risk desk existed still loads
    assert paper.State.from_json(old).directive is None


# -- alerts --------------------------------------------------------------------------------

THRESHOLDS = riskdesk.Thresholds(
    filler_source="score_model",
    recent_trades=20,
    recent_decay_r=-0.2,
    account_drawdown_alert_pct=8.0,
    lag_vs_benchmark_alert_pct=3.0,
    stop_warning_atr=0.5,
    min_weight_pct=10.0,
    max_cash_pct=25.0,
    min_positions=5,
)
NAMES_MAP = {"s": "Strategy S", "score_model": "Scoring model"}


def _snapshot(**changes: Any) -> riskdesk.Snapshot:
    base: dict[str, Any] = {
        "as_of": "2026-12-15",
        "currency": "INR",
        "strategy_key": "s",
        "edges": {"s": _edge(riskdesk.PROVEN, 0.3), "score_model": _edge(riskdesk.PROVEN, 0.2)},
        "recent": {"s": (20, 0.3)},
        "directive": Directive(),
        "risk_level": "Normal",
        "risk_reasons": (),
        "account_started": True,
        "account_return_pct": 1.0,
        "benchmark_return_pct": 1.5,
        "account_drawdown_pct": 1.0,
        "sessions_behind": 0,
        "holdings": (),
        "pending_fillins": 0,
        "years": (),
        "target_per_week": 50_000.0,
        "target_per_year_pct": 52.0,
        "benchmark_name": "Nifty 50",
    }
    base.update(changes)
    return riskdesk.Snapshot(**base)


def test_quiet_when_everything_is_fine() -> None:
    assert riskdesk.build_alerts(_snapshot(), THRESHOLDS, NAMES_MAP) == []


def test_losing_strategy_and_account_problems_are_critical_first() -> None:
    years = (
        riskdesk.YearResult("2025-12-10", "2026-12-15", -7.2, 0.6, 8.4, 53, 1),
        riskdesk.YearResult("2024-12-09", "2025-12-09", 7.0, 5.0, 3.9, 52, 0),
    )
    snap = _snapshot(
        edges={"s": _edge(riskdesk.LOSING, -0.1), "score_model": _edge(riskdesk.LOSING, -0.3)},
        recent={"s": (20, -0.5)},
        directive=Directive(False, riskdesk.ENTRIES_HALTED),
        account_return_pct=-9.0,
        benchmark_return_pct=0.5,
        account_drawdown_pct=9.5,
        sessions_behind=3,
        holdings=(riskdesk.HoldingView("TCS.NS", "2026-12-01", 101.0, 100.0, 4.0, 100, False),),
        pending_fillins=2,
        years=years,
        risk_level="Defensive",
        risk_reasons=("market regime is Bearish",),
    )
    alerts = riskdesk.build_alerts(snap, THRESHOLDS, NAMES_MAP)
    by_key = {a.key: a for a in alerts}
    assert alerts[0].severity == riskdesk.CRITICAL
    assert by_key["strategy-halted:s"].severity == riskdesk.CRITICAL
    assert by_key["account-drawdown"].severity == riskdesk.CRITICAL
    assert by_key["decay:s"].severity == riskdesk.HIGH
    assert "2 fill-in orders" in by_key["fillins-blocked"].message
    assert by_key["no-proven-strategy"].severity == riskdesk.HIGH
    assert by_key["account-lags-index"].title.startswith("Paper account trails the Nifty 50 by 9.5")
    near = by_key["near-stop:TCS.NS:2026-12-01"]
    assert "1.0% above its stop" in near.title and "100 INR" in near.message  # 100 sh x 1.00
    assert by_key["paper-stale"].label == "DATA"
    assert by_key["defensive"].severity == riskdesk.MEDIUM
    # Behind the index in 1 of 2 years: no "every year" alert; target met in 1 of 53 weeks.
    assert "trails-index" not in by_key
    assert "1 of 53 weeks" in by_key["target-unrealistic"].message
    severities = [riskdesk.SEVERITY_ORDER[a.severity] for a in alerts]
    assert severities == sorted(severities)


def test_trailing_the_index_every_year_is_high_with_a_suggestion() -> None:
    years = (
        riskdesk.YearResult("2025-12-10", "2026-12-15", -7.2, 0.6, 8.4, 53, 20),
        riskdesk.YearResult("2024-12-09", "2025-12-09", -3.4, 5.0, 3.9, 52, 20),
    )
    alerts = riskdesk.build_alerts(_snapshot(years=years), THRESHOLDS, NAMES_MAP)
    trails = next(a for a in alerts if a.key == "trails-index")
    assert trails.severity == riskdesk.HIGH and "every year" in trails.title
    assert "needs your approval" in trails.action
    assert "rules -7.2%, Nifty 50 +0.6%" in trails.message


# -- alert history -------------------------------------------------------------------------


class _FixedDesk(RiskDeskService):
    """The risk desk with its assessment replaced by a list of alerts set by the test."""

    alerts: list[riskdesk.Alert] = []

    def _assess(self, db: Any, now: dt.datetime) -> dict[str, Any] | None:
        return {"alerts": list(self.alerts)}


def test_alert_history_dedups_and_resolves(tmp_path: Path, settings: Settings) -> None:
    engine = make_engine(f"sqlite:///{tmp_path / 'alerts.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    desk = _FixedDesk(settings, None)  # type: ignore[arg-type]
    a = riskdesk.Alert("a", riskdesk.HIGH, "PAPER", "A", "a", "do a")
    b = riskdesk.Alert("b", riskdesk.CRITICAL, "PAPER", "B", "b", "do b")
    t0 = dt.datetime(2026, 12, 16, 11, 0, tzinfo=dt.UTC)
    with factory() as db:
        desk.alerts = [a]
        assert desk.update(db, t0)["new"] == ["HIGH: A"]
        desk.alerts = [a, b]
        assert desk.update(db, t0 + dt.timedelta(hours=1))["new"] == ["CRITICAL: B"]
        desk.alerts = [b]
        assert desk.update(db, t0 + dt.timedelta(hours=2))["new"] == []
        rows = {r.key: r for r in db.scalars(select(RiskAlert))}
        assert rows["a"].resolved_at == dt.datetime(2026, 12, 16, 13, 0)
        assert rows["a"].first_seen == dt.datetime(2026, 12, 16, 11, 0)
        assert rows["b"].resolved_at is None
        assert rows["b"].last_seen == dt.datetime(2026, 12, 16, 13, 0)
        desk.alerts = [a]  # the same condition returns: a new episode, a new row
        assert desk.update(db, t0 + dt.timedelta(hours=3))["new"] == ["HIGH: A"]
        assert len(list(db.scalars(select(RiskAlert).where(RiskAlert.key == "a")))) == 2
