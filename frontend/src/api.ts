// Types and fetch helpers for the backend API. The frontend only displays what the
// backend sends: no financial calculations happen here.
import { cacheKey } from "./dataVersion";

export type Freshness = "fresh" | "stale" | "missing" | "unknown";

export interface Scheduler {
  active: boolean;
  last_successful_run_utc: string | null;
  note: string;
}

export interface Clock {
  timezone: string;
  now_local: string;
  is_open: boolean;
  last_completed_session: string | null;
  last_completed_close_utc: string | null;
  next_session: string | null;
  calendar: string;
  calendar_valid_through: string;
  calendar_warning: string | null;
}

export interface SourceSymbol {
  symbol: string;
  market: string;
  is_benchmark: boolean;
  freshness: Freshness;
  first_candle_date: string | null;
  latest_candle_date: string | null;
  stored_rows: number;
  last_attempt_utc: string | null;
  last_success_utc: string | null;
  last_error_utc: string | null;
  last_error: string | null;
  last_outcome: string | null;
  last_rows_fetched: number | null;
  quality_issue_count: number;
}

export interface SourcesStatus {
  generated_at_utc: string;
  provider: {
    name: string;
    label: string;
    data_kind: string;
    last_success_utc: string | null;
    last_attempt_utc: string | null;
    symbols_failing: string[];
  };
  scheduler: Scheduler;
  markets: {
    code: string;
    name: string;
    currency: string;
    clock: Clock;
    freshness_counts: Record<Freshness, number>;
  }[];
  symbols: SourceSymbol[];
}

export interface Provenance {
  symbol: string;
  market: string;
  currency: string;
  timezone: string;
  source: string;
  source_label: string;
  last_completed_session: string | null;
  candle_date: string | null;
  as_of_local: string | null;
  fetched_at_utc: string | null;
  freshness: Freshness;
  sessions_stored: number;
  unavailable_reason?: string;
}

export type Values = Record<string, number | null | undefined>;

export interface WatchRow extends Provenance {
  is_benchmark: boolean;
  name: string | null;
  relative_strength_benchmark: string | null;
  values: Values;
  unavailable: Record<string, string>;
}

export interface WatchMarket {
  code: string;
  name: string;
  currency: string;
  timezone: string;
  relative_strength_benchmark: string;
  relative_strength_window: number;
  clock: Clock;
  rows: WatchRow[];
}

export interface Level {
  price: number;
  kind: string;
  pivot_date: string;
  confirmed_date: string;
}

export interface Bar {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  adj_close: number;
  adj_open: number;
  adj_high: number;
  adj_low: number;
  volume: number;
  fetched_at_utc: string | null;
}

export interface PricesResponse extends Provenance {
  bars: Bar[];
  price_note?: string;
}

export interface IndicatorsResponse extends Provenance {
  is_benchmark: boolean;
  relative_strength_benchmark: string | null;
  parameters: {
    sma_windows: number[];
    ema_windows: number[];
    rsi_period: number;
    atr_period: number;
    relative_volume_window: number;
    relative_strength_window: number;
    volatility_window: number;
    return_windows: number[];
    macd: { fast: number; slow: number; signal: number };
    bollinger: { window: number; num_std: number };
  };
  profile: {
    name: string | null;
    sector: string | null;
    industry: string | null;
    exchange: string | null;
    currency: string | null;
    quote_type: string | null;
    source: string;
    fetched_at_utc: string | null;
  } | null;
  quality_issues: { kind: string; date: string | null; detail: string }[];
  corporate_actions: { date: string; type: string; value: number }[];
  snapshot: Values;
  unavailable: Record<string, string>;
  dates: string[];
  series: Record<string, (number | null)[]>;
  support: Level[];
  resistance: Level[];
}

export interface Quote {
  symbol: string;
  is_benchmark: boolean;
  currency: string;
  price: number | null;
  unavailable_reason?: string;
  provider_currency?: string | null;
  previous_close?: number | null;
  change_pct?: number | null;
  kind?: "during_session" | "after_close";
  market_time_utc?: string;
  market_time_local?: string;
  fetched_at_utc?: string | null;
  warnings?: string[];
  last_error?: string | null;
  last_error_utc?: string | null;
}

export interface QuotesResponse {
  generated_at_utc: string;
  source: string;
  source_label: string;
  note: string;
  markets: {
    code: string;
    name: string;
    currency: string;
    timezone: string;
    is_open: boolean;
    quotes: Quote[];
  }[];
}

