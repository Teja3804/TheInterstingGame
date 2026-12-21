"""The long/short futures plan: engine on hand-built prices, plan settings, lab and service."""

from __future__ import annotations

import datetime as dt
import json
import random
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.config import REPO_ROOT, Settings, load_settings
from app.core import futures as fut
from app.core import learned
from app.core.futures import LONG, SHORT, Costs, Params, Play, Quote, Signal
from app.core.futures_backtest import monthly_profit, run, summary
from app.core.futures_strategies import FAMILIES, Panels, season
from app.db import Base
from app.lab import futures_lab
from app.lab.ledger import Ledger
from app.services import futures_model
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
    assert plan.capital == 5_000_000 and plan.margin_cap == 1_000_000
    assert plan.target_per_month / plan.capital == 0.04
    assert plan.max_positions == 4
    settings = load_settings(REPO_ROOT / "config")
    market = settings.markets["IN"]
    known = {*market.symbols, *market.research_symbols}
    assert set(market.symbols) <= set(plan.contracts.stocks) <= known
    assert "HAVELLS.NS" in plan.contracts.stocks
    for play in plan.plays:
        if play.family == "learned":
            assert set(play.params) == {"top"}
        else:
            assert set(play.params) == set(plan.lab.families[play.family].params)


def test_contract_always_outlives_the_trade(plan: Any) -> None:
    settings = load_settings(REPO_ROOT / "config")
    service = FuturesService(settings, research=None)  # type: ignore[arg-type]
    calendar = service._calendar()
    assert service.expiry(dt.date(2026, 12, 21), 10) == dt.date(2027, 1, 25)
    assert service.lot("INFY.NS", dt.date(2026, 12, 29)) == 400
    assert service.lot("INFY.NS", dt.date(2027, 1, 25)) == 500
    for start in (
        dt.date(2026, 12, 21),
        dt.date(2027, 2, 1),
        dt.date(2027, 3, 15),
        dt.date(2027, 9, 20),
    ):
        for hold in (5, 10, 21):
            sessions = calendar.sessions_between(
                start + dt.timedelta(days=1), start + dt.timedelta(days=60)
            )
            assert service.expiry(start, hold) >= sessions[hold]  # the exit open


def test_calendar_continues_into_2027() -> None:
    settings = load_settings(REPO_ROOT / "config")
    calendar = MarketCalendar("IN", settings.markets["IN"], settings.sessions)
    sessions = calendar.sessions_between(dt.date(2026, 12, 30), dt.date(2027, 1, 29))
    assert dt.date(2026, 12, 31) in sessions and dt.date(2027, 1, 4) in sessions
    assert dt.date(2027, 1, 26) not in sessions and dt.date(2027, 1, 2) not in sessions
    after_close = dt.datetime(2027, 1, 5, 11, 0, tzinfo=dt.UTC)
    assert calendar.last_completed_session(after_close) == dt.date(2027, 1, 5)
    assert calendar.is_open(dt.datetime(2027, 1, 5, 5, 0, tzinfo=dt.UTC))
    assert "tentative" in (calendar.calendar_warning(after_close) or "")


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
    service = FuturesService(load_settings(REPO_ROOT / "config"), research=None)  # type: ignore[arg-type]
    book = service.book()
    assert book[0][0].key == "lab_T0001" and book[0][3] == "approved"
    assert book[0][0].priority > max(p.priority for p, _, _, _ in book[1:])  # served first


# -- the account ------------------------------------------------------------------------------


class FakeResearch:
    """Stands in for ResearchService: one market built from the synthetic panels."""

    def __init__(self, panels: Panels, settings: Settings) -> None:
        from types import SimpleNamespace as N

        assert settings.futures is not None
        self.names = list(settings.futures.contracts.stocks)[: len(panels.close.columns)]
        symbols = {}
        for name, column in zip(self.names, panels.close.columns, strict=True):
            frame = pd.DataFrame(
                {
                    c: getattr(panels, c)[column]
                    for c in ("open", "high", "low", "close", "volume", "atr")
                }
            )
            symbols[name] = N(
                frame=frame, data=N(frame=frame.drop(columns="atr")), sector=panels.sectors[column]
            )
        self.market = N(
            symbols=symbols,
            wide={},
            last_completed=None,
            benchmark=N(adjusted=pd.DataFrame({"close": panels.index}), empty=False),
        )

    def build(self, _db: Any, _now: Any) -> dict[str, Any]:
        return {"IN": self.market}

    def add_research_symbols(self, _db: Any, market: Any) -> Any:
        return market


