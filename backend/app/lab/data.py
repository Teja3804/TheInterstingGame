"""Builds the lab's universe from the project database (same frames the screens use)."""

from __future__ import annotations

import datetime as dt
import json
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.api.deps import get_research
from app.config import get_settings
from app.core.paper import EngineParams, SessionInput
from app.db import get_session_factory, init_db
from app.lab.config import DeskConfig
from app.lab.desk import auto_applicable, breakdown, facts, run_variants
from app.lab.evaluate import Universe
from app.services.calendars import utc_now
from app.services.paper import PaperService
from app.services.research import feature_frames


def load_universe(market: str, wide: bool = False) -> Universe:
    """The lab's universe: the watchlist, plus the research-only stocks when `wide`."""
    settings, research = get_settings(), get_research()
    if market not in settings.markets:
        raise ValueError(f"unknown market {market}")
    init_db()
    with get_session_factory()() as db:
        built = research.build(db, utc_now())[market]
        if wide:
            research.add_research_symbols(db, built)
    if not built.symbols:
        raise RuntimeError(f"no stored price data for market {market}")
    limits = settings.risk.limits
    thresholds = settings.scoring.thresholds
    regime = None if built.regimes.empty else built.regimes["regime"]
    return Universe(
        market=market,
        frames=feature_frames(built, wide=wide),
        regime=regime,
        execution=research._execution(market),
        risk_pct=limits.risk_per_trade_pct,
        slots=math.floor(limits.max_open_risk_pct / limits.risk_per_trade_pct),
        buy=thresholds.buy_candidate,
        exit_below=thresholds.exit_below,
    )


@dataclass
class DeskContext:
    """Everything needed to replay the paper rules for the desk review (one database read)."""

    desk: DeskConfig
    base: EngineParams
    windows: list[list[dt.date]]
    build: Callable[[dt.date, str | None], SessionInput]
    benchmark_returns: list[float | None]
    account: dict[str, Any]

    def replay_variants(
        self,
        variants: Sequence[tuple[str, str, Mapping[str, Any]]],
        current_results: Sequence[Mapping[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        return run_variants(
            self.desk,
            self.base,
            self.windows,
            self.build,
            PaperService.replay,
            variants,
            current_results,
        )


def load_desk(desk: DeskConfig) -> tuple[DeskContext, dict[str, Any]]:
    """Replays the configured variants and returns the context plus the desk record."""
    settings, research = get_settings(), get_research()
    service = PaperService(settings, research)
    init_db()
    with get_session_factory()() as db:
        now = utc_now()
        market = service.market(db, now)
        if market is None:
            raise RuntimeError("no stored data for the paper account's market")
        dates = service.completed_dates(market)
        size, count = desk.window_sessions, desk.windows
        count = min(count, len(dates) // size)
        if count < 1:
            raise RuntimeError("not enough history for one desk window")
        windows = [dates[len(dates) - size * (k + 1) : len(dates) - size * k] for k in range(count)]
        build = service.session_builder(db, market, dates[-size * count :])
        payload = service.payload(db, now)
        bench = market.benchmark.adjusted["close"] if not market.benchmark.empty else None
    returns: list[float | None] = []
    for w in windows:
        if bench is None:
            returns.append(None)
            continue
        part = bench[(bench.index >= w[0]) & (bench.index <= w[-1])]
        returns.append(
            round((float(part.iloc[-1]) / float(part.iloc[0]) - 1) * 100.0, 1)
            if len(part) > 1
            else None
        )
    keep = ("account", "strategy", "holdings", "pending_orders")
    account = {k: payload.get(k) for k in keep}
    context = DeskContext(desk, service.params(), windows, build, returns, account)

    variants = [(f"V{i}", v.name, v.knobs) for i, v in enumerate(desk.variants)]
    replayed = context.replay_variants(variants)
    fills, _, _ = PaperService.replay(context.base, windows[0], build)
    record: dict[str, Any] = {
        "as_of": windows[0][-1].isoformat(),
        "windows": [
            {"from": w[0].isoformat(), "to": w[-1].isoformat(), "benchmark_return_pct": r}
            for w, r in zip(windows, returns, strict=True)
        ],
        "account": _jsonable(account),
        "breakdown": breakdown(fills),
        "variants": replayed,
    }
    for entry in replayed:
        entry["auto_applicable"] = auto_applicable(entry, replayed[0], desk)
    record["facts"] = facts(record)
    return context, record


def _jsonable(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))
