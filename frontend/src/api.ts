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

export const api = {
  ingest: () =>
    request<IngestResponse>("/api/ingest", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
    }),
};

// ---- Screens: stocks, risk analysis, strategy comparison -------------------------------

// -- Paper trading (PAPER account; BACKTEST preview) ------------------------------------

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
    /** 95% range of the average month when whole years are drawn again at random. */
    redrawn?: [number, number];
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

/** events.json: the two paper accounts that also read company results and block deals. */
export interface EventMark {
  symbol: string;
  held: boolean;
  push: number;
  rank: number;
  rank_without: number;
  results: { date: string; reacted: string; moved_pct: number; sessions_left: number } | null;
  block: { date: string; sold_crore: number } | null;
}
export interface EventsPair {
  key: "plain" | "world";
  from: string | null;
  account: FuturesResponse;
  risk: RiskDeskResponse;
  with_events: WorldSide;
  without: WorldSide;
  only_here: string[];
  only_there: string[];
  events: {
    day: string;
    made_at_utc: string;
    rules: { results_sessions: number; block_sessions: number; block_crore: number };
    stocks: EventMark[];
    upcoming: { symbol: string; date: string; held: boolean }[];
  } | null;
}
export interface EventsResponse {
  pairs: EventsPair[];
}

/** "Options": four PAPER accounts that sell options on ranked stocks. */
export type OptionAccountKey = "plain" | "world" | "events" | "world-events";
export interface OptionGap {
  real_pct: number;
  charged_pct: number;
}
export interface OptionPosition {
  symbol: string;
  kind: "put" | "call";
  strike: number;
  expiry: string;
  days_left: number;
  lots: number;
  shares: number;
  entry_date: string;
  sold_at: number;
  price: number;
  live: boolean;
  estimate: boolean;
  future: number;
  loses_beyond: number;
  pnl: number;
  time_pnl: number;
  margin: number;
  rank: number | null;
  reason: string;
  no_price: number;
  gap: OptionGap | null;
}
export interface OptionOrder {
  symbol: string;
  action: "open" | "close";
  kind: "put" | "call";
  strike: number;
  expiry: string;
  lots: number;
  shares: number;
  price: number;
  margin: number;
  rank: number | null;
  reason: string;
  gap: OptionGap | null;
}
export interface OptionFill {
  date: string;
  symbol: string;
  action: "open" | "close";
  kind: "put" | "call";
  strike: number;
  expiry: string;
  shares: number;
  price: number;
  pnl: number | null;
  reason: string;
  estimate: boolean;
}
export interface OptionTest {
  made_on: string;
  first: string;
  last: string;
  repeats: number;
  avg_month: number;
  recent_month: number;
  worst_month: number;
  worst_fall: number;
  months_up_pct: number;
  won_pct: number;
  trades_per_month: number;
}
export interface OptionAccount {
  key: OptionAccountKey;
  new_trades?: boolean;
  capital: number;
  margin_cap: number;
  month_loss_limit: number;
  keep_rank: number;
  rules: string[];
  backtest: OptionTest | null;
  account: {
    opened: string;
    as_of: string;
    seen_at_utc: string | null;
    value: number;
    total_pnl: number;
    total_pnl_pct: number;
    month_pnl: number;
    halted: boolean;
    margin_used: number;
    contract_value: number;
    premium_received: number;
    from_time: number;
    from_moves: number;
    costs: number;
    closed: number;
    won: number;
  } | null;
  next_open_utc?: string | null;
  positions?: OptionPosition[];
  orders?: OptionOrder[];
  fills?: OptionFill[];
  months?: { month: string; pnl: number }[];
  notes?: { date: string; title: string }[];
  shocks?: { move_pct: number; pnl: number; margin: number }[];
  /** Every stock moves 5% against us at once. */
  all_wrong?: { pnl: number; margin: number; value: number };
  gap?: (OptionGap & { options: number }) | null;
}
/** together.json: every PAPER account as if one person held them all. */
export interface TogetherResponse {
  as_of: string | null;
  accounts: {
    key: OptionAccountKey | "nifty";
    kind: "futures" | "options" | "nifty options";
    open: number;
    margin: number;
    pnl: number;
  }[];
  nifty?: { falls: number; rises: number } | null;
  trades: number;
  different: number;
  margin: number;
  pnl: number;
  one_stock_pct: number;
  stocks: {
    symbol: string;
    futures: number;
    options: number;
    gains_if: "rises" | "falls" | "mixed";
    worst: number;
    worst_if: "falls" | "rises";
  }[];
  more: number;
  wide_pct: number;
  all_wrong: number;
  market_down: number;
  market_up: number;
  orders?: number;
  after_orders?: {
    trades: number;
    different: number;
    margin: number;
    all_wrong: number;
    market_down: number;
    market_up: number;
  };
}

