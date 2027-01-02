"""The page "Results & deals": the two PAPER accounts that also read company results and block
deals, next to the accounts they stand beside."""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping
from typing import Any

from sqlalchemy.orm import Session

from app.services import world_page
from app.services.futures import FuturesService


def page(
    plain: FuturesService,
    world: FuturesService | None,
    marked: Mapping[str, FuturesService],
    db: Session,
    now: dt.datetime,
) -> dict[str, Any]:
    beside = {"plain": plain} | ({"world": world} if world is not None else {})
    pairs = []
    for key, service in marked.items():
        body, base = service.payload(db, now), beside[key].payload(db, now)
        account = body.get("account")
        start = account["opened"] if account else None  # both count from the same close
        feed = service.feed()
        ours = {x["symbol"] for x in [*body.get("positions", []), *body.get("orders", [])]}
        base_has = {x["symbol"] for x in [*base.get("positions", []), *base.get("orders", [])]}
        found = feed["events"] if feed else None
        pairs.append(
            {
                "key": key,
                "from": start,
                "account": body,
                "risk": service.risk_payload(db, now),
                "with_events": world_page.side(body, start),
                "without": world_page.side(base, start),
                # What the new data changed so far: stocks only one of the two has.
                "only_here": sorted(ours - base_has),
                "only_there": sorted(base_has - ours),
                "events": None
                if feed is None or found is None
                else {
                    "day": feed["day"],
                    "made_at_utc": feed["made_at_utc"],
                    "rules": found["rules"],
                    "stocks": [x | {"held": x["symbol"] in ours} for x in found["stocks"]],
                    "upcoming": [x | {"held": x["symbol"] in ours} for x in found["upcoming"]],
                },
            }
        )
    return {"pairs": pairs}