export interface SiteSnapshot {
  exported_at_utc: string;
  note: string;
  scheduled?: boolean;
  update_every_minutes?: number | null;
  stale_after_minutes?: number | null;
}

export interface IngestResponse {
  fetched: number;
  cached: number;
  failed: number;
  results: { symbol: string; outcome: string; error: string | null }[];
}

/** Snapshot files are relative paths; add the data version so no cache serves old files. */
function withVersion(path: string, fresh: boolean): string {
  if (!path.startsWith("./")) return path;
  const key = fresh ? String(Date.now()) : cacheKey();
  return key ? `${path}?v=${encodeURIComponent(key)}` : path;
}

async function request<T>(
  path: string,
  init?: RequestInit,
  fresh = false,
): Promise<T> {
  const snapshotFile = path.startsWith("./");
  const response = await fetch(
    withVersion(path, fresh),
    snapshotFile ? { ...init, cache: "no-store" } : init,
  );
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = (await response.json()) as { detail?: string };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      // not JSON: keep the status text
    }
    throw new Error(`${response.status}: ${detail}`);
  }
  return (await response.json()) as T;
}

const sym = (symbol: string) => encodeURIComponent(symbol);

export const api = {
  status: () => request<SourcesStatus>("/api/sources/status"),
  watchlists: () => request<{ markets: WatchMarket[] }>("/api/watchlists"),
  prices: (symbol: string, sessions: number) =>
    request<PricesResponse>(
      `/api/symbols/${sym(symbol)}/prices?sessions=${sessions}`,
    ),
  indicators: (symbol: string, sessions: number) =>
    request<IndicatorsResponse>(
      `/api/symbols/${sym(symbol)}/indicators?sessions=${sessions}`,
    ),
  ingest: () =>
    request<IngestResponse>("/api/ingest", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
    }),
};

// ---- Screens: stocks, risk analysis, strategy comparison -------------------------------

export interface Suggestion {
  action: string;
  reasons: string[];
}

export interface Regime {
  label: string;
  benchmark: string;
  as_of: string | null;
  evidence: string[];
  rule?: string;
}

export interface StockRow extends Provenance {
  name: string | null;
  sector: string | null;
  score: number | null;
  suggestion: Suggestion;
  values: Values;
  spark?: (number | null)[];
}

export interface StocksMarket {
  code: string;
  name: string;
  currency: string;
  timezone: string;
  last_completed_session: string | null;
  regime: Regime;
  rows: StockRow[];
}

export interface StocksResponse {
  generated_at_utc: string;
  thresholds: { buy_candidate: number; watch: number; exit_below: number };
  note: string;
  markets: StocksMarket[];
}

export interface Summary {
  trades: number;
  wins: number;
  win_rate: number | null;
  win_rate_low: number | null;
  win_rate_high: number | null;
  avg_win_r: number | null;
  avg_loss_r: number | null;
  expectancy_r: number | null;
  profit_factor: number | null;
  total_r: number;
  total_return_pct: number;
  max_drawdown_pct: number;
  avg_holding_sessions: number | null;
  avg_cost_pct: number | null;
  worst_r: number | null;
  best_r: number | null;
  longest_losing_streak: number;
  gap_stops: number;
  worst_gap_r: number | null;
  exit_reasons: Record<string, number>;
}

export interface TradeRow {
  symbol: string;
  entry_date: string | null;
  exit_date: string | null;
  reason: string;
  holding_sessions: number;
  r_multiple: number | null;
  return_pct: number | null;
}

