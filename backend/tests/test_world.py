"""The second account: what other markets say, when it was known, and which links are real."""

from __future__ import annotations

import datetime as dt
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
from sqlalchemy.orm import Session

from app import nse
from app.config import REPO_ROOT, load_settings
from app.core import world
from app.core.nse_panels import Nse
from app.core.world import Market
from app.services import futures as futures_service
from app.services import nse_model, world_model, world_page
from app.services.futures import FuturesService
from tests.test_futures import account, make_feed, panels, plan

__all__ = ["account", "panels", "plan"]  # fixtures

DAYS = pd.DatetimeIndex(pd.bdate_range("2019-01-01", periods=1500))
NEXT = DAYS[-1] + pd.offsets.BDay(1)
MARKETS = [
    Market("oil", "OIL", "Oil", "energy"),
    Market("us", "SPX", "S&P 500", "us"),
    Market("japan", "NKY", "Nikkei", "asia", same_day=True),
    Market("us10y", "TNX", "US yield", "money", rate=True),
]


def prices(seed: int = 0) -> dict[str, pd.Series]:
    rng = np.random.default_rng(seed)
    moves = rng.normal(0, 0.015, (len(DAYS), 3))
    out = {
        s: pd.Series(100 * np.exp(moves[:, i].cumsum()), DAYS)
        for i, s in enumerate(("OIL", "SPX", "NKY"))
    }
    out["TNX"] = pd.Series(4 + rng.normal(0, 0.03, len(DAYS)).cumsum() * 0.3, DAYS)
    return out


def market_data(oil: pd.Series) -> Nse:
    """Ten stocks; S0 follows the night's oil move at the next session, S1 goes against it."""
    rng = np.random.default_rng(5)
    names = [f"S{i}" for i in range(10)]
    nifty = rng.normal(0, 0.008, len(DAYS))
    last_night = np.log(oil).diff().shift(1).fillna(0).to_numpy()
    moves = nifty[:, None] + rng.normal(0, 0.012, (len(DAYS), 10))
    moves[:, 0] += 0.6 * last_night
    moves[:, 1] -= 0.6 * last_night
    close = pd.DataFrame(100 * np.exp(moves.cumsum(axis=0)), DAYS, names)
    close["NIFTY"] = 100 * np.exp(nifty.cumsum())
    flat = pd.DataFrame(0.02, DAYS, close.columns)
    live = pd.DataFrame(True, DAYS, close.columns)
    live["NIFTY"] = False
    return Nse(
        close, close, close, close, flat * close, flat, flat, live, flat * 0 + 1, live, {}, {}
    )


def test_a_price_counts_only_when_its_market_had_closed() -> None:
    known = prices()
    levels = world.levels(known, MARKETS, DAYS, NEXT)
    t = 700
    # In the evening America's last finished day is yesterday; Japan's is today.
    assert levels.evening["us"].iloc[t] == known["SPX"].iloc[t - 1]
    assert levels.evening["japan"].iloc[t] == known["NKY"].iloc[t]
    # Next morning, before the open, America's day t is known, and nothing of day t + 1.
    assert levels.morning["us"].iloc[t] == known["SPX"].iloc[t]
    assert levels.morning["japan"].iloc[t] == known["NKY"].iloc[t]
    night = levels.night().iloc[t]
    assert night["japan"] == 0
    assert night["us"] == pytest.approx(np.log(known["SPX"].iloc[t] / known["SPX"].iloc[t - 1]))
    # India rests on day t + 1 and Japan trades: that move is part of the night.
    rests = world.levels(known, MARKETS, DAYS.delete(t + 1), NEXT).night().iloc[t]
    assert rests["japan"] == pytest.approx(np.log(known["NKY"].iloc[t + 1] / known["NKY"].iloc[t]))
    gap = known["TNX"].iloc[t] - known["TNX"].iloc[t - 1]
    assert night["us10y"] == pytest.approx(gap / 100)


def test_later_prices_never_change_an_earlier_day() -> None:
    known = prices()
    data = market_data(known["OIL"])
    cut = 1200
    levels = world.levels(known, MARKETS, DAYS, NEXT)
    whole = world.conditions(data, levels, world.links(data, levels))[0]
    changed = {s: x.where(x.index < DAYS[cut], x * 1.5) for s, x in known.items()}
    other = market_data(known["OIL"])
    other.close.iloc[cut:] *= 1.3
    later = world.levels(changed, MARKETS, DAYS, NEXT)
    again = world.conditions(other, later, world.links(other, later))[0]
    for name, frame in whole.items():
        # Up to the last session whose next morning comes before the change.
        pd.testing.assert_frame_equal(frame.iloc[: cut - 1], again[name].iloc[: cut - 1])


