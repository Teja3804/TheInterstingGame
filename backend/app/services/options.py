"""One PAPER account that sells options on ranked stocks. It reads the ranking of one futures
account and nothing else of it: money, trades and limits are its own."""

from __future__ import annotations

import copy
import datetime as dt
import hashlib
import json
from collections.abc import Mapping
from dataclasses import asdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import REPO_ROOT, Settings
from app.core import option_math as om
from app.core import options as core
from app.models import FuturesAccount, LiveFuture, LiveOption
from app.services import option_prices
from app.services.calendars import MarketCalendar
from app.services.futures import FuturesService
from app.services.nifty_options import NiftyOptionsService
from app.services.quotes import account_keys, iso

SHOWN_FILLS = 80
MOVES = (-0.10, -0.05, -0.02, 0.02, 0.05, 0.10)


def _day(text: str) -> dt.date:
    return dt.date.fromisoformat(text)


class OptionsService:
    def __init__(self, settings: Settings, ranking: FuturesService, name: str) -> None:
        plan = settings.futures
        assert plan is not None and plan.options is not None
        self.cfg, self.name, self.key = plan.options, name, account_keys(settings)[name]
        self._settings, self._ranking = settings, ranking
        self._contracts = plan.contracts
        self._market = plan.market
        c = self.cfg
        self.rules = core.Rules(
            capital=c.capital,
            margin_cap=c.margin_cap,
            fill_to=c.fill_to,
            trade_value=c.trade_value,
            largest=c.largest,
            enter_rank=c.enter_rank,
            keep_rank=c.keep_rank,
            month_loss_limit=c.month_loss_limit,
            least_days=c.least_days,
            leave_days=c.leave_days,
            least_contracts=c.least_contracts,
            fees=om.OptionFees(
                c.costs.sell_tax_pct,
                c.costs.exchange_pct,
                c.costs.stamp_buy_pct,
                c.costs.gst_pct,
                c.costs.per_order,
            ),
            new_trades=c.new_trades,
        )

    def _calendar(self) -> MarketCalendar:
        return MarketCalendar(
            self._market, self._settings.markets[self._market], self._settings.sessions
        )

    def _account(self, db: Session) -> FuturesAccount | None:
        return db.scalar(select(FuturesAccount).where(FuturesAccount.key == self.key))

    def _next(self, day: dt.date, count: int = 1) -> list[dt.date]:
        one = dt.timedelta(days=1)
        return self._calendar().sessions_between(day + one, day + 15 * one)[:count]

    def _in_time(self, day: dt.date, now: dt.datetime) -> bool:
        """Orders decided from `day` may only be made before the next open."""
        ahead = self._next(day)
        return bool(ahead) and now < self._calendar().session_open_utc(ahead[0])

    # -- moving the account ------------------------------------------------------------------

    def _decide(
        self,
        state: core.State,
        day: dt.date,
        feed: Mapping[str, Any],
        prices: option_prices.EveningPrices,
    ) -> None:
        after = self._next(day, 2)[-1]

        def ends(expiry: dt.date) -> bool:
            """Tomorrow is the last day with enough time left."""
            return (expiry - after).days < self.rules.leave_days

        def why(symbol: str, rank: float) -> str:
            top = rank > 0.5
            place = max(1, round(100 * (1 - rank if top else rank)))
            return f"ranked in the {'top' if top else 'bottom'} {place}%"

        today = feed["days"][day.isoformat()]
        # The higher of the rate on file and NSE's of the evening, as for the futures accounts.
        rates = {
            s: rate
            for s, q in today["quotes"].items()
            if (rate := self._contracts.rate(s, q.get("margin_pct")))
        }
        core.decide(self.rules, state, day, prices, today["ranks"], rates, ends, why)

    def _fingerprint(self, feed: Mapping[str, Any], day: dt.date) -> str:
        """Changes when this evening's ranks or our rules do: then the orders are decided again."""
        seen = [feed["days"][day.isoformat()]["ranks"], asdict(self.rules)]
        return hashlib.sha256(json.dumps(seen, sort_keys=True).encode()).hexdigest()[:16]

    def update(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        """Process every session of the ranking that has option prices and is not processed yet."""
        feed = self._ranking.feed()
        if feed is None:
            return {"processed": [], "note": "no nightly ranking yet"}
        tables = option_prices.read(REPO_ROOT / "data" / option_prices.FILE)
        days = [d for d in sorted(feed["days"]) if d in tables]
        account = self._account(db)
        if account is None:
            if not days or days[-1] != feed["day"]:
                return {"processed": [], "note": "waiting for NSE's option prices"}
            first = _day(days[-1])
            if not self._in_time(first, now):
                # Its first orders would be filled at an open that is already known.
                return {"processed": [], "note": "opens with the next evening's ranking"}
            state = core.State(cash=self.rules.capital)
            history: dict[str, Any] = {"fills": [], "days": [], "notes": []}
            self._decide(state, first, feed, self._prices(feed, tables, days[-1]))
            history["days"].append(asdict(core.point(state, first)))
            account = FuturesAccount(
                key=self.key, opened_session=first, last_session=first,
                state_json="", history_json="", updated_at=now,
            )  # fmt: skip
            db.add(account)
            processed = [days[-1]]
        else:
            state = core.State.from_json(json.loads(account.state_json))
            history = json.loads(account.history_json)
            processed = []
            for text in sorted(feed["days"]):
                day = _day(text)
                if day <= account.last_session:
                    continue
                if text not in tables:
                    break  # never skip a day: its fills and closing prices are needed
                prices = self._prices(feed, tables, text)
                for p in state.positions.values():
                    quote = feed["days"][text]["quotes"].get(p.symbol) or {}
                    factor = quote.get("factor") or 1.0
                    if factor != 1.0:
                        core.split(p, factor)
                for o in state.pending:
                    factor = (feed["days"][text]["quotes"].get(o.symbol) or {}).get("factor") or 1.0
                    if factor != 1.0:
                        core.split_order(o, factor)
                stopped = state.halted_month
                history["fills"] += [
                    asdict(f) for f in core.trade_session(self.rules, state, day, prices)
                ]
                if state.halted_month != stopped:
                    history["notes"].append({"date": text, "title": "Monthly loss limit reached"})
                self._decide(state, day, feed, prices)
                history["days"].append(asdict(core.point(state, day)))
                account.last_session = day
                processed.append(text)
            if (
                not processed
                and account.last_session.isoformat() == feed["day"]
                and feed["day"] in tables
                and history.get("rules") != self._fingerprint(feed, account.last_session)
                and self._in_time(account.last_session, now)
            ):
                self._decide(
                    state,
                    account.last_session,
                    feed,
                    self._prices(feed, tables, feed["day"]),
                )
                processed.append(f"{feed['day']} decided again")
        if processed:
            if account.last_session.isoformat() == feed["day"]:
                history["rules"] = self._fingerprint(feed, account.last_session)
            account.state_json = json.dumps(state.to_json())
            account.history_json = json.dumps(history)
            account.updated_at = now.astimezone(dt.UTC).replace(tzinfo=None) if now.tzinfo else now
            db.commit()
        waiting = account.last_session.isoformat() < feed["day"]
        return {
            "processed": processed,
            "orders": [
                f"{o.action} {o.kind} {o.symbol} {o.strike:g} x{o.lots}" for o in state.pending
            ],
            "note": "waiting for NSE's option prices" if waiting else None,
        }

    @staticmethod
    def _prices(
        feed: Mapping[str, Any], tables: Mapping[str, Any], day: str
    ) -> option_prices.EveningPrices:
        return option_prices.EveningPrices(feed["days"][day]["quotes"], tables[day])

    # -- the page ----------------------------------------------------------------------------

    def _so_far(
        self, db: Session, stored: core.State, last: dt.date
    ) -> tuple[core.State, list[core.Fill], option_prices.LivePrices | None, dt.datetime | None]:
        """The account with the running session as NSE's website shows it. For the page only:
        nothing is saved, and the evening file decides the final figures."""
        futures = [f for f in db.scalars(select(LiveFuture)) if f.date > last]
        if not futures:
            return stored, [], None, None
        day = max(f.date for f in futures)
        if self._next(last) != [day]:
            return stored, [], None, None  # a session in between is not processed yet
        live = option_prices.LivePrices(day, futures, db.scalars(select(LiveOption)))
        state = copy.deepcopy(stored)
        later = [
            o
            for o in state.pending
            if (bar := live.bar(o.symbol, _day(o.expiry), o.strike, o.kind)) is None or not bar.open
        ]
        state.pending = [o for o in state.pending if o not in later]
        missed = {s: p.missing for s, p in state.positions.items()}
        fills = core.trade_session(self.rules, state, day, live, settle=False)
        for symbol, p in state.positions.items():
            p.missing = missed.get(symbol, 0)
        state.pending += later
        return state, fills, live, max(f.fetched_at for f in futures if f.date == day)

    def rule_lines(self) -> list[str]:
        r = self.rules
        best, keep = round(100 * (1 - r.enter_rank)), round(100 * (1 - r.keep_rank))
        return [
            f"Sell a put on a stock in the best {best}% of the ranking, a call on one in the worst "
            f"{best}%. The strike nearest to the price, in the nearest month with at least "
            f"{r.least_days} days left.",
            "Sold at the option's first trade of the next day, less an estimated gap between "
            "buyers and sellers.",
            f"A put is bought back when its stock drops out of the best {keep}% of the ranking, a "
            f"call when it leaves the worst {keep}%, both while at least {r.leave_days} days are "
            "left.",
            f"At most {r.margin_cap:,.0f} INR of margin, never more than the account is worth. "
            f"New trades stop at {100 * r.fill_to:.0f}% of that. Each trade: about "
            f"{r.trade_value:,.0f} INR of shares.",
            "The margin is worked out again every evening. If the account cannot carry it, the "
            "trades ranked weakest are bought back.",
            f"Down {r.month_loss_limit:,.0f} INR in a month: everything closes until next month. "
            "It acts at the next open, so a gap can cost more.",
        ]

    def payload(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        r = self.rules
        body: dict[str, Any] = {
            "key": self.name,
            "label": "PAPER",
            "capital": r.capital,
            "margin_cap": r.margin_cap,
            "month_loss_limit": r.month_loss_limit,
            "keep_rank": r.keep_rank,
            "new_trades": r.new_trades,
            "rules": self.rule_lines(),
            "backtest": self._backtest(),
            "account": None,
        }
        account = self._account(db)
        if account is None:
            return body
        state = core.State.from_json(json.loads(account.state_json))
        history = json.loads(account.history_json)
        state, fresh, live, seen_at = self._so_far(db, state, account.last_session)
        ahead = self._next(account.last_session)
        today = ahead[0] if live is not None else account.last_session
        feed = self._ranking.feed()
        ranks = ((feed or {}).get("days", {}).get(account.last_session.isoformat()) or {}).get(
            "ranks", {}
        )
        fills = [*history["fills"], *(asdict(f) for f in fresh)]
        points = [(d["date"], float(d["equity"])) for d in history["days"]]
        if live is not None:
            points.append((today.isoformat(), state.cash))
        positions = [self._position(p, ranks, live, today) for p in state.positions.values()]
        closed = [f for f in fills if f["pnl"] is not None]
        time_part = sum(f["time_pnl"] for f in closed) + sum(x["time_pnl"] for x in positions)
        costs = sum(f["charges"] + f["gap_cost"] for f in fills)
        total = state.cash - r.capital
        month = today.isoformat()[:7]
        month_pnl = state.cash - next((v for d, v in reversed(points) if d[:7] < month), r.capital)
        gaps = [x["gap"] for x in [*positions, *self._orders(state, ranks, live)] if x.get("gap")]
        return body | {
            "account": {
                "opened": account.opened_session.isoformat(),
                "as_of": today.isoformat(),
                "seen_at_utc": iso(seen_at),
                "value": round(state.cash),
                "total_pnl": round(total),
                "total_pnl_pct": round(100 * total / r.capital, 2),
                "month_pnl": round(month_pnl),
                "halted": bool(state.month) and state.halted_month == month,
                "margin_used": round(sum(p.margin for p in state.positions.values())),
                "contract_value": round(sum(p.strike * p.shares for p in state.positions.values())),
                "premium_received": round(
                    sum(p.entry_price * p.shares for p in state.positions.values())
                ),
                "from_time": round(time_part),
                "from_moves": round(total - time_part + costs),
                "costs": round(costs),
                "closed": len(closed),
                "won": sum(f["pnl"] > 0 for f in closed),
            },
            "next_open_utc": iso(self._calendar().session_open_utc(ahead[0])) if ahead else None,
            "positions": sorted(positions, key=lambda x: -x["pnl"]),
            "orders": self._orders(state, ranks, live),
            "fills": [
                {
                    **{k: f[k] for k in ("date", "symbol", "action", "kind", "strike", "expiry")},
                    "shares": f["shares"],
                    "price": round(f["price"], 2),
                    "pnl": None if f["pnl"] is None else round(f["pnl"]),
                    "reason": f["reason"],
                    "estimate": live is not None and f["date"] == today.isoformat(),
                }
                for f in reversed(fills)
            ][:SHOWN_FILLS],
            "months": self._months(points),
            "series": [{"date": d, "value": round(v)} for d, v in points],
            "notes": history["notes"][-5:][::-1],
            "shocks": [
                {
                    "move_pct": round(100 * m),
                    "pnl": round((moved := core.if_moved(state.positions, today, m))[0]),
                    "margin": round(moved[1]),
                }
                for m in MOVES
            ],
            "all_wrong": self._all_wrong(state, today),
            "gap": None
            if not gaps
            else {
                "options": len(gaps),
                "real_pct": round(sum(g["real_pct"] for g in gaps) / len(gaps), 3),
                "charged_pct": round(sum(g["charged_pct"] for g in gaps) / len(gaps), 3),
            },
        }

    @staticmethod
    def _all_wrong(state: core.State, today: dt.date) -> dict[str, int]:
        """Every stock moves 5% against us at once: loss, margin then needed, what is left."""
        profit, need = core.if_moved(state.positions, today, 0.05, against=True)
        return {"pnl": round(profit), "margin": round(need), "value": round(state.cash + profit)}

    def _months(self, points: list[tuple[str, float]]) -> list[dict[str, Any]]:
        out: dict[str, float] = {}
        before = self.rules.capital
        for day, value in points:
            out[day[:7]] = out.get(day[:7], 0.0) + value - before
            before = value
        return [{"month": m, "pnl": round(v)} for m, v in sorted(out.items(), reverse=True)]

    def _gap(
        self,
        item: core.Position | core.Order,
        live: option_prices.LivePrices | None,
        share: float,
    ) -> dict[str, float] | None:
        """Half the gap between the best buyer and seller now, against the one we charge."""
        row = live.row(item.symbol, item.expiry, item.strike, item.kind) if live else None
        if row is None or not row.bid or not row.ask or row.ask < row.bid or share <= 0:
            return None
        return {
            "real_pct": round(100 * (row.ask - row.bid) / 2 / share, 4),
            "charged_pct": round(100 * om.half_gap(item.contracts, share) / share, 4),
        }

    def _position(
        self,
        p: core.Position,
        ranks: Mapping[str, float],
        live: option_prices.LivePrices | None,
        today: dt.date,
    ) -> dict[str, Any]:
        rank = ranks.get(p.symbol)
        expiry = _day(p.expiry)
        shown = live is not None and live.future(p.symbol, expiry) is not None
        bar = live.bar(p.symbol, expiry, p.strike, p.kind) if live is not None else None
        # The share price at expiry below (put) or above (call) which the trade loses.
        edge = p.strike - p.entry_price if p.kind == core.PUT else p.strike + p.entry_price
        return {
            "symbol": p.symbol,
            "kind": p.kind,
            "strike": round(p.strike, 2),
            "expiry": p.expiry,
            "days_left": (expiry - today).days,
            "lots": p.lots,
            "shares": p.shares,
            "entry_date": p.entry_date,
            "sold_at": round(p.entry_price, 2),
            "price": round(p.mark, 2),
            "live": shown,
            "estimate": shown and bar is None,  # nobody traded this option yet today
            "future": round(p.future, 2),
            "loses_beyond": round(edge, 2),
            "pnl": round((p.entry_price - p.mark) * p.shares - p.charges),
            "time_pnl": round(core.time_pnl(p, today)),
            "margin": round(p.margin),
            "rank": rank,
            "reason": p.reason,
            "no_price": p.missing,
            "gap": self._gap(p, live, p.future),
        }

    def _orders(
        self,
        state: core.State,
        ranks: Mapping[str, float],
        live: option_prices.LivePrices | None,
    ) -> list[dict[str, Any]]:
        out = []
        for o in state.pending:
            future = live.future(o.symbol, _day(o.expiry)) if live is not None else None
            out.append(
                {
                    "symbol": o.symbol,
                    "action": o.action,
                    "kind": o.kind,
                    "strike": round(o.strike, 2),
                    "expiry": o.expiry,
                    "lots": o.lots,
                    "shares": o.shares,
                    "price": round(o.price, 2),
                    "margin": round(o.margin * o.shares),
                    "rank": ranks.get(o.symbol),
                    "reason": o.reason,
                    "gap": self._gap(o, live, future[1]) if future else None,
                }
            )
        return out

    def _backtest(self) -> dict[str, Any] | None:
        """The past test made once with the full option history, stored beside the ranking."""
        try:
            path = REPO_ROOT / "data" / option_prices.TESTS_FILE
            raw = json.loads(path.read_text(encoding="utf-8"))
            made: dict[str, Any] = {k: raw[k] for k in ("made_on", "first", "last", "repeats")}
            return made | dict(raw["accounts"][self.name])
        except (OSError, ValueError, KeyError, TypeError):
            return None


def page(
    services: Mapping[str, OptionsService],
    db: Session,
    now: dt.datetime,
    nifty: NiftyOptionsService | None = None,
) -> dict[str, Any]:
    return {
        "label": "PAPER",
        "generated_at_utc": iso(now),
        "nifty": None if nifty is None else nifty.payload(db, now),
        "accounts": [s.payload(db, now) for s in services.values()],
    }
