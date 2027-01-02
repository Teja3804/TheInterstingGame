"""HTTP routes only. Business logic lives in app.services and app.core."""

from __future__ import annotations

from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import (
    get_analysis,
    get_events,
    get_futures,
    get_ingestion,
    get_nifty_options,
    get_options,
    get_paper,
    get_quotes,
    get_riskdesk,
    get_settings_dep,
    get_traders,
    get_world,
)
from app.config import Settings
from app.core import freshness
from app.db import get_db
from app.services import events_page, options, together, world_page
from app.services.analysis import AnalysisService, iso_utc, series_to_json
from app.services.calendars import MarketClock, utc_now
from app.services.futures import FuturesService
from app.services.ingestion import IngestionService
from app.services.nifty_options import NiftyOptionsService
from app.services.paper import PaperService
from app.services.quotes import QuoteService
from app.services.riskdesk import RiskDeskService

router = APIRouter(prefix="/api")

SCHEDULER_NOTE = (
    "Scheduled monitoring is not active. Phase 1 has no scheduler: data changes only when "
    "a manual refresh is run."
)


def _scheduler() -> dict[str, Any]:
    return {"active": False, "last_successful_run_utc": None, "note": SCHEDULER_NOTE}


def _clock_json(clock: MarketClock) -> dict[str, Any]:
    return {
        "timezone": clock.timezone,
        "now_local": clock.now_local.isoformat(),
        "is_open": clock.is_open,
        "last_completed_session": (
            clock.last_completed_session.isoformat() if clock.last_completed_session else None
        ),
        "last_completed_close_utc": iso_utc(clock.last_completed_close_utc),
        "next_session": clock.next_session.isoformat() if clock.next_session else None,
        "calendar": clock.calendar_code,
        "calendar_valid_through": clock.calendar_valid_through.isoformat(),
        "calendar_warning": clock.calendar_warning,
    }


def _require_market(settings: Settings, symbol: str) -> str:
    market = settings.market_of(symbol)
    if market is None:
        raise HTTPException(404, f"{symbol} is not in config/watchlists.yaml")
    return market


@router.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "time_utc": iso_utc(utc_now()), "scheduler": _scheduler()}


@router.get("/sources/status")
def sources_status(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    analysis: AnalysisService = Depends(get_analysis),
) -> dict[str, Any]:
    now = utc_now()
    statuses = analysis.fetch_status(db)
    ranges = analysis.stored_ranges(db)
    issue_counts = analysis.issue_counts(db)

    markets: list[dict[str, Any]] = []
    symbols: list[dict[str, Any]] = []
    for code, market in settings.markets.items():
        clock = analysis.calendar(code).clock(now)
        counts = {
            freshness.FRESH: 0,
            freshness.STALE: 0,
            freshness.MISSING: 0,
            freshness.UNKNOWN: 0,
        }
        for symbol in market.every_symbol():
            stored = ranges.get(symbol)
            state = freshness.classify(stored[1] if stored else None, clock.last_completed_session)
            counts[state] += 1
            status = statuses.get(symbol)
            symbols.append(
                {
                    "symbol": symbol,
                    "market": code,
                    "is_benchmark": symbol in market.benchmarks,
                    "freshness": state,
                    "first_candle_date": stored[0].isoformat() if stored else None,
                    "latest_candle_date": stored[1].isoformat() if stored else None,
                    "stored_rows": stored[2] if stored else 0,
                    "last_attempt_utc": iso_utc(status.last_attempt_at) if status else None,
                    "last_success_utc": iso_utc(status.last_success_at) if status else None,
                    "last_error_utc": iso_utc(status.last_error_at) if status else None,
                    "last_error": status.last_error if status else None,
                    "last_outcome": status.last_outcome if status else None,
                    "last_rows_fetched": status.last_rows_fetched if status else None,
                    "quality_issue_count": issue_counts.get(symbol, 0),
                }
            )
        markets.append(
            {
                "code": code,
                "name": market.name,
                "currency": market.currency,
                "clock": _clock_json(clock),
                "freshness_counts": counts,
            }
        )

    successes = [s.last_success_at for s in statuses.values() if s.last_success_at]
    attempts = [s.last_attempt_at for s in statuses.values() if s.last_attempt_at]
    failing = [s.symbol for s in statuses.values() if s.last_outcome == "failed"]
    return {
        "generated_at_utc": iso_utc(now),
        "provider": {
            "name": settings.provider.name,
            "label": settings.provider.label,
            "data_kind": "delayed / end-of-day",
            "last_success_utc": iso_utc(max(successes)) if successes else None,
            "last_attempt_utc": iso_utc(max(attempts)) if attempts else None,
            "symbols_failing": sorted(failing),
        },
        "scheduler": _scheduler(),
        "markets": markets,
        "symbols": symbols,
    }


