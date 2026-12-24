"""The nightly ranking of stock futures from NSE's public files (.github/workflows/ranking.yml).

    python -m app.nse due --feed ../data/futures-model.json
    python -m app.nse update --state ../nse-state --feed ../nse-model/futures-model.json

`due` prints yes when a finished Indian session is not in the feed yet and NSE's evening files
should be out, or when the rules changed since the feed was made. `update` fetches the missing
sessions, scores them and writes the feed; it prints what it did and leaves everything as it was
when the files are not published yet.
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from app.config import get_settings
from app.providers.nse import fetch_day
from app.services import nse_model
from app.services.calendars import MarketCalendar, utc_now

READY_AFTER = dt.timedelta(hours=3)  # after the close; the last file comes around 18:30 IST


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


def due(feed_path: Path, now: dt.datetime) -> bool:
    last = last_published(now)
    if last is None:
        return False
    feed = nse_model.read_feed(feed_path)
    return feed is None or not _made_by_our_rules(feed) or dt.date.fromisoformat(feed["day"]) < last


def _vix() -> object:
    import yfinance as yf

    frame = yf.Ticker("^INDIAVIX").history(start="2007-01-01", auto_adjust=False)
    close = frame["Close"].dropna()
    close.index = close.index.tz_localize(None).normalize()
    return close


def update(state: Path, feed_path: Path, now: dt.datetime) -> bool:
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
        have.append(day)
        print(f"{day}: {len(found.futures)} futures, {len(found.options)} option rows")
    feed = nse_model.read_feed(feed_path)
    current = feed is not None and dt.date.fromisoformat(feed["day"]) >= have[-1]
    if feed is not None and current and _made_by_our_rules(feed):
        print("nothing new")
        return False
    vix = _vix()
    if len(vix) < 4000:  # type: ignore[arg-type]
        raise SystemExit("India VIX history is incomplete; trying again next time")
    nse_model.save_vix(state, vix)  # type: ignore[arg-type]
    data = nse_model.load(state)
    scores, rules = nse_model.update_scores(state, data)
    fut = nse_model.futures_table(state)
    contracts = nse_model.load_contracts(data, fut)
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
    return True


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("due", "update"))
    parser.add_argument("--state", type=Path, default=Path("../nse-state"))
    parser.add_argument("--feed", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "due":
        print("yes" if due(args.feed, utc_now()) else "no")
    else:
        update(args.state, args.feed, utc_now())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
