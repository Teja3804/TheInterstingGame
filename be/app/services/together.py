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
from app.services.nifty_options import NiftyOptionsService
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


def _planned(trader: FuturesService, state: futures.State | options.State) -> list[Any]:
    """The trades of an account once its waiting orders are filled, at last evening's prices.
    A sold option starts at the money: the future stands about at its strike."""
    leaving = {o.symbol for o in state.pending if o.action == "close"}
    out: list[Any] = [p for s, p in state.positions.items() if s not in leaving]
    feed = trader.feed()
    quotes = feed["days"][feed["day"]]["quotes"] if feed else {}
    for o in state.pending:
        if o.action == "close":
            continue
        if isinstance(o, options.Order):
            out.append(
                options.Position(
                    o.symbol,
                    o.kind,
                    o.strike,
                    o.expiry,
                    o.lots,
                    o.shares,
                    "",
                    o.price,
                    o.price,
                    o.volatility,
                    o.margin * o.shares,
                    0.0,
                    o.strike,
                    o.volatility,
                    o.strike,
                    o.contracts,
                    o.reason,
                    rate_pct=o.rate_pct,
                )  # fmt: skip
            )
            continue
        q = quotes.get(o.symbol) or {}
        found = (q.get("contracts") or {}).get(o.contract)
        rate = trader.cfg.contracts.rate(o.symbol, q.get("margin_pct"))
        if not found or not rate:
            continue
        price, shares = float(found[3]), o.lots * o.lot
        out.append(
            futures.Position(
                o.symbol,
                o.side,
                o.lots,
                shares,
                "",
                price,
                0.0,
                None,
                price * shares * rate / 100,
                o.strategy,
                o.reason,
                o.max_hold,
                mark=price,
                contract=o.contract,
            )  # fmt: skip
        )
    return out


def page(
    traders: Mapping[str, FuturesService],
    sellers: Mapping[str, OptionsService],
    db: Session,
    now: dt.datetime,
    nifty: NiftyOptionsService | None = None,
) -> dict[str, Any]:
    """`traders` and `sellers`: the futures and the option accounts by ranking."""
    rows = {a.key: a for a in db.scalars(select(FuturesAccount))}
    held: list[tuple[str, str, futures.Position | options.Position]] = []
    accounts: list[dict[str, Any]] = []
    planned: list[futures.Position | options.Position] = []
    waiting = 0
    last: dt.date | None = None

    def add(
        name: str, kind: str, row: FuturesAccount, capital: float, trader: FuturesService
    ) -> None:
        nonlocal last, waiting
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
        planned.extend(_planned(trader, state))
        waiting += len(state.pending)
        last = max(last or row.last_session, row.last_session)

    for name, trader in traders.items():
        if trader.cfg.account_key in rows:
            add(name, "futures", rows[trader.cfg.account_key], trader.params.capital, trader)
    for name, seller in sellers.items():
        if seller.key in rows:
            add(name, "options", rows[seller.key], seller.rules.capital, traders[name])
    # The account on Nifty options holds no stock: it only counts when the whole market moves.
    falls = rises = 0.0
    if nifty is not None and nifty.key in rows:
        own = nifty.payload(db, now)["account"]
        falls, rises = nifty.loss_if(db, -WIDE), nifty.loss_if(db, WIDE)
        accounts.append(
            {
                "key": "nifty",
                "kind": "nifty options",
                "open": int(bool(falls or rises)),
                "margin": own["margin_used"],
                "pnl": own["total_pnl"],
            }
        )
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

    now_held = [p for _, _, p in held]

    def all_at_once(
        move: float | None, parts: list[futures.Position | options.Position] = now_held
    ) -> int:
        index = min(falls, rises) if move is None else falls if move < 0 else rises
        ours = (_loss(p, -_side(p) * WIDE if move is None else move, day) for p in parts)
        return round(sum(ours) + index)

    bets = {(p.symbol, _side(p)) for _, _, p in held}
    return {
        "label": "PAPER",
        "generated_at_utc": iso(now),
        "as_of": last.isoformat() if last else None,
        "accounts": accounts,
        "trades": len(held),
        "different": len(bets),
        "nifty": {"falls": round(falls), "rises": round(rises)} if falls or rises else None,
        "margin": round(sum(a["margin"] for a in accounts)),
        "pnl": round(sum(a["pnl"] for a in accounts)),
        "one_stock_pct": round(100 * MOVE),
        "stocks": lines[:SHOWN],
        "more": max(0, len(lines) - SHOWN),
        "wide_pct": round(100 * WIDE),
        "all_wrong": all_at_once(None),
        "market_down": all_at_once(-WIDE),
        "market_up": all_at_once(WIDE),
        # The same once tomorrow's orders are filled.
        "orders": waiting,
        "after_orders": {
            "trades": len(planned),
            "different": len({(p.symbol, _side(p)) for p in planned}),
            "margin": round(sum(p.margin for p in planned)),
            "all_wrong": all_at_once(None, planned),
            "market_down": all_at_once(-WIDE, planned),
            "market_up": all_at_once(WIDE, planned),
        },
    }
