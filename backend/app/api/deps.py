"""Shared FastAPI dependencies. Tests override these to inject fakes."""

from __future__ import annotations

from functools import lru_cache

from app.config import Settings, get_settings
from app.db import get_session_factory
from app.providers.base import MarketDataProvider
from app.providers.nse_intraday import NseIntraday
from app.providers.nse_live import NseLive
from app.providers.yfinance_provider import YFinanceProvider
from app.services.analysis import AnalysisService
from app.services.futures import FuturesService
from app.services.ingestion import IngestionService
from app.services.nifty_options import NiftyOptionsService
from app.services.options import OptionsService
from app.services.paper import PaperService, openrouter_reviewer
from app.services.quotes import QuoteService, account_keys
from app.services.research import ResearchService
from app.services.riskdesk import RiskDeskService


def get_settings_dep() -> Settings:
    return get_settings()


@lru_cache(maxsize=1)
def get_provider() -> MarketDataProvider:
    """One provider instance per process so request pacing is shared across calls."""
    return YFinanceProvider(get_settings().provider)


def get_analysis() -> AnalysisService:
    settings = get_settings()
    return AnalysisService(settings, source=settings.provider.name)


def get_ingestion() -> IngestionService:
    return IngestionService(get_settings(), get_provider(), get_session_factory())


def get_quotes() -> QuoteService:
    return QuoteService(
        get_settings(), get_provider(), get_session_factory(), futures_source=NseLive()
    )


@lru_cache(maxsize=1)
def get_research() -> ResearchService:
    """One instance per process: it caches the backtests until new data is stored."""
    return ResearchService(get_settings(), get_analysis())


@lru_cache(maxsize=1)
def get_paper() -> PaperService:
    """The paper account. AI reviews are on only when an OpenRouter key is available."""
    settings = get_settings()
    reviewer = (
        openrouter_reviewer(settings.paper.ai_review.max_models_tried)
        if settings.paper.ai_review.enabled
        else None
    )
    return PaperService(settings, get_research(), reviewer)


@lru_cache(maxsize=1)
def get_riskdesk() -> RiskDeskService:
    """The risk desk. One instance per process: it caches its yearly replays."""
    return RiskDeskService(get_settings(), get_paper())


@lru_cache(maxsize=1)
def get_futures() -> FuturesService | None:
    """The futures plan, when config/futures.yaml enables it. It then replaces the share
    account on the site, in the risk desk and in the daily job."""
    settings = get_settings()
    if settings.futures is None or not settings.futures.enabled:
        return None
    if settings.futures.market not in settings.markets:
        return None
    return FuturesService(settings, get_research())


@lru_cache(maxsize=1)
def get_world() -> FuturesService | None:
    """The second PAPER account, whose ranking also reads other markets."""
    settings = get_settings()
    if get_futures() is None or settings.futures is None:
        return None
    if settings.futures.world is None or not settings.futures.world.enabled:
        return None
    return FuturesService(settings, get_research(), world=True)


@lru_cache(maxsize=1)
def get_events() -> dict[str, FuturesService]:
    """The PAPER accounts that also read company results and block deals, by the one each stands
    beside: "plain" and, when it is on, "world"."""
    settings = get_settings()
    if get_futures() is None or settings.futures is None:
        return {}
    if settings.futures.events is None or not settings.futures.events.enabled:
        return {}
    out = {"plain": FuturesService(settings, get_research(), events=True)}
    if get_world() is not None:
        out["world"] = FuturesService(settings, get_research(), world=True, events=True)
    return out


@lru_cache(maxsize=1)
def get_options() -> dict[str, OptionsService]:
    """The PAPER accounts that sell options, by the ranking each one follows."""
    settings, first = get_settings(), get_futures()
    if first is None:
        return {}
    marked = get_events()
    rankings = {
        "plain": first,
        "world": get_world(),
        "events": marked.get("plain"),
        "world-events": marked.get("world"),
    }
    return {
        name: OptionsService(settings, ranking, name)
        for name in account_keys(settings)
        if (ranking := rankings[name]) is not None
    }


@lru_cache(maxsize=1)
def get_nifty_options() -> NiftyOptionsService | None:
    """The PAPER account on Nifty options."""
    settings = get_settings()
    plan = settings.futures
    if get_futures() is None or plan is None or plan.options is None:
        return None
    if plan.nifty_options is None or not plan.nifty_options.enabled:
        return None
    return NiftyOptionsService(settings, NseIntraday())


@lru_cache(maxsize=1)
def get_traders() -> dict[str, FuturesService]:
    """Every futures account, by the ranking it follows."""
    first, second, marked = get_futures(), get_world(), get_events()
    found = {
        "plain": first,
        "world": second,
        "events": marked.get("plain"),
        "world-events": marked.get("world"),
    }
    return {name: service for name, service in found.items() if service is not None}
