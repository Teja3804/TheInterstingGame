"""The risk desk: watches what is live (the paper account and the strategy it uses), judges
every strategy's edge, replays the account's rules over past years against the index, and
raises blunt alerts. Its directives are applied by the paper account itself (see
app.services.paper and app.core.riskdesk); this service reports them and keeps the alert
history (deduplicated, resolved alerts kept).

`update` is run by the scheduled job after the paper account is updated; `payload` is what
the site shows and what the daily phone push reads.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import statistics
from dataclasses import asdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core import paper as engine_mod
from app.core import riskdesk
from app.models import PaperDay, RiskAlert
from app.services.analysis import iso_utc
from app.services.paper import PaperService
from app.services.research import MarketResearch

SESSIONS_PER_YEAR = 250


def _num(value: Any) -> float | None:
    """A finite float from a single DataFrame cell, else None."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _r(value: float | None, digits: int = 2) -> float | None:
    if value is None or not math.isfinite(value):
        return None
    return round(value, digits)


class RiskDeskService:
    def __init__(self, settings: Settings, paper: PaperService) -> None:
        self._settings = settings
        self._paper = paper
        self._years_key: Any = None
        self._years: list[riskdesk.YearResult] = []

    @property
    def cfg(self) -> Any:
        return self._settings.paper.risk_desk

    def _thresholds(self) -> riskdesk.Thresholds:
        d, a = self.cfg, self._settings.paper.allocation
        return riskdesk.Thresholds(
            filler_source=d.filler_source,
            recent_trades=d.recent_trades,
            recent_decay_r=d.recent_decay_r,
            account_drawdown_alert_pct=d.account_drawdown_alert_pct,
            lag_vs_benchmark_alert_pct=d.lag_vs_benchmark_alert_pct,
            stop_warning_atr=d.stop_warning_atr,
            min_weight_pct=a.min_weight_pct,
            max_cash_pct=a.max_cash_pct,
            min_positions=a.min_positions,
        )

    # -- the replays against the index -------------------------------------------------

    def _yearly(self, db: Session, market: MarketResearch) -> list[riskdesk.YearResult]:
        """The account's current rules replayed over each of the last N 250-session
        windows, newest first (BACKTEST). Cached until a new session is stored."""
        key = (id(market), market.last_completed, self.cfg.yearly_windows)
        if key == self._years_key:
            return self._years
        dates = self._paper.completed_dates(market)
        out: list[riskdesk.YearResult] = []
        for k in range(self.cfg.yearly_windows):
            end = len(dates) - SESSIONS_PER_YEAR * k
            start = end - SESSIONS_PER_YEAR
            if start < 0:
                break
            window = dates[start:end]
            result = self._paper.replay_summary(db, market, window)
            out.append(
                riskdesk.YearResult(
                    start=window[0].isoformat(),
                    end=window[-1].isoformat(),
                    rules_pct=result["total_return_pct"],
                    benchmark_pct=result["benchmark_return_pct"],
                    max_drawdown_pct=result["max_drawdown_pct"],
                    weeks=result["weeks"],
                    weeks_at_target=result["weeks_at_or_above_target"],
                )
            )
        self._years_key, self._years = key, out
        return out

    # -- the snapshot the alert rules read -----------------------------------------------

    def _benchmark_change(
        self, market: MarketResearch, start: dt.date, end: dt.date
    ) -> float | None:
        if market.benchmark.empty:
            return None
        series = market.benchmark.adjusted["close"]
        window = series[(series.index >= start) & (series.index <= end)]
        if len(window) < 2:
            return None
        return (float(window.iloc[-1]) / float(window.iloc[0]) - 1.0) * 100.0

    def _assess(self, db: Session, now: dt.datetime) -> dict[str, Any] | None:
        paper = self._paper
        market = paper._market(db, now)  # noqa: SLF001
        if market is None or market.last_completed is None or not market.symbols:
            return None
        as_of = market.last_completed
        names = paper._names()  # noqa: SLF001
        trades, _ = paper.trade_table(market)
        edges = paper.edges(trades, as_of)
        recent: dict[str, tuple[int, float | None]] = {}
        for key, items in trades.items():
            closed = sorted((exit_, r) for _, exit_, r in items if exit_ <= as_of)
            newest = [r for _, r in closed[-self.cfg.recent_trades :]]
            recent[key] = (len(newest), statistics.fmean(newest) if newest else None)

        account = paper._account(db)  # noqa: SLF001
        state = (
            engine_mod.State.from_json(json.loads(account.state_json))
            if account is not None
            else None
        )
        s_cfg = self._settings.paper.strategy
        if state is not None and state.strategy:
            strategy_key: str | None = state.strategy
        else:
            strategy_key, _ = engine_mod.choose_strategy(
                trades,
                as_of,
                None,
                s_cfg.default,
                s_cfg.lookback_days,
                s_cfg.min_trades,
                s_cfg.switch_margin_r,
                names,
            )
        rule = paper._directive(trades, as_of, strategy_key, names)  # noqa: SLF001

        days = (
            list(
                db.scalars(
                    select(PaperDay)
                    .where(PaperDay.account == self._settings.paper.account_key)
                    .order_by(PaperDay.date)
                )
            )
            if account is not None
            else []
        )
        started = bool(days) and account is not None and days[-1].date > account.inception_session
        account_return = bench_return = drawdown = None
        behind = 0
        holdings: list[riskdesk.HoldingView] = []
        if account is not None and days:
            start_capital = self._settings.paper.start_capital
            last_equity = days[-1].equity
            account_return = (last_equity / start_capital - 1.0) * 100.0
            bench_return = self._benchmark_change(market, account.inception_session, days[-1].date)
            peak = max(start_capital, *(d.equity for d in days))
            drawdown = (1 - last_equity / peak) * 100.0
            all_dates = paper.completed_dates(market)
            behind = sum(1 for d in all_dates if d > days[-1].date)
        if state is not None and account is not None and account.last_session is not None:
            last = account.last_session
            for symbol, h in state.holdings.items():
                item = market.symbols.get(symbol)
                if item is None or last not in item.data.frame.index:
                    continue
                close = _num(item.data.frame.loc[last]["close"])
                atr = None
                if close is not None and last in item.frame.index:
                    raw_atr = _num(item.frame.loc[last]["atr"])
                    adjusted = _num(item.frame.loc[last]["close"])
                    # ATR is on adjusted prices; rescale it to the traded price, as the
                    # paper account does.
                    if raw_atr is not None and adjusted:
                        atr = raw_atr * close / adjusted
                if close is None:
                    continue
                holdings.append(
                    riskdesk.HoldingView(
                        symbol, h.entry_date, close, h.stop, atr, h.shares, h.filler
                    )
                )
        pending_fillins = (
            sum(1 for o in state.pending if o.filler and o.side == "buy") if state else 0
        )
        years = self._yearly(db, market)
        target = self._settings.paper.target.per_week
        snapshot = riskdesk.Snapshot(
            as_of=as_of.isoformat(),
            currency=market.config.currency,
            strategy_key=strategy_key,
            edges=edges,
            recent=recent,
            directive=rule,
            risk_level=state.risk_level if state else engine_mod.NORMAL,
            risk_reasons=tuple(state.risk_reasons) if state else (),
            account_started=started,
            account_return_pct=account_return,
            benchmark_return_pct=bench_return,
            account_drawdown_pct=drawdown,
            sessions_behind=behind,
            holdings=tuple(holdings),
            pending_fillins=pending_fillins,
            years=tuple(years),
            target_per_week=target,
            target_per_year_pct=target * 52 / self._settings.paper.start_capital * 100.0,
            benchmark_name="Nifty 50"
            if market.config.relative_strength_benchmark == "^NSEI"
            else market.config.relative_strength_benchmark,
            idle_cash_in_index=self._settings.paper.idle_cash.enabled,
        )
        alerts = riskdesk.build_alerts(snapshot, self._thresholds(), names)
        return {
            "market": market,
            "names": names,
            "snapshot": snapshot,
            "alerts": alerts,
            "state": state,
            "account": account,
        }

    # -- alert history -------------------------------------------------------------------

    def update(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        """Record the current alerts: new ones get a first-seen time, those no longer raised
        are marked resolved. Returns the alerts first seen in this update."""
        if not self.cfg.enabled:
            return {"alerts": 0, "new": []}
        found = self._assess(db, now)
        if found is None:
            return {"alerts": 0, "new": [], "note": "no market data yet"}
        stamp = now.astimezone(dt.UTC).replace(tzinfo=None) if now.tzinfo else now
        account = self._settings.paper.account_key
        active = {
            row.key: row
            for row in db.scalars(
                select(RiskAlert).where(
                    RiskAlert.account == account, RiskAlert.resolved_at.is_(None)
                )
            )
        }
        new: list[str] = []
        current = {a.key: a for a in found["alerts"]}
        for key, alert in current.items():
            row = active.get(key)
            if row is None:
                db.add(
                    RiskAlert(
                        account=account,
                        key=key,
                        severity=alert.severity,
                        label=alert.label,
                        title=alert.title,
                        message=alert.message,
                        action=alert.action,
                        first_seen=stamp,
                        last_seen=stamp,
                    )
                )
                new.append(f"{alert.severity}: {alert.title}")
            else:
                row.severity, row.label, row.title = alert.severity, alert.label, alert.title
                row.message, row.action, row.last_seen = alert.message, alert.action, stamp
        for key, row in active.items():
            if key not in current:
                row.resolved_at = stamp
        db.commit()
        return {"alerts": len(current), "new": new}

    # -- the page ------------------------------------------------------------------------

    def payload(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        base: dict[str, Any] = {
            "generated_at_utc": iso_utc(now),
            "enabled": self.cfg.enabled,
            "push_min_severity": self.cfg.push_min_severity,
            "notes": [
                "The risk desk reads trades already closed on each date, so its verdicts use "
                "no future data. Edges are BACKTEST results after estimated costs.",
                "The lower bound is the average R minus 1.645 standard errors. Trades overlap "
                "and move together, so the real uncertainty is larger: a minimum bar, not a "
                "guarantee.",
                "Directives are applied by the paper account at each close. Exits are never "
                "blocked.",
                "Nothing here is a prediction or advice.",
            ],
        }
        if not self.cfg.enabled:
            base["unavailable_reason"] = "The risk desk is off in config/paper.yaml."
            return base
        found = self._assess(db, now)
        if found is None:
            base["unavailable_reason"] = "No market data or no completed session yet."
            return base
        market: MarketResearch = found["market"]
        names: dict[str, str] = found["names"]
        snap: riskdesk.Snapshot = found["snapshot"]
        state = found["state"]
        account = self._settings.paper.account_key
        history = {
            row.key: row
            for row in db.scalars(
                select(RiskAlert).where(
                    RiskAlert.account == account, RiskAlert.resolved_at.is_(None)
                )
            )
        }
        resolved = list(
            db.scalars(
                select(RiskAlert)
                .where(RiskAlert.account == account, RiskAlert.resolved_at.is_not(None))
                .order_by(RiskAlert.resolved_at.desc())
                .limit(10)
            )
        )
        alerts = []
        for a in found["alerts"]:
            row = history.get(a.key)
            alerts.append(
                {
                    **asdict(a),
                    "first_seen_utc": iso_utc(row.first_seen) if row else None,
                    "last_seen_utc": iso_utc(row.last_seen) if row else None,
                }
            )
        counts = {level: 0 for level in riskdesk.SEVERITY_ORDER}
        for a in found["alerts"]:
            counts[a.severity] += 1
        rule = snap.directive
        in_force = state.directive if state is not None else None
        base.update(
            {
                "market": market.code,
                "market_name": market.config.name,
                "currency": snap.currency,
                "as_of": snap.as_of,
                "counts": counts,
                "alerts": alerts,
                "resolved": [
                    {
                        "key": r.key,
                        "severity": r.severity,
                        "title": r.title,
                        "first_seen_utc": iso_utc(r.first_seen),
                        "resolved_at_utc": iso_utc(r.resolved_at),
                    }
                    for r in resolved
                ],
                "strategy_in_use": {
                    "key": snap.strategy_key,
                    "name": names.get(snap.strategy_key or "", snap.strategy_key),
                    "source": "paper account" if state and state.strategy else "weekly choice",
                },
                "directive": {
                    "fillins_allowed": rule.fillins_allowed,
                    "entries": rule.entries,
                    "headline": rule.headline(),
                    "reasons": list(rule.reasons),
                    "applies_from": "the next close the paper account processes",
                    "in_force": in_force,
                },
                "strategies": [
                    {
                        "key": key,
                        "name": names.get(key, key),
                        "in_use": key == snap.strategy_key,
                        "filler_source": key == self.cfg.filler_source,
                        "trades": e.trades,
                        "mean_r": _r(e.mean_r, 3),
                        "lower_r": _r(e.lower_r, 3),
                        "status": e.status,
                        "status_text": riskdesk.STATUS_TEXT[e.status],
                        "recent_trades": snap.recent.get(key, (0, None))[0],
                        "recent_mean_r": _r(snap.recent.get(key, (0, None))[1], 3),
                    }
                    for key, e in sorted(
                        snap.edges.items(),
                        key=lambda item: -(item[1].mean_r if item[1].mean_r is not None else -9),
                    )
                ],
                "account": {
                    "started": snap.account_started,
                    "return_pct": _r(snap.account_return_pct),
                    "benchmark_return_pct": _r(snap.benchmark_return_pct),
                    "vs_benchmark_pts": _r(
                        snap.account_return_pct - snap.benchmark_return_pct
                        if snap.account_return_pct is not None
                        and snap.benchmark_return_pct is not None
                        else None
                    ),
                    "drawdown_pct": _r(snap.account_drawdown_pct),
                    "sessions_behind": snap.sessions_behind,
                    "label": "PAPER",
                },
                "benchmark_name": snap.benchmark_name,
                "years": [
                    {
                        **asdict(y),
                        "vs_benchmark_pts": _r(
                            (y.rules_pct or 0) - (y.benchmark_pct or 0)
                            if y.rules_pct is not None and y.benchmark_pct is not None
                            else None
                        ),
                        "label": "BACKTEST",
                    }
                    for y in snap.years
                ],
                "years_note": (
                    "The account's current rules, including the risk desk, replayed from a "
                    f"fresh {self._settings.paper.start_capital:,.0f} {snap.currency} account "
                    f"over each of the last {len(snap.years)} 250-session windows. The risk "
                    "desk was designed after seeing the most recent year, so that year is not "
                    "an independent test. Survivorship bias: the list is today's large "
                    "companies."
                ),
            }
        )
        return base
