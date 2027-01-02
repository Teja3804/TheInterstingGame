"""The PAPER accounts that sell options: pricing, the engine day by day, NSE's prices and the page."""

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
from sqlalchemy.orm import Session, sessionmaker

from app import nse as nightly
from app.config import REPO_ROOT, load_settings
from app.core import option_math as om
from app.core import options as core
from app.db import Base
from app.models import FuturesAccount, LiveFuture, LiveOption
from app.providers import nse
from app.providers.nse import NseError
from app.providers.nse_live import FutureNow, OptionNow, Quoted, parse_chain, parse_options
from app.services import option_prices, options
from app.services.futures import FuturesService
from app.services.quotes import QuoteService, account_keys

from .helpers import FakeProvider

JAN = dt.date(2027, 1, 25)
FEB = dt.date(2027, 2, 23)
FEES = om.OptionFees(0.15, 0.03553, 0.003, 18, 20)
RULES = core.Rules(2e6, 2e6, 1.0, 7e5, 1.8, 0.94, 0.65, 2e5, 11, 5, 50, FEES)
D1, D2, D3 = dt.date(2026, 12, 28), dt.date(2026, 12, 29), dt.date(2026, 12, 30)


# -- pricing -------------------------------------------------------------------------------------


def test_black_formula_against_known_values() -> None:
    # Hull, Options, Futures and Other Derivatives: put on a 20 dollar future, 4 months, 25%, 9%.
    hull = om.value(20, 20, 4 / 12, 0.25, False) * math.exp((om.RATE - 0.09) * 4 / 12)
    assert hull == pytest.approx(1.12, abs=0.005)
    call, put = (om.value(105, 100, 0.1, 0.3, c) for c in (True, False))
    assert call - put == pytest.approx(5 * math.exp(-om.RATE * 0.1))  # put-call parity
    assert om.implied(call, 105, 100, 0.1, True) == pytest.approx(0.3, abs=1e-6)
    assert om.implied(4.9, 105, 100, 0.1, True) is None  # below what it is worth at once


def test_margin_and_costs_are_in_a_sensible_range() -> None:
    premium = om.value(1000, 1000, 27 / 365, 0.3, False)
    need = om.margin_of_sale(1000, 1000, 27 / 365, 0.3, premium, False, 20)
    assert 170 < need < 230  # about 20% of the contract
    far = om.margin_of_sale(1000, 800, 27 / 365, 0.3, 0.5, False, 20)
    assert 35 < far < need  # never below the exposure margin
    assert om.margin_of_sale(10, 10, 0.1, 0.5, 1, True, 80) > 0  # a scan beyond zero
    assert om.half_gap(5000, 1000) == pytest.approx(0.39)
    assert om.half_gap(1, 1000) == pytest.approx(2.5) and om.half_gap(5000, 20) == om.TICK
    assert om.half_gap(100, 1000, traded=False) == pytest.approx(1.5 * om.half_gap(100, 1000))
    # Selling 10,000 of premium: 15 tax, and (3.553 + 20) with 18% GST.
    assert FEES.order(10_000, True) == pytest.approx(15 + 23.553 * 1.18)
    assert FEES.order(10_000, False) == pytest.approx(0.3 + 23.553 * 1.18)


# -- the engine ----------------------------------------------------------------------------------


