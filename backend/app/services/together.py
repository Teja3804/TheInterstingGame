"""All PAPER accounts looked at as if one person held them all: how much rides on each stock, and
what a bad night would cost. The accounts are trials of different rankings, each with its own
limits; nobody has to run them together. This only shows what would happen if somebody did."""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import futures, options
from app.models import FuturesAccount
from app.services.futures import FuturesService
from app.services.options import OptionsService
from app.services.quotes import iso

MOVE = 0.10  # one stock overnight: bad news at the company
WIDE = 0.05  # every stock at once, each against its trade
SHOWN = 12


def _side(part: futures.Position | options.Position) -> int:
    """+1 when it gains from a rising stock."""
    if isinstance(part, futures.Position):
        return part.sign
    return 1 if part.kind == options.PUT else -1


def _loss(part: futures.Position | options.Position, move: float, day: dt.date) -> float:
    if isinstance(part, futures.Position):
        return part.sign * part.mark * part.shares * move
    return options.if_moved({part.symbol: part}, day, move)[0]


def page(
    traders: Mapping[str, FuturesService],
    sellers: Mapping[str, OptionsService],
    db: Session,
    now: dt.datetime,
) -> dict[str, Any]:
    """`traders` and `sellers`: the futures and the option accounts by ranking."""
    rows = {a.key: a for a in db.scalars(select(FuturesAccount))}
    held: list[tuple[str, str, futures.Position | options.Position]] = []
    accounts: list[dict[str, Any]] = []
    last: dt.date | None = None

    def add(name: str, kind: str, row: FuturesAccount, capital: float) -> None:
        nonlocal last
        raw = json.loads(row.state_json)
        state = futures.State.from_json(raw) if kind == "futures" else options.State.from_json(raw)
        parts: list[futures.Position | options.Position] = list(state.positions.values())
        accounts.append(
            {
                "key": name,
                "kind": kind,
                "open": len(parts),
                "margin": round(sum(p.margin for p in parts)),
                "pnl": round(state.cash - capital),
            }
        )
        held.extend((name, kind, p) for p in parts)
        last = max(last or row.last_session, row.last_session)

    for name, trader in traders.items():
        if trader.cfg.account_key in rows:
            add(name, "futures", rows[trader.cfg.account_key], trader.params.capital)
    for name, seller in sellers.items():
        if seller.key in rows:
            add(name, "options", rows[seller.key], seller.rules.capital)
    day = last or now.date()
    stocks: dict[str, list[tuple[str, str, futures.Position | options.Position]]] = {}
    for item in held:
        stocks.setdefault(item[2].symbol, []).append(item)
    lines: list[dict[str, Any]] = []
    for symbol, items in stocks.items():
        down = sum(_loss(p, -MOVE, day) for _, _, p in items)
        up = sum(_loss(p, MOVE, day) for _, _, p in items)
        lines.append(
            {
                "symbol": symbol,
                "futures": sum(k == "futures" for _, k, _ in items),
                "options": sum(k == "options" for _, k, _ in items),
                "gains_if": "mixed"
                if len({_side(p) for _, _, p in items}) > 1
                else ("rises" if _side(items[0][2]) > 0 else "falls"),
                "worst": round(min(down, up)),
                "worst_if": "falls" if down <= up else "rises",
            }
        )
    lines.sort(key=lambda x: int(x["worst"]))

    def all_at_once(move: float | None) -> int:
        return round(
            sum(_loss(p, -_side(p) * WIDE if move is None else move, day) for _, _, p in held)
        )

    bets = {(p.symbol, _side(p)) for _, _, p in held}
    return {
        "label": "PAPER",
        "generated_at_utc": iso(now),
        "as_of": last.isoformat() if last else None,
        "accounts": accounts,
        "trades": len(held),
        "different": len(bets),
        "margin": round(sum(a["margin"] for a in accounts)),
        "pnl": round(sum(a["pnl"] for a in accounts)),
        "one_stock_pct": round(100 * MOVE),
        "stocks": lines[:SHOWN],
        "more": max(0, len(lines) - SHOWN),
        "wide_pct": round(100 * WIDE),
        "all_wrong": all_at_once(None),
        "market_down": all_at_once(-WIDE),
        "market_up": all_at_once(WIDE),
    }