export interface Insight {
  available: boolean;
  reason?: string;
  label_note: string;
  regime: Regime;
  suggestion: Suggestion;
  score: number | null;
  weight_used: number | null;
  components: {
    key: string;
    label: string;
    formula: string;
    weight: number;
    score: number | null;
    unavailable_reason: string | null;
    inputs: {
      label: string;
      value: number | null;
      kind: "price" | "pct" | "number";
    }[];
  }[];
  rejections: string[];
  not_checked: string[];
  bullish: string[];
  bearish: string[];
  plan: {
    entry_reference: number;
    entry_condition: string;
    stop: number;
    stop_rule: string;
    target: number;
    target_rule: string;
    risk_per_share: number;
    risk_pct_of_price: number;
    reward_risk_after_costs: number;
    estimated_round_trip_cost_pct: number;
    max_holding_sessions: number;
    sizing: {
      example_equity: number;
      shares: number;
      binding_constraint: string;
      position_value: number;
      risk_amount: number;
      risk_budget: number;
      gap_loss_amount: number;
      gap_r_multiple: number;
      note: string;
    };
    scenarios: { name: string; text: string; changes_the_plan: string }[];
  } | null;
  if_held: {
    action: string;
    reasons: string[];
    trailing_stop: number | null;
    sma_50: number | null;
    max_holding_sessions: number;
    options: string[];
  };
  hedge: {
    instrument: string | null;
    benchmark: string;
    beta_sessions: number;
    beta: number | null;
    correlation?: number;
    variance_explained_pct?: number;
    hedge_value_per_100?: number;
    instrument_last_close?: number | null;
    unavailable_reason?: string;
    limitations: string[];
  };
  alternatives: { symbol: string; score: number }[];
  backtest_history: {
    label: string;
    strategy: string;
    summary: Summary;
    recent: TradeRow[];
  };
}

export interface SymbolBundle {
  prices: PricesResponse;
  indicators: IndicatorsResponse;
  insight: Insight;
}

export type Probability =
  | { available: false; reason: string }
  | {
      available: true;
      sample_trades: number;
      horizon_trades: number;
      paths: number;
      prob_profit: number;
      prob_drawdown: number;
      drawdown_threshold_pct: number;
      prob_losing_streak: number;
      losing_streak: number;
      return_p05_pct: number;
      return_p50_pct: number;
      return_p95_pct: number;
      worst_drawdown_p95_pct: number;
    };

export interface Portfolio {
  max_positions: number;
  trades_taken: number;
  signals_skipped: number;
  total_return_pct: number;
  max_drawdown_pct: number;
  note: string;
}

export type CurvePoint = { date: string; return_pct: number };
export type Bucket = Summary & { name: string };

export interface ExecutionNote {
  fills: string;
  stop: string;
  target: string;
  time_exit: string;
  costs: Record<string, { cost_bps_per_side: number; slippage_bps: number }>;
  risk_per_trade_pct: number;
  r_definition: string;
}

export interface RiskMarket {
  code: string;
  name: string;
  currency: string;
  period: { from: string | null; to: string | null };
  symbols_tested: number;
  summary: Summary;
  probability: Probability;
  by_volatility: Bucket[];
  by_regime: Bucket[];
  by_period: Bucket[];
  stress: {
    name: string;
    expectancy_r: number | null;
    win_rate: number | null;
    total_return_pct: number;
    max_drawdown_pct: number;
  }[];
  loss_limits: {
    risk_per_trade_pct: number;
    max_open_risk_pct: number;
    max_simultaneous_trades_at_full_risk: number;
    worst_tested_trade_r: number | null;
    worst_tested_trade_pct_of_equity: number | null;
    hypothetical_gap_r: number;
    all_open_trades_gap_pct_of_equity: number;
  };
  findings: string[];
  portfolio: Portfolio;
  equity_curve: CurvePoint[];
  open_trades: TradeRow[];
}

export interface RiskResponse {
  label: string;
  strategy: { name: string; rule: string };
  execution: ExecutionNote;
  warnings: string[];
  markets: RiskMarket[];
}

export interface StrategyRow {
  key: string;
  name: string;
  rule: string;
  is_current: boolean;
  summary: Summary;
  probability: Probability;
  portfolio: Portfolio;
  equity_curve: CurvePoint[];
  signals_now: string[];
  in_trade_now: string[];
  expectancy_vs_current_r: number | null;
}

export interface StrategiesResponse {
  label: string;
  execution: ExecutionNote;
  warnings: string[];
  markets: {
    code: string;
    name: string;
    period: { from: string | null; to: string | null };
    symbols_tested: number;
    as_of: string | null;
    benchmark: {
      symbol: string;
      buy_and_hold_return_pct: number | null;
      note: string;
    };
    strategies: StrategyRow[];
  }[];
}

// -- Paper trading (PAPER account; BACKTEST preview) ------------------------------------

export interface PaperPoint {
  date: string;
  equity: number | null;
  expected: number | null;
  live?: boolean;
}

