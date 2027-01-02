"""Loads config/*.yaml plus environment overrides. No tunable values live in code."""

from __future__ import annotations

import datetime as dt
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field

REPO_ROOT = Path(__file__).resolve().parents[2]


class CalendarExtension(BaseModel):
    """Weekday sessions after the calendar library's last date, minus these holidays."""

    through: dt.date
    holidays: list[dt.date] = Field(default_factory=list)
    note: str = ""


class MarketConfig(BaseModel):
    name: str
    timezone: str
    currency: str
    calendar: str
    calendar_extension: CalendarExtension | None = None
    relative_strength_benchmark: str
    symbols: list[str]
    benchmarks: list[str]
    hedge_instrument: str | None = None
    extra_symbols: list[str] = Field(default_factory=list)
    sector_references: dict[str, str] = Field(default_factory=dict)
    # Stocks fetched only for the strategy lab (more evidence per idea, ranks across a wider
    # list). Not shown on the screens and never traded by the paper account.
    research_symbols: list[str] = Field(default_factory=list)

    def every_symbol(self) -> list[str]:
        """Benchmarks, sector references and extras first, then the watchlist; no repeats."""
        ordered = [
            *self.benchmarks,
            *self.extra_symbols,
            *self.sector_references.values(),
            *self.symbols,
        ]
        return list(dict.fromkeys(ordered))


class DatabaseConfig(BaseModel):
    url: str


class ProviderConfig(BaseModel):
    name: str
    label: str
    history_years: int = Field(ge=2)
    min_request_interval_seconds: float = Field(ge=0)
    max_retries: int = Field(ge=0)
    backoff_base_seconds: float = Field(gt=0)
    backoff_max_seconds: float = Field(gt=0)
    rate_limit_cooldown_seconds: float = Field(ge=0)
    cache_ttl_minutes: float = Field(ge=0)
    # Research-only stocks are refreshed less often (the lab runs once a day).
    research_cache_ttl_minutes: float = Field(default=360, ge=0)
    incremental_overlap_days: int = Field(ge=1)
    profile_ttl_days: float = Field(ge=0)


class SessionsConfig(BaseModel):
    close_buffer_minutes: int = Field(ge=0)
    calendar_end_warning_days: int = Field(ge=0)


class DataQualityConfig(BaseModel):
    suspicious_move_pct: float = Field(gt=0)
    missing_session_lookback_days: int = Field(gt=0)


class QuotesConfig(BaseModel):
    max_future_seconds: float = Field(ge=0)
    close_match_tolerance_pct: float = Field(gt=0)


class SiteConfig(BaseModel):
    """The published website, rebuilt by the scheduled GitHub workflow."""

    update_every_minutes: int = Field(gt=0)
    idle_max_minutes: int = Field(gt=0, le=340)  # a GitHub job may run at most 6 hours
    stale_after_minutes: int = Field(gt=0)


class MacdConfig(BaseModel):
    fast: int
    slow: int
    signal: int


class BollingerConfig(BaseModel):
    window: int
    num_std: float


class SupportResistanceConfig(BaseModel):
    pivot_window: int = Field(ge=1)
    lookback_sessions: int = Field(ge=10)
    max_levels: int = Field(ge=1)


class IndicatorConfig(BaseModel):
    sma_windows: list[int]
    ema_windows: list[int]
    rsi_period: int
    macd: MacdConfig
    atr_period: int
    bollinger: BollingerConfig
    relative_volume_window: int
    return_windows: list[int]
    relative_strength_window: int
    volatility_window: int
    trading_days_per_year: int
    support_resistance: SupportResistanceConfig


class ApiConfig(BaseModel):
    default_price_sessions: int = Field(gt=0)
    max_price_sessions: int = Field(gt=0)


class ScoreThresholds(BaseModel):
    buy_candidate: float
    exit_below: float


class RejectionConfig(BaseModel):
    min_sessions: int
    min_avg_traded_value: dict[str, float]
    max_atr_pct: float


class RegimeConfig(BaseModel):
    high_volatility_percentile: float
    volatility_lookback_sessions: int


