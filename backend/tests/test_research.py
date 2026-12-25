"""The three screens' API routes, end to end on synthetic candles."""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.api import deps, routes
from app.config import Settings
from app.db import Base, get_db, make_engine
from app.export import export, safe_name
from app.main import app
from app.services.analysis import AnalysisService
from app.services.ingestion import IngestionService
from app.services.paper import PaperService
from app.services.quotes import QuoteService
from app.services.research import ResearchService, feature_frames
from app.services.riskdesk import RiskDeskService
from tests.helpers import FakeProvider, bars_on_sessions, calendar_for, utc

SATURDAY = utc(2024, 3, 9, 12, 0)
REVIEW_PROMPTS: list[str] = []


def _fake_reviewer(prompt: str) -> tuple[str | None, str | None, str | None]:
    REVIEW_PROMPTS.append(prompt)
    return "Reasonable; watch concentration.", "fake/model:free", None


LAST = dt.date(2024, 3, 8)


@pytest.fixture
def client(
    tmp_path: Path,
    settings: Settings,
    daily: pd.DataFrame,
    benchmark: pd.DataFrame,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[TestClient]:
    engine = make_engine(f"sqlite:///{tmp_path / 'research.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    provider = FakeProvider()
    start = LAST - dt.timedelta(days=366 * settings.provider.history_years)
    for market, symbol in settings.all_symbols():
        sessions = calendar_for(settings, market).sessions_between(start, LAST)
        source = daily if symbol in settings.markets[market].symbols else benchmark
        provider.bars[symbol] = bars_on_sessions(source, sessions)
    provider.bars.pop("NVDA")  # one stock with no data at all
    IngestionService(settings, provider, factory, now=lambda: SATURDAY).ingest_all()

    analysis = AnalysisService(settings, source="fake")
    research = ResearchService(settings, analysis)
    monkeypatch.setattr(routes, "utc_now", lambda: SATURDAY)

    def override_db() -> Iterator[Session]:
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[deps.get_settings_dep] = lambda: settings
    app.dependency_overrides[deps.get_analysis] = lambda: analysis
    app.dependency_overrides[deps.get_futures] = lambda: None  # the share account's own tests
    app.dependency_overrides[deps.get_research] = lambda: research
    paper_settings = settings.model_copy(
        update={"paper": settings.paper.model_copy(update={"inception": "2024-01-02"})}
    )
    paper = PaperService(paper_settings, research, reviewer=_fake_reviewer)
    app.dependency_overrides[deps.get_paper] = lambda: paper
    desk = RiskDeskService(paper_settings, paper)
    app.dependency_overrides[deps.get_riskdesk] = lambda: desk
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_stocks_list_has_scores_suggestions_and_provenance(client: TestClient) -> None:
    body = client.get("/api/stocks").json()
    us = next(m for m in body["markets"] if m["code"] == "US")
    assert us["regime"]["label"] in {"Bullish", "Neutral", "Bearish", "Uncertain"}
    assert us["regime"]["as_of"] == "2024-03-08" and us["regime"]["evidence"]
    rows = {r["symbol"]: r for r in us["rows"]}
    assert set(rows) == {"AAPL", "MSFT", "NVDA", "AMZN", "GOOGL"}  # watchlist only, no references
    aapl = rows["AAPL"]
    assert 0 <= aapl["score"] <= 100 and aapl["freshness"] == "fresh"
    assert aapl["candle_date"] == "2024-03-08" and aapl["currency"] == "USD"
    assert aapl["suggestion"]["action"] in {"Buy candidate", "Watch", "No trade", "Rejected"}
    assert aapl["suggestion"]["reasons"] and len(aapl["spark"]) == 60
    assert rows["NVDA"]["suggestion"]["action"] == "Unavailable" and rows["NVDA"]["score"] is None
    assert "not a probability" in body["note"]


def test_insight_explains_the_score_and_plan(client: TestClient, settings: Settings) -> None:
    body = client.get("/api/symbols/AAPL/insight").json()
    assert body["available"] and len(body["components"]) == 6
    weights = {c["key"]: c["weight"] for c in body["components"]}
    assert weights == settings.scoring.weights
    used = [c for c in body["components"] if c["score"] is not None]
    assert body["weight_used"] == sum(c["weight"] for c in used)
    assert body["score"] == pytest.approx(
        sum(c["weight"] * c["score"] for c in used) / body["weight_used"]
    )
    for component in body["components"]:
        assert component["formula"] and component["inputs"]
        assert (component["score"] is None) == (component["unavailable_reason"] is not None)

    plan = body["plan"]
    assert plan["stop"] < plan["entry_reference"] < plan["target"]
    assert plan["entry_reference"] - plan["stop"] == pytest.approx(plan["risk_per_share"])
    assert plan["target"] - plan["entry_reference"] == pytest.approx(2 * plan["risk_per_share"])
    sizing = plan["sizing"]
    assert sizing["risk_amount"] <= sizing["risk_budget"] + 1e-9
    assert sizing["shares"] == min(sizing["limits"].values())
    assert [s["name"] for s in plan["scenarios"]] == ["Bullish", "Base", "Bearish"]

    assert body["if_held"]["action"] in {"Hold", "Exit", "Hold, consider hedging or reducing"}
    assert len(body["if_held"]["options"]) == 4
    assert body["hedge"]["instrument"] == "SPY" and body["hedge"]["limitations"]
    assert any("Earnings" in note for note in body["not_checked"])
    assert body["backtest_history"]["label"] == "BACKTEST"


def test_insight_edge_cases(client: TestClient) -> None:
    assert client.get("/api/symbols/NVDA/insight").json() == {
        "available": False,
        "reason": "no data stored; run a refresh",
    }
    assert client.get("/api/symbols/SPY/insight").status_code == 404  # reference symbol
    assert client.get("/api/symbols/NOPE/insight").status_code == 404


def test_risk_analysis_is_labelled_and_consistent(client: TestClient, settings: Settings) -> None:
    body = client.get("/api/risk").json()
    assert body["label"] == "BACKTEST" and body["strategy"]["name"].startswith("Scoring model")
    assert any("Survivorship" in w for w in body["warnings"])
    for market in body["markets"]:
        summary = market["summary"]
        assert summary["trades"] == sum(summary["exit_reasons"].values())
        for split in ("by_volatility", "by_regime", "by_period"):
            assert sum(b["trades"] for b in market[split]) == summary["trades"]
        assert [s["name"] for s in market["stress"]][0] == "As tested"
        if summary["trades"]:
            tested, both = market["stress"][0], market["stress"][-1]
            assert tested["expectancy_r"] == pytest.approx(summary["expectancy_r"])
            assert both["expectancy_r"] < tested["expectancy_r"]  # harsher is never better
        probability = market["probability"]
        minimum = settings.risk.analysis.min_trades_for_probability
        assert probability["available"] == (summary["trades"] >= minimum)
        if not probability["available"]:
            assert "statistical support" in probability["reason"]
        else:
            assert 0 <= probability["prob_profit"] <= 1
        limits = market["loss_limits"]
        assert limits["max_simultaneous_trades_at_full_risk"] == 4
        assert limits["all_open_trades_gap_pct_of_equity"] == pytest.approx(-6.0)
        assert market["portfolio"]["trades_taken"] <= summary["trades"]
        assert market["findings"]


def test_strategy_comparison(client: TestClient) -> None:
    body = client.get("/api/strategies").json()
    assert body["label"] == "BACKTEST"
    for market in body["markets"]:
        rows = market["strategies"]
        assert len(rows) == 6 and sum(r["is_current"] for r in rows) == 1
        current = next(r for r in rows if r["is_current"])
        assert current["expectancy_vs_current_r"] is None
        for row in rows:
            assert row["rule"] and "summary" in row and "portfolio" in row
            assert set(row["signals_now"]) <= {s for s in market_symbols(body, market["code"])}
        assert market["benchmark"]["buy_and_hold_return_pct"] is not None


def market_symbols(body: dict, code: str) -> set[str]:  # type: ignore[type-arg]
    known = {
        "US": {"AAPL", "MSFT", "AMZN", "GOOGL"},
        "IN": {"RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "ICICIBANK.NS", "ITC.NS"},
    }
    return known[code]


def test_risk_matches_strategy_table_for_the_current_strategy(client: TestClient) -> None:
    risk = client.get("/api/risk").json()
    table = client.get("/api/strategies").json()
    for r_market, s_market in zip(risk["markets"], table["markets"], strict=True):
        current = next(r for r in s_market["strategies"] if r["is_current"])
        assert current["summary"] == r_market["summary"]


def test_export_writes_one_file_per_stock(
    client: TestClient, tmp_path: Path, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app import export as module

    overrides = app.dependency_overrides
    monkeypatch.setattr(module, "get_settings", lambda: settings)
    monkeypatch.setattr(module, "get_analysis", overrides[deps.get_analysis])
    monkeypatch.setattr(module, "get_research", overrides[deps.get_research])
    monkeypatch.setattr(module, "init_db", lambda: None)
    monkeypatch.setattr(module, "utc_now", lambda: SATURDAY)

    sessions = list(overrides[get_db]())
    factory = lambda: _Ctx(sessions[0])  # noqa: E731
    monkeypatch.setattr(module, "get_session_factory", lambda: factory)
    quotes = QuoteService(settings, FakeProvider(), factory)  # type: ignore[arg-type]
    monkeypatch.setattr(module, "get_quotes", lambda: quotes)
    monkeypatch.setattr(module, "get_paper", overrides[deps.get_paper])
    monkeypatch.setattr(module, "get_riskdesk", overrides[deps.get_riskdesk])
    count = export(tmp_path / "snap", 60, scheduled=True)
    assert count == 9 + 11
    world = json.loads((tmp_path / "snap" / "world.json").read_text())
    assert {"account", "exits", "risk", "compare"} <= set(world)
    assert json.loads((tmp_path / "snap" / "riskdesk.json").read_text())["enabled"] is True
    assert json.loads((tmp_path / "snap" / "paper.json").read_text())["label"] == "PAPER"
    assert (tmp_path / "snap" / "symbols" / "AAPL.json").exists()
    status = json.loads((tmp_path / "snap" / "status.json").read_text())
    assert status["snapshot"]["scheduled"] is True
    assert status["snapshot"]["update_every_minutes"] == settings.site.update_every_minutes
    body = json.loads((tmp_path / "snap" / "quotes.json").read_text())
    assert body["markets"][0]["quotes"][0]["unavailable_reason"] == "no quote fetched yet"
    assert safe_name("^GSPC") == "_GSPC" and safe_name("M&M.NS") == "M_M.NS"


class _Ctx:
    def __init__(self, session: Session) -> None:
        self.session = session

    def __enter__(self) -> Session:
        return self.session

    def __exit__(self, *args: object) -> None:
        return None


def test_paper_account_before_it_opens(client: TestClient) -> None:
    body = client.get("/api/paper").json()
    assert body["label"] == "PAPER" and body["account"] is None
    assert "not been opened" in body["unavailable_reason"]
    preview = body["backtest_preview"]
    assert preview["label"] == "BACKTEST" and preview["series"]
    assert preview["series"][0]["expected"] == 5_000_000
    assert body["rules"]["target_per_year_pct"] == 52.0


def _without_risk_desk(settings: Settings) -> None:
    """Swap in a paper account whose risk desk is off, to exercise trading on synthetic
    data (too few synthetic trades for any strategy to pass the risk desk)."""
    research = app.dependency_overrides[deps.get_research]()
    paper_cfg = settings.paper.model_copy(
        update={
            "inception": "2024-01-02",
            "risk_desk": settings.paper.risk_desk.model_copy(update={"enabled": False}),
        }
    )
    plain = PaperService(
        settings.model_copy(update={"paper": paper_cfg}), research, reviewer=_fake_reviewer
    )
    app.dependency_overrides[deps.get_paper] = lambda: plain


def test_paper_account_moves_forward_once_per_session(
    client: TestClient, settings: Settings
) -> None:
    _without_risk_desk(settings)
    first = client.post("/api/paper/update").json()
    # 8 March 2024 was a BSE holiday, so the last Indian session is the 7th.
    assert first["processed"][0] == "2024-01-02" and first["last_session"] == "2024-03-07"
    assert first["waiting"] is None
    again = client.post("/api/paper/update").json()
    assert again["processed"] == []  # nothing is ever re-run

    body = client.get("/api/paper").json()
    account = body["account"]
    assert account["inception_session"] == "2024-01-02"
    assert account["value"] == pytest.approx(account["cash"] + account["holdings_value"], abs=0.05)
    assert body["strategy"]["key"] and body["strategy"]["reason"]
    days = body["series"]
    assert days[0]["date"] == "2024-01-02" and days[0]["expected"] == 5_000_000
    # Straight line: 50,000 per 7 calendar days.
    last = days[-1]
    weeks = (dt.date.fromisoformat(last["date"]) - dt.date(2024, 1, 2)).days / 7
    assert last["expected"] == pytest.approx(5_000_000 + 50_000 * weeks, abs=0.01)
    assert body["fills"] and all(f["side"] in ("buy", "sell") for f in body["fills"])
    for row in body["holdings"]:
        assert 10.0 - 0.6 <= row["entry_weight_pct"] <= 20.0 + 0.6
        assert row["target"] > row["entry_price"] > row["stop"]
        assert row["time_exit_date"] > row["entry_date"]
        if row["est_sessions_to_target"]:
            assert row["entry_date"] <= row["est_target_date"] <= row["time_exit_date"]
    for row in body["holdings"]:
        assert row["entry_time_local"].startswith(row["entry_date"] + "T09:15")
    for order in body["pending_orders"]:
        assert order["price_now"] and order["approx_value"]
        assert order["fills_at_local"].startswith("2024-03-11T09:15")  # session after the 7th
    assert [c["ok"] for c in body["compliance"]]
    assert body["weekly"][0]["partial"] is True
    assert body["decisions"][-1]["kind"] == "start"
    reviewed = [d for d in body["decisions"] if d["ai_review"]]
    assert len(reviewed) <= 1 and REVIEW_PROMPTS  # one review per update, at most
    assert "OPINION" not in reviewed[0]["ai_review"] if reviewed else True


def test_risk_desk_overrules_the_allocation_rules(client: TestClient) -> None:
    first = client.post("/api/paper/update").json()
    assert first["risk_desk"]["alerts"] >= 1 and first["risk_desk"]["new"]
    again = client.post("/api/paper/update").json()
    assert again["risk_desk"]["new"] == []  # deduplicated: nothing new the second time

    body = client.get("/api/paper").json()
    # Synthetic history has too few trades for any edge: nothing may be bought.
    assert body["fills"] == [] and body["account"]["cash_pct"] == 100.0
    desk_decisions = [d for d in body["decisions"] if d["title"].startswith("Risk desk")]
    assert desk_decisions and "fill-ins blocked" in desk_decisions[-1]["title"]
    assert body["strategy"]["risk_desk"]["fillins_allowed"] is False
    cash_rule = body["compliance"][3]
    assert "suspended by the risk desk" in cash_rule["value"] and cash_rule["ok"] is None

    desk = client.get("/api/riskdesk").json()
    assert desk["enabled"] and desk["market"] == "IN"
    assert desk["directive"]["fillins_allowed"] is False
    assert desk["directive"]["entries"] == "halted"
    keys = {a["key"] for a in desk["alerts"]}
    assert "fillins-blocked" in keys
    for alert in desk["alerts"]:
        assert alert["severity"] in {"CRITICAL", "HIGH", "MEDIUM", "INFO"}
        assert alert["first_seen_utc"] and alert["title"] and alert["action"]
    assert {s["key"] for s in desk["strategies"]} >= {"score_model"}
    assert sum(1 for s in desk["strategies"] if s["in_use"]) == 1
    for year in desk["years"]:
        assert year["label"] == "BACKTEST" and year["start"] < year["end"]


def test_idle_cash_is_held_in_the_index_fund(client: TestClient, settings: Settings) -> None:
    # Risk desk on (nothing has an edge on synthetic data), index fund on: the idle cash goes
    # into NIFTYBEES.NS instead of sitting in cash, and the page shows it as such.
    research = app.dependency_overrides[deps.get_research]()
    paper_cfg = settings.paper.model_copy(
        update={
            "inception": "2024-01-02",
            "idle_cash": settings.paper.idle_cash.model_copy(update={"enabled": True}),
        }
    )
    parked = PaperService(
        settings.model_copy(update={"paper": paper_cfg}), research, reviewer=_fake_reviewer
    )
    app.dependency_overrides[deps.get_paper] = lambda: parked
    client.post("/api/paper/update")
    body = client.get("/api/paper").json()

    fills = body["fills"]
    assert fills and {f["symbol"] for f in fills} == {"NIFTYBEES.NS"}
    assert fills[0]["side"] == "buy" and fills[0]["date"] == "2024-01-03"  # next open
    rows = {r["symbol"]: r for r in body["holdings"]}
    fund = rows["NIFTYBEES.NS"]
    assert fund["park"] is True and fund["stop"] is None and fund["target"] is None
    assert fund["time_exit_date"] is None and fund["strategy"] == "index_park"
    assert fund["strategy_name"] == "Idle cash in the index fund"
    assert 95.0 <= fund["weight_pct"] <= 99.0
    # About 2% stays in cash; the fund is outside the holdings count and size rules.
    assert 1.0 <= body["account"]["cash_pct"] <= 5.0
    count_rule, entry_rule, cap_rule, cash_rule = body["compliance"]
    assert count_rule["value"].startswith("0 held") and "not counted" in count_rule["value"]
    assert cap_rule["value"] == "no holdings"
    assert "in the index fund" in cash_rule["value"]
    by_key = {r["key"]: r for r in body["by_strategy"]["rows"]}
    assert by_key["index_park"]["open_positions"] == 1
    assert body["rules"]["idle_cash"].startswith("Idle cash is held in NIFTYBEES.NS")


def test_research_only_stocks_load_on_demand(client: TestClient, settings: Settings) -> None:
    # SPY is stored (an extra symbol) but not on the US watchlist: as a research-only stock it
    # is loaded only when asked, and only the lab's wide frames include it.
    research = app.dependency_overrides[deps.get_research]()
    us = settings.markets["US"].model_copy(update={"research_symbols": ["SPY", "AAPL"]})
    wide_settings = settings.model_copy(update={"markets": {**settings.markets, "US": us}})
    service = ResearchService(wide_settings, research._analysis)
    db = next(app.dependency_overrides[get_db]())
    market = service.build(db, SATURDAY)["US"]
    assert "SPY" not in market.symbols and not market.wide
    service.add_research_symbols(db, market)
    assert set(market.wide) == {"SPY"}  # AAPL is already a watchlist stock
    assert "SPY" in feature_frames(market, wide=True)
    assert "SPY" not in feature_frames(market)
    assert set(feature_frames(market, wide=True, keep=market.symbols)) == set(market.symbols)


def test_enter_at_close_buys_new_approvals_at_the_close_once(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core import paper as engine_mod
    from app.models import PaperDecision, PaperFill

    research = app.dependency_overrides[deps.get_research]()
    cfg = settings.paper.model_copy(
        update={
            "inception": "2024-01-02",
            "strategy": settings.paper.strategy.model_copy(update={"mode": "multi"}),
        }
    )
    service = PaperService(settings.model_copy(update={"paper": cfg}), research)
    db = next(app.dependency_overrides[get_db]())
    service.update(db, SATURDAY)  # nothing approved: no strategy buys
    account = service._account(db)
    assert account is not None and account.last_session is not None
    last = account.last_session

    # A strategy approved after that close, signalling two stocks at it.
    new = engine_mod.ApprovedStrategy("lab_x", "Lab idea T9")
    original = service._session_inputs

    def with_approval(*args, **kwargs):  # type: ignore[no-untyped-def]
        build = original(*args, **kwargs)

        def patched(day, current):  # type: ignore[no-untyped-def]
            session = build(day, current)
            symbols = {
                s: dataclasses.replace(
                    i, entries={**i.entries, "lab_x": s in ("RELIANCE.NS", "TCS.NS")}
                )
                for s, i in session.symbols.items()
            }
            approved = (
                (*(session.approved or ()), new) if service._approvals_as_of else session.approved
            )
            return dataclasses.replace(session, symbols=symbols, approved=approved)

        return patched

    monkeypatch.setattr(service, "_session_inputs", with_approval)
    report = service.enter_at_close(db, SATURDAY)
    assert report["day"] == last.isoformat() and report["strategies"] == ["lab_x"]
    bought = {e["symbol"]: e for e in report["entered"]}
    assert set(bought) <= {"RELIANCE.NS", "TCS.NS"} and bought
    market = service.market(db, SATURDAY)
    assert market is not None
    for symbol, entry in bought.items():
        close = float(market.symbols[symbol].data.frame.loc[last]["close"])
        assert entry["price"] == pytest.approx(close, abs=0.01)  # the closing price, no slippage
    fills = db.scalars(select(PaperFill).where(PaperFill.date == last)).all()
    assert {f.symbol for f in fills if f.side == "buy"} >= set(bought)
    assert all(
        "closing price at the owner's request" in f.reason for f in fills if f.strategy == "lab_x"
    )
    decision = db.scalars(
        select(PaperDecision).where(PaperDecision.title.like("Entered at the%"))
    ).one()
    assert "PAPER" in decision.detail
    state = engine_mod.State.from_json(json.loads(service._account(db).state_json))  # type: ignore[union-attr]
    assert "lab_x" in (state.approved_keys or [])
    for symbol in bought:
        held = state.holdings[symbol]
        assert held.strategy == "lab_x" and held.stop < held.entry_price < held.target
    # A second run finds nothing new to enter.
    assert service.enter_at_close(db, SATURDAY)["entered"] == []
