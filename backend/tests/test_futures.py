"""The long/short futures plan: engine on hand-built prices, plan settings, lab and service."""

from __future__ import annotations

import datetime as dt
import json
import random
from dataclasses import replace
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.config import REPO_ROOT, load_settings
from app.core import futures as fut
from app.core import ranker
from app.core.futures import LONG, SHORT, Costs, Params, Play, Quote, Signal
from app.core.futures_backtest import monthly_profit, run, summary
from app.core.futures_strategies import FAMILIES, Panels, season
from app.db import Base
from app.lab import futures_lab
from app.lab.ledger import Ledger
from app.models import LatestQuote, SessionRange
from app.services import nse_model
from app.services.calendars import MarketCalendar
from app.services.futures import FuturesService
from tests.test_lab import FakeMember

FREE = Costs(0, 0, 0, 0, 0, 0, 0, 0, 0)
P = Params(5e6, 1e6, 5e6, 4, 2, 2, 2e5, 5e5, FREE)
PLAY = Play("p", "Play", stop_atr=2.0, target_r=2.0, max_hold=5)


def day(n: int) -> dt.date:
    return dt.date(2026, 3, 2) + dt.timedelta(days=n)


def q(
    o: float, h: float | None = None, low: float | None = None, c: float | None = None, **k: Any
) -> Quote:
    close = o if c is None else c
    return Quote(
        o,
        max(o, close) if h is None else h,
        min(o, close) if low is None else low,
        close,
        atr=k.pop("atr", 2.0),
        lot=k.pop("lot", 5000),
        margin_pct=k.pop("margin", 20.0),
        **k,
    )


def opened(side: str, params: Params = P, play: Play = PLAY) -> fut.State:
    """A position of 2 lots of 5,000 at 100 (10 lakh of contract value, 2 lakh margin)."""
    state = fut.new_state(params)
    fut.step(params, state, day(0), {"A": q(100)}, [Signal("A", side, 1.0, play)])
    fut.step(params, state, day(1), {"A": q(100)}, [])
    return state


def test_long_and_short_profit_from_opposite_moves() -> None:
    for side, expected in ((LONG, 10_000), (SHORT, -10_000)):
        state = opened(side)
        assert state.positions["A"].lots == 2 and state.positions["A"].margin == 200_000
        fut.step(P, state, day(2), {"A": q(100, c=101)}, [])
        assert state.cash - P.capital == expected  # 10,000 shares x 1


def test_short_stop_target_and_gap() -> None:
    state = opened(SHORT)  # stop 104, target 92
    assert (state.positions["A"].stop, state.positions["A"].target) == (104, 92)
    result = fut.step(P, state, day(2), {"A": q(101, h=104.5)}, [])
    assert result.fills[0].price == 104 and result.fills[0].reason == "stop"
    assert result.fills[0].pnl == -40_000 and state.cash == P.capital - 40_000
    state = opened(SHORT)
    result = fut.step(P, state, day(2), {"A": q(106)}, [])
    assert result.fills[0].reason == "stop (gap)" and result.fills[0].pnl == -60_000
    state = opened(SHORT)
    result = fut.step(P, state, day(2), {"A": q(95, low=91)}, [])
    assert result.fills[0].reason == "target" and result.fills[0].pnl == 80_000


def test_stop_counts_first_when_both_are_touched() -> None:
    state = opened(LONG)
    assert fut.step(P, state, day(2), {"A": q(100, h=120, low=90)}, []).fills[0].reason == "stop"


def test_time_limit_closes_at_the_next_open() -> None:
    state = opened(LONG)
    for n in range(2, 6):
        fut.step(P, state, day(n), {"A": q(101)}, [])
    assert [o.reason for o in state.pending] == ["time limit"]
    result = fut.step(P, state, day(6), {"A": q(102)}, [])
    assert result.fills[0].price == 102 and not state.positions


def test_limits_on_positions_sides_sectors_and_margin() -> None:
    names = "ABCDEF"
    quotes = {s: q(100, sector="bank" if s in "ABC" else s) for s in names}
    signals = [Signal(s, LONG, 9 - i, PLAY) for i, s in enumerate(names)]
    signals += [Signal(s, SHORT, 1, PLAY) for s in names]
    state = fut.new_state(P)
    fut.step(P, state, day(0), quotes, signals)
    orders = {o.symbol: o.side for o in state.pending}
    # Two longs (the strongest), then shorts; the third bank is skipped.
    assert orders == {"A": LONG, "B": LONG, "D": SHORT, "E": SHORT}
    fut.step(P, state, day(1), quotes, [])
    assert sum(p.margin for p in state.positions.values()) <= P.margin_cap
    assert sum(p.mark * p.shares for p in state.positions.values()) <= P.notional_cap