class ScoringConfig(BaseModel):
    weights: dict[str, float]
    components: dict[str, dict[str, Any]]
    thresholds: ScoreThresholds
    rejections: RejectionConfig
    regime: RegimeConfig


class RiskLimits(BaseModel):
    risk_per_trade_pct: float = Field(gt=0)
    max_open_risk_pct: float = Field(gt=0)


class PlanConfig(BaseModel):
    stop_atr_multiple: float = Field(gt=0)
    target_r_multiple: float = Field(gt=0)
    max_holding_sessions: int = Field(gt=0)


class CostConfig(BaseModel):
    cost_bps_per_side: float = Field(ge=0)
    slippage_bps: float = Field(ge=0)


class RiskConfig(BaseModel):
    limits: RiskLimits
    plan: PlanConfig
    costs: dict[str, CostConfig]


class PaperTargetConfig(BaseModel):
    per_week: float = Field(default=50000, gt=0)


class PaperAllocationConfig(BaseModel):
    min_positions: int = Field(default=5, ge=1)
    max_positions: int = Field(default=10, ge=1)
    min_weight_pct: float = Field(default=10.0, gt=0)
    max_weight_pct: float = Field(default=20.0, gt=0)
    trim_above_pct: float = Field(default=20.0, gt=0)
    trim_to_pct: float = Field(default=18.0, gt=0)
    max_cash_pct: float = Field(default=25.0, ge=0)
    max_sector_pct: float = Field(default=40.0, gt=0)
    risk_per_position_pct: float = Field(default=0.75, gt=0)


class PaperRiskConfig(BaseModel):
    defensive_regimes: list[str] = Field(default_factory=lambda: ["Bearish", "Uncertain"])
    defensive_drawdown_pct: float = Field(default=6.0, gt=0)
    drawdown_window_sessions: int = Field(default=20, ge=1)
    normal_invested_pct: float = Field(default=90.0, gt=0, le=100)


class PaperStrategyConfig(BaseModel):
    lookback_days: int = Field(default=365, gt=0)
    min_trades: int = Field(default=30, ge=1)
    switch_margin_r: float = Field(default=0.05, ge=0)
    default: str = "score_model"
    filler_min_score: float = Field(default=55, ge=0)
    filler_mode: Literal["any", "min_score_only", "off"] = "any"
    # Judge-promoted strategy-lab ideas (JSON written from the research branch) that join
    # the weekly strategy choice. Missing file = no extra strategies.
    lab_ideas_file: str | None = "data/lab-ideas.json"
    # A rule change the lab's judge applied (only inside your rules), and its latest message.
    lab_rules_file: str | None = "data/lab-rules.json"
    lab_desk_file: str | None = "data/lab-desk.json"
    # single: one strategy chosen each week (above). multi: every risk-approved strategy trades
    # at once (risk-desk-approved lab strategies from their approval date, and built-in ones
    # whose edge clears the trial-adjusted bar); each uses its own exits and size.
    mode: Literal["single", "multi"] = "single"
    # Multi mode: closed PAPER trades at the minimum size before full size (or suspension).
    probation_trades: int = Field(default=20, ge=1)


class PaperIdleCashConfig(BaseModel):
    """Idle cash held in an index fund (PAPER). None / enabled false = stays in cash."""

    enabled: bool = False
    symbol: str = "NIFTYBEES.NS"
    keep_cash_pct: float = Field(default=2.0, ge=0, le=100)
    min_trade_pct: float = Field(default=3.0, gt=0, le=100)


class PaperRiskDeskConfig(BaseModel):
    """The risk desk's verdicts and directives. See config/paper.yaml."""

    enabled: bool = True
    filler_source: str = "score_model"
    fillins_need: Literal["proven", "unproven"] = "proven"
    edge_z: float = Field(default=1.645, gt=0)
    recent_trades: int = Field(default=20, ge=5)
    recent_decay_r: float = Field(default=-0.2)
    account_drawdown_alert_pct: float = Field(default=8.0, gt=0)
    lag_vs_benchmark_alert_pct: float = Field(default=3.0, gt=0)
    stop_warning_atr: float = Field(default=0.5, gt=0)
    yearly_windows: int = Field(default=4, ge=0, le=6)
    push_min_severity: Literal["CRITICAL", "HIGH", "MEDIUM"] = "HIGH"


