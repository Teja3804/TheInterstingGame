"""Latest delayed prices: fetched through a provider, checked, stored and served."""

from __future__ import annotations

import datetime as dt
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.config import MarketConfig, Settings
from app.core import quotes as checks
from app.models import FuturesAccount, LatestQuote, LiveFuture, LiveOption, PriceBar, SessionRange
from app.providers.base import MarketDataProvider, ProviderError
from app.providers.nse import NseError
from app.providers.nse_live import FutureNow, OptionKey, OptionNow, Quoted
from app.services.calendars import MarketCalendar, as_utc, to_naive_utc, utc_now

logger = logging.getLogger(__name__)


def iso(moment: dt.datetime | None) -> str | None:
    return as_utc(moment).isoformat().replace("+00:00", "Z") if moment else None


def quote_symbols(market: MarketConfig) -> list[str]:
    """Watchlist stocks, then benchmarks: what the screens show a latest price for."""
    return list(dict.fromkeys([*market.symbols, *market.benchmarks]))


def same_option(a: OptionKey, b: OptionKey) -> bool:
    return a[0] == b[0] and a[2] == b[2] and abs(a[1] / b[1] - 1) < 0.002


def account_keys(settings: Settings) -> dict[str, str]:
    """Which option accounts are on: ranking -> key of the account."""
    plan = settings.futures
    if plan is None or not plan.enabled or plan.options is None or not plan.options.enabled:
        return {}
    world = plan.world is not None and plan.world.enabled
    events = plan.events is not None and plan.events.enabled
    on = {"plain": True, "world": world, "events": events, "world-events": world and events}
    first = plan.options.account_key
    return {k: first if k == "plain" else f"{first}-{k}" for k, wanted in on.items() if wanted}


class FuturesSource(Protocol):
    def session(self, symbol: str) -> tuple[dict[str, FutureNow], dict[OptionKey, OptionNow]]: ...
    def quoted(self, symbol: str, contract: str) -> dict[OptionKey, Quoted]: ...


@dataclass
class QuoteRun:
    fetched: int = 0
    failed: int = 0
    futures: int = 0  # stocks whose futures price came from NSE
    options: int = 0  # options of our accounts whose price came from NSE
    futures_error: str | None = None
    errors: dict[str, str] = field(default_factory=dict)
    warnings: dict[str, list[str]] = field(default_factory=dict)