def test_month_loss_limit_closes_everything_until_next_month() -> None:
    wide = Play("w", "Wide", stop_atr=30.0, target_r=None, max_hold=20)
    state = opened(LONG, play=wide)
    result = fut.step(P, state, day(2), {"A": q(100, c=79)}, [Signal("B", LONG, 1, PLAY)])
    assert "monthly loss limit" in result.notes[0][0]
    assert [(o.symbol, o.action) for o in state.pending] == [("A", "close")]
    fut.step(P, state, day(3), {"A": q(79), "B": q(100)}, [Signal("B", LONG, 1, PLAY)])
    assert not state.positions and not state.pending
    fut.step(P, state, dt.date(2026, 4, 1), {"B": q(100)}, [Signal("B", LONG, 1, PLAY)])
    assert [o.symbol for o in state.pending] == ["B"]


def test_total_loss_limit_stops_trading_for_good() -> None:
    wide = Play("w", "Wide", stop_atr=45.0, target_r=None, max_hold=20)
    state = opened(LONG, play=wide)
    fut.step(P, state, day(2), {"A": q(100, c=49)}, [])
    assert state.stopped
    fut.step(P, state, dt.date(2026, 5, 4), {"A": q(49), "B": q(100)}, [Signal("B", LONG, 1, PLAY)])
    assert not state.pending


def test_charges_carry_and_dividends_by_hand() -> None:
    c = Costs(0.03, 20, 0.05, 0.00183, 0.0001, 0.002, 18, 5, 8.5)
    # Selling 10 lakh: 20 brokerage, 18.3 exchange, 1 SEBI, 18% GST on those, 500 STT.
    assert c.charges(1e6, selling=True) == pytest.approx(20 + 18.3 + 1 + 0.18 * 39.3 + 500)
    assert c.charges(1e6, selling=False) == pytest.approx(20 + 18.3 + 1 + 0.18 * 39.3 + 20)
    carry = Params(**{**P.__dict__, "costs": Costs(0, 0, 0, 0, 0, 0, 0, 0, 8.4)})
    for side, sign in ((LONG, -1), (SHORT, 1)):
        state = opened(side, carry)
        before = state.cash
        fut.step(carry, state, day(2), {"A": q(100, dividend=1.0)}, [])
        # The premium moves 1e6 x 8.4% / 252 against the long; the dividend is made good to it.
        assert state.cash - before == pytest.approx(sign * 1e6 * 0.084 / 252 - sign * 10_000)


def test_state_survives_json() -> None:
    state = opened(SHORT)
    state.pending.append(fut.Order("B", "open", LONG, 1, 10, 1.0, None, 5, "p", "r"))
    again = fut.State.from_json(json.loads(json.dumps(state.to_json())))
    assert again == state


# -- strategies and backtest ------------------------------------------------------------------


@pytest.fixture(scope="module")
def panels() -> Panels:
    rng = random.Random(4)
    dates = [d.date() for d in pd.bdate_range("2022-01-03", "2026-12-21")]
    frames, sectors = {}, {}
    for i in range(20):
        price, rows = 1000.0, []
        for _ in dates:
            price *= 1 + rng.gauss(0.0003, 0.015)
            o = price * (1 + rng.gauss(0, 0.004))
            rows.append((o, max(o, price) * 1.004, min(o, price) * 0.996, price, rng.uniform(1, 4)))
        frame = pd.DataFrame(rows, index=dates, columns=["open", "high", "low", "close", "volume"])
        frame["atr"] = (frame["high"] - frame["low"]).rolling(14).mean()
        frames[f"S{i}"], sectors[f"S{i}"] = frame, f"sec{i % 5}"
    index = pd.concat([f["close"] for f in frames.values()], axis=1).mean(axis=1)
    return Panels.build(frames, index, sectors)


@pytest.fixture(scope="module")
def plan() -> Any:
    cfg = load_settings(REPO_ROOT / "config").futures
    assert cfg is not None
    return cfg


def middle(plan: Any, family: str) -> dict[str, float]:
    rules = plan.lab.families[family].params
    return {
        k: round((r.min + r.max) / 2) if r.type == "int" else (r.min + r.max) / 2
        for k, r in rules.items()
    }


def test_every_family_works_and_never_looks_ahead(panels: Panels, plan: Any) -> None:
    assert set(FAMILIES) == set(plan.lab.families)
    cut = 900
    early = panels.until(panels.close.index[cut - 1])
    rare = {"shock_follow", "sector_spread", "average_gap", "average_cross", "unpredictable"}
    rare.add("season")  # needs five earlier years; tested below
    for name, family in FAMILIES.items():
        args = middle(plan, name)
        full, part = family(panels, args), family(early, args)
        pd.testing.assert_frame_equal(full.iloc[:cut].fillna(0), part.fillna(0), check_freq=False)
        if name not in rare:
            assert (full > 0).any().any() and (full < 0).any().any()


def test_backtest_months_add_up(panels: Panels) -> None:
    strength = FAMILIES["reversal"](panels, {"lookback": 5, "share": 0.2})
    values = dict.fromkeys(panels.close.columns, 6e5)
    margins = dict.fromkeys(panels.close.columns, 18.0)
    points, fills = run(P, panels, [(PLAY, strength)], values, margins)
    months = monthly_profit(points, P.capital)
    assert sum(months.values()) == pytest.approx(points[-1].equity - P.capital)
    assert max(p.margin for p in points) <= P.margin_cap
    result = summary(points, fills, P.capital, 2e5)
    assert result["months"] == len(months) and result["trades"] > 50