class Day:
    """Made-up prices: futures at `level`, options at 30% volatility."""

    def __init__(self, day: dt.date, level: dict[str, float], first: float = 1.0) -> None:
        self.day, self.level, self.first = day, level, first
        self.idle: set[str] = set()  # options nobody traded

    def months(self, symbol: str) -> list[dt.date]:
        return [JAN, FEB] if symbol in self.level else []

    def future(self, symbol: str, expiry: dt.date) -> tuple[float, float, int] | None:
        at = self.level.get(symbol)
        return None if at is None else (at * self.first, at, 700)

    def share(self, symbol: str) -> float | None:
        return self.level.get(symbol)

    def bar(self, symbol: str, expiry: dt.date, strike: float, kind: str) -> core.Bar | None:
        if symbol not in self.level or symbol in self.idle:
            return None
        years = max((expiry - self.day).days, 0.7) / 365
        first, last = (
            om.value(self.level[symbol] * x, strike, years, 0.3, kind == core.CALL)
            for x in (self.first, 1.0)
        )
        return core.Bar(first, max(first, last), min(first, last), last, 500)

    def ladder(self, symbol: str, expiry: dt.date, kind: str) -> dict[float, core.Bar]:
        ks = [900.0, 950.0, 980.0, 1000.0, 1020.0, 1050.0, 1100.0]
        return {k: b for k in ks if (b := self.bar(symbol, expiry, k, kind))}


MARGINS = dict.fromkeys("ABCDEFGHIJKLMNOP", 20.0)
never = lambda _expiry: False  # noqa: E731


def test_sells_a_put_on_the_best_and_a_call_on_the_worst() -> None:
    state = core.State(cash=2e6)
    ranks = {"A": 0.99, "B": 0.01, "C": 0.5, "D": 0.93, "E": 0.97}
    core.decide(RULES, state, D1, Day(D1, dict.fromkeys("ABCDE", 1003.0)), ranks, MARGINS, never)
    assert {(o.symbol, o.kind, o.strike, o.expiry) for o in state.pending} == {
        ("A", "put", 1000.0, "2027-01-25"),
        ("B", "call", 1000.0, "2027-01-25"),
        ("E", "put", 1000.0, "2027-01-25"),
    }
    assert all(o.shares == 700 for o in state.pending)

    fills = core.trade_session(RULES, state, D2, Day(D2, {"A": 1003.0, "B": 1003.0}))
    assert [f.symbol for f in fills] == ["A", "B"]  # E had no price: dropped
    put = state.positions["A"]
    assert put.entry_price < fills[0].first_trade  # type: ignore[operator]
    assert state.pending == []
    # What the account lost so far is exactly the fees and the gap.
    assert 2e6 - state.cash == pytest.approx(sum(f.charges + f.gap_cost for f in fills), abs=1e-6)


def test_time_alone_earns_and_a_faded_rank_is_bought_back() -> None:
    state = core.State(cash=2e6)
    calm = {"A": 1000.0}
    core.decide(RULES, state, D1, Day(D1, calm), {"A": 0.99}, MARGINS, never)
    core.trade_session(RULES, state, D2, Day(D2, calm))
    after = state.cash
    later = dt.date(2027, 1, 12)
    core.trade_session(RULES, state, later, Day(later, calm))
    assert state.cash > after  # nothing moved but the days
    held = state.positions["A"]
    earned = (held.entry_price - held.mark) * held.shares
    assert core.time_pnl(held, later) == pytest.approx(earned, rel=0.05)

    core.decide(RULES, state, later, Day(later, calm), {"A": 0.66}, MARGINS, never)
    assert state.pending == []  # still in the better 35%
    core.decide(RULES, state, later, Day(later, calm), {"A": 0.64}, MARGINS, never)
    assert [(o.action, o.reason) for o in state.pending] == [("close", core.FADED)]
    done = core.trade_session(RULES, state, later + dt.timedelta(days=1), Day(later, calm))
    assert state.positions == {} and done[0].pnl == pytest.approx(state.cash - 2e6)
    assert done[0].time_pnl is not None and done[0].time_pnl > done[0].pnl  # type: ignore[operator]


