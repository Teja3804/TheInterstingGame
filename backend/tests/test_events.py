"""The two accounts that also read company results and block deals: what was known when, the marks on
the ranking, NSE's lists, and the accounts themselves. All data is synthetic."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
from sqlalchemy.orm import Session

from app import nse
from app.config import REPO_ROOT, FuturesConfig, load_settings
from app.core import events, ranker
from app.models import FuturesFeed
from app.providers.events import parse_blocks, parse_filings, parse_meetings
from app.providers.nse import NseError
from app.services import events_model, events_page, nse_model, world_model
from app.services.futures import FuturesService
from tests.test_futures import _contract, account, make_feed, panels, plan

__all__ = ["account", "panels", "plan"]  # fixtures

DAYS = [d.date() for d in pd.bdate_range("2026-01-05", periods=60)]  # starts on a Monday


def meetings(*rows: tuple[str, str]) -> pd.DataFrame:
    x = pd.DataFrame(rows, columns=["sym", "d"])
    x["d"] = pd.to_datetime(x["d"])
    return x.assign(known=x["d"] - pd.Timedelta(days=8))


def filings(*rows: tuple[str, str]) -> pd.DataFrame:
    x = pd.DataFrame(rows, columns=["sym", "at"])
    x["at"] = pd.to_datetime(x["at"])
    return x


def session(met: str, *filed: str) -> dt.date:
    known = filings(*(("A", f) for f in filed))
    out = events.reaction_sessions(DAYS, meetings(("A", met)), known)
    return DAYS[int(out["session"].iloc[0])]


def test_a_reaction_belongs_to_the_first_close_that_knows_the_results() -> None:
    thursday, friday, monday = dt.date(2026, 1, 15), dt.date(2026, 1, 16), dt.date(2026, 1, 19)
    assert session("2026-01-15", "2026-01-15 13:00") == thursday  # during trading
    assert session("2026-01-15", "2026-01-15 18:30") == friday  # after it
    assert session("2026-01-16", "2026-01-16 20:00") == monday  # over the weekend
    assert session("2026-01-15", "2026-01-16 00:10") == friday  # past midnight, before the open
    assert session("2026-01-17", "2026-01-17 12:00") == monday  # a Saturday meeting
    assert session("2026-01-15") == friday  # no time known: taken as late
    assert session("2026-01-15", "2026-01-25 13:00") == friday  # that filing is another one


def test_without_a_filing_time_the_company_keeps_its_habit() -> None:
    met = meetings(("A", "2026-01-13"), ("A", "2026-02-10"))
    out = events.reaction_sessions(DAYS, met, filings(("A", "2026-01-13 12:00")))
    assert [DAYS[i] for i in out["session"]] == [dt.date(2026, 1, 13), dt.date(2026, 2, 10)]


def market() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Five flat stocks; A jumps 10% on the session after its results."""
    index = pd.DatetimeIndex(pd.to_datetime([d.isoformat() for d in DAYS]))
    close = pd.DataFrame(100.0, index, list("ABCDE"))
    close.loc["2026-01-16":, "A"] = 110.0
    usual = pd.DataFrame(0.02, index, close.columns)
    rng = np.random.default_rng(3)
    scores = pd.DataFrame(rng.normal(0, 1, close.shape), index, close.columns)
    return close, usual, scores


def found(close: pd.DataFrame, usual: pd.DataFrame, scores: pd.DataFrame) -> events.Events:
    sales = pd.DataFrame(
        {"sym": ["B", "C"], "d": pd.to_datetime(["2026-01-20"] * 2), "net": [-50.0, -5.0]}
    )
    late = filings(("A", "2026-01-15 19:00"))
    met = meetings(("A", "2026-01-15"))
    return events.find(close, usual, scores.notna(), met, late, sales)


