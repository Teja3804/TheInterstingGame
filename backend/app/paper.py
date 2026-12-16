"""Move the paper account forward from the command line.

    python -m app.paper

Processes every completed session not yet processed (see app.services.paper), then records
the risk desk's alerts (app.services.riskdesk). The scheduled GitHub workflow runs this
after fetching prices and before exporting the site."""

from __future__ import annotations

import json
import logging

from app.api.deps import get_paper, get_riskdesk
from app.db import get_session_factory, init_db
from app.services.calendars import utc_now


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    init_db()
    with get_session_factory()() as db:
        report = get_paper().update(db, utc_now())
        report["risk_desk"] = get_riskdesk().update(db, utc_now())
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
