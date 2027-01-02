"""The paper-trading account (PAPER: simulated money; no order is ever sent anywhere).

Feeds the pure engine in app.core.paper with completed daily candles, strategy signals,
the market regime and corporate actions; stores its state and history; values it with the
latest delayed prices; and replays the same rules over the past year as a BACKTEST preview.

`update` moves the account forward one completed session at a time and is run by the
scheduled job before the site is exported. Past sessions are never re-run: fills, days and
decisions already stored stay as they were, even if the rules change later.
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import logging
import math
import statistics
from collections.abc import Callable
from dataclasses import asdict, replace
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import REPO_ROOT, Settings
from app.core import paper as engine_mod
from app.core import riskdesk, strategies
from app.core.backtest import Trade, simulate
from app.models import (
    CorporateAction,
    LatestQuote,
    PaperAccount,
    PaperDay,
    PaperDecision,
    PaperFill,
)
from app.services.analysis import iso_utc
from app.services.calendars import MarketCalendar, as_utc
from app.services.research import MarketResearch, ResearchService, feature_frames

log = logging.getLogger(__name__)

PAPER = "PAPER"
BACKTEST = "BACKTEST"
# A session is processed only when at least this share of the watchlist has its candle.
MIN_COVERAGE = 0.8

Reviewer = Callable[[str], tuple[str | None, str | None, str | None]]  # text, model, error


def _iso_week(value: Any) -> str:
    year, week, _ = _d(value).isocalendar()
    return f"{year}-{week:02d}"


def _lab_key(idea: dict[str, Any]) -> str:
    return f"lab_{idea['id']}"


def _f(value: Any) -> float:
    return float(value)


def _d(value: Any) -> dt.date:
    if isinstance(value, dt.date):
        return value
    return dt.date.fromisoformat(str(value))


def _r(value: float | None, digits: int = 2) -> float | None:
    if value is None or not math.isfinite(value):
        return None
    return round(value, digits)


class PaperService:
    def __init__(
        self,
        settings: Settings,
        research: ResearchService,
        reviewer: Reviewer | None = None,
    ) -> None:
        self._settings = settings
        self._research = research
        self._reviewer = reviewer
        self._park_frame: pd.DataFrame | None = None  # the index fund's bars (idle cash)
        # Lab approvals count from this date instead of each session's date (enter_at_close).
        self._approvals_as_of: dt.date | None = None
        self._preview_key: Any = None
        self._preview: dict[str, Any] | None = None

    # -- set-up ------------------------------------------------------------------------

    @property
    def cfg(self) -> Any:
        return self._settings.paper

    def _base_params(self) -> engine_mod.EngineParams:
        p, plan = self.cfg, self._settings.risk.plan
        cost = self._settings.risk.costs[p.market]
        a, r = p.allocation, p.risk
        return engine_mod.EngineParams(
            start_capital=p.start_capital,
            min_positions=a.min_positions,
            max_positions=a.max_positions,
            min_weight_pct=a.min_weight_pct,
            max_weight_pct=a.max_weight_pct,
            trim_above_pct=a.trim_above_pct,
            trim_to_pct=a.trim_to_pct,
            max_cash_pct=a.max_cash_pct,
            max_sector_pct=a.max_sector_pct,
            risk_per_position_pct=a.risk_per_position_pct,
            defensive_regimes=tuple(r.defensive_regimes),
            defensive_drawdown_pct=r.defensive_drawdown_pct,
            drawdown_window_sessions=r.drawdown_window_sessions,
            normal_invested_pct=r.normal_invested_pct,
            filler_min_score=p.strategy.filler_min_score,
            stop_atr_multiple=plan.stop_atr_multiple,
            target_r_multiple=plan.target_r_multiple,
            max_holding_sessions=plan.max_holding_sessions,
            slippage_bps=cost.slippage_bps,
            cost_bps_per_side=cost.cost_bps_per_side,
            filler_mode=p.strategy.filler_mode,
            probation_trades=p.strategy.probation_trades,
            park_symbol=p.idle_cash.symbol if p.idle_cash.enabled else None,
            park_keep_cash_pct=p.idle_cash.keep_cash_pct,
            park_min_trade_pct=p.idle_cash.min_trade_pct,
        )

    def _params(self) -> engine_mod.EngineParams:
        base = self._base_params()
        applied = self._lab_rules()
        if not applied:
            return base
        from app.lab.config import load_lab_config
        from app.lab.desk import KnobError, apply_knobs, rule_conflicts, validate_knobs

        try:
            desk = load_lab_config().desk
            params = apply_knobs(base, validate_knobs(applied.get("knobs"), desk))
        except (KnobError, OSError, ValueError) as exc:
            log.warning("lab rule change ignored: %s", exc)
            return base
        conflicts = rule_conflicts(params, desk)
        if conflicts:
            log.warning("lab rule change ignored, it breaks the account rules: %s", conflicts)
            return base
        return params

    def _read_lab_json(self, name: str | None) -> dict[str, Any] | None:
        if not name:
            return None
        path = REPO_ROOT / name
        if not path.is_file():
            return None
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            log.warning("could not read %s", path)
            return None
        return raw if isinstance(raw, dict) else None

    def _lab_rules(self) -> dict[str, Any] | None:
        raw = self._read_lab_json(self.cfg.strategy.lab_rules_file) or {}
        applied = raw.get("applied")
        return applied if isinstance(applied, dict) and applied.get("knobs") else None

    def lab_summary(self) -> dict[str, Any]:
        """The strategy lab's latest message, applied rule change and paper ideas, for the page."""
        desk = self._read_lab_json(self.cfg.strategy.lab_desk_file)
        if desk is None:
            return {
                "status": "unavailable",
                "note": "No strategy lab results have been published yet.",
            }
        rules = self._lab_rules()
        effective = rules if rules and self._params() != self._base_params() else None
        return {
            "status": "ok",
            "label": "OPINION and BACKTEST from the strategy lab; not advice.",
            "latest_day": desk.get("latest_day"),
            "message": desk.get("message"),
            "facts": desk.get("facts", []),
            "ideas_tried": desk.get("ideas_tried"),
            "paper_ideas": desk.get("paper_ideas", []),
            "report_url": desk.get("report_url"),
            "applied_rule_change": effective,
            "rule_change_ignored": bool(rules) and effective is None,
        }

    def _catalogue(self) -> list[strategies.StrategySpec]:
        t = self._settings.scoring.thresholds
        return strategies.catalogue(t.buy_candidate, t.exit_below)

    def _names(self) -> dict[str, str]:
        names = {spec.key: spec.name for spec in self._catalogue()}
        names[engine_mod.PARK_KEY] = engine_mod.PARK_NAME
        for idea in self._lab_ideas():
            names[_lab_key(idea)] = f"Lab idea {idea['id']}"
        return names

    # -- strategy-lab ideas promoted to PAPER tracking ---------------------------------

    def _lab_ideas(self) -> list[dict[str, Any]]:
        """Judge-promoted lab ideas from the file the publishing job writes (may be absent)."""
        name = self.cfg.strategy.lab_ideas_file
        if not name:
            return []
        path = REPO_ROOT / name
        if not path.is_file():
            return []
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            log.warning("could not read %s; lab ideas skipped", path)
            return []
        ideas = raw.get("ideas", []) if isinstance(raw, dict) else []
        return [i for i in ideas if isinstance(i, dict) and "id" in i and "idea" in i]

    def _lab_specs(self, market: MarketResearch) -> list[strategies.StrategySpec]:
        return [spec for spec, _, _ in self._lab_entries(market)]

    def _lab_entries(
        self, market: MarketResearch
    ) -> list[tuple[strategies.StrategySpec, dict[str, Any], Any]]:
        """(spec, exported item, Idea) for each risk-approved lab strategy."""
        from app.lab.config import load_lab_config
        from app.lab.specs import IdeaError, validate
        from app.lab.specs import signals as lab_signals

        ideas = self._lab_ideas()
        if not ideas:
            return []
        lab = load_lab_config()
        regime = None if market.regimes.empty else market.regimes["regime"]
        t = self._settings.scoring.thresholds
        entries: list[tuple[strategies.StrategySpec, dict[str, Any], Any]] = []
        for item in ideas:
            raw = dict(item["idea"])
            raw["filters"] = {"regime": raw.get("regime", "any"), "min_score": raw.get("min_score")}
            try:
                idea = validate(raw, lab)
            except IdeaError as exc:
                log.warning("lab idea %s skipped: %s", item.get("id"), exc)
                continue

            def build(frame: pd.DataFrame, idea: Any = idea) -> strategies.Signals:
                return lab_signals(idea, frame, regime, t.buy_candidate, t.exit_below)

            spec = strategies.StrategySpec(
                _lab_key(item),
                f"Lab idea {item['id']}",
                f"Strategy lab idea {item['id']}, approved "
                f"{item.get('approved_on') or item.get('frozen_at')}: " + idea.describe(lab),
                build,
            )
            entries.append((spec, item, idea))
        return entries

    def _lab_trades(
        self, market: MarketResearch, specs: list[strategies.StrategySpec]
    ) -> dict[str, list[Trade]]:
        if not specs:
            return {}
        from app.lab.evaluate import execution_for

        base = self._research._execution(self.cfg.market)
        ideas = {spec.key: idea for spec, _, idea in self._lab_entries(market)}
        frames = self._frames(market)
        out: dict[str, list[Trade]] = {}
        for spec in specs:
            execution = execution_for(ideas[spec.key], base) if spec.key in ideas else base
            trades: list[Trade] = []
            for symbol, frame in frames.items():
                entries, exits = spec.build(frame)
                trades.extend(simulate(symbol, frame, entries, exits, execution))
            out[spec.key] = trades
        return out

    # -- replays (used by the strategy lab's desk review) ------------------------------

    def params(self) -> engine_mod.EngineParams:
        return self._params()

    def market(self, db: Session, now: dt.datetime) -> MarketResearch | None:
        return self._market(db, now)

    def completed_dates(self, market: MarketResearch) -> list[dt.date]:
        last = market.last_completed
        return sorted(
            {
                d
                for item in market.symbols.values()
                for d in item.data.frame.index
                if last is None or d <= last
            }
        )

    def session_builder(
        self, db: Session, market: MarketResearch, dates: list[dt.date]
    ) -> Callable[[dt.date, str | None], engine_mod.SessionInput]:
        return self._session_inputs(db, market, dates, None)

    @staticmethod
    def replay(
        params: engine_mod.EngineParams,
        dates: list[dt.date],
        build: Callable[[dt.date, str | None], engine_mod.SessionInput],
    ) -> tuple[list[engine_mod.Fill], list[engine_mod.DayPoint], int]:
        """The paper rules from a fresh account over `dates` (BACKTEST)."""
        state = engine_mod.new_state(params)
        engine = engine_mod.Engine(params)
        fills: list[engine_mod.Fill] = []
        points: list[engine_mod.DayPoint] = []
        switches = 0
        for day in dates:
            result = engine.step(state, build(day, state.strategy))
            fills.extend(result.fills)
            switches += sum(1 for d in result.decisions if d.kind == "strategy")
            if result.point:
                points.append(result.point)
        return fills, points, switches

    def _market(self, db: Session, now: dt.datetime) -> MarketResearch | None:
        market = self._research.build(db, now).get(self.cfg.market)
        self._park_frame = self._load_park(db)
        if market is not None and self._lab_ideas() and self._lab_uses_research_symbols():
            # An approved lab strategy was tested with ranks across the research list, so its
            # signals here use the same ranks; the account still buys only its own stocks.
            self._research.add_research_symbols(db, market)
        return market

    def _load_park(self, db: Session) -> pd.DataFrame | None:
        """The index fund's daily bars (unadjusted OHLC as stored) when idle cash is parked."""
        idle = self.cfg.idle_cash
        if not idle.enabled:
            return None
        data = self._research._analysis.load(db, idle.symbol, self.cfg.market)
        return None if data.empty else data.frame

    def _park_day(self, day: dt.date) -> engine_mod.SymbolDay | None:
        frame = self._park_frame
        if frame is None or day not in frame.index:
            return None
        raw = frame.loc[day]
        bar = engine_mod.Bar(_f(raw["open"]), _f(raw["high"]), _f(raw["low"]), _f(raw["close"]))
        if not all(math.isfinite(v) and v > 0 for v in asdict(bar).values()):
            return None
        return engine_mod.SymbolDay(
            bar=bar, atr=None, score=None, rejected=False, entries={}, exits={}
        )

    @staticmethod
    def _lab_uses_research_symbols() -> bool:
        from app.lab.config import load_lab_config

        try:
            return load_lab_config().use_research_symbols
        except FileNotFoundError:
            return False

    @staticmethod
    def _frames(market: MarketResearch) -> dict[str, pd.DataFrame]:
        """Feature frames for the account's own stocks (ranks across the research list when
        it is loaded)."""
        return feature_frames(market, wide=bool(market.wide), keep=market.symbols)

    # -- inputs for the engine -------------------------------------------------------------

    def _session_inputs(
        self, db: Session, market: MarketResearch, dates: list[dt.date], current: str | None
    ) -> Callable[[dt.date, str | None], engine_mod.SessionInput]:
        """Returns a builder for one session's input. The strategy choice depends on the
        account's current strategy, so it is made when the session is built."""
        lab_entries = self._lab_entries(market)
        lab_specs = [spec for spec, _, _ in lab_entries]
        specs = self._catalogue() + lab_specs
        names = self._names()
        frames = self._frames(market)
        signals: dict[str, dict[str, tuple[pd.Series, pd.Series]]] = {}
        for symbol in market.symbols:
            signals[symbol] = {}
            for spec in specs:
                entries, exits = spec.build(frames[symbol])
                signals[symbol][spec.key] = (entries.fillna(False), exits.fillna(False))

        actions: dict[tuple[str, dt.date], dict[str, float]] = {}
        rows = db.scalars(
            select(CorporateAction).where(
                CorporateAction.symbol.in_(list(market.symbols)),
                CorporateAction.source == self._settings.provider.name,
            )
        )
        for row in rows:
            actions.setdefault((row.symbol, row.date), {})[row.action_type] = row.value

        trades, to_target = self.trade_table(market, lab_specs)
        sectors = {s: item.sector for s, item in market.symbols.items()}
        regimes = market.regimes["regime"] if not market.regimes.empty else pd.Series(dtype=str)
        s_cfg = self.cfg.strategy
        lookback = dt.timedelta(days=s_cfg.lookback_days)
        week_of: dict[dt.date, tuple[int, int]] = {d: d.isocalendar()[:2] for d in dates}
        approved_for = (
            self._approval_book(trades, lab_entries, signals, names)
            if s_cfg.mode == "multi"
            else None
        )

        def build(day: dt.date, current_strategy: str | None) -> engine_mod.SessionInput:
            symbols: dict[str, engine_mod.SymbolDay] = {}
            for symbol, item in market.symbols.items():
                frame = item.data.frame
                if day not in frame.index:
                    continue
                raw = frame.loc[day]
                bar = engine_mod.Bar(
                    _f(raw["open"]), _f(raw["high"]), _f(raw["low"]), _f(raw["close"])
                )
                if not all(math.isfinite(v) and v > 0 for v in asdict(bar).values()):
                    continue
                row = item.frame.loc[day]
                atr = _f(row["atr"]) if pd.notna(row["atr"]) else None
                # ATR comes from adjusted prices; rescale it to the traded (unadjusted) price.
                if atr is not None and _f(row["close"]) > 0:
                    atr *= bar.close / _f(row["close"])
                score = _f(row["score"]) if pd.notna(row["score"]) else None
                act = actions.get((symbol, day), {})
                symbols[symbol] = engine_mod.SymbolDay(
                    bar=bar,
                    atr=atr,
                    score=score,
                    rejected=bool(row["rejected"]),
                    entries={k: bool(v[0].get(day, False)) for k, v in signals[symbol].items()},
                    exits={k: bool(v[1].get(day, False)) for k, v in signals[symbol].items()},
                    split_ratio=act.get("split"),
                    dividend=act.get("dividend"),
                )
            index = dates.index(day)
            new_week = index == 0 or week_of[dates[index - 1]] != week_of[day]
            choice = None
            if approved_for is None and (current_strategy is None or new_week):
                choice = engine_mod.choose_strategy(
                    trades,
                    day,
                    current_strategy,
                    s_cfg.default,
                    s_cfg.lookback_days,
                    s_cfg.min_trades,
                    s_cfg.switch_margin_r,
                    names,
                )
            est: dict[str, int | None] = {}
            for key, items in to_target.items():
                recent = [n for d, n in items if day - lookback <= d <= day]
                est[key] = int(round(statistics.median(recent))) if recent else None
            regime_label = str(regimes.get(day)) if day in regimes.index else None
            chosen = choice[0] if choice else current_strategy
            rule = self._directive(trades, day, chosen, names)
            return engine_mod.SessionInput(
                day,
                symbols,
                regime_label,
                choice,
                sectors,
                est,
                directive=rule,
                approved=approved_for(day) if approved_for is not None else None,
                park=self._park_day(day),
            )

        _ = current
        return build

    @staticmethod
    def _by_strategy(
        state: engine_mod.State, holdings: list[dict[str, Any]], names: dict[str, str]
    ) -> dict[str, Any]:
        """PAPER profit and loss per strategy (the strategy that bought each position) and in
        total: closed positions and realised P/L from the account's own record, open
        positions at their latest value."""
        stats = state.strategy_stats or {}
        approved = set(state.approved_keys or [])
        keys = set(stats) | {h["strategy"] for h in holdings} | approved
        rows: list[dict[str, Any]] = []
        for key in sorted(keys):
            st = stats.get(key, {})
            held = [h for h in holdings if h["strategy"] == key]
            unreal = sum(h.get("unrealized_pnl") or 0.0 for h in held)
            realised = float(st.get("pnl", 0.0))
            rows.append(
                {
                    "key": key,
                    "name": names.get(key, key),
                    "approved": key in approved,
                    "stage": (state.strategy_stage or {}).get(key),
                    "closed": int(st.get("closed", 0)),
                    "wins": int(st.get("wins", 0)),
                    "realized_pnl": _r(realised),
                    "open_positions": len(held),
                    "fill_ins": sum(1 for h in held if h.get("filler")),
                    "unrealized_pnl": _r(unreal),
                    "total_pnl": _r(realised + unreal),
                }
            )
        rows.sort(key=lambda r: -(r["total_pnl"] or 0.0))
        total = {
            "closed": sum(r["closed"] for r in rows),
            "wins": sum(r["wins"] for r in rows),
            "realized_pnl": _r(sum(r["realized_pnl"] or 0.0 for r in rows)),
            "unrealized_pnl": _r(sum(r["unrealized_pnl"] or 0.0 for r in rows)),
            "total_pnl": _r(sum(r["total_pnl"] or 0.0 for r in rows)),
        }
        return {"label": "PAPER", "rows": rows, "total": total}

    def _approval_book(
        self,
        trades: dict[str, list[tuple[dt.date, dt.date, float]]],
        lab_entries: list[tuple[strategies.StrategySpec, dict[str, Any], Any]],
        signals: dict[str, dict[str, tuple[pd.Series, pd.Series]]],
        names: dict[str, str],
    ) -> Callable[[dt.date], tuple[engine_mod.ApprovedStrategy, ...]]:
        """Which strategies the risk desk has approved at each close (no look-ahead):
        - lab strategies its approval gate passed, from their approval date on;
        - built-in strategies whose trades closed within the lookback clear the edge bar for
          all ideas tried so far (lab ideas plus the built-in ones).
        Near copies (entries overlapping more than the lab's copy limit) count as one: the
        one with the higher priority is kept."""
        from app.lab.config import load_lab_config

        lab = load_lab_config()
        desk = self._read_lab_json(self.cfg.strategy.lab_desk_file) or {}
        catalogue = [spec.key for spec in self._catalogue()]
        tried = int(desk.get("ideas_tried") or 0) + len(catalogue)
        z = riskdesk.trial_z(lab.approval.alpha, tried)
        s_cfg = self.cfg.strategy
        weeks: dict[str, dict[str, set[str]]] = {}
        for symbol, per_key in signals.items():
            for key, (entries, _) in per_key.items():
                picked = {_iso_week(d) for d, flag in entries.items() if flag}
                if picked:
                    weeks.setdefault(key, {})[symbol] = picked
        overlap_cache: dict[tuple[str, str], float] = {}

        def overlap(a: str, b: str) -> float:
            pair = (a, b) if a < b else (b, a)
            if pair not in overlap_cache:
                overlap_cache[pair] = riskdesk.entry_overlap(weeks.get(a, {}), weeks.get(b, {}))
            return overlap_cache[pair]

        lab_items = []
        for spec, item, idea in lab_entries:
            approved_on = item.get("approved_on") or item.get("frozen_at")
            if not approved_on:
                continue
            execution = idea.execution or {}
            lab_items.append(
                (
                    dt.date.fromisoformat(str(approved_on)),
                    engine_mod.ApprovedStrategy(
                        spec.key,
                        spec.name,
                        str(item.get("stage") or engine_mod.PROBATION),
                        float(item.get("priority") or 0.0),
                        execution.get("stop_atr_multiple"),
                        execution.get("target_r_multiple"),
                        int(execution["max_holding_sessions"])
                        if "max_holding_sessions" in execution
                        else None,
                    ),
                )
            )

        def approved_at(day: dt.date) -> tuple[engine_mod.ApprovedStrategy, ...]:
            start = day - dt.timedelta(days=s_cfg.lookback_days)
            as_of = self._approvals_as_of or day
            found: list[engine_mod.ApprovedStrategy] = [
                a for since, a in lab_items if since <= as_of
            ]
            for key in catalogue:
                rs = [
                    r for entry, exit_, r in trades.get(key, []) if entry >= start and exit_ <= day
                ]
                verdict = riskdesk.edge(rs, s_cfg.min_trades, z)
                if verdict.status == riskdesk.PROVEN and verdict.mean_r is not None:
                    found.append(
                        engine_mod.ApprovedStrategy(
                            key, names.get(key, key), engine_mod.PROBATION, verdict.mean_r
                        )
                    )
            kept: list[engine_mod.ApprovedStrategy] = []
            for item in sorted(found, key=lambda a: (-a.priority, a.key)):
                if all(
                    overlap(item.key, k.key) <= lab.approval.copies.max_entry_overlap for k in kept
                ):
                    kept.append(item)
            return tuple(kept)

        return approved_at

    def trade_table(
        self,
        market: MarketResearch,
        lab_specs: list[strategies.StrategySpec] | None = None,
    ) -> tuple[
        dict[str, list[tuple[dt.date, dt.date, float]]], dict[str, list[tuple[dt.date, int]]]
    ]:
        """Closed BACKTEST trades per strategy, judge-promoted lab ideas included, as
        (entry, exit, R), and (exit, sessions) of those that reached their target."""
        if lab_specs is None:
            lab_specs = self._lab_specs(market)
        trades: dict[str, list[tuple[dt.date, dt.date, float]]] = {}
        to_target: dict[str, list[tuple[dt.date, int]]] = {}
        all_trades = {**market.trades, **self._lab_trades(market, lab_specs)}
        for key, items in all_trades.items():
            closed = [t for t in items if t.closed and t.r_multiple is not None]
            trades[key] = [(_d(t.entry_date), _d(t.exit_date), _f(t.r_multiple)) for t in closed]
            to_target[key] = sorted(
                (_d(t.exit_date), t.holding_sessions) for t in closed if t.reason == "target"
            )
        return trades, to_target

    def edges(
        self, trades: dict[str, list[tuple[dt.date, dt.date, float]]], day: dt.date
    ) -> dict[str, riskdesk.Edge]:
        """Each strategy's edge on trades that entered within the lookback and had closed
        by `day` (the same trades the strategy choice uses; no look-ahead)."""
        s_cfg, desk = self.cfg.strategy, self.cfg.risk_desk
        start = day - dt.timedelta(days=s_cfg.lookback_days)
        return {
            key: riskdesk.edge(
                [r for entry, exit_, r in items if entry >= start and exit_ <= day],
                s_cfg.min_trades,
                desk.edge_z,
            )
            for key, items in trades.items()
        }

    def _directive(
        self,
        trades: dict[str, list[tuple[dt.date, dt.date, float]]],
        day: dt.date,
        strategy_key: str | None,
        names: dict[str, str],
    ) -> riskdesk.Directive:
        desk = self.cfg.risk_desk
        if not desk.enabled:
            return riskdesk.Directive()
        return riskdesk.directive(
            strategy_key, self.edges(trades, day), desk.filler_source, desk.fillins_need, names
        )

    def _processable(
        self, market: MarketResearch, day: dt.date, state: engine_mod.State
    ) -> tuple[bool, str]:
        have = {s for s, item in market.symbols.items() if day in item.data.frame.index}
        if self.cfg.idle_cash.enabled and self._park_day(day) is not None:
            have.add(self.cfg.idle_cash.symbol)
        needed = set(state.holdings) | {o.symbol for o in state.pending}
        missing = sorted(needed - have)
        if missing:
            return False, f"waiting for {day.isoformat()} candles of {', '.join(missing)}"
        stocks = have & set(market.symbols)
        if market.symbols and len(stocks) / len(market.symbols) < MIN_COVERAGE:
            return False, (
                f"waiting for {day.isoformat()} candles: {len(stocks)} of "
                f"{len(market.symbols)} stocks have one"
            )
        return True, ""

    # -- the forward account -------------------------------------------------------------

    def _account(self, db: Session) -> PaperAccount | None:
        query = select(PaperAccount).where(PaperAccount.key == self.cfg.account_key)
        return db.scalars(query).first()

    def update(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        """Process every completed session not yet processed. Returns a short report."""
        market = self._market(db, now)
        if market is None or market.last_completed is None or not market.symbols:
            return {"processed": [], "note": "no market data or no completed session yet"}
        params = self._params()
        account = self._account(db)
        stamp = now.replace(tzinfo=None) if now.tzinfo else now
        if account is None:
            inception = (
                dt.date.fromisoformat(self.cfg.inception)
                if self.cfg.inception
                else market.last_completed
            )
            state = engine_mod.new_state(params)
            account = PaperAccount(
                key=self.cfg.account_key,
                market=self.cfg.market,
                currency=market.config.currency,
                start_capital=params.start_capital,
                inception_session=inception,
                last_session=None,
                state_json=json.dumps(state.to_json()),
                created_at=stamp,
                updated_at=stamp,
            )
            db.add(account)
            db.add(
                PaperDecision(
                    account=self.cfg.account_key,
                    date=inception,
                    kind="start",
                    title="Paper account opened",
                    detail=(
                        f"{params.start_capital:,.0f} {market.config.currency} of simulated cash. "
                        "Decisions are made at this session's close and fill at the next open."
                    ),
                )
            )
        state = engine_mod.State.from_json(json.loads(account.state_json))
        start = (
            account.last_session + dt.timedelta(days=1)
            if account.last_session
            else (account.inception_session)
        )
        dates = sorted(
            {
                d
                for item in market.symbols.values()
                for d in item.data.frame.index
                if start <= d <= market.last_completed
            }
        )
        all_dates = sorted({d for item in market.symbols.values() for d in item.data.frame.index})
        build = self._session_inputs(db, market, all_dates, state.strategy)
        engine = engine_mod.Engine(params)
        processed: list[str] = []
        waiting = ""
        new_decisions: list[PaperDecision] = []
        for day in dates:
            ok, waiting = self._processable(market, day, state)
            if not ok:
                break
            result = engine.step(state, build(day, state.strategy))
            for fill in result.fills:
                db.add(PaperFill(account=self.cfg.account_key, **{**asdict(fill), "date": day}))
            for decision in result.decisions:
                row = PaperDecision(
                    account=self.cfg.account_key,
                    date=day,
                    kind=decision.kind,
                    title=decision.title,
                    detail=decision.detail,
                )
                db.add(row)
                new_decisions.append(row)
            if result.point:
                db.add(
                    PaperDay(
                        account=self.cfg.account_key,
                        **{**asdict(result.point), "date": day},
                    )
                )
            account.last_session = day
            processed.append(day.isoformat())
        account.state_json = json.dumps(state.to_json())
        account.updated_at = stamp
        db.commit()
        reviewed = self._review(db, state, new_decisions)
        return {
            "processed": processed,
            "waiting": waiting or None,
            "last_session": account.last_session.isoformat() if account.last_session else None,
            "ai_reviews": reviewed,
        }

    def enter_at_close(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        """At the owner's request (18 Dec 2026): strategies the risk desk approved after the
        last processed close have their buy signals at that close entered at the closing price
        (NSE's closing-price session trades at it), with their own size, stop, target and time
        limit, costs and no slippage. Logged as a decision. Only the latest processed close,
        only newly approved strategies, multi mode only; nothing else changes. PAPER."""
        if self.cfg.strategy.mode != "multi":
            return {"entered": [], "note": "only in multi mode"}
        market = self._market(db, now)
        account = self._account(db)
        if market is None or account is None or account.last_session is None:
            return {"entered": [], "note": "no paper account or no processed session yet"}
        day = account.last_session
        state = engine_mod.State.from_json(json.loads(account.state_json))
        params = self._params()
        all_dates = sorted({d for item in market.symbols.values() for d in item.data.frame.index})
        self._approvals_as_of = dt.date.max
        try:
            session = self._session_inputs(db, market, all_dates, state.strategy)(day, None)
        finally:
            self._approvals_as_of = None
        already = set(state.approved_keys or [])
        new = tuple(a for a in session.approved or () if a.key not in already)
        if not new:
            return {"entered": [], "note": f"no strategy approved after the {day} close"}
        # What the engine would have ordered at this close with only these strategies approved:
        # replayed on a copy of the account, then filled at the close on the real one.
        trial = copy.deepcopy(state)
        trial.pending = []
        engine_mod.Engine(params).step(trial, replace(session, approved=new, park=None))
        orders = [o for o in trial.pending if o.side == "buy" and not o.park]
        at_close = engine_mod.Engine(replace(params, slippage_bps=0.0))
        equity = state.cash + engine_mod.holdings_value(
            state, {s: i.bar.close for s, i in session.symbols.items()}
        )
        label = day.strftime("%d %b %Y").lstrip("0")
        entered: list[dict[str, Any]] = []
        for order in orders:
            info = session.symbols.get(order.symbol)
            if info is None or order.symbol in state.holdings:
                continue
            order.reason = (
                f"{order.reason}; entered at the {label} closing price at the owner's request"
            )
            fill = at_close._buy(state, day.isoformat(), order, info.bar.close, equity)
            if fill is None:
                continue
            db.add(PaperFill(account=self.cfg.account_key, **{**asdict(fill), "date": day}))
            entered.append(
                {
                    "symbol": fill.symbol,
                    "shares": fill.shares,
                    "price": _r(fill.price),
                    "strategy": fill.strategy,
                }
            )
        # They are now in the approved list (also stops a second run entering them again).
        state.approved_keys = [*(state.approved_keys or []), *(a.key for a in new)]
        for item in new:
            state.strategy_stage.setdefault(item.key, item.stage)
        names = ", ".join(a.name for a in new)
        db.add(
            PaperDecision(
                account=self.cfg.account_key,
                date=day,
                kind="strategy",
                title=f"Entered at the {label} close: {names}",
                detail=(
                    f"Approved by the risk desk's gate after the {label} close. At the owner's "
                    f"request, their buy signals at that close were entered at the closing price "
                    "(NSE's closing-price session trades at it; costs charged, no slippage), at "
                    "their own minimum (probation) size, stop, target and time limit: "
                    + (", ".join(f"{e['symbol']} {e['shares']}" for e in entered) or "none")
                    + ". PAPER."
                ),
            )
        )
        account.state_json = json.dumps(state.to_json())
        account.updated_at = now.replace(tzinfo=None) if now.tzinfo else now
        db.commit()
        return {"entered": entered, "day": day.isoformat(), "strategies": [a.key for a in new]}

    def _review(self, db: Session, state: engine_mod.State, decisions: list[PaperDecision]) -> int:
        """A short second opinion on the newest strategy or risk change (OPINION only)."""
        if not self.cfg.ai_review.enabled or self._reviewer is None:
            return 0
        latest = [d for d in decisions if d.kind in ("strategy", "risk")]
        if not latest:
            return 0
        row = latest[-1]
        holdings = (
            ", ".join(
                f"{h.symbol} {h.shares} sh @ {h.entry_price:.2f} (stop {h.stop:.2f}, "
                f"target {h.target:.2f})"
                for h in state.holdings.values()
            )
            or "none"
        )
        prompt = (
            "You review decisions of a rule-based PAPER trading account (simulated money, "
            "Indian large-cap stocks, holding periods of one to four weeks). Your answer is "
            "shown as an opinion next to the decision and never changes it. In at most 120 "
            "words: is the decision reasonable given the evidence, and what is the main risk "
            "to watch? Do not predict prices, do not give confidence percentages, do not "
            "invent facts beyond what is given.\n\n"
            f"Decision on {row.date.isoformat()}: {row.title}\nEvidence: {row.detail}\n"
            f"Risk level: {state.risk_level} ({'; '.join(state.risk_reasons) or 'no warning'})\n"
            f"Current strategy: {state.strategy}\nHoldings: {holdings}\n"
            f"Cash: {state.cash:,.0f} INR"
        )
        try:
            text, model, error = self._reviewer(prompt)
        except Exception as exc:  # a review must never break the account update
            text, model, error = None, None, f"review failed: {type(exc).__name__}"
        row.ai_review, row.ai_model, row.ai_error = text, model, error
        db.commit()
        return 1 if text else 0

    # -- valuation and the page --------------------------------------------------------

    def _calendar(self) -> MarketCalendar:
        return MarketCalendar(
            self.cfg.market, self._settings.markets[self.cfg.market], self._settings.sessions
        )

    @staticmethod
    def _sessions_after(
        calendar: MarketCalendar, start: dt.date, count: int
    ) -> tuple[dt.date | None, bool]:
        """The `count`-th session after `start`, and whether it is approximate (the
        calendar library's holiday data ends before it, so weekdays are counted instead)."""
        if count <= 0:
            return start, False
        sessions = calendar.sessions_between(
            start + dt.timedelta(days=1), start + dt.timedelta(days=count * 2 + 30)
        )
        if len(sessions) >= count:
            return sessions[count - 1], False
        day, left = (sessions[-1] if sessions else start), count - len(sessions)
        while left > 0:
            day += dt.timedelta(days=1)
            if day.weekday() < 5:
                left -= 1
        return day, True

    @staticmethod
    def _open_time(calendar: MarketCalendar, session: dt.date) -> str | None:
        moment = calendar.open_local(session)
        return moment.isoformat() if moment else None

    @staticmethod
    def _close_time(calendar: MarketCalendar, session: dt.date | None) -> str | None:
        moment = calendar.candle_as_of_local(session) if session else None
        return moment.isoformat() if moment else None

    def _expected(self, inception: dt.date, day: dt.date) -> float:
        weeks = (day - inception).days / 7.0
        return _f(self.cfg.start_capital + self.cfg.target.per_week * weeks)

    def _weekly(
        self, points: list[tuple[dt.date, float]], inception: dt.date, start_value: float
    ) -> list[dict[str, Any]]:
        weeks: dict[tuple[int, int], tuple[dt.date, float]] = {}
        for day, equity in points:
            weeks[day.isocalendar()[:2]] = (day, equity)
        out: list[dict[str, Any]] = []
        previous = start_value
        for (year, week), (day, equity) in sorted(weeks.items()):
            pnl = equity - previous
            monday = dt.date.fromisocalendar(year, week, 1)
            out.append(
                {
                    "week_start": monday.isoformat(),
                    "last_session": day.isoformat(),
                    "equity": _r(equity),
                    "pnl": _r(pnl),
                    "target": self.cfg.target.per_week,
                    "vs_target": _r(pnl - self.cfg.target.per_week),
                    "partial": monday <= inception <= day,
                }
            )
            previous = equity
        return out

    def payload(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        cfg, params = self.cfg, self._params()
        market = self._market(db, now)
        currency = market.config.currency if market else "INR"
        names = self._names()
        rules = {spec.key: spec.rule for spec in self._catalogue()}
        for idea in self._lab_ideas():
            rules[_lab_key(idea)] = f"Strategy lab idea {idea['id']}: {idea.get('key', '')}"
        base: dict[str, Any] = {
            "generated_at_utc": iso_utc(now),
            "lab": self.lab_summary(),
            "label": PAPER,
            "market": cfg.market,
            "currency": currency,
            "timezone": self._settings.markets[cfg.market].timezone,
            "rules": self._rules_json(params),
            "notes": [
                "PAPER account: simulated money. No order is sent to any broker.",
                "Decisions use completed daily candles: made at a session's close, filled at "
                "the next session's open with estimated slippage and costs.",
                "Live values use Yahoo's latest delayed price (often about 15 minutes late), "
                "refreshed by the scheduled job about every 15 minutes in the session.",
                "The weekly target is a straight line for comparison only. Sizing never "
                "stretches to catch up with it, and nothing here promises any return.",
            ],
        }
        account = self._account(db)
        base["backtest_preview"] = self.preview(db, now)
        if account is None or market is None:
            base["account"] = None
            base["unavailable_reason"] = (
                "The paper account has not been opened yet: it opens on the first scheduled "
                "update after market data is stored."
            )
            return base
        state = engine_mod.State.from_json(json.loads(account.state_json))
        calendar = self._calendar()

        # Latest prices: the delayed quote when it is newer than the last processed candle.
        quotes = {
            q.symbol: q
            for q in db.scalars(
                select(LatestQuote).where(
                    LatestQuote.symbol.in_(
                        list(state.holdings) + [o.symbol for o in state.pending] or [""]
                    ),
                    LatestQuote.source == self._settings.provider.name,
                )
            )
        }
        last = account.last_session
        holdings: list[dict[str, Any]] = []
        held_value = 0.0
        close_value = 0.0
        for symbol, h in sorted(state.holdings.items()):
            item = market.symbols.get(symbol)
            frame = (
                item.data.frame
                if item
                else (
                    self._park_frame if h.park and self._park_frame is not None else pd.DataFrame()
                )
            )
            close = (
                _f(frame.loc[last]["close"]) if last is not None and last in frame.index else None
            )
            price, price_time, kind = close, None, "close"
            quote = quotes.get(symbol)
            if quote and quote.price and quote.market_time is not None:
                local = as_utc(quote.market_time).astimezone(calendar.tz)
                if last is None or local.date() > last:
                    price, price_time, kind = float(quote.price), local.isoformat(), "delayed quote"
            price = price if price is not None else h.entry_price
            value = h.shares * price
            held_value += value
            close_value += h.shares * (close if close is not None else h.entry_price)
            entry = dt.date.fromisoformat(h.entry_date)
            est = h.est_sessions_to_target
            est_date, est_approx = (
                self._sessions_after(calendar, entry, est - 1) if est else (None, False)
            )
            time_exit, time_approx = (
                (None, False)
                if h.park
                else self._sessions_after(
                    calendar, entry, h.max_holding_sessions or params.max_holding_sessions
                )
            )
            unreal = value - h.entry_cost
            holdings.append(
                {
                    "symbol": symbol,
                    "name": self._name(db, symbol),
                    "sector": h.sector,
                    "shares": h.shares,
                    "entry_date": h.entry_date,
                    "entry_time_local": self._open_time(calendar, entry),
                    "entry_price": _r(h.entry_price),
                    "entry_weight_pct": _r(h.entry_weight_pct),
                    "price": _r(price),
                    "price_kind": kind,
                    "price_time_local": price_time or self._close_time(calendar, last),
                    "value": _r(value),
                    "unrealized_pnl": _r(unreal),
                    "unrealized_pct": _r(unreal / h.entry_cost * 100.0 if h.entry_cost else None),
                    # The index fund holding idle cash has no stop, target or time limit.
                    "stop": None if h.park else _r(h.stop),
                    "target": None if h.park else _r(h.target),
                    "target_pct": None if h.park else _r((h.target / h.entry_price - 1) * 100.0),
                    "stop_pct": None if h.park else _r((h.stop / h.entry_price - 1) * 100.0),
                    "sessions_held": h.sessions_held,
                    "est_sessions_to_target": est,
                    "est_target_date": est_date.isoformat() if est_date else None,
                    "est_basis": (
                        f"median sessions to target of {names.get(h.strategy, h.strategy)} "
                        "trades that hit their target in the past year (BACKTEST)"
                        if est
                        else "no past target hits to estimate from"
                    ),
                    "est_target_date_passed": bool(est_date and last and est_date < last),
                    "time_exit_date": time_exit.isoformat() if time_exit else None,
                    "dates_approximate": est_approx or time_approx,
                    "strategy": h.strategy,
                    "strategy_name": names.get(h.strategy, h.strategy),
                    "filler": h.filler,
                    "park": h.park,
                }
            )
        equity = state.cash + held_value
        for row in holdings:
            row["weight_pct"] = _r((row["value"] or 0) / equity * 100.0 if equity else None)

        days = list(
            db.scalars(
                select(PaperDay).where(PaperDay.account == cfg.account_key).order_by(PaperDay.date)
            )
        )
        last_close_equity = days[-1].equity if days else cfg.start_capital
        today_local = as_utc(now).astimezone(calendar.tz).date()
        inception = account.inception_session
        series = [
            {
                "date": d.date.isoformat(),
                "equity": _r(d.equity),
                "expected": _r(self._expected(inception, d.date)),
            }
            for d in days
        ]
        live_newer = any(h["price_kind"] == "delayed quote" for h in holdings)
        if live_newer and (not days or today_local > days[-1].date):
            series.append(
                {
                    "date": today_local.isoformat(),
                    "equity": _r(equity),
                    "expected": _r(self._expected(inception, today_local)),
                    "live": True,
                }
            )
        fills = list(
            db.scalars(
                select(PaperFill)
                .where(PaperFill.account == cfg.account_key)
                .order_by(PaperFill.date.desc(), PaperFill.id.desc())
            )
        )
        decisions = list(
            db.scalars(
                select(PaperDecision)
                .where(PaperDecision.account == cfg.account_key)
                .order_by(PaperDecision.date.desc(), PaperDecision.id.desc())
            )
        )
        expected_now = self._expected(inception, today_local)
        # Orders fill at the open of the session after `last`; they are recorded once that
        # session's candle is complete. Show when, and the latest delayed price as a guide.
        fill_session, _ = self._sessions_after(calendar, last, 1) if last else (None, False)
        open_time = calendar.open_local(fill_session) if fill_session else None
        pending: list[dict[str, Any]] = []
        for o in state.pending:
            item = market.symbols.get(o.symbol)
            frame = item.data.frame if item else pd.DataFrame()
            o_price: float | None = None
            o_time: str | None = None
            o_kind: str | None = None
            if last is not None and last in frame.index:
                o_price, o_kind = _f(frame.loc[last]["close"]), "close"
                o_time = self._close_time(calendar, last)
            quote = quotes.get(o.symbol)
            if quote and quote.price and quote.market_time is not None:
                local = as_utc(quote.market_time).astimezone(calendar.tz)
                if last is None or local.date() > last:
                    o_price, o_time, o_kind = float(quote.price), local.isoformat(), "delayed quote"
            pending.append(
                {
                    "symbol": o.symbol,
                    "name": self._name(db, o.symbol),
                    "side": o.side,
                    "shares": o.shares,
                    "reason": o.reason,
                    "strategy": o.strategy,
                    "decided_on": o.decided_on,
                    "filler": o.filler,
                    "fills_at_local": open_time.isoformat() if open_time else None,
                    "price_now": _r(o_price),
                    "price_now_kind": o_kind,
                    "price_now_time_local": o_time,
                    "approx_value": _r(o.shares * o_price) if o_price else None,
                }
            )
        invested_pct = held_value / equity * 100.0 if equity else 0.0
        cash_pct = state.cash / equity * 100.0 if equity else 0.0
        a = cfg.allocation
        # The index fund holding idle cash is outside the holdings and size rules.
        positions = [row for row in holdings if not row["park"]]
        parked = sum(row["value"] or 0.0 for row in holdings if row["park"])
        weights = [row["weight_pct"] or 0.0 for row in positions]
        started = account.last_session is not None and bool(days)
        deployed = bool(days) and days[-1].date > inception
        base["account"] = {
            "key": cfg.account_key,
            "inception_session": inception.isoformat(),
            "last_session": last.isoformat() if last else None,
            "start_capital": cfg.start_capital,
            "value": _r(equity),
            "cash": _r(state.cash),
            "cash_pct": _r(cash_pct),
            "holdings_value": _r(held_value),
            "invested_pct": _r(invested_pct),
            "total_pnl": _r(equity - cfg.start_capital),
            "total_pnl_pct": _r((equity / cfg.start_capital - 1) * 100.0),
            "realized_pnl": _r(state.realized_pnl),
            "unrealized_pnl": _r(sum(h["unrealized_pnl"] or 0 for h in holdings)),
            "dividends": _r(state.dividends),
            "today_pnl": _r(equity - last_close_equity) if live_newer else None,
            "today_note": (
                "since the last processed close, at delayed prices"
                if live_newer
                else "no price newer than the last processed close yet"
            ),
            "expected_now": _r(expected_now),
            "vs_target": _r(equity - expected_now),
            "weeks_elapsed": _r((today_local - inception).days / 7.0, 1),
            "peak_value": _r(max(state.peak_equity, equity)),
            "drawdown_pct": _r(
                (1 - equity / max(state.peak_equity, equity)) * 100.0 if equity else None
            ),
            "valued_with": "delayed quotes" if live_newer else "last processed close",
            "updated_at_utc": iso_utc(account.updated_at),
            "close_value": _r(state.cash + close_value),
        }
        directive = state.directive or {}
        base["strategy"] = {
            "key": state.strategy,
            "name": names.get(state.strategy or "", state.strategy),
            "rule": rules.get(state.strategy or ""),
            "since": state.strategy_since,
            "reason": state.strategy_reason,
            "reviewed": (
                "Approved strategies are re-checked by the risk desk at every close."
                if self.cfg.strategy.mode == "multi"
                else "Re-chosen at the first session of each week."
            ),
            "mode": self.cfg.strategy.mode,
            "approved": [
                {
                    "key": key,
                    "name": names.get(key, key),
                    "stage": (state.strategy_stage or {}).get(key),
                }
                for key in state.approved_keys or []
            ],
            "risk_level": state.risk_level,
            "risk_reasons": state.risk_reasons,
            "risk_desk": directive or None,
            "regime": market.regimes["regime"].iloc[-1] if not market.regimes.empty else None,
        }
        base["by_strategy"] = self._by_strategy(state, holdings, names)
        base["compliance"] = [
            {
                "rule": f"{a.min_positions} to {a.max_positions} holdings",
                "value": f"{len(positions)} held"
                + (f", {len(pending)} orders for the next open" if pending else "")
                + (" (the index fund holding idle cash is not counted)" if parked else ""),
                "ok": a.min_positions <= len(positions) <= a.max_positions,
            },
            {
                "rule": f"Each new position {a.min_weight_pct:g}% to {a.max_weight_pct:g}% "
                "of the account when bought",
                "value": (
                    "entry weights " + ", ".join(f"{h['entry_weight_pct']:.1f}%" for h in positions)
                    if positions
                    else "no holdings"
                ),
                "ok": all(
                    a.min_weight_pct - 0.5 <= (h["entry_weight_pct"] or 0) <= a.max_weight_pct + 0.5
                    for h in positions
                ),
            },
            {
                "rule": f"No holding above {a.max_weight_pct:g}% now (trimmed at the next open)",
                "value": f"largest {max(weights):.1f}%" if weights else "no holdings",
                "ok": all(w <= a.trim_above_pct + 0.5 for w in weights),
            },
            {
                "rule": f"Free cash at most {a.max_cash_pct:g}%",
                "value": f"{cash_pct:.1f}% cash"
                + (
                    f", {parked / equity * 100.0:.1f}% in the index fund"
                    if parked and equity
                    else ""
                ),
                "ok": cash_pct <= a.max_cash_pct + 0.5,
            },
        ]
        if directive and not directive.get("fillins_allowed", True):
            for index in (0, 3):  # the holdings minimum and the cash limit
                item = base["compliance"][index]
                item["ok"] = None
                item["value"] += " (suspended by the risk desk: fill-ins blocked)"
        if not deployed:
            for item in base["compliance"]:
                item["ok"] = None  # nothing is held until the first orders fill
        base["compliance_note"] = (
            "Rules are applied by each close's decisions. Between a close and the next open, "
            "and after a stop or target exit during a session, cash can sit above the limit "
            "until the next open. A holding that falls below "
            f"{a.min_weight_pct:g}% is not topped up: buying more of a falling stock is "
            "averaging down, which the project's rules forbid."
            + ("" if deployed else " The account has not had its first fills yet.")
        )
        base["holdings"] = holdings
        base["pending_orders"] = pending
        base["series"] = series
        base["weekly"] = self._weekly(
            [(d.date, d.equity) for d in days], inception, cfg.start_capital
        )
        base["fills"] = [
            {
                "date": f.date.isoformat(),
                "symbol": f.symbol,
                "side": f.side,
                "shares": f.shares,
                "price": _r(f.price),
                "value": _r(f.value),
                "costs": _r(f.costs),
                "realized_pnl": _r(f.realized_pnl),
                "reason": f.reason,
                "strategy": names.get(f.strategy, f.strategy),
            }
            for f in fills
        ]
        base["decisions"] = [
            {
                "date": d.date.isoformat(),
                "kind": d.kind,
                "title": d.title,
                "detail": d.detail,
                "ai_review": d.ai_review,
                "ai_model": d.ai_model,
                "ai_error": d.ai_error,
            }
            for d in decisions
        ]
        base["ai_review_status"] = (
            "off in config/paper.yaml"
            if not cfg.ai_review.enabled
            else ("available" if self._reviewer is not None else "unavailable: no OpenRouter key")
        )
        base["started"] = started
        return base

    def _name(self, db: Session, symbol: str) -> str | None:
        profile = self._research._analysis.profile(db, symbol)  # noqa: SLF001
        return profile.get("name") if profile else None

    def _rules_json(self, p: engine_mod.EngineParams) -> dict[str, Any]:
        cfg = self.cfg
        return {
            "start_capital": cfg.start_capital,
            "target_per_week": cfg.target.per_week,
            "target_per_year_pct": _r(cfg.target.per_week * 52 / cfg.start_capital * 100.0, 1),
            "min_positions": p.min_positions,
            "max_positions": p.max_positions,
            "min_weight_pct": p.min_weight_pct,
            "max_weight_pct": p.max_weight_pct,
            "max_cash_pct": p.max_cash_pct,
            "max_sector_pct": p.max_sector_pct,
            "stop": f"{p.stop_atr_multiple:g} x ATR 14 below the entry",
            "target": f"{p.target_r_multiple:g} x the stop distance above the entry",
            "time_limit_sessions": p.max_holding_sessions,
            "sizing": (
                f"sized so a stop-out costs about {p.risk_per_position_pct:g}% of the account, "
                f"kept between {p.min_weight_pct:g}% and {p.max_weight_pct:g}%; "
                f"{p.min_weight_pct:g}% when defensive"
            ),
            "defensive_when": (
                f"regime is {' or '.join(p.defensive_regimes)}, or the account is "
                f"{p.defensive_drawdown_pct:g}% or more below its highest close of the last "
                f"{p.drawdown_window_sessions} sessions"
            ),
            "costs_bps_per_side": p.cost_bps_per_side,
            "slippage_bps": p.slippage_bps,
            "idle_cash": (
                f"Idle cash is held in {p.park_symbol} (Nifty 50 index fund), keeping "
                f"{p.park_keep_cash_pct:g}% in cash; sold only as far as strategy buys need "
                f"the cash; rebalanced when the gap reaches {p.park_min_trade_pct:g}% of the "
                "account. No stop, target or time limit."
                if p.park_symbol
                else None
            ),
        }

    # -- BACKTEST preview ----------------------------------------------------------------

    def preview(self, db: Session, now: dt.datetime) -> dict[str, Any] | None:
        """The same rules replayed over about the last year from a fresh account."""
        market = self._market(db, now)
        if market is None or market.last_completed is None or not market.symbols:
            return None
        key = (id(market), market.last_completed)
        if key == self._preview_key and self._preview is not None:
            return self._preview
        all_dates = sorted(
            {
                d
                for item in market.symbols.values()
                for d in item.data.frame.index
                if d <= market.last_completed
            }
        )
        dates = all_dates[-self.cfg.backtest_preview_sessions :]
        if len(dates) < 20:
            return None
        result_json = self.replay_summary(db, market, dates)
        self._preview_key, self._preview = key, result_json
        return result_json

    def replay_summary(
        self, db: Session, market: MarketResearch, dates: list[dt.date]
    ) -> dict[str, Any]:
        """The account's rules replayed from a fresh account over `dates` (BACKTEST)."""
        params = self._params()
        state = engine_mod.new_state(params)
        build = self._session_inputs(db, market, dates, None)
        engine = engine_mod.Engine(params)
        fills: list[engine_mod.Fill] = []
        points: list[engine_mod.DayPoint] = []
        decisions: list[engine_mod.Decision] = []
        switches = 0
        for day in dates:
            result = engine.step(state, build(day, state.strategy))
            fills.extend(result.fills)
            decisions.extend(result.decisions)
            switches += sum(1 for d in result.decisions if d.kind == "strategy")
            if result.point:
                points.append(result.point)
        inception = dates[0]
        series = [
            {
                "date": p.date,
                "equity": _r(p.equity),
                "expected": _r(self._expected(inception, dt.date.fromisoformat(p.date))),
            }
            for p in points
        ]
        weekly = self._weekly(
            [(dt.date.fromisoformat(p.date), p.equity) for p in points],
            inception,
            self.cfg.start_capital,
        )
        full_weeks = [w for w in weekly if not w["partial"]]
        peak, worst = self.cfg.start_capital, 0.0
        for p in points:
            peak = max(peak, p.equity)
            worst = max(worst, (1 - p.equity / peak) * 100.0)
        final = points[-1].equity if points else self.cfg.start_capital
        bench = market.benchmark.adjusted["close"] if not market.benchmark.empty else None
        bench_return = None
        if bench is not None:
            window = bench[(bench.index >= dates[0]) & (bench.index <= dates[-1])]
            if len(window) > 1:
                bench_return = (_f(window.iloc[-1]) / _f(window.iloc[0]) - 1.0) * 100.0
        sells = [f for f in fills if f.side == "sell" and f.realized_pnl is not None]
        result_json = {
            "label": BACKTEST,
            "from": dates[0].isoformat(),
            "to": dates[-1].isoformat(),
            "sessions": len(dates),
            "final_value": _r(final),
            "total_pnl": _r(final - self.cfg.start_capital),
            "expected_at_end": _r(self._expected(inception, dates[-1])),
            "average_week_pnl": _r(
                statistics.fmean(w["pnl"] for w in full_weeks) if full_weeks else None
            ),
            "weeks": len(full_weeks),
            "weeks_at_or_above_target": sum(
                1 for w in full_weeks if (w["pnl"] or 0) >= w["target"]
            ),
            "max_drawdown_pct": _r(worst),
            "total_return_pct": _r((final / self.cfg.start_capital - 1.0) * 100.0),
            "benchmark": market.config.relative_strength_benchmark,
            "benchmark_return_pct": _r(bench_return),
            "sells": len(sells),
            "winning_sells": sum(1 for f in sells if (f.realized_pnl or 0) > 0),
            "strategy_switches": switches,
            "average_invested_pct": _r(
                statistics.fmean(p.invested_pct for p in points[5:]) if len(points) > 5 else None
            ),
            "series": series,
            "risk_desk_changes": sum(1 for d in decisions if d.title.startswith("Risk desk")),
            "note": (
                "BACKTEST: the same rules, strategy choice, risk cuts and risk-desk directives "
                "replayed from a fresh "
                f"{self.cfg.start_capital:,.0f} {market.config.currency} account over the "
                "sessions shown. Past results on past data; they do not predict the paper "
                "account's results. Survivorship bias: the stock list is today's large "
                "companies. The strategy choice uses only trades closed before each date."
            ),
        }
        return result_json


def openrouter_reviewer(max_models: int = 2) -> Reviewer | None:
    """A reviewer backed by free OpenRouter models, or None when no key is available."""
    from app.council.clients import OpenRouterParticipant, load_api_key
    from app.council.config import load_council_config

    try:
        council = load_council_config()
    except Exception:  # missing or invalid council config: reviews are simply off
        return None
    settings = council.openrouter
    key = load_api_key(settings) if settings.enabled else None
    if not key:
        return None
    models = [m for m in settings.preferred_models if m not in settings.benched]

    def review(prompt: str) -> tuple[str | None, str | None, str | None]:
        error = None
        for model in models[:max_models]:
            reply = OpenRouterParticipant(
                model, settings.model_copy(update={"max_retries": 1}), key
            ).ask(prompt)
            if reply.text:
                return reply.text.strip(), model, None
            error = reply.error
        return None, None, error

    return review