def test_a_put_loses_when_the_stock_falls_and_the_month_stops() -> None:
    state = core.State(cash=2e6)
    names = "ABCDEFGH"
    core.decide(
        RULES, state, D1, Day(D1, dict.fromkeys(names, 1000.0)),
        {s: 0.95 + i / 1000 for i, s in enumerate(names)}, MARGINS, never,
    )  # fmt: skip
    core.trade_session(RULES, state, D2, Day(D2, dict.fromkeys(names, 1000.0)))
    held = len(state.positions)
    assert held == 8 and core.point(state, D2).margin <= 2e6
    guess, need = core.if_moved(state.positions, D2, -0.08)
    assert core.if_moved(state.positions, D2, 0.08, against=True) == pytest.approx((guess, need))
    assert need > core.point(state, D2).margin  # a fall makes the margin grow as well
    before = state.cash
    crash = Day(D3, dict.fromkeys(names, 920.0))
    core.trade_session(RULES, state, D3, crash)
    lost = state.cash - before
    assert guess < lost < 0.8 * guess  # the guess lets volatility jump, these prices do not
    assert state.halted_month == "2026-12"
    core.decide(RULES, state, D3, crash, dict.fromkeys(names, 0.99), MARGINS, never)
    assert {o.reason for o in state.pending} == {core.MONTH_STOP} and len(state.pending) == held
    # The next month starts fresh.
    first = dt.date(2027, 1, 4)
    core.trade_session(RULES, state, first, Day(first, dict.fromkeys(names, 920.0)))
    assert state.positions == {} and state.month == "2027-01"
    core.decide(RULES, state, first, Day(first, {"A": 1000.0}), {"A": 0.99}, MARGINS, never)
    assert [o.action for o in state.pending] == ["open"]


def test_margin_is_never_passed_and_expiry_is_avoided() -> None:
    state = core.State(cash=2e6)
    ranks = {s: 0.95 + i / 1000 for i, s in enumerate(MARGINS)}
    day = Day(D1, dict.fromkeys(MARGINS, 1000.0))
    core.decide(RULES, state, D1, day, ranks, MARGINS, never)
    used = sum(o.margin * o.shares for o in state.pending)
    assert 1.7e6 < used <= 2e6 and len(state.pending) < len(MARGINS)
    # January would have to be closed right away: February is sold instead.
    core.decide(RULES, state, D1, day, {"A": 0.99}, MARGINS, lambda e: e == JAN)
    assert [o.expiry for o in state.pending] == ["2027-02-23"]
    core.trade_session(RULES, state, D2, Day(D2, {"A": 1000.0}))
    core.decide(RULES, state, D2, day, {"A": 0.99}, MARGINS, lambda e: True)
    assert [o.reason for o in state.pending] == [core.EXPIRING]


def test_orders_are_checked_against_what_is_left_at_the_open() -> None:
    """The outside review's case: a loss on a buy-back leaves less than the evening counted on."""
    state = core.State(cash=2e6)
    ranks = {s: 0.95 + i / 1000 for i, s in enumerate(MARGINS)}
    core.decide(RULES, state, D1, Day(D1, dict.fromkeys(MARGINS, 1000.0)), ranks, MARGINS, never)
    wanted = len(state.pending)
    state.cash = 1.6e6  # lost since the evening
    core.trade_session(RULES, state, D2, Day(D2, dict.fromkeys(MARGINS, 1000.0)))
    assert 0 < len(state.positions) < wanted
    assert core.point(state, D2).margin <= state.cash


def test_margin_is_worked_out_again_and_the_weakest_trade_pays_for_a_shortage() -> None:
    state = core.State(cash=2e6)
    names = "ABCDEFGHIJ"
    ranks = {s: 0.95 + i / 1000 for i, s in enumerate(names)}
    flat = dict.fromkeys(names, 1000.0)
    core.decide(RULES, state, D1, Day(D1, flat), ranks, MARGINS, never)
    core.trade_session(RULES, state, D2, Day(D2, flat))
    before = core.point(state, D2).margin
    dearer = {s: 30.0 for s in MARGINS}  # NSE asks for more overnight
    core.decide(RULES, state, D2, Day(D2, flat), ranks, dearer, never)
    assert core.point(state, D2).margin > 1.3 * before
    called = [o for o in state.pending if o.action == "close"]
    assert called and {o.reason for o in called} == {core.MARGIN_CALL}
    assert [o.symbol for o in called] == sorted(state.positions)[: len(called)]  # ranked weakest
    assert not [o for o in state.pending if o.action == "open"]
    left = sum(p.margin for s, p in state.positions.items() if s not in {o.symbol for o in called})
    assert left <= state.cash