# -- plan settings ----------------------------------------------------------------------------


def test_plan_matches_the_owners_numbers(plan: Any) -> None:
    assert plan.capital == 5_000_000 and plan.margin_cap == 2_000_000
    assert plan.target_per_month / plan.capital == 0.04
    assert plan.max_positions == 16 and plan.max_per_side == 8
    assert plan.notional_cap == 2 * plan.capital and plan.risk.fall_warning == 1_200_000
    # The race keeps the limits of before, so the raise has to prove itself.
    old = {v.key: v for v in plan.race.frozen}["limits15"]
    assert (old.margin_cap, old.max_positions) == (1_500_000, 12)
    settings = load_settings(REPO_ROOT / "config")
    assert set(settings.markets["IN"].symbols) <= set(plan.contracts.margin_pct)
    assert "HAVELLS.NS" in plan.contracts.margin_pct
    assert [p.family for p in plan.plays] == ["ranking"]
    assert 0.5 < plan.plays[0].params["keep_rank"] < 1


def test_a_new_trade_uses_the_nearest_contract_with_room() -> None:
    settings = load_settings(REPO_ROOT / "config")
    service = FuturesService(settings, research=None)  # type: ignore[arg-type]
    assert service.expiry(dt.date(2026, 12, 18)) == dt.date(2026, 12, 29)
    assert service.expiry(dt.date(2026, 12, 21)) == dt.date(2027, 1, 25)
    for start in (dt.date(2027, 2, 1), dt.date(2027, 3, 15), dt.date(2027, 9, 20)):
        assert 9 <= (service.expiry(start) - start).days <= 45


def test_calendar_continues_into_2027() -> None:
    settings = load_settings(REPO_ROOT / "config")
    calendar = MarketCalendar("IN", settings.markets["IN"], settings.sessions)
    sessions = calendar.sessions_between(dt.date(2026, 12, 30), dt.date(2027, 1, 29))
    assert dt.date(2026, 12, 31) in sessions and dt.date(2027, 1, 4) in sessions
    assert dt.date(2027, 1, 26) not in sessions and dt.date(2027, 1, 2) not in sessions
    after_close = dt.datetime(2027, 1, 5, 11, 0, tzinfo=dt.UTC)
    assert calendar.last_completed_session(after_close) == dt.date(2027, 1, 5)
    assert calendar.is_open(dt.datetime(2027, 1, 5, 5, 0, tzinfo=dt.UTC))
    # Newer calendar libraries know 2027 themselves; only then does our own list stay silent.
    own_list = calendar._library_end < after_close.date()
    assert ("tentative" in (calendar.calendar_warning(after_close) or "")) == own_list


# -- the lab ----------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def universe(panels: Panels, plan: Any) -> futures_lab.Universe:
    names = list(panels.close.columns)
    return futures_lab.Universe(panels, dict.fromkeys(names, 6e5), dict.fromkeys(names, 18.0))


def idea(family: str = "momentum", **params: float) -> dict[str, Any]:
    return {
        "family": family,
        "params": params or {"lookback": 63, "share": 0.2},
        "exits": {"stop_atr": 2, "max_hold": 10},
        "hypothesis": "h",
    }


def test_ideas_outside_the_menu_are_refused(plan: Any) -> None:
    good = futures_lab.validate(idea(), plan)
    assert (
        futures_lab.key_of(good) == "momentum(lookback=63,share=0.2)|stop=2ATR|target=none|hold=10"
    )
    for bad in (
        {"family": "magic"},
        idea(lookback=9999, share=0.2),
        idea(lookback=63),
        idea() | {"exits": {"stop_atr": 2, "max_hold": 90}},
        idea() | {"exits": {"stop_atr": 2, "max_hold": 5, "leverage": 10}},
        "text",
    ):
        with pytest.raises(futures_lab.IdeaError):
            futures_lab.validate(bad, plan)


def test_gate_bar_rises_and_the_unseen_period_decides(plan: Any) -> None:
    rng = random.Random(1)
    months = {
        f"{y}-{m:02d}": 1.0 + rng.gauss(0, 2.5) for y in range(2010, 2026) for m in range(1, 13)
    }
    part = {"trades": 400, "avg_month_pct": 1.0}
    result = {
        "months": months,
        "dev": part,
        "validation": part,
        "final": {"trades": 40, "avg_month_pct": 0.5},
    }
    ok = futures_lab.gate(result, 10, plan)
    assert ok["result"] == "approved"
    assert futures_lab.gate(result, 10_000, plan)["lower_bound_pct"] < ok["lower_bound_pct"]
    lost = result | {"final": {"trades": 40, "avg_month_pct": -0.1}}
    assert futures_lab.gate(lost, 10, plan)["result"] == "failed"
    few = result | {"final": {"trades": 2, "avg_month_pct": 9.0}}
    assert futures_lab.gate(few, 10, plan)["result"] == "waiting"
    assert futures_lab.gate(result, 10, plan, [months])["result"] == "copy"
    weak = result | {"months": {k: v - 1.0 for k, v in months.items()}}
    assert futures_lab.gate(weak, 10, plan)["result"] == "screened out"


