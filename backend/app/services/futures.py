"""The long/short futures PAPER account (config/futures.yaml): moves it forward one completed
session at a time, and builds the page and the risk desk's view of it.

While the plan is enabled this account replaces the share account. It places no real orders.
"""

from __future__ import annotations

import calendar as month_calendar
import datetime as dt
import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import asdict, replace
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import REPO_ROOT, FuturesConfig, Settings
from app.core import futures as engine
from app.core.futures import LONG, Costs, Params, Play, Quote, Signal
from app.core.futures_backtest import monthly_profit, run, summary
from app.core.futures_strategies import FAMILIES, Panels
from app.models import CorporateAction, FuturesAccount, LatestQuote, RiskAlert
from app.services.analysis import iso_utc
from app.services.calendars import MarketCalendar
from app.services.research import MarketResearch, ResearchService, feature_frames

JOIN_SESSIONS = 60  # how far back the strategies are replayed when the account opens
MIN_COVERAGE = 0.8  # share of the stocks that must have a session's candle
APPROVED_FILE = "futures-approved.json"  # written by `python -m app.lab export`
SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "INFO")


def params_from(cfg: FuturesConfig) -> Params:
    return Params(
        capital=cfg.capital,
        margin_cap=cfg.margin_cap,
        notional_cap=cfg.notional_cap,
        max_positions=cfg.max_positions,
        max_per_side=cfg.max_per_side,
        max_per_sector=cfg.max_per_sector,
        month_loss_limit=cfg.risk.month_loss_limit,
        total_loss_limit=cfg.risk.total_loss_limit,
        costs=Costs(**cfg.costs.model_dump()),
    )


def panels_from(market: MarketResearch) -> Panels:
    frames = feature_frames(market)
    sectors = {s: item.sector for s, item in market.symbols.items()}
    return Panels.build(frames, market.benchmark.adjusted["close"], sectors)


def contract_values(cfg: FuturesConfig, panels: Panels) -> dict[str, float]:
    """One contract's value today, for the stocks that have both a price and a contract."""
    last = panels.close.ffill().iloc[-1]
    return {
        s: c.lot * float(last[s])
        for s, c in cfg.contracts.stocks.items()
        if s in last.index and math.isfinite(float(last[s]))
    }


def _r(value: float | None, digits: int = 2) -> float | None:
    return None if value is None or not math.isfinite(value) else round(value, digits)