def test_room_is_kept_free() -> None:
    state = core.State(cash=2e6)
    ranks = {s: 0.95 + i / 1000 for i, s in enumerate(MARGINS)}
    careful = replace(RULES, fill_to=0.6)
    core.decide(careful, state, D1, Day(D1, dict.fromkeys(MARGINS, 1000.0)), ranks, MARGINS, never)
    assert sum(o.margin * o.shares for o in state.pending) <= 1.2e6


def test_nobody_sells_so_nothing_is_bought_back() -> None:
    state = core.State(cash=2e6)
    calm = {"A": 1000.0}
    core.decide(RULES, state, D1, Day(D1, calm), {"A": 0.99}, MARGINS, never)
    core.trade_session(RULES, state, D2, Day(D2, calm))
    core.decide(RULES, state, D2, Day(D2, calm), {"A": 0.5}, MARGINS, never)
    quiet = Day(D3, calm)
    quiet.idle = {"A"}
    assert core.trade_session(RULES, state, D3, quiet) == []
    assert "A" in state.positions and [o.reason for o in state.pending] == [core.FADED]
    # Nobody ever trades it: the exchange settles it on the last day at what it is worth.
    last = Day(JAN, {"A": 940.0})
    last.idle = {"A"}
    done = core.trade_session(RULES, state, JAN, last)
    assert [(f.reason, f.price, f.gap_cost) for f in done] == [(core.SETTLED, 60.0, 0.0)]
    assert state.positions == {}


def test_a_waiting_order_follows_a_split() -> None:
    state = core.State(cash=2e6)
    core.decide(RULES, state, D1, Day(D1, {"A": 1000.0}), {"A": 0.99}, MARGINS, never)
    order = state.pending[0]
    need = order.margin * order.shares
    core.split_order(order, 0.1)
    assert (order.strike, order.shares) == (100.0, 7000.0)
    assert order.margin * order.shares == pytest.approx(need)


def test_an_option_nobody_traded_is_valued_and_a_split_changes_nothing() -> None:
    state = core.State(cash=2e6)
    core.decide(RULES, state, D1, Day(D1, {"A": 1000.0}), {"A": 0.99}, MARGINS, never)
    core.trade_session(RULES, state, D2, Day(D2, {"A": 1000.0}))
    quiet = Day(D3, {"A": 990.0})
    quiet.idle = {"A"}
    core.trade_session(RULES, state, D3, quiet)
    held = state.positions["A"]
    assert held.mark == pytest.approx(om.value(990, 1000, 26 / 365, 0.3, False), rel=1e-3)
    value = held.mark * held.shares
    core.split(held, 0.1)
    assert (held.strike, held.shares) == (100.0, 7000.0)
    assert held.mark * held.shares == pytest.approx(value)
    # Gone from futures and options for three sessions: closed at the last price.
    for n in range(1, 4):
        day = D3 + dt.timedelta(days=n)
        fills = core.trade_session(RULES, state, day, Day(day, {}))
    assert [f.reason for f in fills] == [core.GONE] and state.positions == {}
    assert core.State.from_json(json.loads(json.dumps(state.to_json()))) == state


# -- NSE's answers -------------------------------------------------------------------------------