class PaperAiReviewConfig(BaseModel):
    enabled: bool = True
    max_models_tried: int = Field(default=2, ge=1)


class PaperConfig(BaseModel):
    """The simulated (PAPER) account. See config/paper.yaml."""

    market: str = "IN"
    account_key: str = "IN-paper-50L"
    start_capital: float = Field(default=5_000_000, gt=0)
    inception: str | None = None
    target: PaperTargetConfig = Field(default_factory=PaperTargetConfig)
    allocation: PaperAllocationConfig = Field(default_factory=PaperAllocationConfig)
    risk: PaperRiskConfig = Field(default_factory=PaperRiskConfig)
    strategy: PaperStrategyConfig = Field(default_factory=PaperStrategyConfig)
    backtest_preview_sessions: int = Field(default=250, ge=20)
    ai_review: PaperAiReviewConfig = Field(default_factory=PaperAiReviewConfig)
    risk_desk: PaperRiskDeskConfig = Field(default_factory=PaperRiskDeskConfig)
    idle_cash: PaperIdleCashConfig = Field(default_factory=PaperIdleCashConfig)


class FuturesRiskConfig(BaseModel):
    month_loss_limit: float = Field(gt=0)
    total_loss_limit: float | None = Field(default=None, gt=0)  # None = never stops for good
    fall_warning: float = Field(gt=0)


class FuturesCostsConfig(BaseModel):
    brokerage_pct: float = Field(ge=0)
    brokerage_max: float = Field(ge=0)
    stt_sell_pct: float = Field(ge=0)
    exchange_pct: float = Field(ge=0)
    sebi_pct: float = Field(ge=0)
    stamp_buy_pct: float = Field(ge=0)
    gst_pct: float = Field(ge=0)
    slippage_bps: float = Field(ge=0)
    carry_pct_per_year: float
    first_lot: float | None = Field(default=None, ge=0)
    extra_lot: float = Field(default=0, ge=0)


class FuturesContractsConfig(BaseModel):
    as_of: dt.date
    # The broker's rate per stock. A stock without one is traded at NSE's own rate of the evening;
    # one without that either, or without a group below, is never traded.
    margin_pct: dict[str, float]
    sectors: dict[str, list[str]] = Field(default_factory=dict)  # group -> NSE names
    past_sectors: dict[str, list[str]] = Field(default_factory=dict)  # companies that left futures

    def sector_of(self) -> dict[str, str]:
        """NSE name -> its group."""
        both = [*self.past_sectors.items(), *self.sectors.items()]
        return {name: group for group, names in both for name in names}

    def rate(self, symbol: str, tonight: float | None) -> float | None:
        """The margin to count for a stock (`X.NS`): the higher of the broker's rate on file, which
        also holds the extra margin NSE asks for some stocks, and NSE's rate of the evening."""
        known = [r for r in (self.margin_pct.get(symbol), tonight) if r]
        if not known or symbol.removesuffix(".NS") not in self.sector_of():
            return None
        return max(known)


class FuturesPlayConfig(BaseModel):
    key: str
    name: str
    description: str = ""
    family: str
    params: dict[str, float] = Field(default_factory=dict)
    stop_atr: float = Field(gt=0)
    target_r: float | None = Field(default=None, gt=0)
    max_hold: int = Field(ge=1, le=21)  # so the next monthly contract always outlives the trade
    priority: float = 0.0


class FuturesRange(BaseModel):
    type: Literal["int", "float"]
    min: float
    max: float


class FuturesFamilyConfig(BaseModel):
    description: str
    params: dict[str, FuturesRange] = Field(default_factory=dict)


class FuturesLabAccount(BaseModel):
    margin_cap: float = Field(gt=0)
    notional_cap: float = Field(gt=0)
    max_positions: int = Field(ge=1)
    max_per_side: int = Field(ge=1)
    max_per_sector: int = Field(ge=1)
    carry_pct_per_year: float