export interface PaperHolding {
  symbol: string;
  name: string | null;
  sector: string | null;
  shares: number;
  entry_date: string;
  entry_time_local: string | null;
  entry_price: number | null;
  entry_weight_pct: number | null;
  price: number | null;
  price_kind: "close" | "delayed quote";
  price_time_local: string | null;
  value: number | null;
  weight_pct: number | null;
  unrealized_pnl: number | null;
  unrealized_pct: number | null;
  stop: number | null;
  stop_pct: number | null;
  target: number | null;
  target_pct: number | null;
  sessions_held: number;
  est_sessions_to_target: number | null;
  est_target_date: string | null;
  est_basis: string;
  est_target_date_passed: boolean;
  time_exit_date: string | null;
  dates_approximate: boolean;
  strategy: string;
  strategy_name: string;
  filler: boolean;
  /** The index fund holding idle cash: no stop, target or time limit. */
  park?: boolean;
}

export interface PaperWeek {
  week_start: string;
  last_session: string;
  equity: number | null;
  pnl: number | null;
  target: number;
  vs_target: number | null;
  partial: boolean;
}

export interface PaperFill {
  date: string;
  symbol: string;
  side: "buy" | "sell";
  shares: number;
  price: number | null;
  value: number | null;
  costs: number | null;
  realized_pnl: number | null;
  reason: string;
  strategy: string;
}

export interface PaperDecision {
  date: string;
  kind: string;
  title: string;
  detail: string;
  ai_review: string | null;
  ai_model: string | null;
  ai_error: string | null;
}

export interface PaperPreview {
  label: "BACKTEST";
  from: string;
  to: string;
  sessions: number;
  final_value: number | null;
  total_pnl: number | null;
  total_return_pct: number | null;
  expected_at_end: number | null;
  average_week_pnl: number | null;
  weeks: number;
  weeks_at_or_above_target: number;
  max_drawdown_pct: number | null;
  sells: number;
  winning_sells: number;
  strategy_switches: number;
  average_invested_pct: number | null;
  benchmark: string;
  benchmark_return_pct: number | null;
  series: PaperPoint[];
  note: string;
}

export interface LabVariant {
  id: string;
  name: string;
  knobs: Record<string, string | number>;
  conflicts: string[];
  results: { return_pct: number; max_drawdown_pct: number }[];
  vs_current: {
    windows_won: number;
    windows: number;
    avg_return_pct: number;
    avg_drawdown_pct: number;
  };
}

export interface LabSummary {
  status: "ok" | "unavailable";
  note?: string;
  label?: string;
  latest_day?: string | null;
  message?: null | {
    day: string;
    text: string;
    recommend: LabVariant | null;
    applied: (LabVariant & { variant?: string; day?: string }) | null;
  };
  facts?: string[];
  ideas_tried?: number;
  paper_ideas?: string[];
  report_url?: string | null;
  applied_rule_change?: null | {
    day: string;
    variant: string;
    name: string;
    knobs: Record<string, string | number>;
  };
  rule_change_ignored?: boolean;
}

export interface PaperResponse {
  generated_at_utc: string;
  lab?: LabSummary;
  label: "PAPER";
  market: string;
  currency: string;
  timezone: string;
  notes: string[];
  rules: {
    start_capital: number;
    target_per_week: number;
    target_per_year_pct: number | null;
    min_positions: number;
    max_positions: number;
    min_weight_pct: number;
    max_weight_pct: number;
    max_cash_pct: number;
    max_sector_pct: number;
    stop: string;
    target: string;
    time_limit_sessions: number;
    sizing: string;
    defensive_when: string;
    costs_bps_per_side: number;
    slippage_bps: number;
    idle_cash?: string | null;
  };
  backtest_preview: PaperPreview | null;
  unavailable_reason?: string;
  account: null | {
    key: string;
    inception_session: string;
    last_session: string | null;
    start_capital: number;
    value: number | null;
    cash: number | null;
    cash_pct: number | null;
    holdings_value: number | null;
    invested_pct: number | null;
    total_pnl: number | null;
    total_pnl_pct: number | null;
    realized_pnl: number | null;
    unrealized_pnl: number | null;
    dividends: number | null;
    today_pnl: number | null;
    today_note: string;
    expected_now: number | null;
    vs_target: number | null;
    weeks_elapsed: number | null;
    peak_value: number | null;
    drawdown_pct: number | null;
    valued_with: string;
    updated_at_utc: string | null;
    close_value: number | null;
  };
  strategy?: {
    key: string | null;
    name: string | null;
    rule: string | null;
    since: string | null;
    reason: string | null;
    reviewed: string;
    risk_level: string;
    risk_reasons: string[];
    risk_desk: RiskDeskDirective | null;
    regime: string | null;
    mode?: "single" | "multi";
    approved?: { key: string; name: string; stage: string | null }[];
  };
  by_strategy?: {
    label: string;
    rows: {
      key: string;
      name: string;
      approved: boolean;
      stage: string | null;
      closed: number;
      wins: number;
      realized_pnl: number | null;
      open_positions: number;
      fill_ins: number;
      unrealized_pnl: number | null;
      total_pnl: number | null;
    }[];
    total: {
      closed: number;
      wins: number;
      realized_pnl: number | null;
      unrealized_pnl: number | null;
      total_pnl: number | null;
    };
  };
  compliance?: { rule: string; value: string; ok: boolean | null }[];
  compliance_note?: string;
  holdings?: PaperHolding[];
  pending_orders?: {
    symbol: string;
    side: "buy" | "sell";
    shares: number;
    reason: string;
    strategy: string;
    decided_on: string;
    filler: boolean;
    name: string | null;
    fills_at_local: string | null;
    price_now: number | null;
    price_now_kind: "close" | "delayed quote" | null;
    price_now_time_local: string | null;
    approx_value: number | null;
  }[];
  series?: PaperPoint[];
  weekly?: PaperWeek[];
  fills?: PaperFill[];
  decisions?: PaperDecision[];
  ai_review_status?: string;
  started?: boolean;
}