@router.get("/watchlists")
def watchlists(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    analysis: AnalysisService = Depends(get_analysis),
) -> dict[str, Any]:
    now = utc_now()
    out: list[dict[str, Any]] = []
    for code, market in settings.markets.items():
        calendar = analysis.calendar(code)
        clock = calendar.clock(now)
        benchmark_symbol = market.relative_strength_benchmark
        benchmark = analysis.load(db, benchmark_symbol, code)
        rows: list[dict[str, Any]] = []
        for symbol in [*market.symbols, *market.benchmarks]:
            data = benchmark if symbol == benchmark_symbol else analysis.load(db, symbol, code)
            versus = None if symbol == benchmark_symbol else benchmark_symbol
            values, reasons = analysis.snapshot(data, benchmark if versus else None, versus)
            profile = analysis.profile(db, symbol)
            row = analysis.provenance(data, calendar, clock.last_completed_session)
            row |= {
                "is_benchmark": symbol in market.benchmarks,
                "name": profile["name"] if profile else None,
                "relative_strength_benchmark": versus,
                "values": values,
                "unavailable": reasons,
            }
            if data.empty:
                row["unavailable_reason"] = "no data stored; run a manual refresh"
            rows.append(row)
        out.append(
            {
                "code": code,
                "name": market.name,
                "currency": market.currency,
                "timezone": market.timezone,
                "relative_strength_benchmark": benchmark_symbol,
                "relative_strength_window": settings.indicators.relative_strength_window,
                "clock": _clock_json(clock),
                "rows": rows,
            }
        )
    return {"generated_at_utc": iso_utc(now), "markets": out}


@router.get("/symbols/{symbol}/prices")
def prices(
    symbol: str,
    sessions: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    analysis: AnalysisService = Depends(get_analysis),
) -> dict[str, Any]:
    market = _require_market(settings, symbol)
    count = min(sessions or settings.api.default_price_sessions, settings.api.max_price_sessions)
    calendar = analysis.calendar(market)
    data = analysis.load(db, symbol, market)
    meta = analysis.provenance(data, calendar, calendar.last_completed_session(utc_now()))
    if data.empty:
        return meta | {"bars": [], "unavailable_reason": "no data stored; run a manual refresh"}
    frame = data.frame.tail(count)
    adjusted = data.adjusted.tail(count)
    fetched = [iso_utc(pd.Timestamp(v).to_pydatetime()) for v in frame["fetched_at"]]
    bars = [
        {
            "date": day.isoformat(),
            "open": float(frame["open"].iloc[i]),
            "high": float(frame["high"].iloc[i]),
            "low": float(frame["low"].iloc[i]),
            "close": float(frame["close"].iloc[i]),
            "adj_close": float(frame["adj_close"].iloc[i]),
            "adj_open": float(adjusted["open"].iloc[i]),
            "adj_high": float(adjusted["high"].iloc[i]),
            "adj_low": float(adjusted["low"].iloc[i]),
            "volume": float(frame["volume"].iloc[i]),
            "fetched_at_utc": fetched[i],
        }
        for i, day in enumerate(frame.index)
    ]
    return meta | {
        "price_note": (
            "close is split-adjusted as reported by the provider; adj_* are also "
            "dividend-adjusted and are what indicators use"
        ),
        "bars": bars,
    }


