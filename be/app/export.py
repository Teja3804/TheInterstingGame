"""Writes every screen's data as JSON files, for the hosted read-only snapshot.

    python -m app.export OUTPUT_DIR [--scheduled]

The files hold exactly what the API would return at the moment of export. `--scheduled` marks
the export as made by the scheduled GitHub workflow that republishes the website.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from app.api import routes
from app.api.deps import (
    get_analysis,
    get_events,
    get_futures,
    get_nifty_options,
    get_options,
    get_paper,
    get_quotes,
    get_riskdesk,
    get_traders,
    get_world,
)
from app.config import get_settings
from app.db import get_session_factory, init_db
from app.services import events_page, options, together, world_page
from app.services.analysis import iso_utc
from app.services.calendars import utc_now


def _write(path: Path, body: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, separators=(",", ":"), allow_nan=False), encoding="utf-8")


def export(output: Path, scheduled: bool = False) -> int:
    settings, analysis = get_settings(), get_analysis()
    init_db()
    with get_session_factory()() as db:
        status = routes.sources_status(db, settings, analysis)
        site = settings.site
        status["snapshot"] = {
            "exported_at_utc": iso_utc(utc_now()),
            "scheduled": scheduled,
            "update_every_minutes": site.update_every_minutes if scheduled else None,
            "stale_after_minutes": site.stale_after_minutes if scheduled else None,
            "note": (
                "Updated by a scheduled GitHub job about every "
                f"{site.update_every_minutes} minutes while a market is open. "
                "Figures are as of the update time shown."
                if scheduled
                else "Read-only snapshot. Figures are as of the export time shown."
            ),
        }
        _write(output / "status.json", status)
        _write(output / "quotes.json", get_quotes().payload(db, utc_now()))
        futures = get_futures()
        if futures is not None:
            futures.keep_feed(db)
            _write(output / "paper.json", futures.payload(db, utc_now()))
            desk = futures.risk_payload(db, utc_now())
            _write(output / "exits.json", futures.exits_payload(db, utc_now()))
            second = get_world()
            if second is not None:
                second.keep_feed(db)
                body = world_page.page(futures, second, db, utc_now())
                _write(output / "world.json", body)
                desk = world_page.joined_risk(desk, body["risk"])
            _write(output / "riskdesk.json", desk)
            marked = get_events()
            if marked:
                for account in marked.values():
                    account.keep_feed(db)
                page = events_page.page(futures, second, marked, db, utc_now())
                _write(output / "events.json", page)
            if get_options():
                _write(
                    output / "options.json",
                    options.page(get_options(), db, utc_now(), get_nifty_options()),
                )
            _write(
                output / "together.json",
                together.page(get_traders(), get_options(), db, utc_now(), get_nifty_options()),
            )
        else:
            _write(output / "paper.json", get_paper().payload(db, utc_now()))
            _write(output / "riskdesk.json", get_riskdesk().payload(db, utc_now()))
        # status, quotes, paper, riskdesk; with the futures plan also exits, and one file for the
        # second account, one for the two with company events, one for the option accounts
        # and one for all of them together.
        more = [get_world(), get_events(), get_options()]
        count = 4 if futures is None else 6 + sum(bool(x) for x in more)
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description="Export a read-only JSON snapshot.")
    parser.add_argument("output", type=Path)
    parser.add_argument("--sessions", type=int, help="no longer used, still accepted")
    parser.add_argument(
        "--scheduled", action="store_true", help="made by the scheduled publishing workflow"
    )
    args = parser.parse_args()
    count = export(args.output, args.scheduled)
    print(f"wrote {count} files to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
