"""Move the paper account forward from the command line.

    python -m app.paper
    python -m app.paper enter-at-close   (one-off: see enter_at_close in the services)

With config/futures.yaml enabled it moves the long/short futures account
(app.services.futures) instead of the share account.

Processes every completed session not yet processed (see app.services.paper), then records
the risk desk's alerts (app.services.riskdesk). The scheduled GitHub workflow runs this
after fetching prices and before exporting the site."""

from __future__ import annotations

import json
import logging
import sys

from app.api.deps import (
    get_events,
    get_futures,
    get_nifty_options,
    get_options,
    get_paper,
    get_riskdesk,
    get_world,
)
from app.db import get_session_factory, init_db
from app.services.calendars import utc_now


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = sys.argv[1:] if argv is None else argv
    init_db()
    futures = get_futures()
    if futures is not None:
        # The futures plan replaces the share account, which stays stored as it was.
        with get_session_factory()() as db:
            futures.keep_feed(db)
            if args[:1] == ["enter-at-close"]:
                print(json.dumps(futures.enter_at_close(db, utc_now()), indent=2))
                return 0
            report = futures.update(db, utc_now())
            report["risk_desk"] = futures.risk_update(db, utc_now())
            second = get_world()
            if second is not None:  # the account that also reads other markets
                second.keep_feed(db)
                report["wrt_other"] = second.update(db, utc_now())
                report["wrt_other"]["risk_desk"] = second.risk_update(db, utc_now())
            for beside, account in get_events().items():  # with company results and block deals
                account.keep_feed(db)
                moved = account.update(db, utc_now())
                report[f"events_{beside}"] = moved | {
                    "risk_desk": account.risk_update(db, utc_now())
                }
            report["options"] = {
                name: account.update(db, utc_now()) for name, account in get_options().items()
            }
            nifty = get_nifty_options()
            if nifty is not None:
                report["nifty_options"] = nifty.update(db, utc_now())
        print(json.dumps(report, indent=2))
        return 0
    if args[:1] == ["enter-at-close"]:
        # One-off, at the owner's request: newly approved strategies' buy signals at the last
        # processed close, entered at that close's price (PAPER).
        with get_session_factory()() as db:
            print(json.dumps(get_paper().enter_at_close(db, utc_now()), indent=2))
        return 0
    with get_session_factory()() as db:
        report = get_paper().update(db, utc_now())
        report["risk_desk"] = get_riskdesk().update(db, utc_now())
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
