"""The long/short futures PAPER account (config/futures.yaml): moves it forward one completed
session at a time, and builds the page and the risk desk's view of it.

While the plan is enabled this account replaces the share account. It places no real orders.
"""

from __future__ import annotations

import calendar as month_calendar
import copy
import datetime as dt
import json
import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import asdict, replace
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import REPO_ROOT, Settings
from app.core import futures as engine
from app.core.exit_review import Trade, judge, kind, replacements, rivals, trades_from
from app.core.exits import ExitRule, leaving, offers_from, profit_in_risk, resting
from app.core.futures import LONG, SHORT, Play, Quote, Signal
from app.core.futures_backtest import monthly_profit
from app.core.futures_contracts import LEAVE_DAYS, ROOM_DAYS
from app.core.futures_gap import usual_gaps
from app.core.futures_strategies import FAMILIES, Panels
from app.models import (
    FuturesAccount,
    FuturesFeed,
    LatestQuote,
    LiveFuture,
    RiskAlert,
    SessionRange,
)
from app.services import events_model, world_model
from app.services.analysis import iso_utc
from app.services.calendars import MarketCalendar
from app.services.events_model import EVENTS_FEED, WORLD_EVENTS_FEED
from app.services.exit_review import ExitPlan, Followed, exit_plan, follow, read_exits, verdict
from app.services.nse_model import FEED, account_params, picked_by, read_feed
from app.services.research import MarketResearch, ResearchService, SymbolResearch
from app.services.world_model import WORLD_FEED

APPROVED_FILE = "futures-approved.json"  # written by `python -m app.lab export`
RANKING = "ranking"  # the family whose signals come from the nightly feed (app.nse)
SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "INFO")


params_from = account_params


def stocks_of(market: MarketResearch) -> dict[str, SymbolResearch]:
    """The watchlist and the research-only stocks (once loaded): what this account trades."""
    return {**market.symbols, **market.wide}


def panels_from(market: MarketResearch) -> Panels:
    items = stocks_of(market)
    frames = {}
    for symbol, item in items.items():
        frame = item.frame[["open", "high", "low", "close", "atr"]].copy()
        raw = item.data.frame
        frame["volume"] = raw["volume"].reindex(frame.index) if "volume" in raw else np.nan
        frames[symbol] = frame
    sectors = {s: item.sector for s, item in items.items()}
    return Panels.build(frames, market.benchmark.adjusted["close"], sectors)


def contract_values(lots: Mapping[str, int], panels: Panels) -> dict[str, float]:
    """One contract's value today, for the stocks that have both a price and a contract."""
    last = panels.close.ffill().iloc[-1]
    return {
        s: lot * float(last[s])
        for s, lot in lots.items()
        if s in last.index and math.isfinite(float(last[s]))
    }


def _nearest(contracts: Collection[str], wanted: str) -> str | None:
    """The wanted contract, or the one NSE moved it to for a holiday, or the first there is."""
    if wanted in contracts:
        return wanted
    same = sorted(c for c in contracts if c[:7] == wanted[:7])
    return same[0] if same else min(contracts, default=None)


def _r(value: float | None, digits: int = 2) -> float | None:
    return None if value is None or not math.isfinite(value) else round(value, digits)