def test_a_lab_day_hides_the_unseen_period_and_counts_prior_tests(
    tmp_path: Path, plan: Any, universe: futures_lab.Universe
) -> None:
    def block(raw: dict[str, Any]) -> str:
        return "```json\n" + json.dumps(raw) + "\n```"

    a = FakeMember(
        "openrouter/a:free",
        [block(idea()) + block({"family": "magic"}), "I disagree. PROMOTE: T0001"],
    )
    b = FakeMember(
        "openrouter/b:free", [block(idea("reversal", lookback=5, share=0.2)), "PROMOTE: none"]
    )
    current = futures_lab.evaluate(futures_lab.validate(idea(), plan), plan, universe)["dev"]
    record = futures_lab.run_day(
        tmp_path, "2026-12-21", plan, universe, current, [a, b], [], rng=random.Random(2)
    )
    assert len(record["new_ideas"]) == 2 and len(record["rejected_proposals"]) == 1
    assert record["tests_counted"] == 2 + plan.lab.prior_tests
    assert all("final" not in i for i in record["new_ideas"])
    assert "unseen" not in " ".join(getattr(a, "prompts", []))
    assert len(record["gate"]) == 2
    text = (tmp_path / "days" / "2026-12-21" / "report.md").read_text(encoding="utf-8")
    assert "Awaiting the judge" in text
    assert futures_lab.verify_day(tmp_path, "2026-12-21", plan, universe) == []
    # A day stored without its stock list is re-tested on the watchlist stocks only.
    path = tmp_path / "days" / "2026-12-21" / "day.json"
    path.write_text(json.dumps({k: v for k, v in record.items() if k != "stocks"}))
    fewer = futures_lab.Universe(
        universe.panels, universe.values, universe.margins, list(universe.panels.close.columns)[:9]
    )
    assert futures_lab.verify_day(tmp_path, "2026-12-21", plan, fewer) != []