def test_the_marks_start_on_time_fade_and_end() -> None:
    close, usual, scores = market()
    seen = found(close, usual, scores)
    row = seen.results.iloc[0]
    own = np.log(1.1) * (1 - 1 / 5)  # less the average stock's move
    assert row["move"] == pytest.approx(100 * own)
    assert row["z"] == pytest.approx(own / 0.02)
    results, block = events.push(seen, scores, 20, 20, 10.0)
    at = DAYS.index(dt.date(2026, 1, 16))
    assert (results.iloc[:at] == 0).all().all()  # nothing before the reaction is known
    assert results["A"].iloc[at] == pytest.approx(events.BIG)  # capped
    assert results["A"].iloc[at + 10] == pytest.approx(events.BIG * 0.75)
    assert results["A"].iloc[at + 20] == 0
    sold = DAYS.index(dt.date(2026, 1, 20))
    assert block["B"].iloc[sold - 1] == 0 and (block["B"].iloc[sold : sold + 20] == -1).all()
    assert block["B"].iloc[sold + 20] == 0
    assert (block["C"] == 0).all()  # too small
    tilted = events.tilt(scores, seen, 0.2, 0.3, 20, 20, 10.0)
    gain = (tilted - scores).iloc[sold]
    spread = scores.iloc[sold].std()
    assert gain["B"] == pytest.approx(-0.3 * spread)
    assert gain["A"] == pytest.approx(0.2 * spread * results["A"].iloc[sold])
    assert gain["D"] == 0


def test_later_events_never_change_an_earlier_day() -> None:
    close, usual, scores = market()
    whole = events.tilt(scores, found(close, usual, scores), 0.2, 0.3, 20, 20, 10.0)
    cut = DAYS.index(dt.date(2026, 1, 16))
    short = [x.iloc[:cut] for x in (close, usual, scores)]
    part = events.tilt(short[2], found(*short), 0.2, 0.3, 20, 20, 10.0)
    pd.testing.assert_frame_equal(whole.iloc[:cut], part)


def test_nse_lists_are_read_without_names() -> None:
    met = parse_meetings(
        [
            {"bm_symbol": "A", "bm_date": "15-Jan-2026", "bm_timestamp": "07-Jan-2026 10:00:00",
             "bm_purpose": "Board Meeting Intimation", "bm_desc": "to consider financial results"},
            {"bm_symbol": "A", "bm_date": "15-Jan-2026", "bm_timestamp": "05-Jan-2026 10:00:00",
             "bm_purpose": "Financial Results", "bm_desc": ""},
            {"bm_symbol": "B", "bm_date": "15-Jan-2026", "bm_timestamp": "05-Jan-2026 10:00:00",
             "bm_purpose": "Fund Raising", "bm_desc": ""},
            {"bm_symbol": "C", "bm_date": "15-Jan-2026", "bm_timestamp": "05-Jan-2026 10:00:00",
             "bm_purpose": "Board Meeting Postponed", "bm_desc": "financial results"},
        ]
    )  # fmt: skip
    assert list(met["sym"]) == ["A"] and met["known"].iloc[0] == pd.Timestamp("2026-01-05 10:00")
    filed = parse_filings(
        [
            {"symbol": "A", "broadCastDate": "15-Jan-2026 19:00:34"},
            {"symbol": "B", "broadcast_Date": "15-Jan-2026 13:00:00", "type_Sub": "Original"},
            {"symbol": "B", "broadcast_Date": "20-Jan-2026 13:00:00", "type_Sub": "Revision"},
            {"symbol": "C", "broadcast_Date": None, "type_Sub": "Original"},
        ]
    )
    assert list(filed["sym"]) == ["A", "B"]
    table = (
        '"Date ","Symbol ","Security Name ","Client Name ","Buy / Sell ","Quantity Traded ",'
        '"Trade Price / Wght. Avg. Price ","Remarks "\n'
        '"20-JAN-2026","B","B Ltd","XYZ MUTUAL FUND","SELL","10,00,000","1,000.00",\n'
        '"20-JAN-2026","B","B Ltd","SOME PERSON","BUY","10,00,000","1,000.00",\n'
    )
    deals = parse_blocks(table)
    assert deals.to_dict("list") == {
        "sym": ["B"], "d": [pd.Timestamp("2026-01-20")], "net": [-100.0]
    }  # fmt: skip
    with pytest.raises(NseError):
        parse_blocks("<html>blocked</html>")


