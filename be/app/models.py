"""Database tables. All timestamps are stored as naive UTC."""

from __future__ import annotations

import datetime as dt

from sqlalchemy import (
    Date,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class PriceBar(Base):
    """One completed daily candle. `close` is split-adjusted (as the provider reports it);
    `adj_close` is split- and dividend-adjusted. Indicators use the adjusted series."""

    __tablename__ = "price_bars"
    __table_args__ = (UniqueConstraint("symbol", "date", "source", name="uq_price_bar"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    market: Mapped[str] = mapped_column(String(8))
    date: Mapped[dt.date] = mapped_column(Date, index=True)
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float)
    adj_close: Mapped[float] = mapped_column(Float)
    volume: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(32))
    fetched_at: Mapped[dt.datetime] = mapped_column(DateTime)


class CorporateAction(Base):
    __tablename__ = "corporate_actions"
    __table_args__ = (
        UniqueConstraint("symbol", "date", "action_type", "source", name="uq_corporate_action"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    market: Mapped[str] = mapped_column(String(8))
    date: Mapped[dt.date] = mapped_column(Date)
    action_type: Mapped[str] = mapped_column(String(16))  # "split" | "dividend"
    value: Mapped[float] = mapped_column(Float)  # split ratio or dividend per share
    source: Mapped[str] = mapped_column(String(32))
    fetched_at: Mapped[dt.datetime] = mapped_column(DateTime)


class SymbolProfile(Base):
    __tablename__ = "symbol_profiles"
    __table_args__ = (UniqueConstraint("symbol", "source", name="uq_symbol_profile"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    market: Mapped[str] = mapped_column(String(8))
    name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    sector: Mapped[str | None] = mapped_column(String(128), nullable=True)
    industry: Mapped[str | None] = mapped_column(String(128), nullable=True)
    exchange: Mapped[str | None] = mapped_column(String(64), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(8), nullable=True)
    quote_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source: Mapped[str] = mapped_column(String(32))
    fetched_at: Mapped[dt.datetime] = mapped_column(DateTime)


class FetchStatus(Base):
    """Source availability per symbol: last attempt, success, error and row count."""

    __tablename__ = "fetch_status"
    __table_args__ = (UniqueConstraint("symbol", "source", name="uq_fetch_status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    market: Mapped[str] = mapped_column(String(8))
    source: Mapped[str] = mapped_column(String(32))
    last_attempt_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    last_success_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    last_error_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_rows_fetched: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_outcome: Mapped[str | None] = mapped_column(String(32), nullable=True)


class HistoryFloor(Base):
    """Where the provider's history for a symbol really begins. Recorded after a full
    download that asked for an earlier start, so a symbol whose history starts later than
    the configured window (an index launched in 2011, say) is not re-downloaded in full on
    every run."""

    __tablename__ = "history_floors"
    __table_args__ = (UniqueConstraint("symbol", "source", name="uq_history_floor"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    source: Mapped[str] = mapped_column(String(32))
    requested_start: Mapped[dt.date] = mapped_column(Date)
    earliest: Mapped[dt.date] = mapped_column(Date)
    checked_at: Mapped[dt.datetime] = mapped_column(DateTime)


class DataQualityIssue(Base):
    """Warnings found by validation. Replaced for a symbol on every successful ingest."""

    __tablename__ = "data_quality_issues"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    source: Mapped[str] = mapped_column(String(32))
    date: Mapped[dt.date | None] = mapped_column(Date, nullable=True)
    kind: Mapped[str] = mapped_column(String(32))
    detail: Mapped[str] = mapped_column(Text)
    detected_at: Mapped[dt.datetime] = mapped_column(DateTime)


class LatestQuote(Base):
    """Latest delayed price per symbol. Replaced in place on every quote refresh.

    `price` and `market_time` stay at the last good quote when a refresh fails; the failure
    is kept in `last_error` with `last_error_at`.
    """

    __tablename__ = "latest_quotes"
    __table_args__ = (UniqueConstraint("symbol", "source", name="uq_latest_quote"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    market: Mapped[str] = mapped_column(String(8))
    source: Mapped[str] = mapped_column(String(32))
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    previous_close: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str | None] = mapped_column(String(8), nullable=True)
    market_time: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    fetched_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    warnings: Mapped[str | None] = mapped_column(Text, nullable=True)  # one per line
    last_error_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class PaperAccount(Base):
    """The simulated (PAPER) account's current state. One row per account key.

    `state_json` holds cash, holdings, orders waiting for the next open, the chosen strategy
    and the risk level (app.core.paper.State). History is in the paper_* tables below, which
    are only ever appended to."""

    __tablename__ = "paper_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(64), unique=True)
    market: Mapped[str] = mapped_column(String(8))
    currency: Mapped[str] = mapped_column(String(8))
    start_capital: Mapped[float] = mapped_column(Float)
    inception_session: Mapped[dt.date] = mapped_column(Date)
    last_session: Mapped[dt.date | None] = mapped_column(Date, nullable=True)
    state_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime)


class PaperFill(Base):
    __tablename__ = "paper_fills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account: Mapped[str] = mapped_column(String(64), index=True)
    date: Mapped[dt.date] = mapped_column(Date, index=True)
    symbol: Mapped[str] = mapped_column(String(32))
    side: Mapped[str] = mapped_column(String(8))
    shares: Mapped[int] = mapped_column(Integer)
    price: Mapped[float] = mapped_column(Float)
    value: Mapped[float] = mapped_column(Float)
    costs: Mapped[float] = mapped_column(Float)
    realized_pnl: Mapped[float | None] = mapped_column(Float, nullable=True)
    reason: Mapped[str] = mapped_column(Text)
    strategy: Mapped[str] = mapped_column(String(64))


class PaperDay(Base):
    __tablename__ = "paper_days"
    __table_args__ = (UniqueConstraint("account", "date", name="uq_paper_day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account: Mapped[str] = mapped_column(String(64), index=True)
    date: Mapped[dt.date] = mapped_column(Date)
    cash: Mapped[float] = mapped_column(Float)
    holdings_value: Mapped[float] = mapped_column(Float)
    equity: Mapped[float] = mapped_column(Float)
    invested_pct: Mapped[float] = mapped_column(Float)
    positions: Mapped[int] = mapped_column(Integer)
    strategy: Mapped[str | None] = mapped_column(String(64), nullable=True)
    risk_level: Mapped[str] = mapped_column(String(16))


class PaperDecision(Base):
    """Strategy choices, risk-level changes and notes, with an optional AI second opinion."""

    __tablename__ = "paper_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account: Mapped[str] = mapped_column(String(64), index=True)
    date: Mapped[dt.date] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(Text)
    detail: Mapped[str] = mapped_column(Text)
    ai_review: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    ai_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class FuturesAccount(Base):
    """The long/short futures PAPER account (app.core.futures). One row per account key.

    `state_json` is the engine's state; `history_json` holds every fill, daily value and note,
    and is only ever appended to."""

    __tablename__ = "futures_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(64), unique=True)
    opened_session: Mapped[dt.date] = mapped_column(Date)
    last_session: Mapped[dt.date] = mapped_column(Date)
    state_json: Mapped[str] = mapped_column(Text)
    history_json: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime)


class SessionRange(Base):
    """Open, high and low so far of the latest session, fetched together with the quote."""

    __tablename__ = "session_ranges"

    symbol: Mapped[str] = mapped_column(String(32), primary_key=True)
    date: Mapped[dt.date] = mapped_column(Date)
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)


class LiveFuture(Base):
    """A future's session so far as NSE showed it, with the share price beside it. For the
    page's estimate of the running session only; the evening file decides every trade."""

    __tablename__ = "live_futures"

    symbol: Mapped[str] = mapped_column(String(32), primary_key=True)
    contract: Mapped[str] = mapped_column(String(10), primary_key=True)
    date: Mapped[dt.date] = mapped_column(Date)
    price: Mapped[float] = mapped_column(Float)
    share: Mapped[float] = mapped_column(Float)
    open: Mapped[float] = mapped_column(Float)  # first trade, highest and lowest of the session
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    fetched_at: Mapped[dt.datetime] = mapped_column(DateTime)


class LiveOption(Base):
    """An option's session so far as NSE showed it, for the options an account holds or has ordered.
    For the page only, like LiveFuture. `bid` and `ask` are the best buyer and seller."""

    __tablename__ = "live_options"

    symbol: Mapped[str] = mapped_column(String(32), primary_key=True)
    contract: Mapped[str] = mapped_column(String(10), primary_key=True)
    strike: Mapped[float] = mapped_column(Float, primary_key=True)
    kind: Mapped[str] = mapped_column(String(4), primary_key=True)
    date: Mapped[dt.date] = mapped_column(Date)
    price: Mapped[float] = mapped_column(Float)
    open: Mapped[float] = mapped_column(Float)  # 0: not shown
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    volume: Mapped[float] = mapped_column(Float)
    bid: Mapped[float | None] = mapped_column(Float, nullable=True)
    ask: Mapped[float | None] = mapped_column(Float, nullable=True)
    fetched_at: Mapped[dt.datetime] = mapped_column(DateTime)


class FuturesFeed(Base):
    """A copy of the latest nightly ranking, so the database file alone is enough to rebuild the
    account's page (the daily risk alerts task restores only the database)."""

    __tablename__ = "futures_feed"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    data: Mapped[str] = mapped_column(Text)


class RiskAlert(Base):
    """The risk desk's alerts, one row per alert key while it stays active (deduplicated).

    An alert that is no longer raised is marked resolved, not deleted, so the history stays."""

    __tablename__ = "risk_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account: Mapped[str] = mapped_column(String(64), index=True)
    key: Mapped[str] = mapped_column(String(160), index=True)
    severity: Mapped[str] = mapped_column(String(16))
    label: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)
    first_seen: Mapped[dt.datetime] = mapped_column(DateTime)
    last_seen: Mapped[dt.datetime] = mapped_column(DateTime)
    resolved_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
