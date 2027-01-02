"""The PAPER account on Nifty options. All prices here are synthetic."""

from __future__ import annotations

import datetime as dt
import json
import math
from dataclasses import replace
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.config import REPO_ROOT, load_settings
from app.core import nifty_options as core
from app.core import nifty_swings as sw
from app.core import option_math as om
from app.models import Base
from app.providers.nse import NseError
from app.providers.nse_intraday import (
    OPENS,
    NseDay,
    NseIntraday,
    Trace,
    parse_expiries,
    parse_trace,
    parse_yahoo,
)
from app.services.nifty_options import NiftyOptionsService, clock, plan_rules

SETTINGS = load_settings(REPO_ROOT / "config")
assert SETTINGS.futures is not None and SETTINGS.futures.nifty_options is not None
CFG = SETTINGS.futures.nifty_options
RULES = plan_rules(CFG)
EVE, END = dt.date(2027, 1, 4), dt.date(2027, 1, 5)


class Made:
    """A session with a given path; options follow Black's formula at a given volatility."""

    def __init__(
        self, path: dict[int, float], volatility: float, days: float, gaps: Any = ()
    ) -> None:
        self.path, self.volatility, self.days, self.gaps = path, volatility, days, set(gaps)

    def index(self, minute: int) -> float:
        return self.path[max(m for m in self.path if m <= minute)]

    def price(self, expiry: dt.date, strike: float, kind: str, minute: int) -> float | None:
        years = (self.days - minute / 375) / 365
        at = om.value(self.index(minute), strike, years, self.volatility, kind == core.CALL)
        return max(round(at, 2), 0.05)

    def fill(self, expiry: dt.date, strike: float, kind: str, minute: int) -> float | None:
        return None if minute in self.gaps else self.price(expiry, strike, kind, minute)


def plan(left: int, d: float) -> core.Plan:
    return core.Plan(END if left == 0 else EVE, END, left, lambda *_: d)


def opened(d: float = 1.2, market: Made | None = None) -> tuple[core.State, core.Session]:
    state = core.State(value=RULES.capital)
    return state, core.run(RULES, state, plan(1, d), market or Made({0: 25310.0}, 0.13, 2.0))


def test_it_sells_at_1520_the_day_before_expiry_when_options_are_dear() -> None:
    state, seen = opened()
    assert {(x.kind, x.strike, x.shares) for x in state.legs} == {
        ("call", 25400.0, -975.0),
        ("put", 25200.0, -975.0),
        ("call", 26050.0, 975.0),
        ("put", 24550.0, 975.0),
    }
    assert {f.minute for f in seen.fills} == {366} and clock(365) == "15:20"
    assert seen.gauges == [(365, 1.2)] and state.expiry == "2027-01-05" and seen.finished
    # Only the gap and the charges are lost at first.
    state = core.State(value=RULES.capital)
    seen = core.run(RULES, state, plan(1, 1.2), Made({0: 25310.0}, 0.13, 2.0), 366)
    assert state.value == pytest.approx(RULES.capital - sum(f.costs for f in seen.fills))
    assert opened(0.99)[0].legs == [] and "0.99" in opened(0.99)[1].notes[0]


def test_nothing_is_sold_on_other_days() -> None:
    for left in (0, 2, 3):
        state = core.State(value=RULES.capital)
        seen = core.run(RULES, state, plan(left, 3.0), Made({0: 25310.0}, 0.13, left + 1.0))
        assert not seen.fills and not seen.gauges


def test_everything_is_closed_at_1520_on_expiry_day() -> None:
    state, _ = opened()
    seen = core.run(RULES, state, plan(0, 1.1), Made({0: 25310.0}, 0.13, 1.0))
    assert state.legs == [] and state.expiry is None
    assert {(f.minute, f.reason) for f in seen.fills} == {(366, "expiry day, 15:20")}
    assert state.value > RULES.capital + 50_000  # a quiet day: the premium is kept


def test_cheap_options_the_next_morning_end_the_trade() -> None:
    state, _ = opened()
    seen = core.run(RULES, state, plan(0, 0.7), Made({0: 25310.0}, 0.13, 1.0))
    assert {f.minute for f in seen.fills} == {6} and "0.70" in seen.fills[0].reason


def test_strikes_follow_nifty_after_150_points_and_the_protection_stays() -> None:
    state, _ = opened()
    quiet = core.run(RULES, replace(state, legs=[*state.legs]), plan(0, 1.1), Made({0: 25310.0, 60: 25455.0}, 0.13, 1.0), 100)  # fmt: skip
    assert not quiet.fills  # 145 points
    state, _ = opened()
    loose = replace(RULES, stop_pct=5.0)
    seen = core.run(loose, state, plan(0, 1.1), Made({0: 25310.0, 60: 25465.0}, 0.13, 1.0), 100)
    assert {(x.kind, x.strike) for x in state.legs} == {
        ("call", 25550.0),
        ("put", 25350.0),
        ("call", 26050.0),
        ("put", 24550.0),
    }
    assert len(seen.fills) == 4 and state.centre == 25465.0
    assert "+1" in seen.fills[0].reason