class Source:
    """Counts what is asked, and fails after `most` requests."""

    def __init__(self, most: int = 9999) -> None:
        self.asked: list[tuple[str, str]] = []
        self.most = most

    def _note(self, name: str, first: dt.date) -> None:
        if len(self.asked) >= self.most:
            raise NseError("gone")
        self.asked.append((name, f"{first:%Y-%m}"))

    def meetings(self, first: dt.date, last: dt.date) -> pd.DataFrame:
        self._note("meetings", first)
        return meetings(("TATAMOTORS", f"{first:%Y-%m}-10"), ("OTHER", f"{first:%Y-%m}-11"))

    def filings(self, first: dt.date, last: dt.date) -> pd.DataFrame:
        self._note("filings", first)
        return filings(("A", f"{first:%Y-%m}-10 12:00"))

    def blocks(self, first: dt.date, last: dt.date) -> pd.DataFrame:
        self._note("blocks", first)
        return pd.DataFrame({"sym": [], "d": [], "net": []})


def test_a_broken_download_goes_on_where_it_stopped(tmp_path: Path, plan: FuturesConfig) -> None:
    assert plan.events is not None
    cfg = plan.events.model_copy(update={"history_from": dt.date(2026, 1, 1)})
    today, names = dt.date(2026, 5, 20), {"TMPV", "A"}
    with pytest.raises(NseError):
        events_model.refresh(tmp_path, Source(most=4), cfg, names, today)
    stored = events_model.read(tmp_path, "meetings")
    assert len(stored) == 4 and set(stored["sym"]) == {"TMPV"}  # today's name, our stocks only
    again = Source()
    events_model.refresh(tmp_path, again, cfg, names, today)
    # Finished months are not read again, but the last one and this one are; meetings also next month.
    assert [m for n, m in again.asked if n == "meetings"] == ["2026-04", "2026-05", "2026-06"]
    assert [m for n, m in again.asked if n == "filings"][0] == "2026-01"
    assert len(events_model.read(tmp_path, "meetings")) == 6
    assert len(events_model.read(tmp_path, "filings")) == 5
    assert events_model.read(tmp_path, "blocks").empty


def test_the_new_rankings_follow_the_ones_they_stand_on(
    tmp_path: Path, plan: FuturesConfig
) -> None:
    path, other = tmp_path / "futures-model.json", tmp_path / "futures-world.json"
    head = {"version": ranker.VERSION, "day": "2026-12-24"}
    evening = dt.datetime(2026, 12, 24, 15, tzinfo=dt.UTC)

    def missing(now: dt.datetime = evening) -> list[bool]:
        return nse.events_due(path, head, other, now)

    assert missing() == [False]  # the world-aware one is not made yet
    nse_model.write_feed(other, head | {"world": {"final": False}})
    assert missing() == [False, True]
    files = nse.event_paths(path)
    nse_model.write_feed(files[False], head | {"picked_by": events_model.made_by(plan, False)})
    done = {"picked_by": events_model.made_by(plan, True)}
    nse_model.write_feed(files[True], head | done | {"world": {"final": False}})
    assert missing() == []
    nse_model.write_feed(other, head | {"world": {"final": True}})
    assert missing() == [True]  # the night abroad is over
    assert missing(dt.datetime(2026, 12, 28, 3, 40, tzinfo=dt.UTC)) == []  # too late for the open


def test_same_money_rules_and_their_own_books(plan: FuturesConfig) -> None:
    one = nse_model.account_params(plan)
    keys = {plan.account_key, plan.world_account().account_key}
    for world in (False, True):
        cfg = plan.events_account(world)
        base = plan.world_account() if world else plan
        assert nse_model.account_params(cfg) == nse_model.account_params(base) == one
        assert cfg.follow_exit_debate == base.follow_exit_debate
        assert [p.family for p in cfg.plays] == ["ranking"]
        keys.add(cfg.account_key)
    assert len(keys) == 4