class FuturesLabConfig(BaseModel):
    development_end: dt.date
    final_test_start: dt.date
    alpha: float = Field(gt=0, lt=1)
    prior_tests: int = Field(default=0, ge=0)
    min_trades: int = Field(ge=1)
    final_min_trades: int = Field(ge=1)
    max_approved: int = Field(ge=1)
    test_account: FuturesLabAccount
    exits: dict[str, FuturesRange]
    families: dict[str, FuturesFamilyConfig]


class FuturesExitLabConfig(BaseModel):
    """The models' debate about exits (app.lab.exit_lab)."""

    seats: int = Field(ge=2)
    skip_models: list[str] = Field(default_factory=list)
    answer_minutes: float = Field(gt=0)
    debate_minutes: float = Field(gt=0)
    max_rounds: int = Field(ge=1)
    ideas_per_member: int = Field(ge=1)
    keep_requests: int = Field(ge=0)  # free requests left unused at the end of a debate
    prior_tests: int = Field(default=0, ge=0)
    shaken_runs: int = Field(ge=1)
    alpha: float = Field(gt=0, lt=1)
    max_extra_fall: float = Field(ge=1)  # the worst fall may grow by this factor at most
    menu: dict[str, FuturesRange]


class FuturesExitsConfig(BaseModel):
    """The exit department. See docs/FUTURES_PLAN.md."""

    follow_sessions: int = Field(ge=10)
    judge_after: int = Field(ge=1)
    no_difference_pct: float = Field(ge=0)
    no_difference_share: float = Field(default=0.25, ge=0)
    enough_exits: int = Field(ge=3)
    live_stocks: int = Field(ge=0)
    recent_from: dt.date
    lab: FuturesExitLabConfig


class FuturesVersionConfig(BaseModel):
    """A frozen set of rules that keeps trading on paper next to the live ones."""

    key: str
    name: str
    margin_cap: float = Field(gt=0)
    notional_cap: float = Field(gt=0)
    max_positions: int = Field(ge=1)
    max_per_side: int = Field(ge=1)
    margin_share: float = Field(gt=0)
    room_days: int = Field(ge=3)
    swing_tilt: float = Field(ge=0, le=2)
    cost_weight: float = Field(ge=0)
    keep_rank: float = Field(gt=0, lt=1)
    swap_lead: float = Field(ge=0, lt=1)
    stop_atr: float = Field(gt=0)
    max_hold: int = Field(ge=1, le=21)


class FuturesRaceConfig(BaseModel):
    start: dt.date  # the first orders are decided at this close
    frozen: list[FuturesVersionConfig]


class WorldMarketConfig(BaseModel):
    key: str
    symbol: str
    name: str
    group: str
    same_day: bool = False
    rate: bool = False


class FuturesWorldConfig(BaseModel):
    """The second PAPER account, whose ranking also reads other markets."""

    enabled: bool = False
    account_key: str
    name: str
    month_loss_limit: float = Field(gt=0)
    weight: float = Field(gt=0, le=1)
    ready_utc: dt.time
    history_from: dt.date
    markets: list[WorldMarketConfig]


class FuturesEventsConfig(BaseModel):
    """Two more PAPER accounts: each ranking above, plus company results and block deals."""

    enabled: bool = False
    account_key: str  # beside the first account
    world_account_key: str  # beside "WRT other"
    history_from: dt.date
    results_weight: float = Field(ge=0, le=1)
    results_sessions: int = Field(ge=1, le=60)
    block_weight: float = Field(ge=0, le=1)
    block_sessions: int = Field(ge=1, le=60)
    block_crore: float = Field(gt=0)


class FuturesLiveConfig(BaseModel):
    """Futures prices of the running session, for the page only."""

    from_nse: bool = True
    usual_sessions: int = Field(default=10, ge=1, le=15)
    max_gap_pct: float = Field(default=10, gt=0)
    after_close_minutes: int = Field(default=60, ge=0)
    give_up_after: int = Field(default=3, ge=1)


