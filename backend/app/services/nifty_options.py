"""The PAPER account on Nifty options: moves it through each session with NSE's own prices of that
day, and prepares its page. Rules and arithmetic: app/core/nifty_options.py.

Every update replays the running session from its start with NSE's charts, so a late update gives
the same trades at the same times as a punctual one. Only a finished session is stored as final."""

from __future__ import annotations

import copy
import datetime as dt
import json
from collections.abc import Callable
from dataclasses import asdict
from typing import Any, Protocol

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import REPO_ROOT, NiftyOptionsConfig, OptionCostsConfig, Settings, get_settings
from app.core import nifty_options as core
from app.core import nifty_swings as sw
from app.core import option_math as om
from app.models import FuturesAccount
from app.providers.nse import NseError
from app.providers.nse_intraday import NseDay
from app.services.calendars import MarketCalendar
from app.services.quotes import iso

SWINGS_FILE = "nifty-swings.parquet"  # Nifty's daily swings since 2017
TESTS_FILE = "nifty-option-tests.json"
SHOWN_FILLS = 120
MOVES = (-0.10, -0.05, -0.03, -0.01, 0.01, 0.03, 0.05, 0.10)
KEPT_SWINGS = 400
AFTER_CLOSE = dt.timedelta(minutes=3)


class Source(Protocol):
    def expiries(self) -> list[dt.date]: ...
    def today(self) -> NseDay: ...
    def earlier(self) -> dict[str, tuple[float, list[float], float]]: ...


def _minute(clock: str) -> int:
    return int(clock[:2]) * 60 + int(clock[3:]) - (9 * 60 + 15)


def clock(minute: int) -> str:
    """The time at the end of a minute of the session."""
    at = 9 * 60 + 15 + minute
    return f"{at // 60}:{at % 60:02d}"


def plan_rules(c: NiftyOptionsConfig, costs: OptionCostsConfig | None = None) -> core.Rules:
    if costs is None:
        plan = get_settings().futures
        assert plan is not None and plan.options is not None
        costs = plan.options.costs
    return core.Rules(
        capital=c.capital,
        margin_cap=c.margin_cap,
        lots=c.lots,
        lot_size=c.lot_size,
        step=c.strike_step,
        distance=c.distance,
        protect_pct=c.protect_pct,
        sell_from=c.sell_from,
        keep_from=c.keep_from,
        shift_points=c.shift_points,
        stop_pct=c.stop_pct,
        check_minute=_minute(c.check_at),
        close_minute=_minute(c.close_at),
        last_shift=_minute(c.last_shift_at),
        scan_pct=c.scan_pct,
        volatility_step=c.volatility_step,
        exposure_pct=c.exposure_pct,
        expiry_extra_pct=c.expiry_extra_pct,
        gap_points=c.gap_points,
        gap_share=c.gap_share,
        fees=om.OptionFees(
            costs.sell_tax_pct,
            costs.exchange_pct,
            costs.stamp_buy_pct,
            costs.gst_pct,
            costs.per_order,
        ),
    )


def gauge(
    before: list[sw.Swing],
    day: str,
    sessions_left: int,
    opened: float,
    closes: list[float],
    profile: list[float],
) -> Callable[[int, float, float], float | None]:
    """D at any minute of a session, from what was known at that minute: in the afternoon before an
    expiry today's swings so far count towards the forecast for tomorrow."""
    half = sw.half_year_of(day)

    def ask(minute: int, price: float, index: float) -> float | None:
        rows = before
        if sessions_left > 0:
            if not before or minute < 5:
                return None
            rows = [*before, sw.measure(day, opened, closes, before[-1].close, minute + 1)]
        f = sw.forecast(rows, half)
        if f is None:
            return None
        rest = sw.share_left(minute, profile) + sessions_left * (1 + f.night)
        return sw.dearness(price, index, f.day * rest)

    return ask