def test_the_account_moves_day_by_day_and_reports(
    panels: Panels, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("app.services.futures.REPO_ROOT", tmp_path)
    settings = load_settings(REPO_ROOT / "config")
    research = FakeResearch(panels, settings)
    service = FuturesService(settings, research)  # type: ignore[arg-type]
    db_engine = create_engine("sqlite://")
    Base.metadata.create_all(db_engine)
    dates = list(panels.close.index)
    now = dt.datetime(2026, 12, 21, 12, tzinfo=dt.UTC)
    with Session(db_engine) as db:
        research.market.last_completed = dates[-41]
        assert service.update(db, now)["processed"] == [dates[-41].isoformat()]
        assert service.update(db, now)["processed"] == []  # a session is never run twice
        research.market.last_completed = dates[-1]
        assert len(service.update(db, now)["processed"]) == 40
        body = service.payload(db, now)
        json.dumps(body, allow_nan=False)
        assert body["outlook"]["day"] == dates[-1].isoformat() and body["outlook"]["best"]
        assert all("stands_out" in r for r in body["outlook"]["best"] + body["outlook"]["worst"])
        assert body["backtest"]["compare"]["random_runs"] == 5
        account, rows = body["account"], body["by_strategy"]
        assert account["margin_used"] <= 1_000_000
        assert len(body["positions"]) <= 4 and body["fills"]
        assert rows["total"]["total"] == pytest.approx(account["total_pnl"], abs=5)
        assert sum(m["profit"] for m in body["months"]) == pytest.approx(
            account["total_pnl"], abs=5
        )
        service.risk_update(db, now)
        desk = service.risk_payload(db, now)
        json.dumps(desk, allow_nan=False)
        assert {a["key"] for a in desk["alerts"]} >= {"fut_trial"}
        assert all(a["first_seen_utc"] for a in desk["alerts"])


def test_orders_of_a_dropped_strategy_are_replaced_before_the_open(
    panels: Panels, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("app.services.futures.REPO_ROOT", tmp_path)
    settings = load_settings(REPO_ROOT / "config")
    research = FakeResearch(panels, settings)
    service = FuturesService(settings, research)  # type: ignore[arg-type]
    db_engine = create_engine("sqlite://")
    Base.metadata.create_all(db_engine)
    last = panels.close.index[-1]
    research.market.last_completed = last
    evening = dt.datetime(2026, 12, 21, 18, tzinfo=dt.UTC)
    morning = dt.datetime(2026, 12, 22, 5, tzinfo=dt.UTC)  # the market is open
    with Session(db_engine) as db:
        service.update(db, evening)
        account = service._account(db)
        assert account is not None
        state = fut.State.from_json(json.loads(account.state_json))
        old = fut.Order("OLD.NS", "open", LONG, 1, 10, 1.0, None, 5, "gone", "r")
        state.pending = [old]
        account.state_json = json.dumps(state.to_json())
        history = json.loads(account.history_json)
        history["plays"] = ["gone"]
        account.history_json = json.dumps(history)
        db.commit()
        service.update(db, morning)  # too late: the order stands
        assert "OLD.NS" in account.state_json
        assert service.update(db, evening)["strategies_changed"]
        after = fut.State.from_json(json.loads(account.state_json)).pending
        assert after and "OLD.NS" not in {o.symbol for o in after}
        assert all(o.strategy in {"learned", "big_move"} for o in after)
        assert not service.update(db, evening)["strategies_changed"]


def test_waiting_orders_take_up_places() -> None:
    state = fut.new_state(P)
    quotes = {s: q(100, sector=s) for s in "ABC"}
    fut.enter(P, state, day(0), quotes, [Signal("A", LONG, 1, PLAY)])
    fut.enter(P, state, day(0), quotes, [Signal(s, LONG, 1, PLAY) for s in "ABC"])
    assert [o.symbol for o in state.pending] == ["A", "B"]  # at most two longs


# -- the learned strategy -----------------------------------------------------------------------


@pytest.fixture(scope="module")
def paid(panels: Panels) -> list[learned.Dividend]:
    return [learned.Dividend("S1", dt.date(y, 6, 15), 2.0) for y in range(2022, 2027)]


def test_scores_never_use_later_data(panels: Panels, paid: list[learned.Dividend]) -> None:
    full = learned.walk_forward(panels, paid)
    cut = panels.close.index[-60]
    early = learned.walk_forward(panels.until(cut), paid)
    assert full.loc[cut].notna().all()
    pd.testing.assert_frame_equal(full.loc[:cut], early)
    # Scoring only the new sessions gives the same scores as scoring everything.
    later = learned.walk_forward(panels, paid, cut)
    pd.testing.assert_frame_equal(full.loc[cut:], later.loc[cut:])


def test_the_model_finds_a_real_pattern(panels: Panels) -> None:
    """Stocks S0..S4 are made to rise steadily: they must end up ranked above the rest."""
    lift = pd.DataFrame(0.0, panels.close.index, panels.close.columns)
    lift[[f"S{i}" for i in range(5)]] = 0.003
    grow = (1 + lift).cumprod()
    better = Panels(
        *(f * grow for f in (panels.open, panels.high, panels.low, panels.close)),
        panels.volume,
        panels.atr * grow,
        panels.index,
        panels.sectors,
    )
    scores = learned.walk_forward(better, []).iloc[-250:].mean()
    assert (
        scores[[f"S{i}" for i in range(5)]].mean()
        > scores[[f"S{i}" for i in range(5, 20)]].mean() + 0.2
    )


def test_picks_short_only_below_the_market_average(panels: Panels) -> None:
    rng = random.Random(3)
    scores = panels.close.map(lambda _: rng.random())
    out = learned.picks(panels, scores, 3, list(panels.close.columns)[:10])
    rising = panels.index > panels.index.rolling(100).mean()
    assert (out[rising] >= 0).all().all() and (out[~rising].iloc[100:] < 0).any(axis=1).all()
    assert (out > 0).sum(axis=1).max() == 3 and not out.iloc[:, 10:].any().any()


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


def test_stored_scores_survive_and_old_ones_never_change(
    panels: Panels, paid: list[learned.Dividend]
) -> None:
    db_engine = create_engine("sqlite://")
    Base.metadata.create_all(db_engine)
    with Session(db_engine) as db:
        first = futures_model.update_scores(db, panels.until(panels.close.index[-4]), paid)
        kept = futures_model.stored_scores(db)
        assert (kept - first).abs().max().max() < 1e-4 and list(kept.index) == list(first.index)
        both = futures_model.update_scores(db, panels, paid)
        assert len(both) == len(first) + 3
        pd.testing.assert_frame_equal(both.iloc[:-3], kept)
