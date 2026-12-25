"""Loads the watched and researched stocks once per run and prepares what the paper accounts and the
strategy lab read: adjusted prices, the score, rejections, the index's state and past trades.

All maths lives in app.core. Every performance number built on this is a BACKTEST.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from app.config import MarketConfig, Settings
from app.core import regime, scoring, strategies
from app.core.backtest import Execution, Trade, simulate
from app.core.features import add_features
from app.services.analysis import AnalysisService, SymbolData
from app.services.calendars import MarketCalendar


@dataclass
class SymbolResearch:
    data: SymbolData
    sector: str | None
    sector_reference: str | None
    sector_available: bool
    frame: pd.DataFrame  # adjusted OHLC + atr + score + rejected, indexed by date
    scores: pd.DataFrame
    rejections: pd.DataFrame


@dataclass
class MarketResearch:
    code: str
    config: MarketConfig
    calendar: MarketCalendar
    last_completed: dt.date | None
    benchmark: SymbolData
    regimes: pd.DataFrame  # empty when the benchmark has no data
    symbols: dict[str, SymbolResearch] = field(default_factory=dict)
    trades: dict[str, list[Trade]] = field(default_factory=dict)  # strategy key -> trades
    # Research-only stocks, loaded on demand (ResearchService.add_research_symbols).
    wide: dict[str, SymbolResearch] = field(default_factory=dict)


class ResearchService:
    def __init__(self, settings: Settings, analysis: AnalysisService) -> None:
        self._settings = settings
        self._analysis = analysis
        self._cache_key: tuple[Any, ...] | None = None
        self._cache: dict[str, MarketResearch] = {}

    # -- construction ------------------------------------------------------------------

    def _score_params(self) -> scoring.ScoreParams:
        c = self._settings.scoring.components
        plan = self._settings.risk.plan
        sr = self._settings.indicators.support_resistance
        return scoring.ScoreParams(
            weights=self._settings.scoring.weights,
            slope_sessions=int(c["trend"]["slope_sessions"]),
            rs_sessions=int(c["relative_strength"]["sessions"]),
            rs_floor_pct=float(c["relative_strength"]["floor_pct"]),
            rs_cap_pct=float(c["relative_strength"]["cap_pct"]),
            momentum_return_sessions=int(c["momentum"]["return_sessions"]),
            rsi_best=(float(c["momentum"]["rsi_best"][0]), float(c["momentum"]["rsi_best"][1])),
            rsi_ok=(float(c["momentum"]["rsi_ok"][0]), float(c["momentum"]["rsi_ok"][1])),
            volume_average_sessions=int(c["volume"]["average_sessions"]),
            volume_floor=float(c["volume"]["floor"]),
            volume_cap=float(c["volume"]["cap"]),
            sector_sessions=int(c["sector"]["sessions"]),
            sector_floor_pct=float(c["sector"]["floor_pct"]),
            sector_cap_pct=float(c["sector"]["cap_pct"]),
            rr_floor=float(c["reward_risk"]["floor"]),
            rr_cap=float(c["reward_risk"]["cap"]),
            stop_atr_multiple=plan.stop_atr_multiple,
            target_r_multiple=plan.target_r_multiple,
            pivot_window=sr.pivot_window,
            pivot_lookback=sr.lookback_sessions,
        )

    def _execution(self, market: str) -> Execution:
        plan, cost = self._settings.risk.plan, self._settings.risk.costs[market]
        return Execution(
            stop_atr_multiple=plan.stop_atr_multiple,
            target_r_multiple=plan.target_r_multiple,
            max_holding_sessions=plan.max_holding_sessions,
            slippage_bps=cost.slippage_bps,
            cost_bps_per_side=cost.cost_bps_per_side,
        )

    def _catalogue(self) -> list[strategies.StrategySpec]:
        t = self._settings.scoring.thresholds
        return strategies.catalogue(t.buy_candidate, t.exit_below)

    def _symbol(
        self,
        db: Session,
        code: str,
        symbol: str,
        benchmark: SymbolData,
        references: dict[str, SymbolData],
        params: scoring.ScoreParams,
    ) -> SymbolResearch | None:
        """One stock's adjusted frame with ATR, score and rejections (None without data)."""
        market = self._settings.markets[code]
        data = self._analysis.load(db, symbol, code)
        if data.empty:
            return None
        profile = self._analysis.profile(db, symbol)
        sector = profile["sector"] if profile else None
        reference = market.sector_references.get(sector) if sector else None
        sector_close = None
        if reference:
            if reference not in references:
                references[reference] = self._analysis.load(db, reference, code)
            ref = references[reference]
            # A reference needs enough history to be usable at all.
            if not ref.empty and len(ref.frame) > params.sector_sessions + 1:
                sector_close = ref.adjusted["close"]
        bench_close = None if benchmark.empty else benchmark.adjusted["close"]
        scores = scoring.score_frame(
            data.adjusted, data.frame["volume"], bench_close, sector_close, params
        )
        rejections = scoring.rejection_frame(
            data.adjusted,
            data.frame["close"],
            data.frame["volume"],
            scores["input_atr_pct"],
            self._settings.scoring.rejections.min_sessions,
            self._settings.scoring.rejections.min_avg_traded_value[code],
            self._settings.scoring.rejections.max_atr_pct,
        )
        frame = data.adjusted.copy()
        frame["atr"] = scores["input_atr"]
        frame["score"] = scores["score"]
        frame["rejected"] = rejections["rejected"]
        return SymbolResearch(
            data, sector, reference, sector_close is not None, frame, scores, rejections
        )

    def add_research_symbols(self, db: Session, market: MarketResearch) -> MarketResearch:
        """Loads the market's research-only stocks (watchlists.yaml `research_symbols`) into
        `market.wide`, once per built market. They are tested by the strategy lab and used for
        cross-sectional ranks."""
        wanted = [s for s in market.config.research_symbols if s not in market.symbols]
        if market.wide or not wanted:
            return market
        params = self._score_params()
        references: dict[str, SymbolData] = {}
        for symbol in wanted:
            item = self._symbol(db, market.code, symbol, market.benchmark, references, params)
            if item is not None:
                market.wide[symbol] = item
        return market

    def build(self, db: Session, now: dt.datetime) -> dict[str, MarketResearch]:
        """Everything the accounts and the lab need, cached until new data is stored or a session ends."""
        ranges = self._analysis.stored_ranges(db)
        statuses = self._analysis.fetch_status(db)
        stamp = max(
            (s.last_success_at for s in statuses.values() if s.last_success_at), default=None
        )
        calendars = {code: self._analysis.calendar(code) for code in self._settings.markets}
        completed = {code: cal.last_completed_session(now) for code, cal in calendars.items()}
        key = (stamp, tuple(sorted(completed.items(), key=str)), len(ranges))
        if key == self._cache_key:
            return self._cache

        params = self._score_params()
        result: dict[str, MarketResearch] = {}
        for code, market in self._settings.markets.items():
            benchmark = self._analysis.load(db, market.relative_strength_benchmark, code)
            ind_cfg, reg_cfg = self._settings.indicators, self._settings.scoring.regime
            regimes = (
                pd.DataFrame()
                if benchmark.empty
                else regime.regime_frame(
                    benchmark.adjusted["close"],
                    ind_cfg.volatility_window,
                    ind_cfg.trading_days_per_year,
                    reg_cfg.high_volatility_percentile,
                    reg_cfg.volatility_lookback_sessions,
                )
            )
            research = MarketResearch(
                code, market, calendars[code], completed[code], benchmark, regimes
            )
            references: dict[str, SymbolData] = {}
            for symbol in market.symbols:
                item = self._symbol(db, code, symbol, benchmark, references, params)
                if item is not None:
                    research.symbols[symbol] = item

            execution = self._execution(code)
            for spec in self._catalogue():
                trades: list[Trade] = []
                for symbol, item in research.symbols.items():
                    entries, exits = spec.build(item.frame)
                    trades.extend(simulate(symbol, item.frame, entries, exits, execution))
                research.trades[spec.key] = trades
            result[code] = research

        self._cache_key, self._cache = key, result
        return result


def feature_frames(
    market: MarketResearch, wide: bool = False, keep: Iterable[str] | None = None
) -> dict[str, pd.DataFrame]:
    """Each symbol's research frame plus raw volume and the cross-sectional features
    (app.core.features) that the strategy-lab families read. Same for lab and paper account.

    `wide` adds the research-only stocks in `market.wide`, so ranks are taken across all of
    them; `keep` then returns only those symbols (the paper account keeps its own list)."""
    items = {**market.symbols, **(market.wide if wide else {})}
    frames: dict[str, pd.DataFrame] = {}
    for symbol, item in items.items():
        frame = item.frame.copy()
        raw = item.data.frame
        if "volume" in raw:
            frame["volume"] = raw["volume"].reindex(frame.index)
        frames[symbol] = frame
    index_close = None if market.benchmark.adjusted.empty else market.benchmark.adjusted["close"]
    sectors = {symbol: item.sector for symbol, item in items.items()}
    out = add_features(frames, sectors, index_close)
    if keep is None:
        return out
    wanted = set(keep)
    return {symbol: frame for symbol, frame in out.items() if symbol in wanted}