class FuturesService:
    def __init__(
        self,
        settings: Settings,
        research: ResearchService,
        world: bool = False,
        events: bool = False,
    ) -> None:
        """`world`: the second account, whose ranking also reads other markets. `events`: the
        account beside it (or beside the first) that also reads company results and block deals."""
        assert settings.futures is not None
        self._settings = settings
        self._research = research
        self.world = world
        self.events = events
        plan = settings.futures
        if events:
            self.cfg = plan.events_account(world)
            self._made_by = events_model.made_by(plan, world)
        else:
            self.cfg = plan.world_account() if world else plan
            self._made_by = world_model.made_by(plan) if world else picked_by(plan)
        # Its ranking's file, and its row in the database.
        self._feed_file, self._feed_row = {
            (False, False): (FEED, 1),
            (True, False): (WORLD_FEED, 2),
            (False, True): (EVENTS_FEED, 3),
            (True, True): (WORLD_EVENTS_FEED, 4),
        }[world, events]
        self.params = params_from(self.cfg)

    # -- data --------------------------------------------------------------------------------

    def _market(self, db: Session, now: dt.datetime) -> MarketResearch | None:
        market = self._research.build(db, now).get(self.cfg.market)
        if market is None or not market.symbols or market.benchmark.empty:
            return None
        return self._research.add_research_symbols(db, market)

    def book(self) -> list[tuple[Play, str, dict[str, float], str]]:
        """What the account trades: strategies the lab approved first, then the trial plays."""
        out: list[tuple[Play, str, dict[str, float], str]] = []
        path = REPO_ROOT / "data" / APPROVED_FILE
        try:
            approved = json.loads(path.read_text(encoding="utf-8")).get("plays", [])
        except (OSError, ValueError):
            approved = []
        if self.world or self.events:
            approved = []  # those ideas read NSE prices only: they belong to the first account
        for raw in approved:
            if raw.get("family") not in FAMILIES:  # never the learned one
                continue
            play = Play(
                raw["key"],
                raw["name"],
                float(raw["stop_atr"]),
                raw.get("target_r"),
                int(raw["max_hold"]),
                10.0 + float(raw.get("priority") or 0.0),
            )
            out.append((play, raw["family"], dict(raw["params"]), "approved"))
        for p in self.cfg.plays:
            if p.family == RANKING:
                out.append((self.exit_plan().play(p), p.family, dict(p.params), "trial"))
                continue
            play = Play(p.key, p.name, p.stop_atr, p.target_r, p.max_hold, p.priority)
            out.append((play, p.family, dict(p.params), "trial"))
        return out

    def feed(self) -> dict[str, Any] | None:
        """The nightly ranking: real futures prices, ranks and signals of the last sessions."""
        plain = read_feed(REPO_ROOT / "data" / FEED)
        if self.world or self.events:
            return world_model.read(REPO_ROOT / "data" / self._feed_file, plain)
        return plain

    def keep_feed(self, db: Session) -> None:
        """Copy the ranking into the database, or bring it back when only the database is here."""
        path, number = REPO_ROOT / "data" / self._feed_file, self._feed_row
        row = db.get(FuturesFeed, number)
        if not path.exists():
            if row is not None:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(row.data, encoding="utf-8")
            return
        text = path.read_text(encoding="utf-8")
        if row is None:
            db.add(FuturesFeed(id=number, data=text))
        elif row.data != text:
            row.data = text
        db.commit()

    def lots(self) -> dict[str, int]:
        """Shares per contract of the last listed contract, for the stocks that may be traded."""
        feed = self.feed()
        if feed is None:
            return {}
        quotes = feed["days"][feed["day"]]["quotes"]
        return {
            s: int(q["contracts"][max(q["contracts"])][4])
            for s, q in quotes.items()
            if s in self.cfg.contracts.margin_pct
        }

    def exit_plan(self) -> ExitPlan:
        """How ranking trades end, with the exit debate's approved change if there is one."""
        entry = next(p for p in self.cfg.plays if p.family == RANKING)
        return exit_plan(entry, self.cfg.follow_exit_debate)

    def _exit_rules(self) -> dict[str, ExitRule]:
        rule = self.exit_plan().rule
        return {p.key: rule for p in self.cfg.plays if p.family == RANKING}

    def _resting(self, history: Mapping[str, Any], day: dt.date) -> dict[tuple[str, str], int]:
        """Stocks closed at a loss, by side, with the sessions since."""
        last = {
            (f["symbol"], f["side"]): dt.date.fromisoformat(f["date"])
            for f in history["fills"]
            if f["pnl"] is not None and f["pnl"] < 0
        }
        calendar, one = self._calendar(), dt.timedelta(days=1)
        return {k: len(calendar.sessions_between(d + one, day)) for k, d in last.items()}

    def _calendar(self) -> MarketCalendar:
        market = self._settings.markets[self.cfg.market]
        return MarketCalendar(self.cfg.market, market, self._settings.sessions)

    def expiry(self, day: dt.date) -> dt.date:
        """The contract of a trade ordered on `day`: the nearest one with enough days left. The
        nearest is the most traded one, so it costs least."""
        needed = day + dt.timedelta(days=ROOM_DAYS)
        for known in sorted(self.cfg.expiries):
            if known >= needed:
                return known
        year, month = needed.year, needed.month
        while True:
            last = dt.date(year, month, month_calendar.monthrange(year, month)[1])
            tuesday = last - dt.timedelta(days=(last.weekday() - 1) % 7)
            sessions = self._calendar().sessions_between(tuesday - dt.timedelta(days=7), tuesday)
            found = sessions[-1] if sessions else tuesday
            if found >= needed:
                return found
            year, month = (year + 1, 1) if month == 12 else (year, month + 1)

    def _quotes(
        self, db: Session, today: Mapping[str, Any], day: dt.date, state: engine.State
    ) -> dict[str, Quote]:
        """The day's futures prices: the contract held or ordered, otherwise the one a new trade
        would use. No carry and no dividends: real futures prices already hold both."""
        using = {o.symbol: o.contract for o in state.pending}
        using |= {p.symbol: p.contract for p in state.positions.values()}
        sectors = self.cfg.contracts.sector_of()
        target = self.expiry(day).isoformat()
        out: dict[str, Quote] = {}
        for symbol, q in today["quotes"].items():
            contracts, margin = q["contracts"], self.cfg.contracts.margin_pct.get(symbol)
            wanted = using.get(symbol) or target
            if wanted not in contracts:
                # NSE moved the expiry by a day or two for a holiday: take the nearest one.
                near = [c for c in contracts if c[:7] == wanted[:7]]
                if not near:
                    continue
                wanted = near[0]
            if margin is None:
                continue
            # NSE's rate of the evening when it is higher than the one on file: rates change daily, and
            # the one on file also holds the extra margin NSE asks for some stocks.
            margin = max(margin, q.get("margin_pct") or 0.0)
            o, h, low, c, lot = contracts[wanted][:5]
            traded, cost = contracts[wanted][5:7] if len(contracts[wanted]) > 5 else (1, None)
            out[symbol] = Quote(
                o,
                h,
                low,
                c,
                q["atr_pct"] * c / 100,
                lot,
                margin,
                sectors.get(symbol.removesuffix(".NS")),
                traded=bool(traded),
                slippage_bps=cost,
            )
        return out

    def _signals(
        self, feed: Mapping[str, Any], day: dt.date, extra: Sequence[tuple[Play, pd.DataFrame]]
    ) -> list[Signal]:
        today = feed["days"][day.isoformat()]
        out: list[Signal] = []
        for play, family, _, _ in self.book():
            if family != RANKING:
                continue
            for symbol, v in today["signals"].items():
                side = LONG if v > 0 else SHORT
                rank = today["ranks"].get(symbol)
                place = f"rank {rank:.0%}" if rank is not None else "ranked"
                why = feed["reasons"].get(symbol) if day.isoformat() == feed["day"] else None
                out.append(Signal(symbol, side, abs(v), play, place + (f": {why}" if why else "")))
        for play, strength in extra:
            if day not in strength.index:
                continue
            row: Any = strength.loc[day]
            for symbol, value in row.items():
                v = float(value)
                if math.isfinite(v) and v != 0 and symbol in self.cfg.contracts.margin_pct:
                    side = LONG if v > 0 else SHORT
                    out.append(Signal(str(symbol), side, abs(v), play, f"{play.name} signal"))
        return out

    def _lab_strengths(self, db: Session, now: dt.datetime) -> list[tuple[Play, pd.DataFrame]]:
        """Signals of strategies the AI lab approved, from share prices."""
        plays = [(p, f, a) for p, f, a, _ in self.book() if f != RANKING]
        market = self._market(db, now) if plays else None
        if market is None:
            return []
        panels = panels_from(market)
        return [(p, FAMILIES[f](panels, a)) for p, f, a in plays]

    # -- moving the account -------------------------------------------------------------------

    def _account(self, db: Session) -> FuturesAccount | None:
        return db.scalar(select(FuturesAccount).where(FuturesAccount.key == self.cfg.account_key))

    def _evening(
        self,
        db: Session,
        feed: Mapping[str, Any],
        state: engine.State,
        day: dt.date,
        extra: Sequence[tuple[Play, pd.DataFrame]],
        history: Mapping[str, Any],
    ) -> tuple[dict[str, Quote], list[Signal], dict[str, str]]:
        """The day's prices, its candidates, and the held stocks that should go."""
        today = feed["days"][day.isoformat()]
        quotes = self._quotes(db, today, day, state)
        rules = self._exit_rules()
        lost = self._resting(history, day)
        signals = [x for x in self._signals(feed, day, extra) if not resting(lost, rules, x)]
        held = engine.held_tonight(state, quotes)  # this morning's orders are checked too
        leave = leaving(
            held,
            [feed["days"][d]["ranks"] for d in sorted(feed["days"], reverse=True) if d <= str(day)],
            rules,
            {s: q.close for s, q in quotes.items()},
            offers_from(signals, today["ranks"], held),
        )
        calendar = self._calendar()
        for symbol, contract in {
            **{o.symbol: o.contract for o in state.pending},
            **{p.symbol: p.contract for p in state.positions.values()},
        }.items():
            end = dt.date.fromisoformat(contract) if contract else None
            if (
                end
                and len(calendar.sessions_between(day + dt.timedelta(days=1), end)) <= LEAVE_DAYS
            ):
                leave.setdefault(symbol, engine.EXPIRING)  # a faded rank stays the reason
        return quotes, signals, leave

    def _step(
        self,
        db: Session,
        feed: Mapping[str, Any],
        state: engine.State,
        day: dt.date,
        extra: Sequence[tuple[Play, pd.DataFrame]],
        history: Mapping[str, Any],
    ) -> engine.StepResult:
        today = feed["days"][day.isoformat()]
        for position in state.positions.values():
            factor = (today["quotes"].get(position.symbol) or {}).get("factor") or 1.0
            if factor != 1.0:
                engine.split(position, factor)
        for order in state.pending:
            factor = (today["quotes"].get(order.symbol) or {}).get("factor") or 1.0
            if factor != 1.0:
                engine.split_order(order, factor)
        quotes, signals, leave = self._evening(db, feed, state, day, extra, history)
        expiry = self.expiry(day).isoformat()
        result = engine.step(
            self.params,
            state,
            day,
            quotes,
            signals,
            lambda _day, _hold: expiry,
            leave,
        )
        missing = sorted(set(state.positions) - set(quotes))
        if missing:
            result.notes.append(
                ("No futures price today for " + ", ".join(missing), "kept at the last price")
            )
        return result

    def _before_next_open(self, day: dt.date, now: dt.datetime) -> bool:
        calendar = self._calendar()
        upcoming = calendar.sessions_between(
            day + dt.timedelta(days=1), day + dt.timedelta(days=15)
        )
        return bool(upcoming) and now < calendar.session_open_utc(upcoming[0])

    def enter_at_close(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        """One-off, at the owner's request: the orders waiting for the next open are entered at
        the close they were decided on instead. Every fill and the log say so, and the next
        processed session records what the choice changed."""
        feed, account = self.feed(), self._account(db)
        if feed is None or account is None or account.last_session.isoformat() not in feed["days"]:
            return {"entered": [], "note": "no account or no prices for its last session"}
        day = account.last_session
        state = engine.State.from_json(json.loads(account.state_json))
        history = json.loads(account.history_json)
        for o in state.pending:
            if o.action == "open":
                o.reason += f" (entered at the {day:%d %b} close at your request)"
        result = engine.enter_at_close(
            self.params, state, day, self._quotes(db, feed["days"][day.isoformat()], day, state)
        )
        if not result.fills:
            return {"entered": [], "note": "no orders are waiting"}
        assert result.point is not None
        names = ", ".join(f"{f.side} {f.symbol}" for f in result.fills)
        history["fills"] += [asdict(f) for f in result.fills]
        history["days"][-1] = asdict(result.point)
        history["at_close"] = [
            {"symbol": f.symbol, "side": f.side, "shares": f.shares, "price": f.price}
            for f in result.fills
        ]
        history["notes"].append(
            {
                "date": day.isoformat(),
                "title": f"Entered at the {day:%d %b} closing price, at your request",
                "detail": f"{names}. Backdated on {now:%d %b %Y %H:%M} UTC: the ranking is made "
                "after the close, so a real order would have filled at the next open.",
            }
        )
        account.state_json, account.history_json = json.dumps(state.to_json()), json.dumps(history)
        account.updated_at = now.astimezone(dt.UTC).replace(tzinfo=None) if now.tzinfo else now
        db.commit()
        return {"entered": [f"{f.side} {f.symbol} at {f.price:.2f}" for f in result.fills]}

    def _restate_charges(self, state: engine.State, history: dict[str, Any]) -> bool:
        """When the owner changes the flat charges, every past trade is charged at the new rates
        too, so profits, history and the charges table agree. Runs once per change."""
        costs = self.params.costs
        rule = None if costs.first_lot is None else [costs.first_lot, costs.extra_lot]
        if rule is None or history.get("charges") == rule:
            return False
        saved: dict[str, float] = {}  # per day: old charge minus new
        entry: dict[str, tuple[float, float]] = {}  # stock: old and new charge of its open trade
        for f in history["fills"]:
            old = float(f["charges"])
            if f["action"] == "open":
                new = costs.entry(f["price"] * f["shares"], f["lots"], f["side"] == SHORT)
                entry[f["symbol"]] = (old, new)
            else:
                new = 0.0
                before, after = entry.pop(f["symbol"], (0.0, 0.0))
                f["pnl"] += before + old - after
            f["charges"] = new
            saved[f["date"]] = saved.get(f["date"], 0.0) + old - new
        for symbol, (old, new) in entry.items():
            if symbol in state.positions:
                state.positions[symbol].paid += new - old
        for d in history["days"]:
            d["equity"] += sum(v for day, v in saved.items() if day <= d["date"])
        total = sum(saved.values())
        state.cash += total
        state.month_start += sum(v for day, v in saved.items() if day[:7] < state.month)
        history["charges"] = rule
        if history["fills"]:
            history["notes"].append(
                {
                    "date": history["days"][-1]["date"],
                    "title": f"Charges changed to {rule[0]:g} INR for the first lot and "
                    f"{rule[1]:g} for each further one, on entry only",
                    "detail": f"Past trades were charged again at these rates: {total:+,.0f} INR.",
                }
            )
        return True

    @staticmethod
    def _earlier_ranges(
        state: engine.State, history: dict[str, Any], days: Mapping[str, Any], last: str
    ) -> bool:
        """How far trades went for and against us, for days before the account recorded it. Uses
        the feed's sessions; a trade with a split or a missing session among them is left out."""

        def reach(p: engine.Position, until: str) -> bool:
            inside = [d for d in sorted(days) if p.entry_date <= d <= until]
            rows = [days[d]["quotes"].get(p.symbol) or {} for d in inside]
            bars = [(r.get("contracts") or {}).get(p.contract) for r in rows]
            split = any((r.get("factor") or 1) != 1 for r in rows)
            if not inside or inside[0] != p.entry_date or split or not all(bars):
                return False
            for bar in bars:
                if bar is not None:
                    p.reach(bar[1])
                    p.reach(bar[2])
            return True

        changed = False
        for p in state.positions.values():
            if p.high == 0 and p.entry_date <= last:
                changed = reach(p, last) or changed
        entries: dict[str, dict[str, Any]] = {}
        for f in history["fills"]:
            if f["action"] == "open":
                entries[f["symbol"]] = f
                continue
            first = entries.pop(f["symbol"], None)
            if first is None or f.get("made_pct") is not None or f["date"] < first["date"]:
                continue
            p = engine.Position(
                symbol=f["symbol"],
                side=f["side"],
                lots=f["lots"],
                shares=f["shares"],
                entry_date=first["date"],
                entry_price=first["price"],
                stop=0.0,
                target=None,
                margin=0.0,
                strategy="",
                reason="",
                max_hold=0,
                contract=f.get("contract") or "",
            )
            before = max((d for d in days if d < f["date"]), default="")
            if f["date"] == first["date"] or (before and reach(p, before)):
                p.reach(first["price"])
                p.reach(f["price"])
                f |= {"best_pct": p.pct(p.high), "worst_pct": p.pct(p.low)}
                f["made_pct"] = p.pct(f["price"])
                changed = True
        return changed

    def _backdating_effect(
        self, history: dict[str, Any], quotes: Mapping[str, Quote], day: dt.date
    ) -> None:
        """What entering at the close instead of this morning's open was worth."""
        entries = history.pop("at_close", None)
        if not entries:
            return
        slip, gain = self.params.costs.slippage_bps / 10_000.0, 0.0
        for e in entries:
            quote = quotes.get(e["symbol"])
            if quote is None:
                continue
            sign = 1 if e["side"] == LONG else -1
            gain += sign * (quote.open * (1 + sign * slip) - e["price"]) * e["shares"]
        history["notes"].append(
            {
                "date": day.isoformat(),
                "title": f"Entering at the earlier close changed the result by {gain:+,.0f} INR",
                "detail": "Compared with filling the same orders at this session's open.",
            }
        )

    def _change_strategies(
        self,
        db: Session,
        feed: Mapping[str, Any],
        state: engine.State,
        history: dict[str, Any],
        extra: Sequence[tuple[Play, pd.DataFrame]],
        day: dt.date,
    ) -> None:
        """Strategies were added or dropped after `day` was processed and the next session has
        not opened yet: orders of dropped strategies are cancelled, and the new ones use `day`'s
        close to fill the free places. Open positions are never touched."""
        keys = {play.key for play, *_ in self.book()}
        known = set(history.get("plays") or [])
        history["plays"] = sorted(keys)
        dropped = [o for o in state.pending if o.action == "open" and o.strategy not in keys]
        state.pending = [o for o in state.pending if o not in dropped]
        before = {o.symbol for o in state.pending}
        if not state.stopped and state.halted_month != day.isoformat()[:7]:
            expiry = self.expiry(day).isoformat()
            engine.enter(
                self.params,
                state,
                day,
                self._quotes(db, feed["days"][day.isoformat()], day, state),
                [x for x in self._signals(feed, day, extra) if x.play.key not in known],
                lambda _day, _hold: expiry,
            )
        added = [f"{o.side} {o.symbol}" for o in state.pending if o.symbol not in before]
        detail = []
        if dropped:
            detail.append(
                "Orders cancelled before they filled, because their strategy was dropped: "
                + ", ".join(o.symbol for o in dropped)
            )
        detail.append(
            "New orders for the next open, from the same close: " + ", ".join(added)
            if added
            else "No new orders"
        )
        history["notes"].append(
            {
                "date": day.isoformat(),
                "title": "Strategies changed",
                "detail": ". ".join(detail) + ".",
            }
        )

    def _fingerprint(self, feed: Mapping[str, Any]) -> str:
        """The rules that decide the ranking's orders. When they change, waiting orders are
        decided again."""
        entry = next(p for p in self.cfg.plays if p.family == RANKING)
        parts = [self._made_by, self.cfg.margin_share, self.exit_plan().values()]
        rules = [*parts, {k: entry.params[k] for k in sorted(entry.params)}]
        # The second account's orders are decided again when the night abroad is over.
        return json.dumps([*rules, feed["day"], feed["world"]["final"]] if self.world else rules)

    def _decide_again(
        self,
        db: Session,
        feed: Mapping[str, Any],
        state: engine.State,
        history: dict[str, Any],
        extra: Sequence[tuple[Play, pd.DataFrame]],
        day: dt.date,
        night: bool = False,
    ) -> None:
        """The rules changed after `day` was processed and before the next open (or the `night`
        abroad is over): its orders are replaced by what the rules say now at the same close. Open
        positions are not touched."""
        old = {(o.action, o.side, o.symbol) for o in state.pending}
        state.pending = []
        quotes, signals, leave = self._evening(db, feed, state, day, extra, history)
        expiry = self.expiry(day).isoformat()
        engine.decide(self.params, state, day, quotes, signals, lambda _day, _hold: expiry, leave)
        new = {(o.action, o.side, o.symbol) for o in state.pending}

        def words(orders: set[tuple[str, str, str]]) -> str:
            return ", ".join(" ".join(o) for o in sorted(orders)) or "none"

        if old == new:
            return
        history["notes"].append(
            {
                "date": day.isoformat(),
                "title": "The night abroad is over: orders decided again before the open"
                if night
                else "Trading rules or limits changed: orders decided again before the open",
                "detail": f"Cancelled: {words(old - new)}. New: {words(new - old)}.",
            }
        )

    def update(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        """Process every session in the nightly feed that is not yet processed. The first run
        opens the account at the feed's last close and decides the first orders there."""
        feed = self.feed()
        if feed is None:
            return {"processed": [], "note": "no nightly ranking yet"}
        account = self._account(db)
        if account is None:
            if self.events and not self._before_next_open(dt.date.fromisoformat(feed["day"]), now):
                # Its first orders would be filled at an open that is already known.
                return {"processed": [], "note": "opens with the next evening's ranking"}
            state = engine.new_state(self.params)
            history: dict[str, Any] = {"fills": [], "days": [], "notes": []}
        else:
            state = engine.State.from_json(json.loads(account.state_json))
            history = json.loads(account.history_json)
        restated = self._restate_charges(state, history)
        every = [dt.date.fromisoformat(d) for d in sorted(feed["days"])]
        days = every[-1:] if account is None else [d for d in every if d > account.last_session]
        keys = {play.key for play, *_ in self.book()}
        changed = (
            account is not None
            and account.last_session in every
            and set(history.get("plays") or []) != keys
            and self._before_next_open(account.last_session, now)  # else the next close does it
        )
        rules = self._fingerprint(feed)
        ours = feed.get("picked_by") == self._made_by  # else a new ranking is on its way
        again = (
            ours
            and account is not None
            and account.last_session == every[-1]
            and history.get("rules") != rules
            and self._before_next_open(account.last_session, now)
        )
        extra = self._lab_strengths(db, now) if days or changed or again else []
        if account is not None and changed:
            self._change_strategies(db, feed, state, history, extra, account.last_session)
        if account is not None and again:
            before = json.loads(history.get("rules") or "[]")
            # The second account's rules end with the day and whether the night abroad is over.
            night = self.world and before[:-2] == json.loads(rules)[:-2]
            self._decide_again(db, feed, state, history, extra, account.last_session, night)
        if ours and (days or again):
            history["rules"] = rules
        ranged = account is not None and self._earlier_ranges(
            state, history, feed["days"], account.last_session.isoformat()
        )
        processed: list[str] = []
        for day in days:
            today = feed["days"][day.isoformat()]
            self._backdating_effect(history, self._quotes(db, today, day, state), day)
            result = self._step(db, feed, state, day, extra, history)
            if account is None:
                history["notes"].append(
                    {
                        "date": day.isoformat(),
                        "title": "Futures paper account opened",
                        "detail": f"{self.cfg.capital:,.0f} INR of simulated money, at most "
                        f"{self.cfg.margin_cap:,.0f} of it used as margin.",
                    }
                )
                account = FuturesAccount(
                    key=self.cfg.account_key,
                    opened_session=day,
                    last_session=day,
                    state_json="",
                    history_json="",
                    updated_at=now,
                )
                db.add(account)
            history["plays"] = sorted(keys)
            history["fills"] += [asdict(f) for f in result.fills]
            history["notes"] += [
                {"date": day.isoformat(), "title": t, "detail": d} for t, d in result.notes
            ]
            assert result.point is not None
            history["days"].append(asdict(result.point))
            account.last_session = day
            processed.append(day.isoformat())
        followed = follow(
            history.setdefault("after", {}),
            trades_from(history["fills"]),
            feed["days"],
            self.cfg.exits.follow_sessions,
        )
        if account is not None and (
            processed or changed or again or restated or followed or ranged
        ):
            account.state_json = json.dumps(state.to_json())
            account.history_json = json.dumps(history)
            account.updated_at = now.astimezone(dt.UTC).replace(tzinfo=None) if now.tzinfo else now
            db.commit()
        last = self._calendar().last_completed_session(now)
        waiting = last is not None and account is not None and last > account.last_session
        return {
            "processed": processed,
            "strategies_changed": changed,
            "orders": [f"{o.action} {o.side} {o.symbol} x{o.lots}" for o in state.pending],
            "note": f"waiting for NSE's evening files for {last}" if waiting else None,
        }

    # -- the page ----------------------------------------------------------------------------

    def _per_share(self, feed: Mapping[str, Any]) -> dict[str, float]:
        """What each future usually costs against its share at the last processed close, over its real
        close: 1.02 when the future closed 2% too low. See app.core.futures_gap."""
        order = sorted(d for d in feed["days"] if d <= feed["day"])
        recent = [feed["days"][d]["quotes"] for d in order[-self.cfg.live.usual_sessions :]]
        target = self.expiry(dt.date.fromisoformat(feed["day"])).isoformat()
        usual: dict[str, dict[str, float]] = {}
        out: dict[str, float] = {}
        for symbol, q in feed["days"][feed["day"]]["quotes"].items():
            contract = _nearest(q["contracts"], target)
            if contract is None or not q.get("spot"):
                continue
            if contract not in usual:
                usual[contract] = usual_gaps(recent, contract)
            close = q["contracts"][contract][3]
            gap = usual[contract].get(symbol, close / q["spot"] - 1)
            out[symbol] = q["spot"] * (1 + gap) / close
        return out

    @staticmethod
    def _shown(db: Session) -> dict[str, dict[str, LiveFuture]]:
        """Stock -> contract -> its session as NSE's website last showed it (check the date)."""
        out: dict[str, dict[str, LiveFuture]] = {}
        for row in db.scalars(select(LiveFuture)):
            out.setdefault(row.symbol, {})[row.contract] = row
        return out

    def _live(self, db: Session, feed: Mapping[str, Any]) -> dict[str, tuple[float, str, float]]:
        """How far each future has moved since the last processed close (ratio, time, share price now).
        From the share's delayed quote and what the future costs against it: as NSE's website showed
        it in this session, otherwise as usual. The evening file settles the difference."""
        usual, target = (
            self._per_share(feed),
            self.expiry(dt.date.fromisoformat(feed["day"])).isoformat(),
        )
        shown = self._shown(db)
        last = dt.date.fromisoformat(feed["day"])
        quotes = feed["days"][feed["day"]]["quotes"]
        tz = self._calendar().tz
        out: dict[str, tuple[float, str, float]] = {}
        for row in db.scalars(select(LatestQuote).where(LatestQuote.market == self.cfg.market)):
            spot = (quotes.get(row.symbol) or {}).get("spot")
            if row.price is None or row.market_time is None or not spot:
                continue
            when = row.market_time.replace(tzinfo=dt.UTC)
            day = when.astimezone(tz).date()
            if day <= last:
                continue
            closes = quotes[row.symbol]["contracts"]
            now = {
                c: r for c, r in shown.get(row.symbol, {}).items() if r.date == day and c in closes
            }
            contract = _nearest(now, target)
            if contract is not None:
                real = now[contract]
                moved = row.price * real.price / real.share / closes[contract][3]
            else:
                moved = row.price / spot * usual.get(row.symbol, 1.0)
            out[row.symbol] = (moved, iso_utc(row.market_time) or "", row.price)
        return out

    def _spots(self, feed: Mapping[str, Any]) -> dict[str, float]:
        """The share price at which each future would usually stand at its last close: where the page
        starts from when it follows the share live."""
        usual = self._per_share(feed)
        return {
            s: q["spot"] / usual.get(s, 1.0)
            for s, q in feed["days"][feed["day"]]["quotes"].items()
            if q.get("spot")
        }

    def _so_far(
        self, db: Session, feed: Mapping[str, Any], stored: engine.State, last: dt.date
    ) -> tuple[engine.State, list[dict[str, Any]], dict[str, tuple[float, str]]]:
        """The account with today's session as far as it has gone: orders filled at the open,
        stops that were reached, the rest at the latest price. From NSE's own open, high and low of
        the future where its website showed them, otherwise estimated from the share. For the
        page only: nothing is saved, and the evening file decides the final figures.
        Returns the state, today's fills, and each stock's latest share price with its time."""
        moves = self._live(db, feed) if feed["day"] == last.isoformat() else {}
        ranges = {r.symbol: r for r in db.scalars(select(SessionRange))}
        base = feed["days"][feed["day"]]
        tz = self._calendar().tz
        state = copy.deepcopy(stored)
        shown, target = self._shown(db), self.expiry(last).isoformat()
        using = {o.symbol: o.contract for o in state.pending}
        using |= {p.symbol: p.contract for p in state.positions.values()}
        quotes: dict[str, Quote] = {}
        seen: dict[str, tuple[float, str]] = {}
        day: dt.date | None = None
        for symbol, quote in self._quotes(db, base, last, state).items():
            moved, when, share = moves.get(symbol, (None, "", 0.0))
            if moved is None or not 0.6 < moved < 1.6:  # nothing today, or a split
                continue
            price = quote.close * moved
            bar = ranges.get(symbol)
            date = dt.datetime.fromisoformat(when.replace("Z", "+00:00")).astimezone(tz).date()
            if bar is None or bar.date != date:
                continue
            day = date if day is None else max(day, date)
            scale = price / share
            first, high, low = bar.open * scale, bar.high * scale, bar.low * scale
            contract = _nearest(base["quotes"][symbol]["contracts"], using.get(symbol) or target)
            real = shown.get(symbol, {}).get(contract or "")
            if real is not None and real.date == date:
                first, high, low = real.open, real.high, real.low
            quotes[symbol] = replace(
                quote, open=first, high=max(high, price), low=min(low, price), close=price
            )
            seen[symbol] = (share, when)
        if day is None:
            return stored, [], {}
        # An order whose stock has no price yet keeps waiting instead of being dropped.
        later = [o for o in state.pending if o.action == "open" and o.symbol not in quotes]
        state.pending = [o for o in state.pending if o not in later]
        # The free feed can be minutes late with a stock's first price. That is not a session without
        # a futures price: only the evening file counts those.
        missed = {p.symbol: p.missing for p in state.positions.values()}
        for p in state.positions.values():
            p.missing = 0
        out = engine.StepResult()
        engine.trade_session(self.params, state, day, quotes, out)
        for p in state.positions.values():
            p.missing = missed.get(p.symbol, 0)
        state.pending += later
        return state, [asdict(f) | {"estimate": True} for f in out.fills], seen

    def payload(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        cfg = self.cfg
        feed = self.feed()
        base: dict[str, Any] = {
            "plan": "futures",
            "label": "PAPER",
            "generated_at_utc": iso_utc(now),
            "currency": "INR",
            "capital": cfg.capital,
            "margin_cap": cfg.margin_cap,
            "target_per_month": cfg.target_per_month,
            "target_pct": round(100 * cfg.target_per_month / cfg.capital, 2),
            "rules": self.rules(),
            "contracts_as_of": cfg.contracts.as_of.isoformat(),
        }
        if feed is None:
            return base | {"unavailable_reason": "The nightly ranking has not run yet."}
        names = {play.key: (play, status) for play, _, _, status in self.book()}
        tests = feed["tests"]
        base["stocks"] = len(self.lots())
        base["outlook"] = feed["outlook"]
        base["own_strategies"] = feed["own_strategies"]
        base["ranking_made_utc"] = feed["made_at_utc"]
        base["inputs"] = feed.get("inputs")
        base["ranks"] = {s: round(v, 3) for s, v in feed["days"][feed["day"]]["ranks"].items()}
        base["backtest"] = tests
        base["plays"] = [
            {
                "key": play.key,
                "name": play.name,
                "status": status,
                "stop_atr": play.stop_atr,
                "target_r": play.target_r,
                "max_hold": play.max_hold,
                "description": self._describe(play.key, family, args),
                "params": args,
                "backtest": tests["plays"].get(play.key),
            }
            for play, family, args, status in self.book()
        ]
        base["lab"] = self._lab()
        account = self._account(db)
        if account is None:
            return base | {"unavailable_reason": "The account opens at the next update."}
        state = engine.State.from_json(json.loads(account.state_json))
        history = json.loads(account.history_json)
        state, today_fills, seen = self._so_far(db, feed, state, account.last_session)
        upcoming = self._calendar().sessions_between(
            account.last_session + dt.timedelta(days=1),
            account.last_session + dt.timedelta(days=15),
        )
        base["next_open_utc"] = (
            iso_utc(self._calendar().session_open_utc(upcoming[0])) if upcoming else None
        )
        base["session_seen"] = bool(seen)
        # The ranking of the last processed close; share prices only when it is the feed's last.
        today = feed["days"].get(account.last_session.isoformat()) or {}
        ranks, rules = today.get("ranks", {}), self._exit_rules()
        current = feed["day"] == account.last_session.isoformat()
        spots = self._spots(feed) if current else {}
        positions: list[dict[str, Any]] = []
        for p in state.positions.values():
            share, as_of = seen.get(p.symbol, (spots.get(p.symbol), None))
            price = p.mark
            pnl = p.sign * (price - p.entry_price) * p.shares + p.dividends - p.paid
            positions.append(
                {
                    "symbol": p.symbol,
                    "side": p.side,
                    "lots": p.lots,
                    "shares": p.shares,
                    "contract": p.contract,
                    "entry_date": p.entry_date,
                    "entry_price": _r(p.entry_price),
                    "price": _r(price),
                    "price_as_of_utc": as_of,
                    "stop": _r(p.stop),
                    "target": _r(p.target),
                    "margin": round(p.margin),
                    "value": round(price * p.shares),
                    "pnl": round(pnl),
                    "charges": round(p.paid, 2),
                    "loss_at_stop": round(p.sign * (p.stop - p.entry_price) * p.shares - p.paid),
                    "sessions": p.sessions,
                    "no_price": p.missing,
                    "max_hold": p.max_hold,
                    "strategy": p.strategy,
                    "strategy_name": self._name(names, p.strategy),
                    "reason": p.reason,
                    # What the page needs to follow the share live (frontend/src/live.ts).
                    "close_price": p.mark,
                    "close_spot": share,
                    "close_pnl": round(
                        p.sign * (p.mark - p.entry_price) * p.shares + p.dividends - p.paid, 2
                    ),
                    "rank": ranks.get(p.symbol),
                    "keep_rank": rules[p.strategy].limit(profit_in_risk(p))
                    if p.strategy in rules
                    else None,
                }
            )
        value = state.cash
        days = history["days"]
        live_change = value - days[-1]["equity"] if days else 0.0
        month_now = value - state.month_start
        months = monthly_profit([engine.DayPoint(**d) for d in days], cfg.capital)
        if seen:
            months[state.month] = months.get(state.month, 0.0) + live_change
        fills = history["fills"] + today_fills
        rows = []
        # A strategy that no longer trades keeps its row, so the rows always add up.
        traded = {f["strategy"] for f in fills} | {p["strategy"] for p in positions}
        listed = [(k, p.name, status) for k, (p, status) in names.items()]
        listed += [(k, k, "stopped") for k in sorted(traded - set(names))]
        for key, title, status in listed:
            closed = [f for f in fills if f["pnl"] is not None and f["strategy"] == key]
            open_pnl = sum(p["pnl"] for p in positions if p["strategy"] == key)
            realised = sum(f["pnl"] for f in closed)
            rows.append(
                {
                    "key": key,
                    "name": title,
                    "status": status,
                    "closed": len(closed),
                    "wins": sum(1 for f in closed if float(f["pnl"]) > 0),
                    "realised": round(realised),
                    "open": round(open_pnl),
                    "total": round(realised + open_pnl),
                }
            )
        margin = sum(p.margin for p in state.positions.values())
        base["account"] = {
            "value": round(value),
            "total_pnl": round(value - cfg.capital),
            "total_pnl_pct": _r(100 * (value - cfg.capital) / cfg.capital),
            "month": state.month,
            "month_pnl": round(month_now),
            "month_pct": _r(100 * month_now / cfg.capital),
            "month_left_to_target": round(max(0.0, cfg.target_per_month - month_now)),
            "margin_used": round(margin),
            "leaning": round(sum((1 if p["side"] == LONG else -1) * p["value"] for p in positions)),
            "if_every_stop": round(sum(p["loss_at_stop"] - p["pnl"] for p in positions)),
            "contract_value": sum(p["value"] for p in positions),
            "backup": round(value - margin),
            "cash_pct": _r(100 * (value - margin) / value) if value else None,
            "opened": account.opened_session.isoformat(),
            "as_of": account.last_session.isoformat(),
            "live": bool(seen),
            "paused_this_month": state.halted_month == state.month and bool(state.month),
            "stopped": state.stopped,
        }
        base["positions"] = positions
        base["shocks"] = self._shocks(positions)
        view = self._followed(db, feed, history, today_fills)
        checks = self._order_checks(view.trades, state, tests, upcoming)
        base["exit_verdict"] = self._verdict(view, {p["symbol"]: p["pnl"] for p in positions})
        base["orders"] = [
            {
                "symbol": o.symbol,
                "action": o.action,
                "side": o.side,
                "lots": o.lots,
                "shares": o.lots * o.lot,
                "contract": o.contract,
                "reason": o.reason,
                "strategy": o.strategy,
                "strategy_name": self._name(names, o.strategy),
                "exit_check": checks.get(o.symbol) if o.action == "open" else None,
            }
            for o in state.pending
        ]
        base["by_strategy"] = {
            "rows": rows,
            "total": {
                k: sum(r[k] for r in rows) for k in ("closed", "wins", "realised", "open", "total")
            },
            "label": "PAPER",
        }
        paid = [f for f in fills if f["charges"]]
        base["charges"] = {
            "first_lot": self.params.costs.first_lot,
            "extra_lot": self.params.costs.extra_lot,
            "total": round(sum(f["charges"] for f in paid)),
            "month": round(sum(f["charges"] for f in paid if f["date"][:7] == state.month)),
            "trades": len(paid),
            "rows": [
                {
                    k: f.get(k)
                    for k in ("date", "symbol", "action", "side", "lots", "charges", "estimate")
                }
                for f in reversed(paid)
            ][:100],
        }
        base["months"] = [
            {"month": m, "profit": round(p), "pct": _r(100 * p / cfg.capital)}
            for m, p in months.items()
        ]
        base["series"] = [{"date": d["date"], "value": round(d["equity"])} for d in days]
        base["fills"] = list(reversed(fills))[:200]
        base["notes"] = list(reversed(history["notes"]))[:50]
        return base

    def _shocks(self, positions: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
        """What a big week in each other market would do to the open trades, going by how each
        stock moved with it over the last three years. Worst direction first."""
        made = read_feed(REPO_ROOT / "data" / WORLD_FEED)
        if made is None or not positions:
            return []
        out = []
        for m in made["world"].get("exposures", []):
            hits = {
                p["symbol"]: (1 if p["side"] == LONG else -1)
                * p["value"]
                * m["effects"][p["symbol"]]
                for p in positions
                if p["symbol"] in m["effects"]
            }
            total = sum(hits.values()) / 100
            out.append(
                {
                    "key": m["key"],
                    "name": m["name"],
                    "rate": m["rate"],
                    # The direction that hurts, and what it would cost.
                    "move_pct": -m["move_pct"] if total > 0 else m["move_pct"],
                    "effect": -round(abs(total)),
                    "most": max(hits, key=lambda s: hits[s] * (1 if total > 0 else -1))
                    if hits
                    else None,
                }
            )
        return sorted(out, key=lambda r: r["effect"])

    # -- the exit department ---------------------------------------------------------------------

    def _followed(
        self,
        db: Session,
        feed: Mapping[str, Any],
        history: Mapping[str, Any],
        today_fills: Sequence[Mapping[str, Any]],
    ) -> Followed:
        """Every trade with the price path after its exit, up to the latest price."""
        trades = trades_from([*history["fills"], *today_fills])
        after = dict(history.get("after") or {})
        last = feed["days"][feed["day"]]["quotes"]
        for t in trades:
            # Closed this morning: tonight's file starts its path, until then the last close.
            contracts = (last.get(t.symbol) or {}).get("contracts", {})
            if t.closed and t.estimate and t.contract in contracts:
                price = contracts[t.contract][3]
                after[t.key] = {"path": [[feed["day"], price, price]]}
        current = {t.symbol for t in trades if self._up_to_date(after, t, feed["day"])}
        settled = bool(history["days"]) and history["days"][-1]["date"] == feed["day"]
        moves = self._live(db, feed) if settled else {}
        today = next((str(f["date"]) for f in today_fills), None)
        moved = {s: (m, when) for s, (m, when, _) in moves.items() if s in current}
        return Followed(trades, after, moved, today)

    @staticmethod
    def _up_to_date(after: Mapping[str, Any], t: Trade, day: str) -> bool:
        path = (after.get(t.key) or {}).get("path")
        return bool(path and path[-1][0] == day)

    def _verdict(self, view: Followed, open_pnl: Mapping[str, float]) -> dict[str, Any]:
        c = self.cfg.exits
        return verdict(
            view,
            c.judge_after,
            c.no_difference_pct,
            c.enough_exits,
            c.no_difference_share,
            self._ahead(view, open_pnl),
        )

    @staticmethod
    def _ahead(view: Followed, open_pnl: Mapping[str, float]) -> dict[str, float]:
        """Closed trade -> what its replacement made more than keeping it would have."""
        out: dict[str, float] = {}
        for new_key, old_key in replacements(view.trades).items():
            new, old = view.by_key.get(new_key), view.by_key.get(old_key)
            if new is None or old is None:
                continue
            made = new.pnl if new.closed else open_pnl.get(new.symbol)
            kept = view.gain_while(old, new)
            if made is not None and kept is not None:
                out[old.key] = made - kept
        return out

    def _order_checks(
        self,
        trades: Sequence[Trade],
        state: engine.State,
        tests: Mapping[str, Any],
        upcoming: Sequence[dt.date],
    ) -> dict[str, dict[str, Any]]:
        """For each waiting order: the stock whose place it takes and how such swaps did."""
        if not upcoming:
            return {}
        day = upcoming[0].isoformat()
        closing = {o.symbol: o.reason for o in state.pending if o.action == "close"}
        ahead = [
            replace(t, closed=day, reason=closing[t.symbol])
            if t.closed is None and t.symbol in closing
            else t
            for t in trades
        ]
        ahead += [
            Trade(o.symbol, o.side, 0, o.lots, day, 0, o.contract, o.strategy)
            for o in state.pending
            if o.action == "open"
        ]
        by_key = {t.key: t for t in ahead}
        links = replacements(ahead)
        swaps = {g["group"]: g for g in (tests.get("exits") or {}).get("swaps", [])}
        out: dict[str, dict[str, Any]] = {}
        for t in ahead:
            if t.opened != day:
                continue
            old = by_key.get(links.get(t.key, ""))
            why = kind(old.reason) if old else None
            past = swaps.get(why or "")  # no similar swaps in the test: say nothing
            out[t.symbol] = {
                "replaces": old.symbol if old else None,
                "why_sold": why,
                "past": None
                if old is None or past is None
                else {
                    "sessions": 10,
                    "swaps": past["swaps"],
                    "better_by_pct": past["moves"][1]["mean"],
                    "t": past["moves"][1]["t"],
                },
            }
        return out

    def exits_payload(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        """The Exit analysis page."""
        c, plan = self.cfg.exits, self.exit_plan()
        saved = (
            {} if self.world or self.events else read_exits()
        )  # the debate is about the first account
        body = self.payload(db, now)
        out: dict[str, Any] = {
            "label": "PAPER",
            "generated_at_utc": iso_utc(now),
            "currency": "INR",
            "rule": plan.words(),
            "rule_changed_on": saved.get("approved_on"),
            "judge_after": c.judge_after,
            "no_difference_pct": c.no_difference_pct,
            "follow_sessions": c.follow_sessions,
            "study": (body.get("backtest") or {}).get("exits") or saved.get("study"),
            "debate": saved.get("debate"),
            "verdict": body.get("exit_verdict"),
            "orders": [o for o in body.get("orders", []) if o["action"] == "open"],
            "next_open_utc": body.get("next_open_utc"),
            "exits": [],
            "comparisons": [],
        }
        feed, account = self.feed(), self._account(db)
        if feed is None or account is None:
            return out | {"unavailable_reason": body.get("unavailable_reason")}
        state = engine.State.from_json(json.loads(account.state_json))
        history = json.loads(account.history_json)
        out["as_of"] = account.last_session.isoformat()
        _, today_fills, seen = self._so_far(db, feed, state, account.last_session)
        view = self._followed(db, feed, history, today_fills)
        spots = self._spots(feed)
        links = replacements(view.trades)
        taken_by = {old: new for new, old in links.items()}
        chosen = rivals(view.trades, links, view.gain_while)
        open_now = {p["symbol"]: p for p in body.get("positions", [])}

        def live(t: Trade) -> dict[str, Any]:
            """The price now, and the share price it goes with, so the page can keep it moving."""
            share, as_of = seen.get(t.symbol, (spots.get(t.symbol), None))
            current = self._up_to_date({t.key: {"path": view.path(t)}}, t, feed["day"])
            return {
                "price": _r(view.now(t)),
                "price_as_of_utc": as_of if current else None,
                "close_spot": share if current else None,
            }

        ahead = self._ahead(view, {s: p["pnl"] for s, p in open_now.items()})
        way = {(f["symbol"], f["date"]): f for f in body.get("fills", []) if f["pnl"] is not None}
        for t in reversed(view.trades):
            if t.closed is None or not t.exit:
                continue
            band = view.band(t, c.judge_after, c.no_difference_pct, c.no_difference_share)
            fill = way.get((t.symbol, t.closed)) or {}
            price, waited = view.now(t), view.sessions(t)
            at_judge = view.move_after(t, c.judge_after)
            new = view.by_key.get(taken_by.get(t.key, ""))
            out["exits"].append(
                {
                    "key": t.key,
                    "symbol": t.symbol,
                    "side": t.side,
                    "lots": t.lots,
                    "shares": t.shares,
                    "opened": t.opened,
                    "entry_price": _r(t.entry),
                    "closed": t.closed,
                    "exit_price": _r(t.exit),
                    "pnl": round(t.pnl or 0),
                    "reason": t.reason,
                    "estimate": t.estimate,
                    "sessions": waited,
                    "following": len(view.path(t)) <= c.follow_sessions,
                    "kept_gain": None
                    if price is None
                    else round(t.sign * (price - t.exit) * t.shares),
                    "move_pct": None if price is None else _r(100 * t.sign * (price / t.exit - 1)),
                    "judged_move_pct": _r(at_judge),
                    "result": judge(at_judge, waited, c.judge_after, band),
                    "band_pct": _r(band, 1),
                    "replaced_by": new.symbol if new else None,
                    "replacement_ahead": round(ahead[t.key]) if t.key in ahead else None,
                    # Percent from the entry while it was held: at best, at worst, at the exit.
                    **{k: fill.get(k) for k in ("best_pct", "worst_pct", "made_pct")},
                    "path": [
                        [day, _r(100 * t.sign * (close / t.exit - 1))]
                        for day, _, close in view.path(t)
                        if day >= t.closed
                    ],
                    **live(t),
                }
            )
        for t in reversed(view.trades):
            if t.key not in chosen:
                continue
            holding = open_now.get(t.symbol) if t.closed is None else None
            rows = []
            for key in chosen[t.key]:
                old = view.by_key[key]
                start, gain = view.price_on(old, t.opened), view.gain_while(old, t)
                rows.append(
                    {
                        "symbol": old.symbol,
                        "side": old.side,
                        "shares": old.shares,
                        "closed": old.closed,
                        "direct": key == links[t.key],
                        "start_price": _r(start),
                        "gain": None if gain is None else round(gain),
                        **live(old),
                    }
                )
            out["comparisons"].append(
                {
                    "key": t.key,
                    "symbol": t.symbol,
                    "side": t.side,
                    "opened": t.opened,
                    "closed": t.closed,
                    "pnl": round(t.pnl or 0) if holding is None else holding["pnl"],
                    "position": holding,
                    "rivals": rows,
                }
            )
        return out

    def _describe(self, key: str, family: str, args: Mapping[str, float]) -> str:
        own = next((p.description for p in self.cfg.plays if p.key == key), "")
        if own:
            return own
        text = self.cfg.lab.families[family].description
        for name, value in args.items():
            text = text.replace(f"`{name}`", f"{value:g}")
        return text

    @staticmethod
    def _name(names: Mapping[str, tuple[Play, str]], key: str) -> str:
        return names[key][0].name if key in names else key

    def _lab(self) -> dict[str, Any] | None:
        try:
            raw = json.loads((REPO_ROOT / "data" / APPROVED_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        lab = raw.get("lab")
        return lab if isinstance(lab, dict) else None

    def rules(self) -> list[str]:
        c, total = self.cfg, self.cfg.risk.total_loss_limit
        return [
            f"Goal: {c.target_per_month:,.0f} INR a month ({100 * c.target_per_month / c.capital:g}% "
            f"of {c.capital:,.0f}). Sizes never grow to chase it.",
            f"At most {c.margin_cap:,.0f} INR is used as futures margin; the rest is backup.",
            f"Up to {c.max_positions} stocks at once, at most {c.max_per_side} long and "
            f"{c.max_per_side} short, worth at most {c.notional_cap:,.0f} INR together "
            f"({c.notional_cap / c.capital:g} times the account).",
            "Every trade has a stop from the start, and closes when its rank fades or at its time "
            "limit. There is no fixed profit target.",
            "The 50 most traded names are always allowed; others only when their swings are moderate "
            "or high.",
            f"Down {c.risk.month_loss_limit:,.0f} INR in a month: everything closes until next month. "
            "Checked at the close, acts at the next open, so the final loss can be larger.",
            *(
                [f"Down {total:,.0f} INR in total: trading stops until you decide."]
                if total
                else [
                    "No stop on the total loss. A fall of "
                    f"{c.risk.fall_warning:,.0f} INR from the highest value, the deepest you said you "
                    "accept, raises a critical alert; trading goes on."
                ]
            ),
            "Each trade uses the nearest futures contract with enough days left, because that one is "
            "the most traded. The estimated cost of trading each stock is part of the choice.",
            "Simulated, on NSE's own end-of-day futures prices. Orders fill at the opening price. "
            "During the day that fill, stops and profits are estimated from the share's price; the "
            "evening file sets the final figures.",
        ]

    # -- the risk desk -------------------------------------------------------------------------

    def alerts(self, body: Mapping[str, Any]) -> list[dict[str, str]]:
        """Plain-language alerts for the futures account."""
        out: list[dict[str, str]] = []

        def add(key: str, severity: str, label: str, title: str, message: str, action: str) -> None:
            out.append(
                {
                    "key": key,
                    "severity": severity,
                    "label": label,
                    "title": title,
                    "message": message,
                    "action": action,
                }
            )

        c, account = self.cfg, body.get("account")
        book = (body.get("backtest") or {}).get("book") or {}
        if account:
            if account["stopped"]:
                add(
                    "fut_stopped",
                    "CRITICAL",
                    "PAPER",
                    "Trading stopped: total loss limit reached",
                    f"The account is down {-account['total_pnl']:,} INR.",
                    "Review the results before switching the plan back on.",
                )
            highest = max([c.capital, *(d["value"] for d in body.get("series", []))])
            fall = highest - account["value"]
            if fall >= c.risk.fall_warning and not account["stopped"]:
                add(
                    "fut_broken",
                    "CRITICAL",
                    "PAPER",
                    "The fall has reached the most you said you accept",
                    f"The account is {fall:,.0f} INR below its highest value; your limit is "
                    f"{c.risk.fall_warning:,.0f}.",
                    "Decide whether to go on: trading does not stop by itself, and the ranking may "
                    "have stopped working.",
                )
            if account["paused_this_month"] and not account["stopped"]:
                add(
                    "fut_month",
                    "HIGH",
                    "PAPER",
                    "Paused until next month",
                    f"The monthly loss limit of {c.risk.month_loss_limit:,.0f} INR was reached.",
                    "Nothing to do: trading restarts at the start of the month.",
                )
            elif account["month_pnl"] <= -0.6 * c.risk.month_loss_limit:
                add(
                    "fut_month_near",
                    "MEDIUM",
                    "PAPER",
                    "Close to this month's loss limit",
                    f"Down {-account['month_pnl']:,} INR this month.",
                    "All positions close if the limit is reached.",
                )
        for p in body.get("positions", []):
            stop_gap = abs(p["price"] - p["stop"]) / p["price"] * 100
            if stop_gap < 0.75:
                add(
                    f"fut_stop_{p['symbol']}",
                    "HIGH",
                    "PAPER",
                    f"{p['symbol']} {p['side']} is about to hit its stop",
                    f"Price {p['price']}, stop {p['stop']}.",
                    f"Expect it to close for about {p['loss_at_stop']:,} INR.",
                )
            if p["no_price"]:
                add(
                    f"fut_price_{p['symbol']}",
                    "HIGH",
                    "PAPER",
                    f"{p['symbol']} had no futures price at the last close",
                    f"Missing for {p['no_price']} session(s), so its profit or loss is the last "
                    "known one and it cannot be closed.",
                    "Check whether NSE suspended it. After 3 such sessions it is closed at its last "
                    "price, which can hide a loss.",
                )
        repeats = (body.get("backtest") or {}).get("shaken") or {}  # one run can be lucky
        worst = next(iter(body.get("shocks") or []), None)
        if worst and -worst["effect"] >= 0.5 * c.risk.month_loss_limit:
            unit = " points" if worst["rate"] else "%"
            add(
                "fut_world",
                "MEDIUM",
                "PAPER",
                f"The open trades lean on one market: {worst['name']}",
                f"A move of {worst['move_pct']:+g}{unit} there in a week would cost about "
                f"{-worst['effect']:,} INR, going by the last three years. Most of it from "
                f"{worst['most']}.",
                "Nothing to do now. Expect the trades to lose together if it happens.",
            )
        average = repeats.get("avg_month_pct", book.get("avg_month_pct"))
        reached = repeats.get("months_at_target", book.get("months_at_target")) or 0
        if average is not None and average < 100 * c.target_per_month / c.capital:
            add(
                "fut_goal",
                "MEDIUM",
                "BACKTEST",
                "The monthly goal is far above past results",
                f"These rules averaged {average:+.2f}% a month ({average / 100 * c.capital:,.0f} INR) and "
                f"reached the goal in {100 * reached:.0f}% of months.",
                "Treat the goal as a goal. Do not add size to chase it.",
            )
        fresh = (body.get("backtest") or {}).get("fresh") or {}
        if "lowest_pct" in fresh:
            add(
                "fut_falls",
                "MEDIUM",
                "BACKTEST",
                "The account can go deep into loss before it recovers",
                f"Of {fresh['accounts']} accounts opened at the start of each month since 2012, the "
                f"worst was down {-fresh['lowest_pct'] / 100 * c.capital:,.0f} INR within its first year, and "
                f"{100 * fresh['lost']:.0f}% ended that year in loss.",
                "Only the monthly loss limit pauses trading; nothing stops it for good.",
            )
        exits = body.get("exit_verdict") or {}
        if exits.get("state") == "too early":
            add(
                "fut_exits",
                "HIGH",
                "PAPER",
                "Trades are being closed too early",
                f"After {exits['judged']} exits the stock moved another {exits['avg_after_pct']:+.1f}% "
                f"our way on average within {exits['wait']} sessions.",
                "See the Exit analysis page. The exit debate looks for a better rule every day.",
            )
        if any(p["status"] == "trial" for p in body.get("plays", [])):
            add(
                "fut_trial",
                "MEDIUM",
                "BACKTEST",
                "The strategies are on trial, not proven",
                "The set-up was chosen after seeing past data, so only new trading days test it.",
                "Do not copy these trades with real money.",
            )
        return out

    def risk_update(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        """Record current alerts (deduplicated) and resolve the ones no longer raised."""
        stamp = now.astimezone(dt.UTC).replace(tzinfo=None) if now.tzinfo else now
        rows = {
            row.key: row
            for row in db.scalars(
                select(RiskAlert).where(
                    RiskAlert.account == self.cfg.account_key, RiskAlert.resolved_at.is_(None)
                )
            )
        }
        current = {a["key"]: a for a in self.alerts(self.payload(db, now))}
        new: list[str] = []
        for key, alert in current.items():
            row = rows.get(key)
            if row is None:
                db.add(
                    RiskAlert(
                        account=self.cfg.account_key, first_seen=stamp, last_seen=stamp, **alert
                    )
                )
                new.append(f"{alert['severity']}: {alert['title']}")
            else:
                row.severity, row.title, row.message = (
                    alert["severity"],
                    alert["title"],
                    alert["message"],
                )
                row.action, row.last_seen = alert["action"], stamp
        for key, row in rows.items():
            if key not in current:
                row.resolved_at = stamp
        db.commit()
        return {"alerts": len(current), "new": new}

    def risk_payload(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        """Same shape as the share account's risk desk, so the site banner and the daily phone
        message read it unchanged."""
        body = self.payload(db, now)
        stored = list(
            db.scalars(select(RiskAlert).where(RiskAlert.account == self.cfg.account_key))
        )
        seen = {r.key: r for r in stored if r.resolved_at is None}
        alerts: list[dict[str, Any]] = []
        for alert in sorted(self.alerts(body), key=lambda a: SEVERITIES.index(a["severity"])):
            row = seen.get(alert["key"])
            alerts.append(
                {
                    **alert,
                    "first_seen_utc": iso_utc(row.first_seen) if row else None,
                    "last_seen_utc": iso_utc(row.last_seen) if row else None,
                }
            )
        account = body.get("account")
        returns = self._index_change(db, now, account)
        peak = max([self.cfg.capital, *(d["value"] for d in body.get("series", []))])
        fall = 100 * (1 - account["value"] / peak) if account else None
        return {
            "plan": "futures",
            "generated_at_utc": iso_utc(now),
            "enabled": True,
            "push_min_severity": self._settings.paper.risk_desk.push_min_severity,
            "market": self.cfg.market,
            "market_name": self._settings.markets[self.cfg.market].name,
            "currency": "INR",
            "as_of": account["as_of"] if account else None,
            "counts": {s: sum(a["severity"] == s for a in alerts) for s in SEVERITIES},
            "alerts": alerts,
            "resolved": [
                {
                    "key": r.key,
                    "severity": r.severity,
                    "title": r.title,
                    "first_seen_utc": iso_utc(r.first_seen),
                    "resolved_at_utc": iso_utc(r.resolved_at),
                }
                for r in sorted(
                    (r for r in stored if r.resolved_at is not None),
                    key=lambda r: r.resolved_at or dt.datetime.min,
                    reverse=True,
                )[:10]
            ],
            "account": {
                "started": bool(body.get("fills")),
                "return_pct": account["total_pnl_pct"] if account else None,
                "benchmark_return_pct": _r(returns),
                "vs_benchmark_pts": _r(account["total_pnl_pct"] - returns)
                if account and returns is not None
                else None,
                "drawdown_pct": _r(fall),
                "sessions_behind": 0,
                "label": "PAPER",
            },
            "benchmark_name": "Nifty 50",
            "notes": [],
        }

    def _index_change(
        self, db: Session, now: dt.datetime, account: Mapping[str, Any] | None
    ) -> float | None:
        market = self._market(db, now)
        if market is None or account is None:
            return None
        close = market.benchmark.adjusted["close"]
        part = close[close.index >= dt.date.fromisoformat(account["opened"])]
        return (float(part.iloc[-1]) / float(part.iloc[0]) - 1) * 100 if len(part) else None
