"""The page "WRT other": the second PAPER account next to the first, and the other markets."""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Mapping
from typing import Any

from sqlalchemy.orm import Session

from app.config import REPO_ROOT
from app.services.futures import FuturesService

DEBATE_FILE = "world-debate.json"  # from the research branch, by `python -m app.lab export`
PREFIX = "WRT other: "


def read_debate() -> dict[str, Any] | None:
    try:
        raw = json.loads((REPO_ROOT / "data" / DEBATE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return raw if isinstance(raw, dict) else None


def _since(body: Mapping[str, Any], start: str) -> int | None:
    """Profit or loss since the close of `start`, so both accounts count the same days."""
    account = body.get("account")
    if account is None:
        return None
    before = [d["value"] for d in body.get("series", []) if d["date"] <= start]
    first = before[-1] if before else body["capital"]
    return round(float(account["value"]) - float(first))


def _side(body: Mapping[str, Any], start: str | None) -> dict[str, Any]:
    test = body.get("backtest") or {}
    account = body.get("account") or {}
    return {
        "since_start": _since(body, start) if start else None,
        "value": account.get("value"),
        "total_pnl": account.get("total_pnl"),
        "month_pnl": account.get("month_pnl"),
        "trades_open": len(body.get("positions", [])),
        "if_every_stop": account.get("if_every_stop"),
        "avg_month_pct": (test.get("shaken") or {}).get("avg_month_pct"),
        "recent_month_pct": (test.get("recent") or {}).get("shaken_avg_pct"),
        "worst_fall_pct": (test.get("shaken") or {}).get("worst_fall_pct"),
        "months_at_target": (test.get("shaken") or {}).get("months_at_target"),
    }


def page(
    plain: FuturesService, second: FuturesService, db: Session, now: dt.datetime
) -> dict[str, Any]:
    body, first = second.payload(db, now), plain.payload(db, now)
    account = body.get("account")
    start = account["opened"] if account else None
    feed = second.feed()
    out: dict[str, Any] = {
        "account": body,
        "exits": second.exits_payload(db, now) | {"debate": None},
        "risk": second.risk_payload(db, now),
        "compare": {"from": start, "plain": _side(first, start), "world": _side(body, start)},
        "debate": read_debate(),
        "world": None,
    }
    if feed is None:
        return out
    ours = {p["symbol"] for b in (body, first) for p in b.get("positions", [])}
    ours |= {o["symbol"] for b in (body, first) for o in b.get("orders", [])}
    world = feed["world"]
    out["world"] = {
        "day": feed["day"],
        "made_at_utc": feed["made_at_utc"],
        "final": world["final"],
        "opens": world["opens"],
        "waiting": world["waiting"],
        "markets": world["markets"],
        "effects": [
            {"symbol": s, "held": s in ours, **e}
            for s, e in sorted(world["effects"].items(), key=lambda x: -abs(x[1]["effect_pct"]))
            if s in ours or e["from"]
        ][:60],
        **world["studies"],
    }
    return out


def joined_risk(first: dict[str, Any], second: Mapping[str, Any]) -> dict[str, Any]:
    """One list of alerts for both accounts, so the site's banner and the phone message cover the
    second one too. Alerts about past tests stay on its own page."""
    extra = [
        a | {"key": f"world_{a['key']}", "title": PREFIX + a["title"]}
        for a in second["alerts"]
        if a["label"] == "PAPER"
    ]
    order = list(first["counts"])
    alerts = sorted([*first["alerts"], *extra], key=lambda a: order.index(a["severity"]))
    counts = {s: sum(a["severity"] == s for a in alerts) for s in order}
    return first | {"alerts": alerts, "counts": counts, "other_account": second["account"]}