def test_the_day_stop_includes_the_night() -> None:
    state, _ = opened()
    before = state.value
    seen = core.run(RULES, state, plan(0, 1.1), Made({0: 25700.0}, 0.13, 1.0))
    assert seen.stopped and state.legs == [] and len(seen.fills) == 4
    limit = RULES.stop_pct / 100 * 25700 * 975
    assert before - state.value > limit
    # The far call stops the loss: a 10% jump costs less than the distance between the strikes.
    state, _ = opened()
    assert -core.if_moved(state, 25310.0, EVE, 0.10) < (26050 - 25400) * 975
    assert -core.if_moved(state, 25310.0, EVE, -0.10) < (25200 - 24550) * 975


def test_an_order_waits_until_every_price_is_there() -> None:
    state, seen = opened(1.2, Made({0: 25310.0}, 0.13, 2.0, gaps=(365, 366)))
    assert {f.minute for f in seen.fills} == {368} and len(state.legs) == 4
    state, seen = opened(1.2, Made({0: 25310.0}, 0.13, 2.0, gaps=range(365, 375)))
    assert not state.legs and not seen.finished and state.value == RULES.capital


def test_the_margin_limit_cuts_the_size() -> None:
    small = replace(RULES, margin_cap=1_000_000.0)
    state = core.State(value=RULES.capital)
    core.run(small, state, plan(1, 1.2), Made({0: 25310.0}, 0.13, 2.0))
    lots = -min(x.shares for x in state.legs) / RULES.lot_size
    assert 1 <= lots < 15
    assert core.margin(small, state.legs, 25310.0, EVE, END, True) <= 1_000_000
    bare = [x for x in state.legs if x.shares < 0]
    assert core.margin(small, bare, 25310.0, EVE, END, True) > core.margin(
        small, state.legs, 25310.0, EVE, END, True
    )


def test_an_index_that_stands_still_does_not_hide_a_move() -> None:
    class Auction(Made):
        """Nifty stops at 25310 but its options already trade 200 points higher."""

        def price(self, expiry: dt.date, strike: float, kind: str, minute: int) -> float | None:
            years = (self.days - minute / 375) / 365
            return round(om.value(25510.0, strike, years, 0.13, kind == core.CALL), 2)

    state, _ = opened(1.2, Auction({0: 25310.0}, 0.13, 2.0))
    assert abs(state.centre - 25510) < 10
    assert {x.strike for x in state.legs if x.shares < 0} == {25600.0, 25400.0}


def test_what_is_left_at_expiry_is_worth_what_it_is_in_the_money() -> None:
    state, _ = opened()
    fills = core.settle(RULES, state, END, 25450.0, core.SETTLED)
    assert {f.strike: f.price for f in fills} == {25400: 50, 25200: 0, 26050: 0, 24550: 0}
    assert state.legs == []


# -- the forecast ----------------------------------------------------------------------------


def _rows(count: int, day: float = 4e-5, night: float = 2e-5) -> list[sw.Swing]:
    days = pd.bdate_range(end="2027-01-01", periods=count)
    wave = [1 + 0.5 * math.sin(i / 7) for i in range(count)]
    return [
        sw.Swing(d.date().isoformat(), day * w, night * w, 25000.0 + i % 9)
        for i, (d, w) in enumerate(zip(days, wave, strict=True))
    ]


def test_a_swing_is_the_sum_of_squared_five_minute_moves() -> None:
    line = [100.0] * 5 + [101.0] * 370
    found = sw.measure("2027-01-04", 100.0, line, 99.0)
    assert found.day == pytest.approx(math.log(1.01) ** 2)
    assert found.night == pytest.approx(math.log(100 / 99) ** 2) and found.close == 101.0


def test_the_forecast_reads_nothing_later_and_scales_with_the_swings() -> None:
    rows = _rows(600)
    one = sw.forecast(rows, "2027-01-01")
    assert one is not None and 1.5e-5 < one.day < 7e-5 and one.night == pytest.approx(0.5, abs=0.01)
    assert sw.forecast(rows[:100], "2027-01-01") is None
    wild = [*rows[:-3], *(r._replace(day=r.day * 9) for r in rows[-3:])]
    more = sw.forecast(wild, "2027-01-01")
    assert more is not None and more.day > 1.2 * one.day
    assert sw.half_year_of("2027-06-30") == "2027-01-01"
    assert sw.half_year_of("2027-07-01") == "2027-07-01"