@router.get("/symbols/{symbol}/indicators")
def symbol_indicators(
    symbol: str,
    sessions: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    analysis: AnalysisService = Depends(get_analysis),
) -> dict[str, Any]:
    market = _require_market(settings, symbol)
    count = min(sessions or settings.api.default_price_sessions, settings.api.max_price_sessions)
    calendar = analysis.calendar(market)
    data = analysis.load(db, symbol, market)
    meta = analysis.provenance(data, calendar, calendar.last_completed_session(utc_now()))

    benchmark_symbol: str | None = settings.markets[market].relative_strength_benchmark
    if benchmark_symbol == symbol:
        benchmark_symbol = None
    benchmark = analysis.load(db, benchmark_symbol, market) if benchmark_symbol else None

    body: dict[str, Any] = meta | {
        "is_benchmark": settings.is_benchmark(symbol),
        "relative_strength_benchmark": benchmark_symbol,
        "parameters": settings.indicators.model_dump(),
        "profile": analysis.profile(db, symbol),
        "quality_issues": analysis.issues(db, symbol),
        "corporate_actions": analysis.actions(db, symbol),
    }
    if data.empty:
        return body | {
            "unavailable_reason": "no data stored; run a manual refresh",
            "snapshot": {},
            "unavailable": {},
            "series": {},
            "dates": [],
            "support": [],
            "resistance": [],
        }

    values, reasons = analysis.snapshot(data, benchmark, benchmark_symbol)
    series = analysis.indicator_series(data, benchmark)
    return body | {
        "snapshot": values,
        "unavailable": reasons,
        "dates": [d.isoformat() for d in data.frame.index[-count:]],
        "series": {name: series_to_json(column.tail(count)) for name, column in series.items()},
        **analysis.levels(data),
    }


@router.get("/quotes")
def latest_quotes(
    db: Session = Depends(get_db), quotes: QuoteService = Depends(get_quotes)
) -> dict[str, Any]:
    """Latest stored delayed price for every watchlist stock and benchmark."""
    return quotes.payload(db, utc_now())


class QuotesRequest(BaseModel):
    markets: list[str] | None = None


@router.post("/quotes/refresh")
def refresh_quotes(
    request: QuotesRequest | None = None,
    settings: Settings = Depends(get_settings_dep),
    quotes: QuoteService = Depends(get_quotes),
) -> dict[str, Any]:
    """Fetch the latest delayed price for every watchlist stock and benchmark now."""
    request = request or QuotesRequest()
    if request.markets:
        unknown = [m for m in request.markets if m not in settings.markets]
        if unknown:
            raise HTTPException(404, f"unknown markets: {', '.join(unknown)}")
    started = utc_now()
    run = quotes.refresh(request.markets)
    return {
        "started_utc": iso_utc(started),
        "finished_utc": iso_utc(utc_now()),
        "fetched": run.fetched,
        "failed": run.failed,
        "errors": run.errors,
        "warnings": run.warnings,
    }


class IngestRequest(BaseModel):
    symbols: list[str] | None = None
    force: bool = False


@router.post("/ingest")
def ingest(
    request: IngestRequest | None = None,
    settings: Settings = Depends(get_settings_dep),
    ingestion: IngestionService = Depends(get_ingestion),
) -> dict[str, Any]:
    """Manual refresh. Runs synchronously; there is no scheduler in Phase 1."""
    request = request or IngestRequest()
    if request.symbols:
        unknown = [s for s in request.symbols if settings.market_of(s) is None]
        if unknown:
            raise HTTPException(404, f"not in config/watchlists.yaml: {', '.join(unknown)}")
    started = utc_now()
    results = ingestion.ingest_all(symbols=request.symbols, force=request.force)
    return {
        "started_utc": iso_utc(started),
        "finished_utc": iso_utc(utc_now()),
        "source": settings.provider.name,
        "fetched": sum(r.outcome == "fetched" for r in results),
        "cached": sum(r.outcome == "cached" for r in results),
        "failed": sum(r.outcome == "failed" for r in results),
        "results": [
            {
                "symbol": r.symbol,
                "market": r.market,
                "outcome": r.outcome,
                "rows_stored": r.rows_stored,
                "full_refetch": r.full_refetch,
                "partial_candles_dropped": r.partial_candles_dropped,
                "error": r.error,
                "warning_count": len(r.warnings),
            }
            for r in results
        ],
    }


@router.get("/paper")
def paper_account(
    db: Session = Depends(get_db),
    paper: PaperService = Depends(get_paper),
    futures: FuturesService | None = Depends(get_futures),
) -> dict[str, Any]:
    """The PAPER account: the futures plan when it is on, otherwise the share account."""
    if futures is not None:
        return futures.payload(db, utc_now())
    return paper.payload(db, utc_now())