export interface NiftyOrder {
  date: string;
  time: string;
  action: "sell" | "buy";
  kind: "call" | "put";
  strike: number;
  shares: number;
  price: number;
  reason: string;
}

export interface NiftyTest {
  made_on: string;
  first: string;
  last: string;
  lots: number;
  avg_month: number;
  recent_month: number;
  low_month: number;
  high_month: number;
  worst_month: number;
  worst_day: number;
  worst_fall: number;
  months_up_pct: number;
  won_pct: number;
  trades: number;
  trades_per_month: number;
  double_gap_month: number;
  years: Record<string, number>;
}

/** The account that sells a call and a put on Nifty before its weekly expiry. */
export interface NiftyOptions {
  capital: number;
  margin_cap: number;
  lots: number;
  lot_size: number;
  sell_from: number;
  keep_from: number;
  rules: string[];
  backtest: NiftyTest | null;
  account: {
    opened: string;
    as_of: string;
    as_of_time: string | null;
    checked_at_utc: string;
    value: number;
    total_pnl: number;
    total_pnl_pct: number;
    month_pnl: number;
    day_pnl: number | null;
    margin_used: number;
    costs: number;
    closed: number;
    won: number;
  } | null;
  problem?: string | null;
  index?: number | null;
  next_sale?: { date: string; time: string; expiry: string } | null;
  gauge_now?: number | null;
  waiting_for_price?: boolean;
  open?: {
    expiry: string;
    opened: string;
    gauge: number | null;
    centre: number;
    shift_low: number;
    shift_high: number;
    lots: number;
    legs: {
      kind: "call" | "put";
      strike: number;
      shares: number;
      entry: number;
      price: number;
      pnl: number;
    }[];
    shocks: { move_pct: number; index: number; pnl: number }[];
  } | null;
  trades?: { expiry: string; pnl: number | null; orders: NiftyOrder[] }[];
  gauges?: { date: string; time: string; d: number; left: number | null }[];
  notes?: { date: string; title: string }[];
  months?: { month: string; pnl: number }[];
}

export interface OptionsResponse {
  nifty?: NiftyOptions | null;
  accounts: OptionAccount[];
}

/** paper.json holds the futures plan while it is on, otherwise the share account. */
export const asFutures = (data: FuturesResponse | null): FuturesResponse | null =>
  data && "plan" in data && data.plan === "futures" ? data : null;

/** A hosted snapshot build reads exported JSON files instead of calling the backend. */
export const SNAPSHOT = import.meta.env.VITE_STATIC === "1";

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
  account: () =>
    request<FuturesResponse>(
      SNAPSHOT ? "./data/paper.json" : "/api/paper",
    ),
  riskdesk: () =>
    request<RiskDeskResponse>(
      SNAPSHOT ? "./data/riskdesk.json" : "/api/riskdesk",
    ),
  exits: () => request<ExitsResponse>(SNAPSHOT ? "./data/exits.json" : "/api/exits"),
  world: () => request<WorldResponse>(SNAPSHOT ? "./data/world.json" : "/api/world"),
  events: () => request<EventsResponse>(SNAPSHOT ? "./data/events.json" : "/api/events"),
  together: () => request<TogetherResponse>(SNAPSHOT ? "./data/together.json" : "/api/together"),
  options: () => request<OptionsResponse>(SNAPSHOT ? "./data/options.json" : "/api/options"),
};