def test_the_gauge_compares_the_straddle_with_the_expected_swing() -> None:
    profile = CFG.day_profile
    assert sw.share_left(0, profile) == pytest.approx(1.0)
    assert sw.share_left(375, profile) == 0.0 and 0 < sw.share_left(365, profile) < 0.03
    swing = 0.01
    assert sw.dearness(0.798 * swing * 25000, 25000, swing**2) == pytest.approx(1.0)
    assert sw.dearness(2 * 0.798 * swing * 25000, 25000, swing**2) == pytest.approx(4.0)


# -- NSE's charts ----------------------------------------------------------------------------


def _ms(day: dt.date, second: int) -> int:
    return ((day - dt.date(1970, 1, 1)).days * 86400 + second) * 1000


def test_charts_are_read_in_indian_time() -> None:
    text = json.dumps(
        {"grapthData": [[_ms(EVE, OPENS), 77], [_ms(EVE, OPENS + 19), 72.7], [_ms(EVE, 0), 0]]}
    )
    trace, _ = parse_trace(text)
    assert trace == Trace(EVE, [OPENS, OPENS + 19], [77.0, 72.7])
    for bad in ("", "{}", '{"grapthData": []}', '{"grapthData": [["x"]]}'):
        with pytest.raises(NseError):
            parse_trace(bad)
    assert parse_expiries('{"expiryDates": ["12-Jan-2027", "05-Jan-2027"]}')[0] == END


def test_an_order_gets_the_first_trade_after_the_minute() -> None:
    class Source(NseIntraday):
        def option(self, expiry: dt.date, strike: float, kind: str) -> Trace:
            if strike == 1:
                return Trace(dt.date(2027, 1, 1), [OPENS], [9.0])  # still yesterday's chart
            return Trace(EVE, [OPENS + 50, OPENS + 65, OPENS + 4000], [10.0, 11.0, 12.0])

    points = [(OPENS - 400, 99.0), (OPENS + 59, 100.0), (OPENS + 179, 102.0)]
    trace = Trace(EVE, [s for s, _ in points], [p for _, p in points])
    day = NseDay(Source(), trace, ["PO", "NM", "NM"])
    assert day.open == 99.0 and day.known == 3 and day.closes() == [100.0, 100.0, 102.0]
    assert day.price(END, 5, "call", 0) == 10.0 and day.fill(END, 5, "call", 0) == 11.0
    assert day.price(END, 5, "call", 1) == 11.0
    assert day.fill(END, 5, "call", 1) is None and day.price(END, 5, "call", 30) is None
    assert day.price(END, 1, "call", 0) is None


def test_yahoo_fills_a_missed_session() -> None:
    start = _ms(EVE, OPENS) // 1000 - 19800
    body = {
        "meta": {"gmtoffset": 19800},
        "timestamp": [start, start + 300, start + 600],
        "indicators": {"quote": [{"open": [1.0, 2.0, None], "close": [2.0, 3.0, None]}]},
    }
    found = parse_yahoo(json.dumps({"chart": {"result": [body]}}))
    assert found == {"2027-01-04": (1.0, [2.0, 3.0], 3.0)}


# -- the account -----------------------------------------------------------------------------


class FakeDay(NseDay):
    def __init__(self, day: dt.date, market: Made, known: int) -> None:
        self.day, self.open, self.known, self.failed = day, market.index(0), known, []
        self._made = market

    def index(self, minute: int) -> float | None:
        return self._made.index(minute) if minute < self.known else None

    def closes(self) -> list[float]:
        return [self._made.index(m) for m in range(self.known)]

    def price(self, expiry: dt.date, strike: float, kind: str, minute: int) -> float | None:
        return self._made.price(expiry, strike, kind, minute)

    def fill(self, expiry: dt.date, strike: float, kind: str, minute: int) -> float | None:
        found = self._made.fill(expiry, strike, kind, minute)
        return found if minute + 1 < self.known or self.known == sw.MINUTES else None


class FakeSource:
    def __init__(self) -> None:
        self.day: FakeDay | None = None

    def expiries(self) -> list[dt.date]:
        return [END, dt.date(2027, 1, 12), dt.date(2027, 1, 19)]

    def today(self) -> NseDay:
        if self.day is None:
            raise NseError("live prices: HTTP 503")
        return self.day

    def earlier(self) -> dict[str, tuple[float, list[float], float]]:
        raise NseError("nothing")