class OptionCostsConfig(BaseModel):
    sell_tax_pct: float = Field(ge=0)
    exchange_pct: float = Field(ge=0)
    stamp_buy_pct: float = Field(ge=0)
    gst_pct: float = Field(ge=0)
    per_order: float = Field(ge=0)


class NiftyOptionsConfig(BaseModel):
    """One PAPER account that sells a call and a put on Nifty before its weekly expiry."""

    enabled: bool = True
    account_key: str = Field(min_length=1)
    capital: float = Field(gt=0)
    margin_cap: float = Field(gt=0)
    lots: int = Field(ge=1)
    lot_size: int = Field(ge=1)
    strike_step: float = Field(gt=0)
    distance: float = Field(ge=0)
    protect_pct: float = Field(gt=0, le=20)
    sell_from: float = Field(ge=0)
    keep_from: float = Field(ge=0)
    shift_points: float = Field(gt=0)
    stop_pct: float = Field(gt=0)
    check_at: str = Field(pattern=r"^\d\d:\d\d$")
    close_at: str = Field(pattern=r"^\d\d:\d\d$")
    last_shift_at: str = Field(pattern=r"^\d\d:\d\d$")
    scan_pct: float = Field(gt=0)
    volatility_step: float = Field(ge=0)
    exposure_pct: float = Field(ge=0)
    expiry_extra_pct: float = Field(ge=0)
    gap_points: float = Field(ge=0)
    gap_share: float = Field(ge=0)
    day_profile: list[float] = Field(min_length=13, max_length=13)


class OptionsConfig(BaseModel):
    """Four PAPER accounts that sell options on the best and worst ranked stocks."""

    enabled: bool = False
    new_trades: bool = True
    account_key: str  # the others add "-world", "-events" and "-world-events"
    capital: float = Field(gt=0)
    margin_cap: float = Field(gt=0)
    fill_to: float = Field(gt=0, le=1)
    month_loss_limit: float = Field(gt=0)
    trade_value: float = Field(gt=0)
    largest: float = Field(ge=1)
    enter_rank: float = Field(gt=0.5, lt=1)
    keep_rank: float = Field(gt=0, lt=1)
    least_days: int = Field(ge=1)
    leave_days: int = Field(ge=1)
    least_contracts: int = Field(ge=1)
    keep_sessions: int = Field(ge=3)
    costs: OptionCostsConfig


class FuturesConfig(BaseModel):
    """The long/short futures plan (PAPER). See config/futures.yaml."""

    enabled: bool = False
    market: str = "IN"
    account_key: str
    capital: float = Field(gt=0)
    margin_cap: float = Field(gt=0)
    notional_cap: float = Field(gt=0)
    target_per_month: float = Field(gt=0)
    max_positions: int = Field(ge=1)
    max_per_side: int = Field(ge=1)
    max_per_sector: int = Field(ge=1)
    margin_share: float = Field(default=1.25, gt=0)
    risk: FuturesRiskConfig
    costs: FuturesCostsConfig
    expiries: list[dt.date]
    contracts: FuturesContractsConfig
    plays: list[FuturesPlayConfig]
    lab: FuturesLabConfig
    exits: FuturesExitsConfig
    race: FuturesRaceConfig
    world: FuturesWorldConfig | None = None
    events: FuturesEventsConfig | None = None
    options: OptionsConfig | None = None
    nifty_options: NiftyOptionsConfig | None = None
    live: FuturesLiveConfig = Field(default_factory=FuturesLiveConfig)
    follow_exit_debate: bool = True  # use the exit rule the models' debate got approved

    def world_account(self) -> FuturesConfig:
        """The same plan for the account that also reads other markets."""
        assert self.world is not None
        plays = [
            p.model_copy(
                update={
                    "name": "Nightly ranking plus other markets",
                    "description": "The nightly ranking, and what happened abroad after India "
                    "closed: US shares, commodities, currencies and bonds, times each stock's own "
                    "past link with them. Decided again every morning before the open.",
                }
            )
            for p in self.plays
            if p.family == "ranking"
        ]
        return self.model_copy(
            update={
                "account_key": self.world.account_key,
                "risk": self.risk.model_copy(
                    update={"month_loss_limit": self.world.month_loss_limit}
                ),
                "plays": plays,
                "follow_exit_debate": False,  # its rules were tested on the other account
            }
        )

    def events_account(self, world: bool) -> FuturesConfig:
        """The first account, or "WRT other", with company events in its ranking."""
        assert self.events is not None
        base = self.world_account() if world else self
        plays = [
            p.model_copy(
                update={
                    "name": f"{p.name} plus results and block deals",
                    "description": f"{p.description} After a company's results it leans the way "
                    f"the stock reacted for {self.events.results_sessions} sessions, and it marks "
                    f"a stock down for {self.events.block_sessions} sessions after a fund sold a "
                    "big block.",
                }
            )
            for p in base.plays
            if p.family == "ranking"
        ]
        key = self.events.world_account_key if world else self.events.account_key
        return base.model_copy(update={"account_key": key, "plays": plays})