class FuturesService:
    def __init__(self, settings: Settings, research: ResearchService) -> None:
        assert settings.futures is not None
        self._settings = settings
        self._research = research
        self.cfg = settings.futures
        self.params = params_from(self.cfg)
        self._tests: tuple[Any, dict[str, Any]] | None = None

    # -- data --------------------------------------------------------------------------------

    def _market(self, db: Session, now: dt.datetime) -> MarketResearch | None:
        market = self._research.build(db, now).get(self.cfg.market)
        if market is None or not market.symbols or market.benchmark.empty:
            return None
        return market

    def book(self) -> list[tuple[Play, str, dict[str, float], str]]:
        """What the account trades: strategies the lab approved first, then the trial plays."""
        out: list[tuple[Play, str, dict[str, float], str]] = []
        path = REPO_ROOT / "data" / APPROVED_FILE
        try:
            approved = json.loads(path.read_text(encoding="utf-8")).get("plays", [])
        except (OSError, ValueError):
            approved = []
        for raw in approved:
            if raw.get("family") not in FAMILIES:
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
            play = Play(p.key, p.name, p.stop_atr, p.target_r, p.max_hold, p.priority)
            out.append((play, p.family, dict(p.params), "trial"))
        return out

    def strengths(self, panels: Panels) -> list[tuple[Play, pd.DataFrame]]:
        return [(play, FAMILIES[family](panels, args)) for play, family, args, _ in self.book()]

    def _calendar(self) -> MarketCalendar:
        market = self._settings.markets[self.cfg.market]
        return MarketCalendar(self.cfg.market, market, self._settings.sessions)

    def expiry(self, day: dt.date, hold: int) -> dt.date:
        """The first monthly expiry that leaves room for a trade entered after `day` to reach its
        time limit, so a position never has to be rolled."""
        needed = day + dt.timedelta(days=math.ceil((hold + 2) * 7 / 5) + 2)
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

    def lot(self, symbol: str, expiry: dt.date) -> int:
        stock = self.cfg.contracts.stocks[symbol]
        new = expiry.strftime("%Y-%m") >= self.cfg.contracts.first_new_lot_month
        return stock.lot if new else stock.lot_old

    def _quotes(self, db: Session, market: MarketResearch, day: dt.date) -> dict[str, Quote]:
        """Traded (split-adjusted) prices for the day; ATR is rescaled to them."""
        dividends = {
            row.symbol: row.value
            for row in db.scalars(
                select(CorporateAction).where(
                    CorporateAction.date == day, CorporateAction.action_type == "dividend"
                )
            )
        }
        out: dict[str, Quote] = {}
        for symbol, stock in self.cfg.contracts.stocks.items():
            item = market.symbols.get(symbol)
            if item is None or day not in item.data.frame.index or day not in item.frame.index:
                continue
            raw: Any = item.data.frame.loc[day]
            adjusted: Any = item.frame.loc[day]
            prices = [float(raw[c]) for c in ("open", "high", "low", "close")]
            if not all(math.isfinite(v) and v > 0 for v in prices):
                continue
            atr = float(adjusted["atr"]) * prices[3] / float(adjusted["close"])
            out[symbol] = Quote(
                open=prices[0],
                high=prices[1],
                low=prices[2],
                close=prices[3],
                atr=atr,
                lot=stock.lot,
                margin_pct=stock.margin_pct,
                sector=item.sector,
                dividend=float(dividends.get(symbol, 0.0)),
            )
        return out

    def _signals(self, book: Sequence[tuple[Play, pd.DataFrame]], day: dt.date) -> list[Signal]:
        out: list[Signal] = []
        for play, strength in book:
            if day not in strength.index:
                continue
            row: Any = strength.loc[day]
            for symbol, value in row.items():
                v = float(value)
                if math.isfinite(v) and v != 0 and str(symbol) in self.cfg.contracts.stocks:
                    out.append(
                        Signal(
                            str(symbol),
                            LONG if v > 0 else engine.SHORT,
                            abs(v),
                            play,
                            self._why(play, str(symbol), v),
                        )
                    )
        return out

    def _why(self, play: Play, symbol: str, value: float) -> str:
        family = next((f for p, f, _, _ in self.book() if p.key == play.key), "")
        if family == "shock_follow":
            return (
                f"moved {abs(value):.1f} times its usual daily range "
                f"{'up' if value > 0 else 'down'} on heavy volume"
            )
        if family == "sector_spread":
            return (
                f"{abs(value):.1f} points {'behind' if value > 0 else 'ahead of'} its sector "
                "peers over two weeks"
            )
        return f"{play.name} signal"

    # -- moving the account -------------------------------------------------------------------

    def _account(self, db: Session) -> FuturesAccount | None:
        return db.scalar(select(FuturesAccount).where(FuturesAccount.key == self.cfg.account_key))

    def _ready(self, market: MarketResearch, day: dt.date, needed: set[str]) -> bool:
        have = {s for s, item in market.symbols.items() if day in item.data.frame.index}
        if day not in market.benchmark.adjusted.index:
            return False
        return needed <= have and len(have) / len(market.symbols) >= MIN_COVERAGE

    def _step(
        self,
        db: Session,
        market: MarketResearch,
        state: engine.State,
        book: Sequence[tuple[Play, pd.DataFrame]],
        day: dt.date,
    ) -> engine.StepResult:
        hold = max(play.max_hold for play, _ in book)
        expiry = self.expiry(day, hold)
        quotes = {
            s: replace(q, lot=self.lot(s, expiry)) for s, q in self._quotes(db, market, day).items()
        }

        def contract(_day: dt.date, _hold: int) -> str:
            return expiry.isoformat()

        return engine.step(self.params, state, day, quotes, self._signals(book, day), contract)

    def _join_open_trades(
        self,
        db: Session,
        market: MarketResearch,
        state: engine.State,
        book: Sequence[tuple[Play, pd.DataFrame]],
        days: Sequence[dt.date],
    ) -> list[str]:
        """On opening: the strategies are replayed over the last sessions, and trades they
        would hold now with at least half their time left are entered at the next open, with a
        fresh stop and only the time that is left. Orders already decided come first."""
        shadow = engine.new_state(self.params)
        for day in days[-JOIN_SESSIONS:]:
            self._step(db, market, shadow, book, day)
        plays = {play.key: play for play, _ in book}
        quotes = self._quotes(db, market, days[-1])
        expiry = self.expiry(days[-1], max(play.max_hold for play, _ in book))
        leaving = {o.symbol for o in shadow.pending if o.action == "close"}
        joined: list[str] = []
        for p in sorted(shadow.positions.values(), key=lambda x: x.sessions / x.max_hold):
            left = p.max_hold - p.sessions
            taken = {o.symbol for o in state.pending}
            if (
                2 * left < p.max_hold
                or p.symbol in taken | leaving
                or len(taken) >= self.params.max_positions
                or sum(o.side == p.side for o in state.pending) >= self.params.max_per_side
            ):
                continue
            quote, play = quotes[p.symbol], plays[p.strategy]
            lot = self.lot(p.symbol, expiry)
            lots = engine.lots_for(self.params, quote.close, lot, quote.margin_pct)
            if lots <= 0:
                continue
            state.pending.append(
                engine.Order(
                    p.symbol,
                    "open",
                    p.side,
                    lots,
                    lot,
                    play.stop_atr * quote.atr,
                    play.target_r,
                    left,
                    p.strategy,
                    f"{p.reason}; joining the trade this strategy opened on {p.entry_date}",
                    expiry.isoformat(),
                )
            )
            joined.append(p.symbol)
        return joined

    def update(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        """Process every completed session not yet processed. The first run opens the account at
        the latest completed close and decides the first orders there."""
        market = self._market(db, now)
        if market is None or market.last_completed is None:
            return {"processed": [], "note": "no market data yet"}
        panels = panels_from(market)
        book = self.strengths(panels)
        account = self._account(db)
        every = [d for d in panels.close.index if d <= market.last_completed]
        days = every
        if account is None:
            state = engine.new_state(self.params)
            history: dict[str, Any] = {"fills": [], "days": [], "notes": []}
            days = days[-1:]
        else:
            state = engine.State.from_json(json.loads(account.state_json))
            history = json.loads(account.history_json)
            days = [d for d in days if d > account.last_session]
        processed: list[str] = []
        note = None
        for day in days:
            needed = set(state.positions) | {o.symbol for o in state.pending}
            if not self._ready(market, day, needed):
                note = f"waiting for the {day.isoformat()} candles"
                break
            result = self._step(db, market, state, book, day)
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
                joined = self._join_open_trades(db, market, state, book, every)
                if joined:
                    history["notes"].append(
                        {
                            "date": day.isoformat(),
                            "title": "Joined open trades: " + ", ".join(joined),
                            "detail": "Trades these strategies already had open, with at least "
                            "half their time left, are entered at the next open.",
                        }
                    )
            history["fills"] += [asdict(f) for f in result.fills]
            history["notes"] += [
                {"date": day.isoformat(), "title": t, "detail": d} for t, d in result.notes
            ]
            assert result.point is not None
            history["days"].append(asdict(result.point))
            account.last_session = day
            processed.append(day.isoformat())
        if account is not None and processed:
            account.state_json = json.dumps(state.to_json())
            account.history_json = json.dumps(history)
            account.updated_at = now.astimezone(dt.UTC).replace(tzinfo=None) if now.tzinfo else now
            db.commit()
        return {
            "processed": processed,
            "orders": [f"{o.action} {o.side} {o.symbol} x{o.lots}" for o in state.pending],
            "note": note,
        }

    # -- past results --------------------------------------------------------------------------

    def tests(self, market: MarketResearch) -> dict[str, Any]:
        """The account's exact rules over all stored history (BACKTEST), cached per data set."""
        key = (
            id(market),
            market.last_completed,
            repr(self.book()),
        )
        if self._tests is not None and self._tests[0] == key:
            return self._tests[1]
        panels = panels_from(market)
        values = contract_values(self.cfg, panels)
        margins = {s: c.margin_pct for s, c in self.cfg.contracts.stocks.items()}
        strengths = self.strengths(panels)

        def measure(book: Sequence[tuple[Play, pd.DataFrame]]) -> tuple[dict[str, Any], Any, Any]:
            points, fills = run(self.params, panels, book, values, margins)
            result = summary(points, fills, self.cfg.capital, self.cfg.target_per_month)
            return result, points, fills

        total, points, _ = measure(strengths)
        months = monthly_profit(points, self.cfg.capital)
        years: dict[str, float] = {}
        for month, profit in months.items():
            years[month[:4]] = years.get(month[:4], 0.0) + profit
        out = {
            "from": points[0].date if points else None,
            "to": points[-1].date if points else None,
            "book": total,
            "plays": {play.key: measure([(play, strength)])[0] for play, strength in strengths}
            if len(strengths) > 1
            else {strengths[0][0].key: total}
            if strengths
            else {},
            "years": [
                {"year": y, "profit": round(p), "pct": round(100 * p / self.cfg.capital, 1)}
                for y, p in sorted(years.items())
            ],
            "months": [
                {"month": m, "profit": round(p), "pct": round(100 * p / self.cfg.capital, 2)}
                for m, p in list(months.items())[-24:]
            ],
            "label": "BACKTEST",
        }
        self._tests = (key, out)
        return out

    # -- the page ----------------------------------------------------------------------------

    def _live(self, db: Session, last: dt.date) -> dict[str, tuple[float, str]]:
        """Delayed quotes newer than the last processed close."""
        tz = self._calendar().tz
        out: dict[str, tuple[float, str]] = {}
        for row in db.scalars(select(LatestQuote).where(LatestQuote.market == self.cfg.market)):
            if row.price is None or row.market_time is None:
                continue
            when = row.market_time.replace(tzinfo=dt.UTC)
            if when.astimezone(tz).date() > last:
                out[row.symbol] = (row.price, iso_utc(row.market_time) or "")
        return out

    def payload(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        cfg = self.cfg
        market = self._market(db, now)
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
        if market is None:
            return base | {"unavailable_reason": "No stored market data yet."}
        names = {play.key: (play, status) for play, _, _, status in self.book()}
        tests = self.tests(market)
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
        live = self._live(db, account.last_session)
        positions: list[dict[str, Any]] = []
        live_change = 0.0
        for p in state.positions.values():
            price, as_of = live.get(p.symbol, (p.mark, None))
            change = p.sign * (price - p.mark) * p.shares
            live_change += change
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
                    "loss_at_stop": round(p.sign * (p.stop - p.entry_price) * p.shares - p.paid),
                    "sessions": p.sessions,
                    "max_hold": p.max_hold,
                    "strategy": p.strategy,
                    "strategy_name": self._name(names, p.strategy),
                    "reason": p.reason,
                }
            )
        value = state.cash + live_change
        days = history["days"]
        month_now = value - state.month_start
        months = monthly_profit([engine.DayPoint(**d) for d in days], cfg.capital)
        if months and live_change:
            last_month = list(months)[-1]
            months[last_month] += live_change
        fills = history["fills"]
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
            "contract_value": sum(p["value"] for p in positions),
            "backup": round(value - margin),
            "cash_pct": _r(100 * (value - margin) / value) if value else None,
            "opened": account.opened_session.isoformat(),
            "as_of": account.last_session.isoformat(),
            "live": bool(live_change),
            "paused_this_month": state.halted_month == state.month and bool(state.month),
            "stopped": state.stopped,
        }
        base["positions"] = positions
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
        base["months"] = [
            {"month": m, "profit": round(p), "pct": _r(100 * p / cfg.capital)}
            for m, p in months.items()
        ]
        base["series"] = [{"date": d["date"], "value": round(d["equity"])} for d in days]
        base["fills"] = list(reversed(fills))[:200]
        base["notes"] = list(reversed(history["notes"]))[:50]
        return base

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
        c = self.cfg
        return [
            f"Goal: {c.target_per_month:,.0f} INR a month ({100 * c.target_per_month / c.capital:g}% "
            f"of {c.capital:,.0f}). Sizes never grow to chase it.",
            f"At most {c.margin_cap:,.0f} INR is used as futures margin; the rest is backup.",
            f"Up to {c.max_positions} stocks at once, at most {c.max_per_side} long and "
            f"{c.max_per_side} short.",
            "Every trade has a stop from the start and closes at its time limit.",
            f"Down {c.risk.month_loss_limit:,.0f} INR in a month: everything closes until next month. "
            f"Down {c.risk.total_loss_limit:,.0f} INR in total: trading stops until you decide.",
            "Simulated. Prices are the shares' own delayed prices plus the usual futures premium; "
            "real futures prices are not in the free data.",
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
            elif account["total_pnl"] <= -0.6 * c.risk.total_loss_limit:
                add(
                    "fut_total",
                    "HIGH",
                    "PAPER",
                    "More than half of the total loss limit is used",
                    f"Down {-account['total_pnl']:,} of {c.risk.total_loss_limit:,.0f} INR.",
                    "Expect trading to stop if losses continue.",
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
        average = book.get("avg_month_pct")
        if average is not None and average < 100 * c.target_per_month / c.capital:
            add(
                "fut_goal",
                "MEDIUM",
                "BACKTEST",
                "The monthly goal is far above past results",
                f"These rules averaged {average:+.2f}% a month ({average / 100 * c.capital:,.0f} INR) and "
                f"reached the goal in {100 * (book.get('months_at_target') or 0):.0f}% of months.",
                "Treat the goal as a goal. Do not add size to chase it.",
            )
        if any(p["status"] == "trial" for p in body.get("plays", [])):
            add(
                "fut_trial",
                "MEDIUM",
                "BACKTEST",
                "The strategies are on trial, not proven",
                "They were chosen after seeing all past data, so only new trading days test them.",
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