class NiftyOptionsService:
    def __init__(self, settings: Settings, source: Source | None) -> None:
        plan = settings.futures
        assert plan is not None and plan.nifty_options is not None and plan.options is not None
        self.cfg, self._settings, self._source = plan.nifty_options, settings, source
        self._market = plan.market
        self.rules = plan_rules(self.cfg, plan.options.costs)
        self.key = self.cfg.account_key

    def _calendar(self) -> MarketCalendar:
        return MarketCalendar(
            self._market, self._settings.markets[self._market], self._settings.sessions
        )

    def _account(self, db: Session) -> FuturesAccount | None:
        return db.scalar(select(FuturesAccount).where(FuturesAccount.key == self.key))

    def _sessions(self, first: dt.date, last: dt.date) -> list[dt.date]:
        return [] if last < first else self._calendar().sessions_between(first, last)

    def _left(self, day: dt.date, expiry: dt.date) -> int:
        return len(self._sessions(day, expiry)) - 1

    # -- what the forecast reads -------------------------------------------------------------

    def _swings(self, history: dict[str, Any], day: dt.date) -> list[sw.Swing]:
        """Every session before `day`. Empty when one is missing: then there is no gauge."""
        try:
            table = pd.read_parquet(REPO_ROOT / "data" / SWINGS_FILE)
            rows = [sw.Swing(*row) for row in table.itertuples(index=False)]
        except (OSError, ValueError):
            rows = []
        last = rows[-1].date if rows else ""
        rows += [sw.Swing(*row) for row in history["swings"] if row[0] > last]
        rows = [row for row in rows if row.date < day.isoformat()]
        if not rows:
            return []
        have = {row.date for row in rows[-60:]}
        since = dt.date.fromisoformat(rows[-30].date if len(rows) > 30 else rows[0].date)
        gaps = [
            d
            for d in self._sessions(since, day - dt.timedelta(days=1))
            if d.isoformat() not in have
        ]
        return [] if gaps else rows

    def _fill_swings(self, history: dict[str, Any], day: dt.date) -> None:
        """Sessions this program missed, from Yahoo's 5-minute prices."""
        if self._source is None or self._swings(history, day):
            return
        try:
            found = self._source.earlier()
        except NseError:
            return
        kept = {row[0]: row for row in history["swings"]}
        before: float | None = None
        for text in sorted(found):
            opened, closes, last = found[text]
            if text < day.isoformat() and text not in kept and len(closes) >= 70 and before:
                steps = [x for x in closes for _ in range(5)][: sw.MINUTES]
                kept[text] = list(sw.measure(text, opened, steps, before))
            before = last
        history["swings"] = [kept[d] for d in sorted(kept)][-KEPT_SWINGS:]

    # -- moving the account ------------------------------------------------------------------

    def _replay(
        self, state: core.State, history: dict[str, Any], market: NseDay, expiries: list[dt.date]
    ) -> tuple[core.Session, core.Plan | None]:
        """One session with the prices known so far."""
        ahead = [e for e in expiries if e >= market.day]
        if state.expiry is not None:
            # NSE moves an expiry when a holiday is changed: the open contract ends on the new day.
            old = dt.date.fromisoformat(state.expiry)
            if ahead and old not in ahead and abs((ahead[0] - old).days) <= 3:
                state.expiry = ahead[0].isoformat()
        if not ahead:
            return core.Session(), None
        left = self._left(market.day, ahead[0])
        ask = gauge(
            self._swings(history, market.day),
            market.day.isoformat(),
            left,
            market.open,
            market.closes(),
            self.cfg.day_profile,
        )
        plan = core.Plan(market.day, ahead[0], left, ask)
        return core.run(self.rules, state, plan, market, market.known), plan

    def update(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        calendar = self._calendar()
        account = self._account(db)
        today = now.astimezone(calendar.tz).date()
        if account is None:
            done = [
                d
                for d in self._sessions(today - dt.timedelta(days=12), today)
                if calendar.session_close_utc(d) + AFTER_CLOSE <= now
            ]
            account = FuturesAccount(
                key=self.key, opened_session=done[-1], last_session=done[-1],
                state_json=json.dumps(core.State(value=self.rules.capital).to_json()),
                history_json=json.dumps(
                    {k: [] for k in ("fills", "days", "gauges", "notes", "swings", "expiries")}
                ),
                updated_at=now.astimezone(dt.UTC).replace(tzinfo=None),
            )  # fmt: skip
            db.add(account)
        if self._source is None:
            db.commit()
            return {"note": "no price source"}
        state = core.State.from_json(json.loads(account.state_json))
        history = json.loads(account.history_json)
        report: dict[str, Any] = {"processed": []}
        history.pop("so_far", None)
        try:
            expiries = self._source.expiries()
            history["expiries"] = [e.isoformat() for e in expiries[:6]]
            market = self._source.today()
        except NseError as exc:
            history["problem"] = str(exc)
            self._store(db, account, state, history, now)
            return {"processed": [], "note": str(exc)}
        history.pop("problem", None)
        missed = self._sessions(account.last_session + dt.timedelta(days=1), market.day)
        if market.day in missed:
            self._fill_swings(history, market.day)
            for day in missed[:-1]:
                self._lost(state, history, day)
                account.last_session = day
            final = (
                now >= calendar.session_close_utc(market.day) + AFTER_CLOSE
                and market.known >= sw.MINUTES - 2
            )
            tried = copy.deepcopy(state)
            seen, plan = self._replay(tried, history, market, expiries)
            report["minute"] = clock(seen.minute + 1) if seen.minute >= 0 else None
            report["trades"] = [asdict(f) for f in seen.fills]
            report["failed"] = market.failed
            if final and not (market.failed and not seen.finished):
                closes = market.closes()
                if tried.legs and plan is not None and plan.sessions_left == 0:
                    # NSE settles at the average of the last half hour.
                    average = sum(closes[-30:]) / 30
                    seen.fills += core.settle(self.rules, tried, market.day, average, core.SETTLED)
                state = tried
                self._keep(state, history, market, seen, plan)
                account.last_session = market.day
                report["processed"].append(market.day.isoformat())
            else:
                history["so_far"] = {
                    "date": market.day.isoformat(),
                    "minute": seen.minute,
                    "index": market.index(seen.minute) if seen.minute >= 0 else None,
                    "state": tried.to_json(),
                    "fills": [asdict(f) for f in seen.fills],
                    "gauges": seen.gauges,
                    "notes": seen.notes,
                    "gauge_now": self._gauge_now(plan, market, seen.minute, tried),
                    "waiting": not seen.finished,
                }
        elif account.last_session < market.day:
            report["note"] = "NSE still shows an earlier day"
        if market.day.isoformat() in {row[0] for row in history["swings"]} | {
            account.last_session.isoformat()
        }:
            history["index"] = [market.day.isoformat(), market.closes()[-1]]
        self._store(db, account, state, history, now)
        return report

    def _gauge_now(
        self, plan: core.Plan | None, market: NseDay, minute: int, state: core.State
    ) -> float | None:
        """D at this moment, on the day it decides."""
        index = market.index(minute) if minute >= 0 else None
        if plan is None or plan.sessions_left != 1 or index is None or state.legs:
            return None
        found = core.straddle(self.rules, market, plan.expiry, index, minute)
        value = plan.dearness(minute, found[1], found[2]) if found else None
        return None if value is None else round(value, 2)

    def _keep(
        self,
        state: core.State,
        history: dict[str, Any],
        market: NseDay,
        seen: core.Session,
        plan: core.Plan | None,
    ) -> None:
        """A finished session becomes part of the record."""
        text, closes = market.day.isoformat(), market.closes()
        if state.legs and plan is not None:
            state.margin = core.margin(
                self.rules, state.legs, closes[-1], market.day, plan.expiry, True
            )
        history["fills"] += [asdict(f) for f in seen.fills]
        history["days"].append({"date": text, "value": state.value, "margin": state.margin})
        for minute, d in seen.gauges:
            row = {"date": text, "time": clock(minute), "d": round(d, 3)}
            history["gauges"].append(row | {"left": plan.sessions_left if plan else None})
        history["notes"] += [{"date": text, "title": n} for n in seen.notes]
        if plan is not None and plan.sessions_left == 1 and not seen.gauges:
            history["notes"].append(
                {"date": text, "title": "No trade: the prices for the gauge were missing"}
            )
        before = self._swings(history, market.day)
        if before:
            swing = sw.measure(text, market.open, closes, before[-1].close)
            history["swings"] = [*history["swings"], list(swing)][-KEPT_SWINGS:]
        history["index"] = [text, closes[-1]]

    def _lost(self, state: core.State, history: dict[str, Any], day: dt.date) -> None:
        """A session whose prices were never read. An option that ended that day is settled at
        Nifty's close; nothing is traded."""
        close = next((row[3] for row in history["swings"] if row[0] == day.isoformat()), None)
        if state.expiry is not None and state.expiry <= day.isoformat() and close is not None:
            reason = "settled at expiry; the day's prices were never read"
            fills = core.settle(self.rules, state, day, close, reason)
            history["fills"] += [asdict(f) for f in fills]
        history["days"].append(
            {"date": day.isoformat(), "value": state.value, "margin": state.margin}
        )
        history["notes"].append(
            {"date": day.isoformat(), "title": "Prices of this day were missed"}
        )

    @staticmethod
    def _store(
        db: Session,
        account: FuturesAccount,
        state: core.State,
        history: dict[str, Any],
        now: dt.datetime,
    ) -> None:
        account.state_json = json.dumps(state.to_json())
        account.history_json = json.dumps(history)
        account.updated_at = now.astimezone(dt.UTC).replace(tzinfo=None) if now.tzinfo else now
        db.commit()

    # -- the page ----------------------------------------------------------------------------

    def rule_lines(self) -> list[str]:
        r, c = self.rules, self.cfg
        return [
            f"At {c.close_at} on the last trading day before Nifty's weekly expiry we work out D: "
            "how big a swing the option prices expect, divided by the one Nifty's recent moves "
            "suggest.",
            f"If D is {r.sell_from:g} or more, we sell a call {r.distance:g} points above, a put "
            f"{r.distance:g} points below the price, and buy a call and a put {r.protect_pct:g}% "
            "away as protection. If D is lower, there is no trade that week.",
            f"At {c.check_at} on expiry day everything is closed if D is below {r.keep_from:g}.",
            f"When Nifty is {r.shift_points:g} points away from where we sold, both sold options "
            "move to the new price.",
            f"Out for the day after losing {r.stop_pct:g}% of Nifty's value on what we sold.",
            f"Everything is closed at {c.close_at} on expiry day. Nothing stays open after that.",
            f"{r.lots} lots of {r.lot_size}, fewer if the margin passes "
            f"{r.margin_cap / 1e5:g} lakh INR.",
        ]

    def payload(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        r = self.rules
        body: dict[str, Any] = {
            "label": "PAPER",
            "capital": r.capital,
            "margin_cap": r.margin_cap,
            "lots": r.lots,
            "lot_size": r.lot_size,
            "sell_from": r.sell_from,
            "keep_from": r.keep_from,
            "rules": self.rule_lines(),
            "backtest": self._backtest(),
            "account": None,
        }
        account = self._account(db)
        if account is None:
            return body
        history = json.loads(account.history_json)
        so_far = history.get("so_far")
        state = core.State.from_json(so_far["state"] if so_far else json.loads(account.state_json))
        fills = [*history["fills"], *(so_far["fills"] if so_far else [])]
        points = [(d["date"], float(d["value"])) for d in history["days"]]
        if so_far:
            points.append((so_far["date"], state.value))
        last = dt.date.fromisoformat(so_far["date"]) if so_far else account.last_session
        index = so_far["index"] if so_far else (history.get("index") or [None, None])[1]
        month = (points[-1][0] if points else last.isoformat())[:7]
        before = next((v for d, v in reversed(points) if d[:7] < month), r.capital)
        yesterday = next((v for d, v in reversed(points) if d < last.isoformat()), r.capital)
        sale = self._next_sale(history, last, finished=so_far is None)
        margin = state.margin
        if so_far and state.legs and index:
            expiry = dt.date.fromisoformat(state.expiry or last.isoformat())
            margin = core.margin(r, state.legs, index, last, expiry, True)
        trades = self._trades(fills, state)
        closed = [t for t in trades if t["pnl"] is not None]
        return body | {
            "account": {
                "opened": account.opened_session.isoformat(),
                "as_of": last.isoformat(),
                "as_of_time": clock(so_far["minute"] + 1) if so_far else None,
                "checked_at_utc": iso(account.updated_at),
                "value": round(state.value),
                "total_pnl": round(state.value - r.capital),
                "total_pnl_pct": round(100 * (state.value / r.capital - 1), 2),
                "month_pnl": round(state.value - before),
                "day_pnl": round(state.value - yesterday) if so_far else None,
                "margin_used": round(margin),
                "costs": round(sum(f["costs"] for f in fills)),
                "closed": len(closed),
                "won": sum(t["pnl"] > 0 for t in closed),
            },
            "problem": history.get("problem"),
            "index": index,
            "next_sale": sale,
            "gauge_now": so_far.get("gauge_now") if so_far else None,
            "waiting_for_price": bool(so_far and so_far["waiting"]),
            "open": self._open(state, index, last),
            "trades": trades[::-1][:SHOWN_FILLS],
            "gauges": history["gauges"][-12:][::-1],
            "notes": history["notes"][-6:][::-1],
            "series": [{"date": d, "value": round(v)} for d, v in points],
            "months": self._months(points),
        }

    def _next_sale(
        self, history: dict[str, Any], last: dt.date, finished: bool
    ) -> dict[str, str] | None:
        """The next afternoon on which the gauge decides."""
        for text in history["expiries"]:
            expiry = dt.date.fromisoformat(text)
            eve = self._sessions(expiry - dt.timedelta(days=12), expiry - dt.timedelta(days=1))
            if eve and (eve[-1] > last or (eve[-1] == last and not finished)):
                return {"date": eve[-1].isoformat(), "time": self.cfg.close_at, "expiry": text}
        return None

    def _open(self, state: core.State, index: float | None, day: dt.date) -> dict[str, Any] | None:
        if not state.legs or state.expiry is None:
            return None
        sold = [x for x in state.legs if x.shares < 0]
        shocks = []
        if index:
            shocks = [
                {
                    "move_pct": round(100 * m),
                    "index": round(index * (1 + m)),
                    "pnl": round(core.if_moved(state, index, day, m)),
                }
                for m in MOVES
            ]
        return {
            "expiry": state.expiry,
            "opened": state.opened,
            "gauge": None if state.gauge is None else round(state.gauge, 2),
            "centre": round(state.centre, 2),
            "shift_low": round(state.centre - self.rules.shift_points, 2),
            "shift_high": round(state.centre + self.rules.shift_points, 2),
            "lots": round(max((-x.shares for x in sold), default=0) / self.rules.lot_size),
            "legs": [
                {
                    "kind": x.kind,
                    "strike": x.strike,
                    "shares": x.shares,
                    "entry": round(x.entry, 2),
                    "price": round(x.mark, 2),
                    "pnl": round(x.shares * (x.mark - x.entry)),
                }
                for x in sorted(state.legs, key=lambda x: x.strike)
            ],
            "shocks": shocks,
        }

    @staticmethod
    def _trades(fills: list[dict[str, Any]], state: core.State) -> list[dict[str, Any]]:
        """Orders by weekly contract, with what each week made after costs."""
        weeks: dict[str, list[dict[str, Any]]] = {}
        for f in fills:
            weeks.setdefault(f["expiry"], []).append(f)
        out = []
        for expiry, rows in weeks.items():
            flow = sum(
                (1 if f["action"] == "sell" else -1) * f["shares"] * f["price"] for f in rows
            )
            charges = sum(f["costs"] for f in rows)
            # The price already holds the gap, so only the charges come off as well.
            gaps = sum(f.get("gap", 0.0) for f in rows)
            running = state.expiry == expiry and bool(state.legs)
            out.append(
                {
                    "expiry": expiry,
                    "pnl": None if running else round(flow - charges + gaps),
                    "orders": [
                        {
                            "date": f["date"],
                            "time": clock(f["minute"]),
                            "action": f["action"],
                            "kind": f["kind"],
                            "strike": f["strike"],
                            "shares": f["shares"],
                            "price": round(f["price"], 2),
                            "reason": f["reason"],
                        }
                        for f in rows
                    ],
                }
            )
        return out

    def _months(self, points: list[tuple[str, float]]) -> list[dict[str, Any]]:
        out: dict[str, float] = {}
        before = self.rules.capital
        for day, value in points:
            out[day[:7]] = out.get(day[:7], 0.0) + value - before
            before = value
        return [{"month": m, "pnl": round(v)} for m, v in sorted(out.items(), reverse=True)]

    def loss_if(self, db: Session, move: float) -> float:
        """What the account would make if Nifty moved that far at once."""
        account = self._account(db)
        if account is None:
            return 0.0
        history = json.loads(account.history_json)
        so_far = history.get("so_far")
        state = core.State.from_json(so_far["state"] if so_far else json.loads(account.state_json))
        index = so_far["index"] if so_far else (history.get("index") or [None, None])[1]
        day = dt.date.fromisoformat(so_far["date"]) if so_far else account.last_session
        return core.if_moved(state, index, day, move) if index else 0.0

    @staticmethod
    def _backtest() -> dict[str, Any] | None:
        """The past test, made by hand with app.nifty_test."""
        try:
            raw = (REPO_ROOT / "data" / TESTS_FILE).read_text(encoding="utf-8")
            found: dict[str, Any] = json.loads(raw)
            return found
        except (OSError, ValueError):
            return None
