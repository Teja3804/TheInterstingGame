"""Futures prices of the running session: NSE's own, or the share price plus the usual gap."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session, sessionmaker

from app.config import REPO_ROOT, load_settings
from app.core.futures_gap import gaps_of_day, usual_gaps
from app.db import Base, init_db
from app.models import FuturesAccount, LatestQuote, LiveFuture, SessionRange
from app.providers.nse import NseError
from app.providers.nse_live import FutureNow, parse_futures
from app.services import nse_model
from app.services.futures import FuturesService
from app.services.quotes import QuoteService

from .helpers import FakeProvider
from .test_futures import account, make_feed, panels, plan  # noqa: F401

JAN = "2027-01-25"


def _day(gaps: dict[str, float]) -> dict[str, Any]:
    return {
        s: {"spot": 100.0, "contracts": {JAN: [1, 1, 1, 100 * (1 + g), 50, 1, 5.0]}}
        for s, g in gaps.items()
    }


def test_the_usual_gap_ignores_one_odd_close() -> None:
    names = [f"S{i}" for i in range(7)]
    calm = dict.fromkeys(names, 0.004) | {"S0": -0.010}  # S0 always stands 1.4% below the others
    odd = dict.fromkeys(names, 0.003) | {"S0": -0.011, "S1": 0.030}  # S1 off by an auction
    gaps = usual_gaps([_day(calm)] * 6 + [_day(odd)], JAN)
    assert gaps["S1"] == pytest.approx(0.003) and gaps["S0"] == pytest.approx(-0.011)
    assert usual_gaps([_day({"S0": 0.1})], JAN) == {}  # too few stocks for a middle
    idle = {"S0": {"spot": 100.0, "contracts": {JAN: [1, 1, 1, 90, 50, 0, 5.0]}}}
    assert gaps_of_day(idle) == {}  # nobody traded it


def test_reads_futures_and_skips_options_and_idle_contracts() -> None:
    row = {"instrumentType": "FUTSTK", "expiryDate": "25-Jan-2027", "lastPrice": 760.1}
    row |= {"underlyingValue": 755.6, "totalTradedVolume": 724}
    row |= {"openPrice": 746.05, "highPrice": 768, "lowPrice": 741.5}
    rows = [
        row,
        row | {"instrumentType": "OPTSTK", "lastPrice": 5},
        row | {"expiryDate": "30-Mar-2027", "totalTradedVolume": 0},
    ]
    assert parse_futures(json.dumps({"data": rows})) == {
        JAN: FutureNow(760.1, 755.6, 746.05, 768, 741.5)
    }
    for broken in ("<html>", "[]", '{"data": [1]}'):
        with pytest.raises(NseError):
            parse_futures(broken)


class FakeNse:
    def __init__(self, answers: dict[str, dict[str, FutureNow] | None]) -> None:
        self.answers, self.asked = answers, []  # type: ignore[var-annotated]

    def session(self, symbol: str) -> tuple[dict[str, FutureNow], dict[Any, Any]]:
        self.asked.append(symbol)
        found = self.answers.get(symbol)
        if found is None:
            raise NseError("live prices: HTTP 403")
        return found, {}

    def quoted(self, symbol: str, contract: str) -> dict[Any, Any]:
        raise AssertionError("no option account holds anything here")


@pytest.mark.parametrize("hour,asks", [(5, True), (10, True), (3, False), (12, False)])
def test_asks_nse_only_during_the_session_and_gives_up(hour: int, asks: bool) -> None:
    settings = load_settings(REPO_ROOT / "config")
    assert settings.futures is not None
    db_engine = create_engine("sqlite://")
    Base.metadata.create_all(db_engine)
    factory = sessionmaker(db_engine)
    names = ["GOOD", "FAR", "BAD1", "BAD2", "BAD3", "NEVER"]
    state = {"positions": dict.fromkeys(names, {}), "pending": []}
    sold = [{"symbol": "SOLD", "action": "close"}]
    with factory() as db:
        db.add(
            FuturesAccount(
                key=settings.futures.account_key,
                opened_session=dt.date(2026, 12, 21),
                last_session=dt.date(2026, 12, 23),
                state_json=json.dumps(state),
                history_json=json.dumps({"fills": sold}),
                updated_at=dt.datetime(2026, 12, 23),
            )
        )
        db.commit()
    nse = FakeNse(
        {
            "GOOD": {JAN: FutureNow(101.0, 100.0, 99.0, 102.0, 98.0)},
            "FAR": {JAN: FutureNow(150.0, 100.0, 99.0, 150.0, 98.0)},
        }
    )
    now = dt.datetime(2026, 12, 24, hour, tzinfo=dt.UTC)  # 10:00 UTC is 15:30 in India
    run = QuoteService(
        settings, FakeProvider(), factory, now=lambda: now, futures_source=nse
    ).refresh(["IN"])
    assert nse.asked == (["GOOD", "FAR", "BAD1", "BAD2", "BAD3"] if asks else [])
    assert run.futures == (1 if asks else 0) and bool(run.futures_error) == asks
    with factory() as db:
        assert [(r.symbol, r.price) for r in db.query(LiveFuture)] == (
            [("GOOD", 101.0)] if asks else []
        )


def test_the_page_uses_nses_price_or_the_usual_gap(
    panels: Any,  # noqa: F811
    account: tuple[FuturesService, Path, Any],  # noqa: F811
) -> None:
    service, path, db_engine = account
    now = dt.datetime(2026, 12, 22, 5, tzinfo=dt.UTC)
    with Session(db_engine) as db:
        for back in (-2, -1):
            nse_model.write_feed(path, make_feed(panels, 9, back))
            service.update(db, now)
        row, feed = service._account(db), service.feed()
        assert row is not None and feed is not None
        first, second = list(json.loads(row.state_json)["positions"])[:2]
        quotes = feed["days"][feed["day"]]["quotes"]
        real = {s: quotes[s]["spot"] for s in (first, second)}
        for s in real:  # the closing auction left the share 3% above its usual place
            quotes[s]["spot"] = real[s] * 1.03
        nse_model.write_feed(path, feed)
        waiting = {p["symbol"]: p for p in service.payload(db, now)["positions"]}
        # What the browser does before the first update of the day: price x tick / close_spot.
        assert waiting[first]["close_spot"] == pytest.approx(real[first], rel=1e-3)
        today = dt.datetime.combine(row.last_session, dt.time(5)) + dt.timedelta(days=4)
        for s, share in real.items():
            db.add(LatestQuote(symbol=s, market="IN", source="t", price=share, market_time=today))
            db.add(
                SessionRange(symbol=s, date=today.date(), open=share, high=share, low=share * 0.999)
            )
        contract = next(iter(quotes[first]["contracts"]))
        kept = {"symbol": first, "contract": contract, "fetched_at": now.replace(tzinfo=None)}
        now_at = {"price": real[first] * 1.02, "share": real[first], "open": real[first]}
        now_at |= {"high": real[first] * 1.02, "low": real[first] * 0.999}
        db.add(LiveFuture(**kept, **now_at, date=today.date()))
        db.commit()
        body = {p["symbol"]: p for p in service.payload(db, now)["positions"]}
        assert body[first]["price"] == pytest.approx(real[first] * 1.02, rel=1e-4)
        assert body[first]["close_spot"] == pytest.approx(real[first])
        close = quotes[second]["contracts"][contract][3]
        assert body[second]["price"] == pytest.approx(close, rel=2e-3)  # not 3% lower
        db.query(LiveFuture).update({"date": today.date() - dt.timedelta(days=1)})
        db.commit()  # yesterday's price is not used
        body = {p["symbol"]: p for p in service.payload(db, now)["positions"]}
        assert body[first]["price"] == pytest.approx(
            quotes[first]["contracts"][contract][3], rel=2e-3
        )


def test_todays_entries_and_stops_use_the_futures_own_prices(
    panels: Any,  # noqa: F811
    account: tuple[FuturesService, Path, Any],  # noqa: F811
) -> None:
    service, path, db_engine = account
    now = dt.datetime(2026, 12, 22, 5, tzinfo=dt.UTC)
    with Session(db_engine) as db:
        nse_model.write_feed(path, make_feed(panels, 9, -1))
        service.update(db, now)
        row, feed = service._account(db), service.feed()
        assert row is not None and feed is not None
        orders = {o["symbol"]: o for o in service.payload(db, now)["orders"]}
        plain, hit = list(orders)[:2]
        today = dt.datetime.combine(row.last_session, dt.time(5)) + dt.timedelta(days=4)
        for s in (plain, hit):
            share = feed["days"][feed["day"]]["quotes"][s]["spot"]
            up = 1 if orders[s]["side"] == "long" else -1
            db.add(LatestQuote(symbol=s, market="IN", source="t", price=share, market_time=today))
            db.add(SessionRange(symbol=s, date=today.date(), open=share, high=share, low=share))
            # The future opened 1% above the share's open; for one stock it also fell or rose 20%.
            far = share * (1 - 0.2 * up) if s == hit else share
            db.add(
                LiveFuture(
                    symbol=s,
                    contract=orders[s]["contract"],
                    date=today.date(),
                    price=share,
                    share=share,
                    open=share * 1.01,
                    high=max(share * 1.01, far),
                    low=min(share, far),
                    fetched_at=now.replace(tzinfo=None),
                )
            )
        db.commit()
        fills = [f for f in service.payload(db, now)["fills"] if f.get("estimate")]
        opened = {f["symbol"]: f["price"] for f in fills if f["action"] == "open"}
        for s in (plain, hit):
            share = feed["days"][feed["day"]]["quotes"][s]["spot"]
            assert opened[s] == pytest.approx(share * 1.01, rel=2e-3)
        assert [(f["symbol"], f["reason"]) for f in fills if f["action"] == "close"] == [
            (hit, "stop")
        ]


def test_an_older_layout_of_the_live_table_is_made_again(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    db_engine = create_engine(f"sqlite:///{tmp_path / 'x.db'}")
    with db_engine.begin() as con:
        con.exec_driver_sql("create table live_futures (symbol text primary key, price float)")
    monkeypatch.setattr("app.db.get_engine", lambda: db_engine)
    init_db()
    init_db()  # and kept once it fits
    names = {c["name"] for c in inspect(db_engine).get_columns("live_futures")}
    assert {"open", "high", "low", "share"} <= names
