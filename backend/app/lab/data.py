"""Builds the lab's universe from the project database (same frames the screens use)."""

from __future__ import annotations

import math

from app.api.deps import get_research
from app.config import get_settings
from app.db import get_session_factory, init_db
from app.lab.evaluate import Universe
from app.services.calendars import utc_now


def load_universe(market: str) -> Universe:
    settings, research = get_settings(), get_research()
    if market not in settings.markets:
        raise ValueError(f"unknown market {market}")
    init_db()
    with get_session_factory()() as db:
        built = research.build(db, utc_now())[market]
    if not built.symbols:
        raise RuntimeError(f"no stored price data for market {market}")
    limits = settings.risk.limits
    thresholds = settings.scoring.thresholds
    regime = None if built.regimes.empty else built.regimes["regime"]
    return Universe(
        market=market,
        frames={symbol: item.frame for symbol, item in built.symbols.items()},
        regime=regime,
        execution=research._execution(market),
        risk_pct=limits.risk_per_trade_pct,
        slots=math.floor(limits.max_open_risk_pct / limits.risk_per_trade_pct),
        buy=thresholds.buy_candidate,
        exit_below=thresholds.exit_below,
    )