export type Severity = "CRITICAL" | "HIGH" | "MEDIUM" | "INFO";

export interface RiskAlert {
  key: string;
  severity: Severity;
  label: string;
  title: string;
  message: string;
  action: string;
  first_seen_utc: string | null;
  last_seen_utc: string | null;
}

export interface RiskDeskDirective {
  fillins_allowed: boolean;
  entries: "normal" | "minimum" | "halted";
  reasons: string[];
}

export interface RiskDeskStrategy {
  key: string;
  name: string;
  in_use: boolean;
  filler_source: boolean;
  trades: number;
  mean_r: number | null;
  lower_r: number | null;
  status: "proven" | "unproven" | "losing" | "too_few";
  status_text: string;
  recent_trades: number;
  recent_mean_r: number | null;
}

export interface RiskDeskYear {
  start: string;
  end: string;
  rules_pct: number | null;
  benchmark_pct: number | null;
  vs_benchmark_pts: number | null;
  max_drawdown_pct: number | null;
  weeks: number;
  weeks_at_target: number;
  label: "BACKTEST";
}

export interface RiskDeskResponse {
  plan?: "futures";
  generated_at_utc: string;
  enabled: boolean;
  push_min_severity: Severity;
  notes: string[];
  unavailable_reason?: string;
  market?: string;
  market_name?: string;
  currency?: string;
  as_of?: string;
  counts?: Record<Severity, number>;
  alerts?: RiskAlert[];
  resolved?: {
    key: string;
    severity: Severity;
    title: string;
    first_seen_utc: string;
    resolved_at_utc: string;
  }[];
  strategy_in_use?: { key: string | null; name: string | null; source: string };
  directive?: RiskDeskDirective & {
    headline: string;
    applies_from: string;
    in_force: RiskDeskDirective | null;
  };
  strategies?: RiskDeskStrategy[];
  account?: {
    started: boolean;
    return_pct: number | null;
    benchmark_return_pct: number | null;
    vs_benchmark_pts: number | null;
    drawdown_pct: number | null;
    sessions_behind: number;
    label: "PAPER";
  };
  benchmark_name?: string;
  years?: RiskDeskYear[];
  years_note?: string;
}

// -- Long/short futures plan (PAPER) -----------------------------------------------------

export type Side = "long" | "short";

export interface FuturesTest {
  avg_month_pct: number | null;
  months_positive: number | null;
  months_at_target: number | null;
  best_month_pct: number | null;
  worst_month_pct: number | null;
  worst_fall_pct: number;
  trades: number;
  win_rate: number | null;
  profit_by_side: Record<Side, number>;
}

/** Live rules against frozen ones on sessions after the rules were fixed. */
export interface FuturesRace {
  start: string;
  sessions: number;
  runners: {
    key: string;
    name: string;
    profit: number;
    pct: number;
    worst_fall_pct: number;
    trades: number;
    win_rate: number | null;
  }[];
}
export interface FuturesInputs {
  files: Record<string, string>;
  ranked: number;
  tradable: number;
  untraded: string[];
  margins_as_of: string;
}

