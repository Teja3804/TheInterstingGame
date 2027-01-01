"""The nightly ranking of stock futures from NSE's public files (.github/workflows/ranking.yml).

    python -m app.nse due --feed ../data/futures-model.json --world ../data/futures-world.json
    python -m app.nse update --state ../nse-state --feed ../nse-model/futures-model.json

`due` prints yes when a finished Indian session is not in the feed yet and NSE's evening files
should be out, or when the rules changed since the feed was made. `update` fetches the missing
sessions, scores them and writes the feed; it prints what it did and leaves everything as it was
when the files are not published yet.

`--world` is the ranking of the second PAPER account, which also reads other markets
(app.services.world_model). It is due with every new ranking, and once more in the morning when
America has closed and India has not opened: then only this file is made again.

`--events` also makes the rankings of the two accounts that read company results and block deals
(app.services.events_model), next to the feed, whenever the ranking they stand on is new.

`--options` keeps the last sessions' option prices in a small file, for the accounts that
sell options.
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from app.config import get_settings
from app.providers.events import EventSource
from app.providers.nse import fetch_day
from app.providers.world import fetch_world
from app.services import events_model, margins, nse_model, option_prices, world_model
from app.services.calendars import MarketCalendar, utc_now

READY_AFTER = dt.timedelta(hours=3)  # after the close; the last file comes around 18:30 IST
PATIENCE = dt.timedelta(hours=2)  # how long to wait for a market the free source is late with
LAST_CALL = dt.timedelta(minutes=20)  # a ranking started later would miss the open


def _calendar() -> MarketCalendar:
    settings = get_settings()
    return MarketCalendar("IN", settings.markets["IN"], settings.sessions)


def last_published(now: dt.datetime) -> dt.date | None:
    """The last session whose evening files should exist."""
    calendar = _calendar()
    today = now.astimezone(calendar.tz).date()
    done = [
        s
        for s in calendar.sessions_between(today - dt.timedelta(days=12), today)
        if now >= calendar.session_close_utc(s) + READY_AFTER
    ]
    return done[-1] if done else None


def _made_by_our_rules(feed: dict[str, Any]) -> bool:
    settings = get_settings()
    assert settings.futures is not None
    return feed.get("picked_by") == nse_model.picked_by(settings.futures)


def next_open(day: dt.date) -> tuple[dt.date, dt.datetime]:
    """The session after `day` and when it opens."""
    calendar = _calendar()
    ahead = calendar.sessions_between(day + dt.timedelta(days=1), day + dt.timedelta(days=15))
    return ahead[0], calendar.session_open_utc(ahead[0])


def night_ready(day: dt.date, ready_utc: dt.time) -> dt.datetime:
    """When the last American day before the session after `day` is complete."""
    last = next_open(day)[0] - dt.timedelta(days=1)
    while last.weekday() >= 5:
        last -= dt.timedelta(days=1)
    return dt.datetime.combine(last, ready_utc, dt.UTC)


def world_due(world_path: Path, plain: dict[str, Any], now: dt.datetime) -> bool:
    """Is there no world-aware ranking for the plain one's day, or only the evening's?"""
    futures = get_settings().futures
    if futures is None or futures.world is None or not futures.world.enabled:
        return False
    day = dt.date.fromisoformat(plain["day"])
    if now >= next_open(day)[1] - LAST_CALL:
        return False  # too late for its orders; the next evening makes a new one
    feed = nse_model.read_feed(world_path)
    if (
        feed is None
        or feed["day"] != plain["day"]
        or feed.get("picked_by") != world_model.made_by(futures)
    ):
        return True
    return not feed["world"]["final"] and now >= night_ready(day, futures.world.ready_utc)


def event_paths(feed_path: Path) -> dict[bool, Path]:
    """Where the rankings with company events are kept, by "stands on the world-aware one"."""
    return {
        False: feed_path.with_name(events_model.EVENTS_FEED),
        True: feed_path.with_name(events_model.WORLD_EVENTS_FEED),
    }


def events_due(
    feed_path: Path, plain: dict[str, Any], world_path: Path | None, now: dt.datetime
) -> list[bool]:
    """Which rankings with company events are missing or stand on an older ranking."""
    futures = get_settings().futures
    if futures is None or futures.events is None or not futures.events.enabled:
        return []
    if now >= next_open(dt.date.fromisoformat(plain["day"]))[1] - LAST_CALL:
        return []
    out = []
    for world, path in event_paths(feed_path).items():
        under = plain
        if world:
            other = nse_model.read_feed(world_path) if world_path is not None else None
            if other is None or other["day"] != plain["day"]:
                continue  # the ranking it stands on comes first
            under = other
        feed = nse_model.read_feed(path)
        if (
            feed is None
            or feed["day"] != under["day"]
            or feed.get("picked_by") != events_model.made_by(futures, world)
            or (world and feed["world"]["final"] != under["world"]["final"])
        ):
            out.append(world)
    return out


def keep_margins(state: Path, day: dt.date) -> None:
    """NSE's margins of the session. Without them the last known ones are used."""
    try:
        if margins.keep_today(state, day):
            print(f"margins for {day}")
    except Exception:  # noqa: BLE001
        logging.getLogger(__name__).exception("no margin file this time")