def test_approved_ideas_reach_the_account(
    tmp_path: Path, plan: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    ledger = Ledger()
    good = futures_lab.validate(idea(), plan)
    ledger.add_trial(futures_lab.key_of(good), good, "m", "d", "d", {}, None)
    ledger.approve("T0001", "2026-12-21", 0.2, 4)
    ledger.save(tmp_path)
    assert futures_lab.export(tmp_path, tmp_path / "data", "a/b") == 1
    monkeypatch.setattr("app.services.futures.REPO_ROOT", tmp_path)
    monkeypatch.setattr("app.services.exit_review.REPO_ROOT", tmp_path)
    service = FuturesService(load_settings(REPO_ROOT / "config"), research=None)  # type: ignore[arg-type]
    book = service.book()
    assert book[0][0].key == "lab_T0001" and book[0][3] == "approved"
    assert book[0][0].priority > max(p.priority for p, _, _, _ in book[1:])  # served first


# -- the account ------------------------------------------------------------------------------


def make_feed(panels: Panels, count: int, end: int | None = None) -> dict[str, Any]:
    """A nightly feed built from the synthetic panels: every stock listed in two contracts."""
    dates = list(panels.close.index)[:end][-count:]
    margins = load_settings(REPO_ROOT / "config").futures
    assert margins is not None
    names = list(margins.contracts.margin_pct)[: len(panels.close.columns)]
    rng, days = random.Random(8), {}
    for d in dates:
        quotes, ranks, signals = {}, {}, {}
        order = rng.sample(names, len(names))
        for name, column in zip(names, panels.close.columns, strict=True):
            bar = [float(getattr(panels, c)[column][d]) for c in ("open", "high", "low", "close")]
            months = [(d.year, d.month + k) for k in range(4)]
            ends = [dt.date(y + (m > 12), (m - 1) % 12 + 1, 25).isoformat() for y, m in months]
            quotes[name] = {
                "atr_pct": 2.0,
                "factor": 1.0,
                "spot": bar[3],
                "contracts": {e: [*bar, 500] for e in ends},
            }
            place = order.index(name)
            ranks[name] = (place + 1) / len(names)
            if place < 6 or place >= len(names) - 6:
                signals[name] = 0.01 if place >= len(names) - 6 else -0.01
        days[d.isoformat()] = {"nifty": 1.0, "quotes": quotes, "ranks": ranks, "signals": signals}
    last = dates[-1].isoformat()
    book = {"avg_month_pct": 1.0, "months_at_target": 0.2}
    return {
        "version": ranker.VERSION,
        "day": last,
        "made_at_utc": "2026-12-21T14:00:00Z",
        "days": days,
        "reasons": {},
        "outlook": {"day": last},
        "own_strategies": [],
        "tests": {
            "book": book,
            "plays": {},
            "shaken": {"avg_month_pct": 1.2, "months_at_target": 0.2},
            "fresh": {"accounts": 50, "lost": 0.2, "lowest_pct": -9.0},
        },
    }


@pytest.fixture
def account(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> tuple[FuturesService, Path, Any]:
    monkeypatch.setattr("app.services.futures.REPO_ROOT", tmp_path)
    monkeypatch.setattr("app.services.exit_review.REPO_ROOT", tmp_path)
    settings = load_settings(REPO_ROOT / "config")
    service = FuturesService(settings, research=None)  # type: ignore[arg-type]
    monkeypatch.setattr(service, "_index_change", lambda *_: 0.5)
    # Synthetic sessions are plain weekdays; the contract rule is tested on the real calendar.
    monkeypatch.setattr(service, "expiry", lambda d: _contract(d))
    db_engine = create_engine("sqlite://")
    Base.metadata.create_all(db_engine)
    return service, tmp_path / "data" / "futures-model.json", db_engine


def _contract(day: dt.date) -> dt.date:
    after = day + dt.timedelta(days=16)
    first = after.replace(day=25)
    return first if first >= after else (first + dt.timedelta(days=10)).replace(day=25)


def test_the_account_moves_day_by_day_and_reports(
    panels: Panels, account: tuple[FuturesService, Path, Any]
) -> None:
    service, path, db_engine = account
    now = dt.datetime(2026, 12, 21, 16, tzinfo=dt.UTC)
    with Session(db_engine) as db:
        assert "no nightly ranking" in service.update(db, now)["note"]
        nse_model.write_feed(path, make_feed(panels, 15, -40))
        assert len(service.update(db, now)["processed"]) == 1
        assert service.update(db, now)["processed"] == []  # a session is never run twice
        nse_model.write_feed(path, make_feed(panels, 45))
        assert len(service.update(db, now)["processed"]) == 40
        body = service.payload(db, now)
        json.dumps(body, allow_nan=False)
        view, rows = body["account"], body["by_strategy"]
        assert view["margin_used"] <= 1_000_000 and view["contract_value"] <= 5_300_000
        assert 0 < len(body["positions"]) <= 8 and body["fills"]
        assert {p["side"] for p in body["positions"]} == {"long", "short"}
        assert rows["total"]["total"] == pytest.approx(view["total_pnl"], abs=8)
        assert sum(m["profit"] for m in body["months"]) == pytest.approx(view["total_pnl"], abs=8)
        reasons = {f["reason"] for f in body["fills"] if f["action"] == "close"}
        assert "no longer ranked well" in reasons
        service.risk_update(db, now)
        desk = service.risk_payload(db, now)
        json.dumps(desk, allow_nan=False)
        assert {a["key"] for a in desk["alerts"]} >= {"fut_trial", "fut_falls", "fut_goal"}
        assert all(a["first_seen_utc"] for a in desk["alerts"])


def test_orders_of_a_dropped_strategy_are_replaced_before_the_open(
    panels: Panels, account: tuple[FuturesService, Path, Any]
) -> None:
    service, path, db_engine = account
    nse_model.write_feed(path, make_feed(panels, 5))
    evening = dt.datetime(2026, 12, 21, 18, tzinfo=dt.UTC)
    morning = dt.datetime(2026, 12, 22, 5, tzinfo=dt.UTC)  # the market is open
    with Session(db_engine) as db:
        service.update(db, evening)
        row = service._account(db)
        assert row is not None
        state = fut.State.from_json(json.loads(row.state_json))
        state.pending = [fut.Order("OLD.NS", "open", LONG, 1, 10, 1.0, None, 5, "gone", "r")]
        row.state_json = json.dumps(state.to_json())
        history = json.loads(row.history_json)
        history["plays"] = ["gone"]
        row.history_json = json.dumps(history)
        db.commit()
        service.update(db, morning)  # too late: the order stands
        assert "OLD.NS" in row.state_json
        assert service.update(db, evening)["strategies_changed"]
        after = fut.State.from_json(json.loads(row.state_json)).pending
        assert after and "OLD.NS" not in {o.symbol for o in after}
        assert all(o.strategy == "ranking" for o in after)
        assert not service.update(db, evening)["strategies_changed"]


def test_the_page_shows_todays_fills_before_the_evening_file(
    panels: Panels, account: tuple[FuturesService, Path, Any]
) -> None:
    service, path, db_engine = account
    now = dt.datetime(2026, 12, 22, 5, tzinfo=dt.UTC)
    with Session(db_engine) as db:
        nse_model.write_feed(path, make_feed(panels, 9, -1))
        service.update(db, now)
        row = service._account(db)
        assert row is not None
        saved = row.state_json
        before = service.payload(db, now)
        assert before["orders"] and not before["session_seen"]
        feed = service.feed()
        assert feed is not None
        today = dt.datetime.combine(row.last_session, dt.time(5)) + dt.timedelta(days=4)
        orders = {o["symbol"]: o for o in before["orders"]}
        late, hit = list(orders)[0], list(orders)[1]
        for symbol in orders:
            if symbol == late:
                continue  # its price has not arrived yet
            spot = feed["days"][feed["day"]]["quotes"][symbol]["spot"]
            up = 1 if orders[symbol]["side"] == LONG else -1
            low, high = spot * 0.99, spot * 1.01
            if symbol == hit:  # moves 20% against the trade: the stop is reached
                low, high = (spot * 0.8, high) if up > 0 else (low, spot * 1.2)
            db.add(
                LatestQuote(
                    symbol=symbol, market="IN", source="t", price=spot * 1.005, market_time=today
                )
            )
            db.add(SessionRange(symbol=symbol, date=today.date(), open=spot, high=high, low=low))
        db.commit()
        body = service.payload(db, now)
        json.dumps(body, allow_nan=False)
        assert [o["symbol"] for o in body["orders"]] == [late]
        assert {p["symbol"] for p in body["positions"]} == set(orders) - {late, hit}
        fills = [f for f in body["fills"] if f.get("estimate")]
        assert len([f for f in fills if f["action"] == "open"]) == len(orders) - 1
        assert [(f["symbol"], f["reason"]) for f in fills if f["action"] == "close"] == [
            (hit, "stop")
        ]
        rows = body["by_strategy"]["total"]
        assert rows["total"] == pytest.approx(body["account"]["total_pnl"], abs=8)
        assert sum(m["profit"] for m in body["months"]) == pytest.approx(
            body["account"]["total_pnl"], abs=8
        )
        p = body["positions"][0]
        assert p["price"] == pytest.approx(p["close_spot"], rel=1e-3) and p["price_as_of_utc"]
        assert row.state_json == saved  # an estimate for the page: nothing is stored


def test_a_late_first_price_is_not_a_missing_futures_price(
    panels: Panels, account: tuple[FuturesService, Path, Any]
) -> None:
    service, path, db_engine = account
    now = dt.datetime(2026, 12, 22, 5, tzinfo=dt.UTC)
    with Session(db_engine) as db:
        for back in (-2, -1):
            nse_model.write_feed(path, make_feed(panels, 9, back))
            service.update(db, now)
        row, feed = service._account(db), service.feed()
        assert row is not None and feed is not None
        state = fut.State.from_json(json.loads(row.state_json))
        late, *others = state.positions
        today = dt.datetime.combine(row.last_session, dt.time(5)) + dt.timedelta(days=4)
        for symbol in others:
            spot = feed["days"][feed["day"]]["quotes"][symbol]["spot"]
            db.add(
                LatestQuote(symbol=symbol, market="IN", source="t", price=spot, market_time=today)
            )
            db.add(SessionRange(symbol=symbol, date=today.date(), open=spot, high=spot, low=spot))
        for stored in (0, 2):  # really missing in the evening file: said as it is, not one more
            state.positions[late].missing = stored
            row.state_json = json.dumps(state.to_json())
            db.commit()
            body = service.payload(db, now)
            assert body["session_seen"]
            assert {p["symbol"]: p["no_price"] for p in body["positions"]}[late] == stored
            keys = {a["key"] for a in service.alerts(body)}
            assert {k for k in keys if k.startswith("fut_price")} == (
                {f"fut_price_{late}"} if stored else set()
            )


def test_flat_charges_are_paid_on_entry_only() -> None:
    c = Costs(0.03, 20, 0.05, 0.00183, 0.0001, 0.002, 18, 5, 0, 350, 200)
    assert [c.entry(1e6, n, selling=False) for n in (1, 2, 5)] == [350, 550, 1150]
    assert c.leaving(1e6, selling=True) == 0


def test_past_trades_are_charged_again_once_when_the_rates_change(
    panels: Panels, account: tuple[FuturesService, Path, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    service, path, db_engine = account
    now = dt.datetime(2026, 12, 21, 16, tzinfo=dt.UTC)
    flat = service.params
    assert (flat.costs.first_lot, flat.costs.extra_lot) == (350, 200)
    nse_model.write_feed(path, make_feed(panels, 5, -10))
    with Session(db_engine) as db:
        percent = replace(flat, costs=replace(flat.costs, first_lot=None))
        monkeypatch.setattr(service, "params", percent)
        service.update(db, now)
        nse_model.write_feed(path, make_feed(panels, 15))
        service.update(db, now)
        old = service.payload(db, now)
        assert any(f["action"] == "close" for f in old["fills"])
        monkeypatch.setattr(service, "params", flat)
        service.update(db, now)
        new = service.payload(db, now)
        entries = [f for f in new["fills"] if f["action"] == "open"]
        due = sum(350 + 200 * (f["lots"] - 1) for f in entries)
        assert new["charges"]["total"] == due and len(new["charges"]["rows"]) == len(entries)
        was = sum(f["charges"] for f in old["fills"])
        gain = new["account"]["total_pnl"] - old["account"]["total_pnl"]
        assert gain == pytest.approx(was - due, abs=2)
        total = new["by_strategy"]["total"]["total"]
        assert total == pytest.approx(new["account"]["total_pnl"], abs=12)
        assert new["series"][-1]["value"] == pytest.approx(new["account"]["value"], abs=2)
        service.update(db, now)
        assert service.payload(db, now)["account"] == new["account"]  # only once


def test_waiting_orders_can_be_entered_at_the_close(
    panels: Panels, account: tuple[FuturesService, Path, Any]
) -> None:
    service, path, db_engine = account
    now = dt.datetime(2026, 12, 22, 5, tzinfo=dt.UTC)
    with Session(db_engine) as db:
        assert service.enter_at_close(db, now)["entered"] == []
        nse_model.write_feed(path, make_feed(panels, 5, -1))
        service.update(db, now)
        waiting = len(service.payload(db, now)["orders"])
        assert waiting and len(service.enter_at_close(db, now)["entered"]) == waiting
        assert service.enter_at_close(db, now)["entered"] == []  # never twice
        body = service.payload(db, now)
        assert body["orders"] == [] and len(body["positions"]) == waiting
        day = service.feed()["day"]  # type: ignore[index]
        for f in body["fills"]:
            quote = service.feed()["days"][day]["quotes"][f["symbol"]]  # type: ignore[index]
            assert f["price"] == pytest.approx(next(iter(quote["contracts"].values()))[3], rel=1e-3)
            assert f["date"] == day and "at your request" in f["reason"]
        assert body["account"]["total_pnl"] < 0  # only charges and slippage so far
        nse_model.write_feed(path, make_feed(panels, 5))
        service.update(db, now)
        titles = [n["title"] for n in service.payload(db, now)["notes"]]
        assert any("changed the result by" in t for t in titles)


def test_the_ranking_comes_back_from_the_database(
    panels: Panels, account: tuple[FuturesService, Path, Any]
) -> None:
    service, path, db_engine = account
    with Session(db_engine) as db:
        service.keep_feed(db)  # nothing anywhere: nothing happens
        assert service.feed() is None
        nse_model.write_feed(path, make_feed(panels, 3))
        service.keep_feed(db)
        before = path.read_text(encoding="utf-8")
        path.unlink()
        service.keep_feed(db)
        assert path.read_text(encoding="utf-8") == before


def test_a_split_leaves_the_position_worth_the_same() -> None:
    p = opened(LONG).positions["A"]
    value, risk = p.mark * p.shares, (p.entry_price - p.stop) * p.shares
    fut.split(p, 0.2)
    assert p.mark * p.shares == pytest.approx(value) and p.entry_price == pytest.approx(20)
    assert (p.entry_price - p.stop) * p.shares == pytest.approx(risk)


def test_a_trade_closes_when_its_rank_fades() -> None:
    state = opened(LONG)
    fut.step(P, state, day(2), {"A": q(100)}, [], leave={"A": "no longer ranked well"})
    assert [(o.action, o.reason) for o in state.pending] == [("close", "no longer ranked well")]


def test_waiting_orders_take_up_places() -> None:
    state = fut.new_state(P)
    quotes = {s: q(100, sector=s) for s in "ABC"}
    fut.enter(P, state, day(0), quotes, [Signal("A", LONG, 1, PLAY)])
    fut.enter(P, state, day(0), quotes, [Signal(s, LONG, 1, PLAY) for s in "ABC"])
    assert [o.symbol for o in state.pending] == ["A", "B"]  # at most two longs


def test_season_reads_only_earlier_years() -> None:
    days = [d.date() for d in pd.bdate_range("2012-01-02", "2022-12-30")]
    prices = {"A": 100.0, "B": 100.0}
    rows = []
    for d in days:
        prices["A"] *= 1.004 if d.month == 3 else 1.0  # A rises every March
        rows.append(dict(prices))
    close = pd.DataFrame(rows, index=days)
    out = season(close, 10)
    assert out["A"][dt.date(2020, 3, 5)] > 0.005 > abs(out["A"][dt.date(2020, 8, 5)])
    assert (out.loc[: dt.date(2016, 12, 30)] == 0).all().all()  # fewer than five years known


def test_waiting_orders_are_decided_again_only_by_a_ranking_made_with_the_new_rules(
    panels: Panels, account: tuple[FuturesService, Path, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    service, path, db_engine = account
    now = dt.datetime(2026, 12, 22, 5, tzinfo=dt.UTC)
    monkeypatch.setattr(service, "_before_next_open", lambda *_: True)
    feed = make_feed(panels, 5)
    with Session(db_engine) as db:
        nse_model.write_feed(path, feed)  # made by older rules: they are not written in it
        service.update(db, now)
        first = {(o["side"], o["symbol"]) for o in service.payload(db, now)["orders"]}
        service.update(db, now)
        assert {(o["side"], o["symbol"]) for o in service.payload(db, now)["orders"]} == first
        today = feed["days"][feed["day"]]
        today["signals"] = {s: -v for s, v in today["signals"].items()}
        feed["picked_by"] = nse_model.picked_by(service.cfg)
        nse_model.write_feed(path, feed)
        service.update(db, now)
        body = service.payload(db, now)
        second = {(o["side"], o["symbol"]) for o in body["orders"]}
        assert second and not second & first
        assert sum("decided again" in n["title"] for n in body["notes"]) == 1
        service.update(db, now)
        notes = service.payload(db, now)["notes"]
        assert sum("decided again" in n["title"] for n in notes) == 1  # only once


def test_after_the_open_waiting_orders_stay(
    panels: Panels, account: tuple[FuturesService, Path, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    service, path, db_engine = account
    now = dt.datetime(2026, 12, 22, 5, tzinfo=dt.UTC)
    monkeypatch.setattr(service, "_before_next_open", lambda *_: False)
    feed = make_feed(panels, 5)
    with Session(db_engine) as db:
        nse_model.write_feed(path, feed)
        service.update(db, now)
        first = {(o["side"], o["symbol"]) for o in service.payload(db, now)["orders"]}
        today = feed["days"][feed["day"]]
        today["signals"] = {s: -v for s, v in today["signals"].items()}
        feed["picked_by"] = nse_model.picked_by(service.cfg)
        nse_model.write_feed(path, feed)
        service.update(db, now)
        assert {(o["side"], o["symbol"]) for o in service.payload(db, now)["orders"]} == first


def test_a_ranking_made_by_other_rules_is_out_of_date(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app import nse

    cfg = load_settings(REPO_ROOT / "config").futures
    assert cfg is not None
    monkeypatch.setattr(nse, "last_published", lambda _now: dt.date(2026, 12, 24))
    path, now = tmp_path / "feed.json", dt.datetime(2026, 12, 24, 16, tzinfo=dt.UTC)
    feed: dict[str, Any] = {"version": ranker.VERSION, "day": "2026-12-24"}
    nse_model.write_feed(path, feed)
    assert nse.due(path, now)
    nse_model.write_feed(path, feed | {"picked_by": nse_model.picked_by(cfg)})
    assert not nse.due(path, now)


def test_every_tradable_stock_has_a_sector() -> None:
    """The limit per sector passed over 48 stocks, banks among them, that had none on file."""
    cfg = load_settings(REPO_ROOT / "config").futures
    assert cfg is not None
    names = [n for group in cfg.contracts.sectors.values() for n in group]
    assert len(names) == len(set(names))
    assert {f"{n}.NS" for n in names} == set(cfg.contracts.margin_pct)


def test_trades_from_before_ranges_were_kept_get_them_from_the_feed() -> None:
    bars = {"2026-01-05": (104, 99), "2026-01-06": (108, 97), "2026-01-07": (103, 90)}
    days = {
        d: {"quotes": {"A": {"factor": 1.0, "contracts": {"2026-01-27": [100, h, low, 100, 10]}}}}
        for d, (h, low) in bars.items()
    }
    common = {"symbol": "A", "side": SHORT, "lots": 1, "shares": 10, "contract": "2026-01-27"}
    history: dict[str, Any] = {
        "fills": [
            common | {"action": "open", "date": "2026-01-05", "price": 100.0},
            common | {"action": "close", "date": "2026-01-07", "price": 98.0},
        ]
    }
    state = fut.new_state(P)
    fill = FuturesService._earlier_ranges
    assert fill(state, history, days, "2026-01-07")
    done = history["fills"][1]  # the day it closed at the open does not count
    assert (done["best_pct"], done["worst_pct"], done["made_pct"]) == (3, -8, 2)
    assert not fill(state, history, days, "2026-01-07")


def test_no_total_stop_but_a_warning_for_a_fall_beyond_the_tests(
    panels: Panels, account: tuple[FuturesService, Path, Any]
) -> None:
    real = load_settings(REPO_ROOT / "config").futures
    assert real is not None and real.risk.total_loss_limit is None
    limits = nse_model.account_params(real)
    wide = Play("w", "Wide", stop_atr=45.0, target_r=None, max_hold=20)
    state = fut.new_state(limits)
    state.cash -= 3_000_000
    fut.step(limits, state, day(0), {"A": q(100)}, [Signal("A", LONG, 1, wide)])
    assert not state.stopped and not state.halted_month
    service, path, db_engine = account
    nse_model.write_feed(path, make_feed(panels, 5))
    now = dt.datetime(2026, 12, 22, 5, tzinfo=dt.UTC)
    with Session(db_engine) as db:
        service.update(db, now)
        body = service.payload(db, now)
    warning = service.cfg.risk.fall_warning
    for fall, expected in ((warning - 1, False), (warning, True)):
        # From the highest value, so earlier profits count as well.
        body["series"] = [{"date": "2026-12-01", "value": 6_000_000}]
        body["account"] |= {"value": 6_000_000 - fall}
        found = {a["key"]: a["severity"] for a in service.alerts(body)}
        assert (found.get("fut_broken") == "CRITICAL") is expected