def test_a_planted_link_is_found_and_the_rest_is_not() -> None:
    known = prices()
    data = market_data(known["OIL"])
    levels = world.levels(known, MARKETS, DAYS, NEXT)
    links = world.links(data, levels)
    beta = pd.DataFrame(links.beta[-1], links.symbols, [m.key for m in levels.markets])
    assert beta.loc["S0", "oil"] > 0.25 and beta.loc["S1", "oil"] < -0.25
    prices_only = beta.drop(index=["S0", "S1"], columns=["us10y"])  # a yield has other units
    assert prices_only.abs().max().max() < 0.15
    found = world.connections(data, levels, links.symbols, tries=60)
    assert {(x["stock"], x["market"]) for x in found["links"]} == {("S0", "oil"), ("S1", "oil")}
    assert [x["effect_pct"] > 0 for x in sorted(found["links"], key=lambda x: x["stock"])] == [
        True,
        False,
    ]
    told = world.explain(links, levels, len(DAYS) - 1, "S0", {"oil"})
    assert all(p["market"] == "oil" for p in told)
    assert world.explain(links, levels, len(DAYS) - 1, "S5", set()) == []


def test_a_bad_print_is_left_out_only_once_the_next_price_has_shown_it() -> None:
    known = prices()
    spiked = known["SPX"].copy()
    spiked.iloc[900] *= 1.4
    clean = world.levels(known | {"SPX": spiked}, MARKETS, DAYS, NEXT)
    # On that day nobody can know: the reading is the one the live job would have made.
    assert clean.morning["us"].iloc[900] == spiked.iloc[900]
    cut = world.levels(known | {"SPX": spiked.iloc[:901]}, MARKETS, DAYS[:901], DAYS[901])
    for made in (lambda x: x.night(), lambda x: x.over(1), lambda x: x.over(5), lambda x: x.day()):
        pd.testing.assert_frame_equal(made(clean).iloc[:901], made(cut), check_freq=False)
    # A day later it is known, and the way back is not read as a crash.
    assert clean.over(1)["us"].iloc[901] == pytest.approx(
        np.log(known["SPX"].iloc[901] / known["SPX"].iloc[899])
    )
    assert clean.night()["us"].iloc[901] == clean.over(1)["us"].iloc[901]
    ended = world.levels(known | {"SPX": known["SPX"].iloc[:1000]}, MARKETS, DAYS, NEXT)
    assert np.isnan(ended.morning["us"].iloc[1100])


def test_late_american_prices_are_waited_for() -> None:
    futures = load_settings(REPO_ROOT / "config").futures
    assert futures is not None and futures.world is not None
    names = [m.symbol for m in futures.world.markets]
    day = pd.Timestamp("2026-12-24")
    rows = pd.DataFrame({"sym": names, "d": day, "c": 1.0})
    assert world_model.behind(rows, futures.world) == []
    rows.loc[rows["sym"] == "XLF", "d"] = day - pd.Timedelta(days=1)
    assert world_model.behind(rows, futures.world) == ["XLF"]


def test_the_morning_ranking_is_due_between_the_american_close_and_the_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    futures = load_settings(REPO_ROOT / "config").futures
    assert futures is not None
    path = tmp_path / "world.json"
    plain = {"day": "2026-12-24"}  # Thursday; NSE is closed on 25 December and opens on the 28th
    assert nse.next_open(dt.date(2026, 12, 24))[0] == dt.date(2026, 12, 28)

    def at(day: int, hour: int, minute: int = 0) -> bool:
        return nse.world_due(path, plain, dt.datetime(2026, 12, day, hour, minute, tzinfo=dt.UTC))

    assert at(24, 15)  # none yet
    feed: dict[str, Any] = {
        "version": nse_model.ranker.VERSION,
        "day": "2026-12-24",
        "picked_by": world_model.made_by(futures),
        "world": {"final": False},
    }
    nse_model.write_feed(path, feed)
    assert not at(24, 23) and not at(25, 22)
    assert at(25, 23) and at(28, 3)
    assert not at(28, 3, 40)  # too late for the 03:45 open
    nse_model.write_feed(path, feed | {"world": {"final": True}})
    assert not at(25, 23)
    nse_model.write_feed(path, feed | {"picked_by": "other markets"})
    assert at(24, 15)


# -- the account ---------------------------------------------------------------------------------