def test_the_accounts_open_before_an_open_and_reach_the_page(
    account: Any,
    panels: Any,
    plan: FuturesConfig,
    monkeypatch: pytest.MonkeyPatch,  # noqa: F811
) -> None:
    first, path, db_engine = account
    settings = load_settings(REPO_ROOT / "config")
    marked = FuturesService(settings, research=None, events=True)  # type: ignore[arg-type]
    monkeypatch.setattr(marked, "_index_change", lambda *_: 0.5)
    monkeypatch.setattr(marked, "expiry", lambda d: _contract(d))
    plain = make_feed(panels, 3)
    nse_model.write_feed(path, plain | {"picked_by": nse_model.picked_by(plan)})
    top = next(s for s, v in plain["days"][plain["day"]]["signals"].items() if v > 0)
    seen = {
        "stocks": [{"symbol": top, "push": 0.4, "rank": 0.99, "rank_without": 0.9,
                    "results": {"date": "2026-01-15", "reacted": "2026-01-16", "moved_pct": 8.0,
                                "sessions_left": 5}, "block": None}],
        "upcoming": [{"symbol": top, "date": "2026-04-15"}],
        "rules": {"results_sessions": 20},
    }  # fmt: skip
    feed = plain | {"picked_by": events_model.made_by(plan, False), "events": seen}
    world_model.write(nse.event_paths(path)[False], feed)
    before_open = dt.datetime.combine(
        dt.date.fromisoformat(plain["day"]), dt.time(16), tzinfo=dt.UTC
    )
    with Session(db_engine) as db:
        late = marked.update(db, before_open + dt.timedelta(days=5))
        assert late["processed"] == [] and "next evening" in late["note"]
        first.update(db, before_open)
        assert marked.update(db, before_open)["processed"] == [plain["day"]]
        marked.keep_feed(db)
        assert db.get(FuturesFeed, 3) is not None
        body = events_page.page(first, None, {"plain": marked}, db, before_open)
        json.dumps(body, allow_nan=False)
    (pair,) = body["pairs"]
    assert pair["with_events"]["value"] == pair["without"]["value"] == plan.capital
    assert pair["only_here"] == pair["only_there"] == []
    ordered = {o["symbol"] for o in pair["account"]["orders"]}
    assert ordered and pair["events"]["stocks"][0]["held"] == (top in ordered)
    assert pair["events"]["upcoming"][0]["date"] == "2026-04-15"


def test_the_reason_starts_with_the_company_event() -> None:
    seen = {
        "stocks": [
            {"symbol": "A.NS", "results": {"reacted": "2026-01-16", "moved_pct": 8.0},
             "block": {"date": "2026-01-20"}}
        ]
    }  # fmt: skip
    out = events_model.lead_with_events({"A.NS": "calm", "B.NS": "jumpy"}, seen)
    assert out["A.NS"] == "moved +8.0% on its results (16 Jan), funds sold a block (20 Jan), calm"
    assert out["B.NS"] == "jumpy"


def test_every_evening_knows_only_what_was_filed_by_then() -> None:
    """The whole history, made today, holds on each evening what the live job would have made then."""
    rng = np.random.default_rng(8)
    index = pd.DatetimeIndex(pd.to_datetime([d.isoformat() for d in DAYS]))
    names = list("ABCDEF")
    steps = rng.normal(0, 0.02, (len(index), len(names)))
    close = pd.DataFrame(100 * np.exp(steps.cumsum(axis=0)), index, names)
    usual = pd.DataFrame(0.02, index, names)
    ranked = close.notna()
    met, sent = [], []
    for name in names:
        for start in range(3, len(DAYS) - 6, 12):
            when = pd.Timestamp(DAYS[start + int(rng.integers(0, 4))])
            met.append((name, when))
            if rng.random() < 0.85:  # filed up to two days later, at any hour
                sent.append(
                    (name, when + pd.Timedelta(minutes=int(rng.integers(9 * 60, 3 * 1440))))
                )
    meets = pd.DataFrame(met, columns=["sym", "d"])
    files = pd.DataFrame(sent, columns=["sym", "at"])
    none = pd.DataFrame({"sym": [], "d": pd.to_datetime([]), "net": []})
    whole = events.find(close, usual, ranked, meets, files, none)
    for n in range(5, len(index)):
        evening = index[n] + pd.Timedelta(hours=18, minutes=30)
        then = events.find(
            close.iloc[: n + 1], usual.iloc[: n + 1], ranked.iloc[: n + 1], meets,
            files[files["at"] < evening], none,
        )  # fmt: skip
        for made, known in ((whole.age, then.age), (whole.z, then.z)):
            pd.testing.assert_series_equal(made.iloc[n], known.iloc[n])