class QuoteService:
    def __init__(
        self,
        settings: Settings,
        provider: MarketDataProvider,
        session_factory: sessionmaker[Session],
        now: Callable[[], dt.datetime] = utc_now,
        futures_source: FuturesSource | None = None,
    ) -> None:
        self._futures_source = futures_source
        self._settings = settings
        self._provider = provider
        self._session_factory = session_factory
        self._now = now

    def _calendar(self, code: str) -> MarketCalendar:
        return MarketCalendar(code, self._settings.markets[code], self._settings.sessions)

    # -- refresh -----------------------------------------------------------------------

    def refresh(self, markets: list[str] | None = None) -> QuoteRun:
        run = QuoteRun()
        for code, market in self._settings.markets.items():
            if markets is not None and code not in markets:
                continue
            calendar = self._calendar(code)
            for symbol in list(dict.fromkeys([*quote_symbols(market), *self._traded(code)])):
                with self._session_factory() as db:
                    error, warnings = self._refresh_one(db, code, market, calendar, symbol)
                    db.commit()
                if error is None:
                    run.fetched += 1
                    if warnings:
                        run.warnings[symbol] = warnings
                else:
                    run.failed += 1
                    run.errors[symbol] = error
            self._refresh_futures(code, calendar, run)
        return run

    def _refresh_futures(self, code: str, calendar: MarketCalendar, run: QuoteRun) -> None:
        """NSE's own futures prices for the stocks held or ordered. Never stops an update: without
        them the page uses the share price and the stock's usual gap."""
        plan, source, now = self._settings.futures, self._futures_source, as_utc(self._now())
        if plan is None or source is None or not plan.live.from_nse:
            return
        today = now.astimezone(calendar.tz).date()
        if today not in calendar.sessions_between(today, today):
            return
        late = dt.timedelta(minutes=plan.live.after_close_minutes)
        if not calendar.session_open_utc(today) <= now <= calendar.session_close_utc(today) + late:
            return
        failures, ours = 0, self._options(code)
        for symbol in dict.fromkeys([*self._traded(code, sold=False), *ours]):
            try:
                found, options = source.session(symbol)
            except NseError as exc:
                failures, run.futures_error = failures + 1, str(exc)
                logger.warning("live futures price failed for %s: %s", symbol, exc)
                if failures >= plan.live.give_up_after:
                    break
                continue
            failures = 0
            near = {
                contract: seen
                for contract, seen in found.items()
                if abs(seen.price / seen.share - 1) <= plan.live.max_gap_pct / 100
            }
            if not near:
                continue
            with self._session_factory() as db:
                for contract, seen in near.items():
                    db.merge(
                        LiveFuture(
                            symbol=symbol,
                            contract=contract,
                            date=today,
                            **seen._asdict(),
                            fetched_at=to_naive_utc(now),
                        )
                    )
                db.commit()
            run.futures += 1
            if symbol in ours:
                run.options += self._keep_options(source, symbol, ours[symbol], options, today)

    def _options(self, code: str) -> dict[str, set[OptionKey]]:
        """The options our accounts hold or have ordered, by stock."""
        out: dict[str, set[OptionKey]] = {}
        if self._settings.futures is None or self._settings.futures.market != code:
            return out
        with self._session_factory() as db:
            keys = account_keys(self._settings).values()
            for account in db.scalars(select(FuturesAccount).where(FuturesAccount.key.in_(keys))):
                state = json.loads(account.state_json)
                for x in [*state["positions"].values(), *state["pending"]]:
                    key = (x["expiry"], float(x["strike"]), x["kind"])
                    out.setdefault(x["symbol"], set()).add(key)
        return out

    def _keep_options(
        self,
        source: FuturesSource,
        symbol: str,
        wanted: set[OptionKey],
        traded: dict[OptionKey, OptionNow],
        today: dt.date,
    ) -> int:
        quoted: dict[OptionKey, Quoted] = {}
        for contract in sorted({c for c, _, _ in wanted}):
            try:
                quoted |= source.quoted(symbol, contract)
            except NseError as exc:  # prices without buyers and sellers are still prices
                logger.warning("live option quotes failed for %s: %s", symbol, exc)
        kept = 0
        with self._session_factory() as db:
            for key in wanted:
                near = next((k for k in {*traded, *quoted} if same_option(k, key)), None)
                if near is None:
                    continue
                now, best = traded.get(near), quoted.get(near)
                if now is None:
                    assert best is not None
                    now = OptionNow(best.price, 0.0, 0.0, 0.0, best.volume)
                db.merge(
                    LiveOption(
                        symbol=symbol,
                        contract=key[0],
                        strike=key[1],
                        kind=key[2],
                        date=today,
                        **now._asdict(),
                        bid=best.bid if best else None,
                        ask=best.ask if best else None,
                        fetched_at=to_naive_utc(as_utc(self._now())),
                    )
                )
                kept += 1
            db.commit()
        return kept

    def _traded(self, code: str, sold: bool = True) -> list[str]:
        """Stocks any futures PAPER account holds, is about to open, or (`sold`) sold recently."""
        plan = self._settings.futures
        if plan is None or not plan.enabled or plan.market != code:
            return []
        keys = [plan.account_key]
        if plan.world:
            keys.append(plan.world.account_key)
        if plan.events:
            keys += [plan.events.account_key, plan.events.world_account_key]
        out: list[str] = []
        with self._session_factory() as db:
            for key in keys:
                account = db.scalar(select(FuturesAccount).where(FuturesAccount.key == key))
                if account is None:
                    continue
                state = json.loads(account.state_json)
                fills = json.loads(account.history_json).get("fills", [])
                gone = dict.fromkeys(f["symbol"] for f in reversed(fills) if f["action"] == "close")
                out += [
                    *state.get("positions", {}),
                    *(o["symbol"] for o in state.get("pending", [])),
                    *(list(gone)[: plan.exits.live_stocks] if sold else []),
                ]
        return out

    def _row(self, db: Session, code: str, symbol: str) -> LatestQuote:
        row = db.scalar(
            select(LatestQuote).where(
                LatestQuote.symbol == symbol, LatestQuote.source == self._provider.name
            )
        )
        if row is None:
            row = LatestQuote(symbol=symbol, market=code, source=self._provider.name)
            db.add(row)
        return row

    def _stored_close(self, db: Session, symbol: str, session: dt.date) -> float | None:
        return db.scalar(
            select(PriceBar.close).where(
                PriceBar.symbol == symbol,
                PriceBar.source == self._provider.name,
                PriceBar.date == session,
            )
        )

    def _refresh_one(
        self,
        db: Session,
        code: str,
        market: MarketConfig,
        calendar: MarketCalendar,
        symbol: str,
    ) -> tuple[str | None, list[str]]:
        now = self._now()
        row = self._row(db, code, symbol)
        try:
            raw = self._provider.fetch_quote(symbol)
        except ProviderError as exc:
            message = str(exc)
        except Exception as exc:  # never let one symbol stop the run
            message = f"{type(exc).__name__}: {exc}"
        else:
            session = raw.market_time.astimezone(calendar.tz).date()
            reference = checks.previous_close(raw.daily_closes, session)
            result = checks.check_quote(
                price=raw.price,
                market_time_utc=as_utc(raw.market_time),
                currency=raw.currency,
                expected_currency=market.currency,
                reference_close=reference,
                stored_close_same_session=self._stored_close(db, symbol, session),
                now_utc=as_utc(now),
                max_future_seconds=self._settings.quotes.max_future_seconds,
                suspicious_move_pct=self._settings.data_quality.suspicious_move_pct,
                close_match_tolerance_pct=self._settings.quotes.close_match_tolerance_pct,
            )
            if result.usable:
                row.market = code
                row.price = raw.price
                row.previous_close = reference
                row.currency = raw.currency
                row.market_time = to_naive_utc(raw.market_time)
                row.fetched_at = to_naive_utc(now)
                row.warnings = "\n".join(result.warnings) or None
                row.last_error = None
                row.last_error_at = None
                if raw.day_range is not None:
                    first, high, low = raw.day_range
                    db.merge(
                        SessionRange(symbol=symbol, date=session, open=first, high=high, low=low)
                    )
                return None, result.warnings
            message = f"{symbol}: quote rejected ({'; '.join(result.warnings)})"
        logger.warning("quote failed for %s: %s", symbol, message)
        row.market = code
        row.last_error = message
        row.last_error_at = to_naive_utc(now)
        return message, []

    # -- read --------------------------------------------------------------------------

    def payload(self, db: Session, now: dt.datetime) -> dict[str, Any]:
        stored = db.scalars(select(LatestQuote).where(LatestQuote.source == self._provider.name))
        rows = {r.symbol: r for r in stored}
        markets: list[dict[str, Any]] = []
        for code, market in self._settings.markets.items():
            calendar = self._calendar(code)
            is_open = calendar.is_open(now)
            today = as_utc(now).astimezone(calendar.tz).date()
            items: list[dict[str, Any]] = []
            for symbol in quote_symbols(market):
                row = rows.get(symbol)
                item: dict[str, Any] = {
                    "symbol": symbol,
                    "is_benchmark": symbol in market.benchmarks,
                    "currency": market.currency,
                }
                if row is None or row.price is None or row.market_time is None:
                    item |= {
                        "price": None,
                        "unavailable_reason": (
                            row.last_error
                            if row is not None and row.last_error
                            else "no quote fetched yet"
                        ),
                    }
                    items.append(item)
                    continue
                local = as_utc(row.market_time).astimezone(calendar.tz)
                during = is_open and local.date() == today
                item |= {
                    "price": row.price,
                    "provider_currency": row.currency,
                    "previous_close": row.previous_close,
                    "change_pct": checks.change_pct(row.price, row.previous_close),
                    "kind": checks.DURING_SESSION if during else checks.AFTER_CLOSE,
                    "market_time_utc": iso(row.market_time),
                    "market_time_local": local.isoformat(),
                    "fetched_at_utc": iso(row.fetched_at),
                    "warnings": row.warnings.split("\n") if row.warnings else [],
                    "last_error": row.last_error,
                    "last_error_utc": iso(row.last_error_at),
                }
                items.append(item)
            markets.append(
                {
                    "code": code,
                    "name": market.name,
                    "currency": market.currency,
                    "timezone": market.timezone,
                    "is_open": is_open,
                    "quotes": items,
                }
            )
        return {
            "generated_at_utc": iso(now),
            "source": self._provider.name,
            "source_label": self._settings.provider.label,
            "note": (
                "Latest prices are delayed (often by about 15 minutes) and come from Yahoo "
                "Finance. Indicators, scores and suggestions use completed daily candles only."
            ),
            "markets": markets,
        }