export interface OutlookRow {
  symbol: string;
  place: number;
  stands_out: string;
  own: string | null;
}

export interface SeasonRow {
  symbol: string;
  avg_pct: number;
  beat: number;
  years: number;
}

export interface FuturesOutlook {
  day: string;
  stocks: number;
  market: { swings: "calm" | "normal" | "jumpy"; rising: boolean };
  best: OutlookRow[];
  worst: OutlookRow[];
  season: { month: number; best: SeasonRow[]; worst: SeasonRow[] };
}

export interface FuturesResponse {
  plan: "futures";
  outlook?: FuturesOutlook | null;
  next_open_utc?: string | null;
  session_seen?: boolean;
  own_strategies?: {
    symbol: string;
    rules: { words: string; cases: number; strength: number }[];
  }[];
  label: "PAPER";
  capital: number;
  margin_cap: number;
  target_per_month: number;
  rules: string[];
  unavailable_reason?: string;
  account?: {
    value: number;
    total_pnl: number;
    total_pnl_pct: number | null;
    month_pnl: number;
    month_left_to_target: number;
    margin_used: number;
    leaning?: number;
    if_every_stop?: number;
    contract_value: number;
    backup: number;
    opened: string;
    as_of: string;
    live: boolean;
    paused_this_month: boolean;
    stopped: boolean;
  };
  positions?: {
    symbol: string;
    side: Side;
    lots: number;
    shares: number;
    contract: string;
    entry_date: string;
    entry_price: number;
    price: number;
    price_as_of_utc: string | null;
    stop: number;
    target: number | null;
    margin: number;
    pnl: number;
    loss_at_stop: number;
    sessions: number;
    max_hold: number;
    strategy: string;
    strategy_name: string;
    charges: number;
    close_price: number;
    close_spot: number | null;
    close_pnl: number;
    rank?: number | null;
    keep_rank?: number | null;
  }[];
  orders?: {
    symbol: string;
    action: "open" | "close";
    side: Side;
    lots: number;
    shares: number;
    contract: string;
    reason: string;
    strategy_name: string;
    exit_check?: ExitCheck | null;
  }[];
  by_strategy?: {
    rows: {
      key: string;
      name: string;
      status: "trial" | "approved" | "stopped";
      closed: number;
      wins: number;
      realised: number;
      open: number;
      total: number;
    }[];
  };
  charges?: {
    first_lot: number | null;
    extra_lot: number;
    total: number;
    month: number;
    trades: number;
    rows: {
      date: string;
      symbol: string;
      action: "open" | "close";
      side: "long" | "short";
      lots: number;
      charges: number;
      estimate?: boolean | null;
    }[];
  };
  months?: { month: string; profit: number; pct: number | null }[];
  fills?: {
    date: string;
    symbol: string;
    action: "open" | "close";
    side: Side;
    shares: number;
    price: number;
    pnl: number | null;
    estimate?: boolean;
    reason: string;
  }[];
  plays?: {
    key: string;
    name: string;
    status: "trial" | "approved";
    stop_atr: number;
    target_r: number | null;
    max_hold: number;
    description: string;
    backtest: FuturesTest | null;
  }[];
  backtest?: {
    from: string;
    to: string;
    book: FuturesTest;
    recent?: FuturesTest & { from: string; shaken_avg_pct: number };
    race?: FuturesRace;
    /** A new account opened every month and followed for a year, with every limit on. */
    fresh?: FreshStarts & { recent?: FreshStarts };
    stocks: number;
    ever: number;
    shaken: {
      runs: number;
      avg_month_pct: number;
      low: number;
      high: number;
      worst_fall_pct: number;
    };
    compare: {
      index_month_pct: number | null;
      random_month_pct?: number;
      random_best_pct?: number;
      random_runs?: number;
    };
    years: { year: string; profit: number; pct: number }[];
    months: { month: string; profit: number; pct: number }[];
  };
  inputs?: FuturesInputs | null;
  /** What a big week in another market would do to the open trades, worst first. */
  shocks?: WorldShock[];
  /** Tonight's place of every ranked stock: 0 worst, 1 best. */
  ranks?: Record<string, number>;
  lab?: {
    latest_day: string | null;
    ideas_tried: number;
    approved: number;
    message: string | null;
    report_url: string | null;
  } | null;
}

export interface FreshStarts {
  accounts: number;
  /** Share of accounts that ended their first year in loss. */
  lost?: number;
  /** The deepest point below the starting money, percent. */
  lowest_pct?: number;
  year_pct?: number;
  worst_year_pct?: number;
}