@router.post("/paper/update")
def paper_update(
    db: Session = Depends(get_db),
    paper: PaperService = Depends(get_paper),
    desk: RiskDeskService = Depends(get_riskdesk),
    futures: FuturesService | None = Depends(get_futures),
    world: FuturesService | None = Depends(get_world),
    marked: dict[str, FuturesService] = Depends(get_events),
    sellers: dict[str, options.OptionsService] = Depends(get_options),
    nifty: NiftyOptionsService | None = Depends(get_nifty_options),
) -> dict[str, Any]:
    """Move the paper account forward through every completed session not yet processed,
    then record the risk desk's alerts."""
    if futures is not None:
        report = futures.update(db, utc_now())
        report["risk_desk"] = futures.risk_update(db, utc_now())
        if world is not None:
            report["wrt_other"] = world.update(db, utc_now())
            report["wrt_other"]["risk_desk"] = world.risk_update(db, utc_now())
        for beside, account in marked.items():
            report[f"events_{beside}"] = account.update(db, utc_now())
            report[f"events_{beside}"]["risk_desk"] = account.risk_update(db, utc_now())
        report["options"] = {n: seller.update(db, utc_now()) for n, seller in sellers.items()}
        if nifty is not None:
            report["nifty_options"] = nifty.update(db, utc_now())
        return report
    report = paper.update(db, utc_now())
    report["risk_desk"] = desk.update(db, utc_now())
    return report


@router.get("/exits")
def exit_analysis(
    db: Session = Depends(get_db),
    futures: FuturesService | None = Depends(get_futures),
) -> dict[str, Any]:
    """The exit department: what stocks did after they were sold, against their replacements."""
    if futures is None:
        raise HTTPException(status_code=404, detail="the futures plan is off")
    return futures.exits_payload(db, utc_now())


@router.get("/world")
def other_markets(
    db: Session = Depends(get_db),
    futures: FuturesService | None = Depends(get_futures),
    world: FuturesService | None = Depends(get_world),
) -> dict[str, Any]:
    """The second PAPER account, whose ranking also reads other markets, next to the first."""
    if futures is None or world is None:
        raise HTTPException(status_code=404, detail="the second account is off")
    return world_page.page(futures, world, db, utc_now())


@router.get("/events")
def company_events(
    db: Session = Depends(get_db),
    futures: FuturesService | None = Depends(get_futures),
    world: FuturesService | None = Depends(get_world),
    marked: dict[str, FuturesService] = Depends(get_events),
) -> dict[str, Any]:
    """The two PAPER accounts that also read company results and block deals."""
    if futures is None or not marked:
        raise HTTPException(status_code=404, detail="the accounts with company events are off")
    return events_page.page(futures, world, marked, db, utc_now())


@router.get("/riskdesk")
def risk_desk(
    db: Session = Depends(get_db),
    desk: RiskDeskService = Depends(get_riskdesk),
    futures: FuturesService | None = Depends(get_futures),
    world: FuturesService | None = Depends(get_world),
) -> dict[str, Any]:
    """The risk desk: alerts and the account's state against its limits."""
    if futures is not None:
        first = futures.risk_payload(db, utc_now())
        if world is None:
            return first
        return world_page.joined_risk(first, world.risk_payload(db, utc_now()))
    return desk.payload(db, utc_now())


@router.get("/options")
def option_accounts(
    db: Session = Depends(get_db),
    sellers: dict[str, options.OptionsService] = Depends(get_options),
    nifty: NiftyOptionsService | None = Depends(get_nifty_options),
) -> dict[str, Any]:
    """The PAPER account on Nifty options, and the ones that sold options on ranked stocks."""
    if not sellers:
        raise HTTPException(status_code=404, detail="the option accounts are off")
    return options.page(sellers, db, utc_now(), nifty)


@router.get("/together")
def all_accounts(
    db: Session = Depends(get_db),
    traders: dict[str, FuturesService] = Depends(get_traders),
    sellers: dict[str, options.OptionsService] = Depends(get_options),
    nifty: NiftyOptionsService | None = Depends(get_nifty_options),
) -> dict[str, Any]:
    """Every PAPER account as if one person held them all."""
    if not traders:
        raise HTTPException(status_code=404, detail="the futures plan is off")
    return together.page(traders, sellers, db, utc_now(), nifty)