def test_reads_live_options_and_quotes() -> None:
    row: dict[str, Any] = {
        "instrumentType": "OPTSTK",
        "optionType": "PE",
        "expiryDate": "25-Jan-2027",
    }
    row |= {"strikePrice": "    1070.00", "lastPrice": 18.9, "openPrice": 19.55}
    row |= {"highPrice": 22.2, "lowPrice": 16.25, "totalTradedVolume": 2513}
    rows = [row, row | {"instrumentType": "FUTSTK"}, row | {"optionType": "CE", "lastPrice": 0}]
    key = ("2027-01-25", 1070.0, "put")
    assert parse_options(json.dumps({"data": rows})) == {
        key: OptionNow(18.9, 19.55, 22.2, 16.25, 2513)
    }
    side = {"buyPrice1": 18.8, "sellPrice1": 19.0, "lastPrice": 18.9, "totalTradedVolume": 2513}
    chain = {"records": {"data": [{"strikePrice": 1070, "PE": side}, {"strikePrice": 1080}]}}
    assert parse_chain(json.dumps(chain), "2027-01-25") == {key: Quoted(18.8, 19.0, 18.9, 2513)}
    for broken in ("<html>", "[]", '{"data": [1], "records": {"data": [1]}}'):
        with pytest.raises(NseError):
            parse_options(broken)
        with pytest.raises(NseError):
            parse_chain(broken, "2027-01-25")


def test_nightly_option_prices_are_kept_in_order(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    contracts = pd.DataFrame(
        [("O", "AAA", k, c, 5.0, 10) for k in range(700, 1301) for c in (True, False)],
        columns=["kind", "sym", "k", "call", "c", "n"],
    ).assign(o=5.0, h=6.0, l=4.0, exp=pd.Timestamp("2027-01-25"))
    extra = contracts.iloc[:2].assign(sym="OTHER")
    idle = contracts[contracts["k"] == 1000].assign(n=0, k=1000.5)
    monkeypatch.setattr(nse, "_unzip", lambda raw: raw)
    monkeypatch.setattr(nse, "parse_contracts", lambda _: pd.concat([contracts, extra, idle]))
    monkeypatch.setattr(nse, "_get", lambda path: None if "20261231" in path else b"x")
    path = tmp_path / "data" / option_prices.FILE
    q = {"AAA.NS": {"contracts": {"2027-01-25": [1, 1, 1, 1000.0, 700, 1, 5]}}}
    feed: dict[str, Any] = {"day": "2026-12-29"}
    feed["days"] = {d: {"quotes": q} for d in ("2026-12-28", "2026-12-29")}
    assert nightly.options_due(path, feed)
    assert option_prices.keep(path, feed, 3) == ["2026-12-29"]  # a new file: the last day only
    table = option_prices.read(path)["2026-12-29"]
    assert set(table["sym"]) == {"AAA"} and table["k"].min() == 700 and table["k"].max() == 1300
    assert (table["n"] > 0).all() and not nightly.options_due(path, feed)
    for d in ("2026-12-30", "2026-12-31", "2027-01-01"):
        feed["days"][d] = {"quotes": q}
    # The 31st is not published: the 1st must wait, or that day would never be read.
    assert option_prices.keep(path, feed, 3) == ["2026-12-30"]
    assert option_prices.stored_days(path) == ["2026-12-29", "2026-12-30"]


# -- the account ---------------------------------------------------------------------------------

STOCKS = ["SBIN.NS", "TCS.NS", "ITC.NS", "INFY.NS"]


def _feed(ranks: dict[str, dict[str, float]], level: dict[str, float]) -> dict[str, Any]:
    days = {}
    for day, placed in ranks.items():
        at = level.get(day, 1000.0)
        row = [at, at, at, at, 700, 1, 5.0]
        quote = {"factor": 1.0, "contracts": {"2027-01-25": row, "2027-02-23": row}}
        days[day] = {"quotes": dict.fromkeys(STOCKS, quote), "ranks": placed}
    return {"day": max(ranks), "days": days}


def _prices(feed: dict[str, Any], path: Path) -> None:
    rows = []
    for day, today in feed["days"].items():
        for symbol, q in today["quotes"].items():
            for exp, (_, _, _, at, *_) in q["contracts"].items():
                years = (dt.date.fromisoformat(exp) - dt.date.fromisoformat(day)).days / 365
                for k in (960.0, 980.0, 1000.0, 1020.0, 1040.0):
                    for call in (True, False):
                        p = om.value(at, k, years, 0.3, call)
                        rows.append((symbol[:-3], exp, k, call, p, p, p, p, 400, day))
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        rows, columns=["sym", "exp", "k", "call", "o", "h", "l", "c", "n", "d"]
    ).to_parquet(path)