def options_due(path: Path, feed: dict[str, Any]) -> bool:
    futures = get_settings().futures
    if futures is None or futures.options is None or not futures.options.enabled:
        return False
    return bool(option_prices.missing(path, feed, futures.options.keep_sessions))


def keep_options(path: Path, feed_path: Path) -> None:
    """A failure never holds back the rankings; it is tried again at the next update."""
    futures, feed = get_settings().futures, nse_model.read_feed(feed_path)
    if feed is None or futures is None or futures.options is None or not options_due(path, feed):
        return
    try:
        for day in option_prices.keep(path, feed, futures.options.keep_sessions):
            print(f"option prices for {day}")
    except Exception:  # noqa: BLE001
        logging.getLogger(__name__).exception("no option prices this time")


def due(
    feed_path: Path,
    now: dt.datetime,
    world_path: Path | None = None,
    events: bool = False,
    options_path: Path | None = None,
) -> bool:
    last = last_published(now)
    if last is None:
        return False
    feed = nse_model.read_feed(feed_path)
    if feed is not None and world_path is not None and world_due(world_path, feed, now):
        return True
    if feed is not None and events and events_due(feed_path, feed, world_path, now):
        return True
    if feed is not None and options_path is not None and options_due(options_path, feed):
        return True
    return feed is None or not _made_by_our_rules(feed) or dt.date.fromisoformat(feed["day"]) < last


def _vix() -> object:
    import yfinance as yf

    frame = yf.Ticker("^INDIAVIX").history(start="2007-01-01", auto_adjust=False)
    close = frame["Close"].dropna()
    close.index = close.index.tz_localize(None).normalize()
    return close


def update(
    state: Path,
    feed_path: Path,
    now: dt.datetime,
    world_path: Path | None = None,
    events: bool = False,
) -> bool:
    settings = get_settings()
    assert settings.futures is not None
    last = last_published(now)
    have = nse_model.stored_days(state)
    if not have or last is None:
        raise SystemExit("no stored NSE tables: restore the nse-data branch first")
    calendar = _calendar()
    for day in calendar.sessions_between(have[-1] + dt.timedelta(days=1), last):
        found = fetch_day(day)
        if found is None:
            print(f"{day}: not published")
            break
        nse_model.add_day(state, day, found)
        keep_margins(state, day)
        have.append(day)
        print(f"{day}: {len(found.futures)} futures, {len(found.options)} option rows")
    feed = nse_model.read_feed(feed_path)
    current = feed is not None and dt.date.fromisoformat(feed["day"]) >= have[-1]
    done = feed is not None and current and _made_by_our_rules(feed)
    also_world = world_path is not None and (
        not done or (feed is not None and world_due(world_path, feed, now))
    )
    also_events = events and (
        not done
        or also_world
        or (feed is not None and bool(events_due(feed_path, feed, world_path, now)))
    )
    if done and not also_world and not also_events:
        print("nothing new")
        return False
    if not done:
        vix = _vix()
        if len(vix) < 4000:  # type: ignore[arg-type]
            raise SystemExit("India VIX history is incomplete; trying again next time")
        nse_model.save_vix(state, vix)  # type: ignore[arg-type]
    data = nse_model.load(state)
    scores, rules, own = nse_model.update_scores(state, data)
    fut = nse_model.futures_table(state)
    contracts = nse_model.load_contracts(data, fut, state)
    if done:
        if also_world and world_path is not None:
            _world(state, world_path, now, data, (scores, rules, own), fut, contracts)
        if also_events:
            _events(state, feed_path, world_path, now, data, scores, rules, fut, contracts)
        return True
    tests = nse_model.run_tests(settings.futures, data, scores, contracts)
    tables = {name: nse_model.read_table(state, name) for name in ("opt", "dlv", "part")}
    tables |= {"fut": fut, "vix": pd.read_parquet(state / "vix.parquet")}
    stamp = now.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    new = nse_model.make_feed(
        settings.futures, fut, data, scores, rules, tests, contracts, tables, stamp
    )
    nse_model.write_feed(feed_path, new)
    book = tests["book"]
    print(f"ranking for {new['day']}: BACKTEST {book['avg_month_pct']}% a month, {tests['shaken']}")
    if also_world:
        assert world_path is not None
        _world(state, world_path, now, data, (scores, rules, own), fut, contracts)
    if also_events:
        _events(state, feed_path, world_path, now, data, scores, rules, fut, contracts)
    return True