@pytest.fixture
def account(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[NiftyOptionsService, FakeSource, Any]:
    (tmp_path / "data").mkdir()
    pd.DataFrame(_rows(600), columns=list(sw.Swing._fields)).to_parquet(
        tmp_path / "data" / "nifty-swings.parquet"
    )
    monkeypatch.setattr("app.services.nifty_options.REPO_ROOT", tmp_path)
    source, engine = FakeSource(), create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return NiftyOptionsService(SETTINGS, source), source, engine


def _utc(day: dt.date, hour: int, minute: int) -> dt.datetime:
    return dt.datetime(day.year, day.month, day.day, hour, minute, tzinfo=dt.UTC)


def test_the_account_lives_through_a_week(
    account: tuple[NiftyOptionsService, FakeSource, Any],
) -> None:
    service, source, engine = account
    with Session(engine) as db:
        weekend = _utc(dt.date(2027, 1, 2), 5, 0)
        assert "503" in service.update(db, weekend)["note"]
        page = service.payload(db, weekend)
        assert page["account"]["value"] == 5_000_000 and page["open"] is None
        assert "503" in page["problem"]
        # Monday morning: nothing to do, and the page says when the next decision is.
        quiet = Made({0: 25310.0}, 0.16, 2.0)
        source.day = FakeDay(EVE, quiet, 60)
        service.update(db, _utc(EVE, 4, 50))
        page = service.payload(db, _utc(EVE, 4, 50))
        assert page["next_sale"] == {"date": "2027-01-04", "time": "15:20", "expiry": "2027-01-05"}
        assert page["gauge_now"] > 1 and page["open"] is None
        # 15:25: sold, but the day is not final.
        source.day = FakeDay(EVE, quiet, 371)
        service.update(db, _utc(EVE, 9, 56))
        page = service.payload(db, _utc(EVE, 9, 56))
        assert page["open"]["lots"] == 15 and len(page["open"]["legs"]) == 4
        assert 2_000_000 < page["account"]["margin_used"] < 3_000_000
        assert service._account(db).last_session == dt.date(2027, 1, 1)  # type: ignore[union-attr]
        early = page["trades"][0]["orders"]
        # After the close the same trades become final; repeating changes nothing.
        source.day = FakeDay(EVE, quiet, sw.MINUTES)
        assert service.update(db, _utc(EVE, 10, 10))["processed"] == ["2027-01-04"]
        assert service.update(db, _utc(EVE, 11, 0))["processed"] == []
        page = service.payload(db, _utc(EVE, 11, 0))
        assert page["trades"][0]["orders"] == early and page["next_sale"]["date"] == "2027-01-11"
        assert service.loss_if(db, -0.05) < -300_000 and service.loss_if(db, 0.0) == 0
        # Expiry day.
        source.day = FakeDay(END, Made({0: 25330.0}, 0.16, 1.0), sw.MINUTES)
        service.update(db, _utc(END, 10, 10))
        page = service.payload(db, _utc(END, 10, 10))
        assert page["open"] is None and page["account"]["closed"] == 1
        # What the week made is what the account gained.
        gained = page["account"]["value"] - 5_000_000
        assert gained > 0 and abs(page["trades"][0]["pnl"] - gained) <= 2
        assert [g["left"] for g in page["gauges"]] == [0, 1]


def test_a_day_nobody_read_is_reported_and_an_ended_option_settled(
    account: tuple[NiftyOptionsService, FakeSource, Any],
) -> None:
    service, source, engine = account
    with Session(engine) as db:
        source.day = None
        service.update(db, _utc(dt.date(2027, 1, 2), 5, 0))
        source.day = FakeDay(EVE, Made({0: 25310.0}, 0.16, 2.0), sw.MINUTES)
        service.update(db, _utc(EVE, 10, 10))
        row = service._account(db)
        assert row is not None
        history = json.loads(row.history_json)
        history["swings"].append([END.isoformat(), 4e-5, 2e-5, 25480.0])
        row.history_json = json.dumps(history)
        day = dt.date(2027, 1, 6)
        source.day = FakeDay(day, Made({0: 25500.0}, 0.16, 6.0), sw.MINUTES)
        service.update(db, _utc(day, 10, 10))
        page = service.payload(db, _utc(day, 10, 10))
        assert (
            page["open"] is None and page["notes"][0]["title"] == "Prices of this day were missed"
        )
        prices = {(o["strike"], o["action"]): o["price"] for o in page["trades"][0]["orders"]}
        assert prices[25400.0, "buy"] == 80.0


def test_a_missing_session_in_the_swings_means_no_gauge(
    account: tuple[NiftyOptionsService, FakeSource, Any],
) -> None:
    service, _, _ = account
    history: dict[str, Any] = {"swings": []}
    assert service._swings(history, EVE) and not service._swings(history, END)