class Settings(BaseModel):
    scoring: ScoringConfig
    risk: RiskConfig
    database: DatabaseConfig
    provider: ProviderConfig
    sessions: SessionsConfig
    data_quality: DataQualityConfig
    quotes: QuotesConfig
    site: SiteConfig
    indicators: IndicatorConfig
    api: ApiConfig
    markets: dict[str, MarketConfig]
    cors_origins: list[str]
    paper: PaperConfig = Field(default_factory=PaperConfig)
    futures: FuturesConfig | None = None  # config/futures.yaml, when present
    # Markets that are fetched and shown. None = every market in watchlists.yaml.
    enabled_markets: list[str] | None = None

    def market_of(self, symbol: str) -> str | None:
        """Market code a configured symbol belongs to, or None if it is not configured."""
        for code, market in self.markets.items():
            if symbol in market.every_symbol() or symbol in market.research_symbols:
                return code
        return None

    def research_only(self) -> list[tuple[str, str]]:
        """(market, symbol) for research-only stocks that are not fetched for the screens."""
        out: list[tuple[str, str]] = []
        for code, market in self.markets.items():
            shown = set(market.every_symbol())
            out.extend((code, s) for s in dict.fromkeys(market.research_symbols) if s not in shown)
        return out

    def is_benchmark(self, symbol: str) -> bool:
        return any(symbol in m.benchmarks for m in self.markets.values())

    def all_symbols(self) -> list[tuple[str, str]]:
        """(market, symbol) for everything that gets fetched, reference symbols first."""
        return [
            (code, symbol)
            for code, market in self.markets.items()
            for symbol in market.every_symbol()
        ]


def _read_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a YAML mapping")
    return data


def load_settings(config_dir: Path | None = None) -> Settings:
    directory = config_dir or Path(os.environ.get("STI_CONFIG_DIR", REPO_ROOT / "config"))
    raw = _read_yaml(directory / "settings.yaml")
    markets = _read_yaml(directory / "watchlists.yaml").get("markets", {})
    enabled = raw.get("enabled_markets")
    if enabled is not None:
        unknown = [code for code in enabled if code not in markets]
        if unknown:
            raise ValueError(f"enabled_markets names unknown markets: {unknown}")
        # Disabled markets stay in watchlists.yaml but are not fetched, analysed or shown.
        markets = {code: market for code, market in markets.items() if code in enabled}
    raw["markets"] = markets
    if (directory / "paper.yaml").is_file():
        raw["paper"] = _read_yaml(directory / "paper.yaml")
    if (directory / "futures.yaml").is_file():
        raw["futures"] = _read_yaml(directory / "futures.yaml")
    raw["scoring"] = _read_yaml(directory / "scoring.yaml")
    raw["risk"] = _read_yaml(directory / "risk.yaml")

    database_url = os.environ.get("STI_DATABASE_URL")
    if database_url:
        raw.setdefault("database", {})["url"] = database_url
    origins = os.environ.get("STI_CORS_ORIGINS", "http://localhost:5173")
    raw["cors_origins"] = [o.strip() for o in origins.split(",") if o.strip()]
    return Settings.model_validate(raw)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return load_settings()