def _events(
    state: Path,
    feed_path: Path,
    world_path: Path | None,
    now: dt.datetime,
    data: Any,
    scores: pd.DataFrame,
    rules: dict[str, Any],
    fut: pd.DataFrame,
    contracts: Any,
) -> None:
    """The rankings with company results and block deals. A failure never holds back the others."""
    futures = get_settings().futures
    plain = nse_model.read_feed(feed_path)
    if futures is None or futures.events is None or plain is None:
        return
    missing = events_due(feed_path, plain, world_path, now)
    if not missing:
        return
    try:
        names = {str(c) for c in data.close.columns}
        events_model.refresh(state, EventSource(), futures.events, names, now.date())
        for world in missing:
            under, base = plain, scores
            if world:
                assert world_path is not None and futures.world is not None
                other = nse_model.read_feed(world_path)
                assert other is not None
                under = other
                base = world_model.stored(state, scores, futures.world.weight)
            path = event_paths(feed_path)[world]
            feed = events_model.make(
                futures, state, data, base, rules, fut, contracts, path, under, world, now
            )
            world_model.write(path, feed)
            print(
                f"ranking with company events ({'WRT other' if world else 'plain'}) for "
                f"{feed['day']}: {len(feed['events']['stocks'])} stocks marked, "
                f"{feed['tests']['shaken']}"
            )
    except Exception:  # noqa: BLE001
        logging.getLogger(__name__).exception("no ranking with company events this time")


def _world(
    state: Path,
    path: Path,
    now: dt.datetime,
    data: Any,
    ranking: tuple[pd.DataFrame, dict[str, Any], pd.DataFrame],
    fut: pd.DataFrame,
    contracts: Any,
) -> None:
    """The second account's ranking. A failure here never holds back the first one."""
    futures = get_settings().futures
    if futures is None or futures.world is None or not futures.world.enabled:
        return
    try:
        plan = futures.world
        fetched = fetch_world([m.symbol for m in plan.markets], plan.history_from)
        world_model.save_prices(state, fetched)
        waiting = world_model.behind(world_model.read_prices(state), plan)
        day = data.days[-1].date()
        opens = next_open(day)[0]
        ready = night_ready(day, plan.ready_utc)
        # Late prices are waited for, but not until the open is missed.
        final = now >= ready and (not waiting or now >= ready + PATIENCE)
        feed = world_model.make(
            futures, state, data, ranking, fut, contracts, path, opens, final, now, waiting
        )
        world_model.write(path, feed)
    except Exception:  # noqa: BLE001
        logging.getLogger(__name__).exception("no ranking with other markets this time")
        return
    print(
        f"ranking with other markets for {feed['day']} "
        f"({'final' if final else 'evening version'}): {feed['tests']['shaken']}"
    )


def past_margins(state: Path, year: int, out: Path) -> None:
    """One margin file a week of a past year, for the weeks that are not stored yet."""
    held = pd.read_parquet(state / f"fut_{year}.parquet", columns=["d"])["d"].unique()
    sessions = sorted(dt.date.fromisoformat(str(d)) for d in held)
    have = {dt.date.fromisoformat(d).isocalendar()[:2] for d in margins.read(state)["d"].unique()}
    found = margins.fetch_past([d for d in sessions if d.isocalendar()[:2] not in have])
    out.mkdir(parents=True, exist_ok=True)
    if len(found):
        margins.add(out, found)
    print(f"{year}: {found['d'].nunique() if len(found) else 0} margin files")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("due", "update", "margins"))
    parser.add_argument("--state", type=Path, default=Path("../nse-state"))
    parser.add_argument("--feed", type=Path, default=Path("../data/futures-model.json"))
    parser.add_argument("--world", type=Path)
    parser.add_argument("--events", action="store_true")
    parser.add_argument("--options", type=Path)
    parser.add_argument("--year", type=int, help="margins: the past year to collect")
    parser.add_argument("--out", type=Path, default=Path("../margins"))
    args = parser.parse_args()
    if args.command == "margins":
        past_margins(args.state, args.year, args.out)
    elif args.command == "due":
        print("yes" if due(args.feed, utc_now(), args.world, args.events, args.options) else "no")
    else:
        update(args.state, args.feed, utc_now(), args.world, args.events)
        if args.options is not None:
            keep_options(args.options, args.feed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