export interface WorldShock {
  key: string;
  name: string;
  rate: boolean;
  move_pct: number;
  effect: number;
  most: string | null;
}

/** world.json: the second paper account, whose ranking also reads other markets. */
export interface WorldSide {
  since_start: number | null;
  value: number | null;
  total_pnl: number | null;
  month_pnl: number | null;
  trades_open: number;
  if_every_stop: number | null;
  avg_month_pct: number | null;
  recent_month_pct: number | null;
  worst_fall_pct: number | null;
  months_at_target: number | null;
}
export interface WorldMarket {
  key: string;
  name: string;
  group: string;
  rate: boolean;
  same_day: boolean;
  price: number;
  price_date: string;
  day_pct: number | null;
  week_pct: number | null;
  month_pct: number | null;
}
export interface WorldLink {
  stock: string;
  market: string;
  corr: number;
  z: number;
  same_years: number;
  years: number;
  last3: number;
  effect_pct: number;
}
export interface WorldEvidence {
  name: string;
  cells: { sessions: number; corr: number; t: number }[];
}
export interface WorldDebate {
  date: string;
  asked: number;
  summary: string;
  members: { name: string; first: string; last: string; says: string; judge: string }[];
  links: { stock: string; market: string; said: string; by: string; result: string; corr: number }[];
  ideas: { idea: string; month_pct: number; result: string }[];
}
export interface WorldResponse {
  account: FuturesResponse;
  exits: ExitsResponse;
  risk: RiskDeskResponse;
  compare: { from: string | null; plain: WorldSide; world: WorldSide };
  debate: WorldDebate | null;
  world: {
    day: string;
    made_at_utc: string;
    final: boolean;
    opens: string;
    waiting: string[];
    markets: WorldMarket[];
    effects: {
      symbol: string;
      held: boolean;
      effect_pct: number;
      from: { market: string; name: string; moved_pct: number; effect_pct: number }[];
    }[];
    connections: {
      from: string;
      to: string;
      weeks: number;
      stocks: number;
      pairs: number;
      bar: number;
      strong_share: number;
      strong_share_luck: number;
      unstable: number;
      links: WorldLink[];
      nifty: { market: string; corr: number | null; last3: number | null }[];
    };
    evidence: { rows: WorldEvidence[]; groups: WorldEvidence[]; years: Record<string, number> };
    stops: {
      limit: number | null;
      live: boolean;
      runs: number;
      net: number;
      avg_month_pct: number;
      recent_month_pct: number;
      worst_month_pct: number;
      worst_fall_pct: number;
    }[];
  } | null;
}