@pytest.fixture
def seller(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> tuple[options.OptionsService, Path, Any]:
    monkeypatch.setattr("app.services.options.REPO_ROOT", tmp_path)
    settings = load_settings(REPO_ROOT / "config")
    ranking = FuturesService(settings, research=None)  # type: ignore[arg-type]
    db_engine = create_engine("sqlite://")
    Base.metadata.create_all(db_engine)
    service = options.OptionsService(settings, ranking, "plain")
    service.rules = replace(service.rules, new_trades=True)  # switched off in the real settings
    return service, tmp_path / "data", db_engine


BEST = {"SBIN.NS": 0.99, "TCS.NS": 0.01, "ITC.NS": 0.5, "INFY.NS": 0.5}
FADED = BEST | {"SBIN.NS": 0.5}


def test_there_is_one_account_per_ranking() -> None:
    keys = account_keys(load_settings(REPO_ROOT / "config"))
    assert keys == {
        "plain": "IN-options-20L",
        "world": "IN-options-20L-world",
        "events": "IN-options-20L-events",
        "world-events": "IN-options-20L-world-events",
    }


def test_the_account_opens_trades_and_reports(
    seller: tuple[options.OptionsService, Path, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    service, data, db_engine = seller
    show: dict[str, Any] = {"feed": None}
    monkeypatch.setattr(service._ranking, "feed", lambda: show["feed"])
    evening = dt.datetime(2026, 12, 28, 16, tzinfo=dt.UTC)
    with Session(db_engine) as db:
        assert "no nightly ranking" in service.update(db, evening)["note"]
        assert service.payload(db, evening)["account"] is None
        show["feed"] = _feed({"2026-12-28": BEST}, {})
        assert "option prices" in service.update(db, evening)["note"]
        _prices(show["feed"], data / option_prices.FILE)
        late = dt.datetime(2026, 12, 29, 5, tzinfo=dt.UTC)  # the next open has passed
        assert "next evening" in service.update(db, late)["note"]
        done = service.update(db, evening)
        assert done["orders"] == ["open put SBIN.NS 1000 x1", "open call TCS.NS 1000 x1"]
        assert service.update(db, evening)["processed"] == []

        # The ranking is made again in the morning: the orders follow it, before the open only.
        show["feed"] = _feed({"2026-12-28": FADED}, {})
        assert service.update(db, late)["processed"] == []
        assert service.update(db, evening)["orders"] == ["open call TCS.NS 1000 x1"]
        show["feed"] = _feed({"2026-12-28": BEST}, {})
        service.update(db, evening)

        # NSE's prices of the running session: filled for the page, not for the account.
        contract, noon = "2027-01-25", dt.datetime(2026, 12, 29, 6)
        for s in ("SBIN.NS", "TCS.NS"):
            db.add(
                LiveFuture(
                    symbol=s,
                    contract=contract,
                    date=D2,
                    price=1010,
                    share=1005,
                    open=1000,
                    high=1012,
                    low=999,
                    fetched_at=noon,
                )  # fmt: skip
            )
        db.add(
            LiveOption(
                symbol="SBIN.NS",
                contract=contract,
                strike=1000,
                kind="put",
                date=D2,
                price=28,
                open=32,
                high=33,
                low=27,
                volume=300,
                bid=27.5,
                ask=28.5,
                fetched_at=noon,
            )  # fmt: skip
        )
        db.commit()
        body = service.payload(db, late)
        json.dumps(body, allow_nan=False)
        sold = body["positions"][0]
        assert len(body["positions"]) == 1 and sold["symbol"] == "SBIN.NS" and sold["live"]
        assert sold["price"] == 28 and 31 < sold["sold_at"] < 32
        assert sold["gap"]["real_pct"] == pytest.approx(0.0495, abs=1e-4)
        assert [o["symbol"] for o in body["orders"]] == ["TCS.NS"]  # its option shows no trade yet
        assert body["fills"][0]["estimate"] and body["account"]["as_of"] == "2026-12-29"
        a = body["account"]
        assert a["total_pnl"] == pytest.approx(a["from_time"] + a["from_moves"] - a["costs"], abs=2)
        assert service.update(db, late)["processed"] == []

        # The evening file decides, and never a day without option prices.
        days = {"2026-12-28": BEST, "2026-12-29": BEST, "2026-12-30": FADED}
        show["feed"] = _feed(days, {"2026-12-30": 990.0})
        after = dt.datetime(2026, 12, 30, 16, tzinfo=dt.UTC)
        assert "option prices" in service.update(db, after)["note"]
        _prices(show["feed"], data / option_prices.FILE)
        done = service.update(db, after)
        assert done["processed"] == ["2026-12-29", "2026-12-30"]
        assert done["orders"] == ["close put SBIN.NS 1000 x1"]
        body = service.payload(db, after)
        assert {p["symbol"]: p["pnl"] > 0 for p in body["positions"]} == {
            "SBIN.NS": False,
            "TCS.NS": True,
        }
        assert body["months"] == [{"month": "2026-12", "pnl": body["account"]["total_pnl"]}]
        assert [s["move_pct"] for s in body["shocks"]] == [-10, -5, -2, 2, 5, 10]
        assert options.page({"plain": service}, db, after)["label"] == "PAPER"


class FakeNse:
    def __init__(self) -> None:
        self.asked: list[tuple[str, str]] = []

    def session(self, symbol: str) -> tuple[dict[str, FutureNow], dict[Any, OptionNow]]:
        self.asked.append((symbol, "session"))
        future = {"2027-01-25": FutureNow(101.0, 100.0, 99.0, 102.0, 98.0)}
        return future, {("2027-01-25", 100.05, "put"): OptionNow(3, 4, 5, 2, 60)}

    def quoted(self, symbol: str, contract: str) -> dict[Any, Quoted]:
        self.asked.append((symbol, contract))
        if symbol == "SHY.NS":
            raise NseError("live option quotes: HTTP 403")
        return {(contract, 100.05, "put"): Quoted(2.9, 3.1, 3, 60)}


def test_live_prices_are_read_for_our_options() -> None:
    settings = load_settings(REPO_ROOT / "config")
    db_engine = create_engine("sqlite://")
    Base.metadata.create_all(db_engine)
    factory = sessionmaker(db_engine)
    # After a split our strike is 100, NSE's 100.05.
    ours = {"expiry": "2027-01-25", "strike": 100.0, "kind": "put"}
    held = {"positions": {"OUR.NS": ours | {"symbol": "OUR.NS"}}}
    held["pending"] = [ours | {"symbol": "SHY.NS"}]  # type: ignore[assignment]
    with factory() as db:
        db.add(
            FuturesAccount(
                key="IN-options-20L",
                opened_session=D1,
                last_session=D1,
                state_json=json.dumps(held),
                history_json="{}",
                updated_at=dt.datetime(2026, 12, 28),
            )  # fmt: skip
        )
        db.commit()
    source = FakeNse()
    now = dt.datetime(2026, 12, 29, 6, tzinfo=dt.UTC)
    run = QuoteService(
        settings, FakeProvider(), factory, now=lambda: now, futures_source=source
    ).refresh(["IN"])
    assert (run.futures, run.options) == (2, 2) and len(source.asked) == 4
    with factory() as db:
        rows = {r.symbol: r for r in db.query(LiveOption)}
    assert (rows["OUR.NS"].strike, rows["OUR.NS"].bid, rows["OUR.NS"].ask) == (100.0, 2.9, 3.1)
    assert rows["SHY.NS"].price == 3 and rows["SHY.NS"].bid is None  # a price without quotes