def world_feed(feed: dict[str, Any], made_by: str, final: bool) -> dict[str, Any]:
    studies = {
        "connections": {"links": []},
        "evidence": {"rows": [], "groups": [], "years": {}},
        "stops": [],
    }
    effects = {s: {"effect_pct": 1.0, "from": []} for s in feed["days"][feed["day"]]["ranks"]}
    moves = {s: 2.0 for s in effects}
    return feed | {
        "picked_by": made_by,
        "world": {
            "final": final,
            "opens": "2026-12-23",
            "waiting": [],
            "markets": [],
            "effects": effects,
            "exposures": [
                {"key": "oil", "name": "Oil", "rate": False, "move_pct": 8.0, "effects": moves}
            ],
            "studies": studies,
        },
    }


@pytest.fixture
def both(
    account: tuple[FuturesService, Path, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> tuple[FuturesService, FuturesService, Path, Any]:
    first, path, engine = account
    second = FuturesService(first._settings, research=None, world=True)  # type: ignore[arg-type]
    for name in ("_index_change", "expiry"):  # the same stand-ins as the first account
        monkeypatch.setattr(second, name, getattr(first, name))
    return first, second, path, engine


def test_the_two_accounts_are_separate_and_the_morning_decides_again(
    both: tuple[FuturesService, FuturesService, Path, Any],
    panels: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first, second, path, engine = both
    other = path.with_name(world_model.WORLD_FEED)
    now = dt.datetime(2026, 12, 22, 5, tzinfo=dt.UTC)
    for service in both[:2]:
        monkeypatch.setattr(service, "_before_next_open", lambda *_: True)
    feed = make_feed(panels, 5)
    nse_model.write_feed(path, feed)
    with Session(engine) as db:
        first.update(db, now)
        assert "no nightly ranking" in second.update(db, now)["note"]  # it waits for its own feed
        flipped = make_feed(panels, 5)
        today = flipped["days"][flipped["day"]]
        today["signals"] = {s: -v for s, v in today["signals"].items()}
        world_model.write(other, world_feed(flipped, second._made_by, final=False))
        second.update(db, now)

        def orders(service: FuturesService) -> set[tuple[str, str]]:
            return {(o["side"], o["symbol"]) for o in service.payload(db, now)["orders"]}

        plain, evening = orders(first), orders(second)
        assert plain and evening and not plain & evening
        world_model.write(other, world_feed(feed, second._made_by, final=True))
        second.update(db, now)
        assert orders(second) == plain and orders(first) == plain
        notes = [n["title"] for n in second.payload(db, now)["notes"]]
        assert sum("night abroad is over" in n for n in notes) == 1
        body = world_page.page(first, second, db, now)
        assert body["compare"]["world"]["value"] == second.cfg.capital
        assert body["world"]["final"] and body["exits"]["debate"] is None
        joined = world_page.joined_risk(first.risk_payload(db, now), body["risk"])
        assert joined["other_account"]["label"] == "PAPER"
    assert first.cfg.account_key != second.cfg.account_key


def test_the_risk_desk_shakes_the_open_trades(
    both: tuple[FuturesService, FuturesService, Path, Any], panels: Any
) -> None:
    first, second, path, _ = both
    feed = make_feed(panels, 5)
    world_model.write(
        path.with_name(world_model.WORLD_FEED), world_feed(feed, second._made_by, True)
    )
    a, b = list(feed["days"][feed["day"]]["ranks"])[:2]
    held = [
        {"symbol": a, "side": "long", "value": 500_000},
        {"symbol": b, "side": "short", "value": 200_000},
    ]
    shock = first._shocks(held)[0]
    # +2% on 5 lakh long and on 2 lakh short is +6,000: it hurts when oil falls instead.
    assert shock["effect"] == -6_000 and shock["move_pct"] == -8.0 and shock["most"] == a
    assert first._shocks([]) == []


def test_the_second_account_keeps_the_money_rules_of_the_first() -> None:
    futures = load_settings(REPO_ROOT / "config").futures
    assert futures is not None
    one, two = nse_model.account_params(futures), nse_model.account_params(futures.world_account())
    assert replace(two, month_loss_limit=one.month_loss_limit) == one
    assert [p.family for p in futures.world_account().plays] == ["ranking"]
    assert futures_service.WORLD_FEED != futures_service.FEED


def test_the_models_debate_reaches_the_page(tmp_path: Path) -> None:
    from app.lab.__main__ import main

    state, out = tmp_path / "research", tmp_path / "data"
    (state / "world").mkdir(parents=True)
    (state / "world" / "debate.json").write_text('{"summary": "run it"}', encoding="utf-8")
    assert main(["export", "--state", str(state), "--out", str(out)]) == 0
    assert (out / world_page.DEBATE_FILE).read_text(encoding="utf-8") == '{"summary": "run it"}'