/** exits.json: the exit department (docs/FUTURES_PLAN.md). */
export interface StudyCell {
  mean: number | null;
  t: number | null;
}
export interface ExitStudy {
  exits: number;
  runs?: number;
  from?: string;
  to?: string;
  horizons?: number[];
  after?: {
    group: string;
    exits: number;
    moves: StudyCell[];
    /** Percent from the entry while it was held: at best, at worst, at the exit. */
    best?: number | null;
    worst?: number | null;
    made?: number | null;
  }[];
  swap_horizons?: number[];
  swaps?: {
    group: string;
    swaps: number;
    moves: (StudyCell & { old: number | null; new: number | null; better: number | null })[];
  }[];
}
export interface ExitRow {
  key: string;
  symbol: string;
  side: Side;
  lots: number;
  shares: number;
  opened: string;
  closed: string;
  exit_price: number;
  pnl: number;
  reason: string;
  estimate: boolean;
  sessions: number;
  kept_gain: number | null;
  move_pct: number | null;
  judged_move_pct: number | null;
  result: "waiting" | "too early" | "right" | "no difference";
  replaced_by: string | null;
  /** The move that counts as a real difference for this stock. */
  band_pct?: number | null;
  /** What the replacement made more than keeping this trade would have. */
  replacement_ahead?: number | null;
  best_pct?: number | null;
  worst_pct?: number | null;
  made_pct?: number | null;
  path: [string, number][];
  price: number | null;
  price_as_of_utc: string | null;
  close_spot: number | null;
}
export interface ExitComparison {
  key: string;
  symbol: string;
  side: Side;
  opened: string;
  closed: string | null;
  pnl: number;
  position: NonNullable<FuturesResponse["positions"]>[number] | null;
  rivals: {
    symbol: string;
    side: Side;
    shares: number;
    closed: string;
    direct: boolean;
    start_price: number | null;
    gain: number | null;
    price: number | null;
    price_as_of_utc: string | null;
    close_spot: number | null;
  }[];
}
export interface ExitCheck {
  replaces: string | null;
  why_sold: string | null;
  past: { sessions: number; swaps: number; better_by_pct: number | null; t: number | null } | null;
}
export interface ExitsResponse {
  as_of?: string;
  unavailable_reason?: string | null;
  rule: string[];
  rule_changed_on: string | null;
  judge_after: number;
  no_difference_pct: number;
  follow_sessions: number;
  study: ExitStudy | null;
  verdict: {
    exits: number;
    judged: number;
    needed: number;
    too_early: number;
    right: number;
    no_difference: number;
    avg_after_pct: number | null;
    missed: number;
    avoided: number;
    /** How much more the replacements made than keeping the judged stocks would have. */
    swaps_ahead?: number;
    state: "too few exits" | "too early" | "right" | "no pattern" | "worth it";
  } | null;
  debate: {
    day: string;
    models: number;
    invited: number;
    rounds: number;
    requests: number;
    tested: number;
    tested_ever: number;
    approved: string | null;
    best: {
      id: string;
      change: Record<string, number>;
      why: string;
      avg_month_pct: number;
      gain_pct: number;
      worst_fall_pct: number;
      result: "approved" | "rejected";
      failed: string[];
    }[];
    conclusions: { label: string; timing?: string; wrong?: string; prevent?: string }[];
    judge: string | null;
    report_url: string | null;
  } | null;
  orders: NonNullable<FuturesResponse["orders"]>;
  exits: ExitRow[];
  comparisons: ExitComparison[];
}

/** paper.json holds the futures plan while it is on, otherwise the share account. */
export const asFutures = (data: PaperResponse | FuturesResponse | null): FuturesResponse | null =>
  data && "plan" in data && data.plan === "futures" ? data : null;

/** A hosted snapshot build reads exported JSON files instead of calling the backend. */
export const SNAPSHOT = import.meta.env.VITE_STATIC === "1";

const safeName = (symbol: string) => symbol.replace(/[^A-Za-z0-9.-]/g, "_");
const SESSIONS = 260;

export type StatusResponse = SourcesStatus & { snapshot?: SiteSnapshot };

export const screens = {
  status: () =>
    request<StatusResponse>(
      SNAPSHOT ? "./data/status.json" : "/api/sources/status",
    ),
  /** Always asks the server: used to notice that a newer build has been published. */
  statusFresh: () =>
    request<StatusResponse>(
      SNAPSHOT ? "./data/status.json" : "/api/sources/status",
      {},
      true,
    ),
  quotes: () =>
    request<QuotesResponse>(SNAPSHOT ? "./data/quotes.json" : "/api/quotes"),
  stocks: () =>
    request<StocksResponse>(SNAPSHOT ? "./data/stocks.json" : "/api/stocks"),
  risk: () =>
    request<RiskResponse>(SNAPSHOT ? "./data/risk.json" : "/api/risk"),
  strategies: () =>
    request<StrategiesResponse>(
      SNAPSHOT ? "./data/strategies.json" : "/api/strategies",
    ),
  account: () =>
    request<PaperResponse | FuturesResponse>(
      SNAPSHOT ? "./data/paper.json" : "/api/paper",
    ),
  paper: () =>
    request<PaperResponse>(SNAPSHOT ? "./data/paper.json" : "/api/paper"),
  riskdesk: () =>
    request<RiskDeskResponse>(
      SNAPSHOT ? "./data/riskdesk.json" : "/api/riskdesk",
    ),
  exits: () => request<ExitsResponse>(SNAPSHOT ? "./data/exits.json" : "/api/exits"),
  world: () => request<WorldResponse>(SNAPSHOT ? "./data/world.json" : "/api/world"),
  symbol: async (symbol: string): Promise<SymbolBundle> => {
    if (SNAPSHOT)
      return request<SymbolBundle>(`./data/symbols/${safeName(symbol)}.json`);
    const [prices, indicators, insight] = await Promise.all([
      api.prices(symbol, SESSIONS),
      api.indicators(symbol, SESSIONS),
      request<Insight>(`/api/symbols/${sym(symbol)}/insight`),
    ]);
    return { prices, indicators, insight };
  },
};
