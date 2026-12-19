"""Risk desk: verdicts on whether a strategy has an edge, and the directives the paper
account must follow. Pure: no network, no DB, no I/O.

A strategy's edge is the average net R of its trades that entered within the lookback and
had closed by the decision date (no look-ahead). Its lower bound is the mean minus
`z` standard errors. Trades overlap in time and their results are correlated, so the true
uncertainty is larger than this bound says: it is a minimum bar, not a guarantee.

Statuses:
- "proven": lower bound above zero.
- "unproven": average above zero, lower bound not.
- "losing": average at or below zero.
- "too_few": fewer trades than the minimum; nothing can be said.

Directives for the paper account:
- Fill-ins (stocks bought only to satisfy the holdings and cash rules) are allowed only
  when the model that picks them has the required status. Otherwise they are blocked and
  the cash limit is suspended: cash may sit idle.
- New entries of the chosen strategy: normal size when proven, the minimum size when
  unproven, none when losing or too few trades.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

PROVEN = "proven"
UNPROVEN = "unproven"
LOSING = "losing"
TOO_FEW = "too_few"

ENTRIES_NORMAL = "normal"
ENTRIES_MINIMUM = "minimum"
ENTRIES_HALTED = "halted"

STATUS_TEXT = {
    PROVEN: "edge above zero",
    UNPROVEN: "positive but could be zero",
    LOSING: "losing",
    TOO_FEW: "too few trades",
}

CRITICAL = "CRITICAL"
HIGH = "HIGH"
MEDIUM = "MEDIUM"
INFO = "INFO"
SEVERITY_ORDER = {CRITICAL: 0, HIGH: 1, MEDIUM: 2, INFO: 3}


@dataclass(frozen=True)
class Edge:
    trades: int
    mean_r: float | None
    lower_r: float | None
    status: str

    def text(self) -> str:
        if self.mean_r is None:
            return f"{self.trades} trades, {STATUS_TEXT[self.status]}"
        lower = f", lower bound {self.lower_r:+.2f} R" if self.lower_r is not None else ""
        return f"{self.mean_r:+.2f} R per trade over {self.trades} trades{lower}"


def edge(r_multiples: Sequence[float], min_trades: int, z: float) -> Edge:
    rs = [float(r) for r in r_multiples if r is not None and math.isfinite(r)]
    n = len(rs)
    if n == 0:
        return Edge(0, None, None, TOO_FEW)
    mean = statistics.fmean(rs)
    lower = mean - z * statistics.stdev(rs) / math.sqrt(n) if n > 1 else None
    if n < min_trades:
        return Edge(n, mean, lower, TOO_FEW)
    if mean <= 0:
        return Edge(n, mean, lower, LOSING)
    if lower is None or lower <= 0:
        return Edge(n, mean, lower, UNPROVEN)
    return Edge(n, mean, lower, PROVEN)


@dataclass(frozen=True)
class Directive:
    """What the risk desk allows the paper account to do at one close."""

    fillins_allowed: bool = True
    entries: str = ENTRIES_NORMAL
    reasons: tuple[str, ...] = ()

    def key(self) -> tuple[bool, str]:
        return self.fillins_allowed, self.entries

    def headline(self) -> str:
        parts = [
            "fill-ins allowed" if self.fillins_allowed else "fill-ins blocked, cash may sit idle",
            {
                ENTRIES_NORMAL: "strategy entries at normal size",
                ENTRIES_MINIMUM: "strategy entries at the minimum size",
                ENTRIES_HALTED: "no new strategy entries",
            }[self.entries],
        ]
        return "; ".join(parts)


def directive(
    strategy_key: str | None,
    edges: Mapping[str, Edge],
    filler_source: str,
    fillins_need: str,
    names: Mapping[str, str],
) -> Directive:
    """The directive for one close, from edges measured on trades closed by that close."""
    reasons: list[str] = []
    source = edges.get(filler_source, Edge(0, None, None, TOO_FEW))
    allowed_statuses = {PROVEN} if fillins_need == PROVEN else {PROVEN, UNPROVEN}
    fillins = source.status in allowed_statuses
    if not fillins:
        reasons.append(
            f"Fill-ins blocked: {names.get(filler_source, filler_source)}, which picks them, "
            f"is {STATUS_TEXT[source.status]} ({source.text()})."
        )
    if strategy_key is None:
        entries = ENTRIES_HALTED
        reasons.append("No strategy is chosen yet, so no strategy entries.")
    else:
        own = edges.get(strategy_key, Edge(0, None, None, TOO_FEW))
        name = names.get(strategy_key, strategy_key)
        if own.status == PROVEN:
            entries = ENTRIES_NORMAL
        elif own.status == UNPROVEN:
            entries = ENTRIES_MINIMUM
            reasons.append(
                f"{name} entries at the minimum size: its edge could be zero ({own.text()})."
            )
        else:
            entries = ENTRIES_HALTED
            reasons.append(f"{name} entries halted: {STATUS_TEXT[own.status]} ({own.text()}).")
    return Directive(fillins, entries, tuple(reasons))


# -- alerts ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Alert:
    key: str  # stable while the same condition lasts, for deduplication
    severity: str
    label: str  # BACKTEST | PAPER | RULE | DATA
    title: str
    message: str
    action: str


@dataclass(frozen=True)
class HoldingView:
    symbol: str
    entry_date: str
    close: float
    stop: float
    atr: float | None
    shares: int
    filler: bool


@dataclass(frozen=True)
class YearResult:
    start: str
    end: str
    rules_pct: float | None
    benchmark_pct: float | None
    max_drawdown_pct: float | None
    weeks: int
    weeks_at_target: int


@dataclass(frozen=True)
class Snapshot:
    """Everything the alert rules look at, as plain values."""

    as_of: str
    currency: str
    strategy_key: str | None
    edges: Mapping[str, Edge]
    recent: Mapping[str, tuple[int, float | None]]  # key -> (trades, mean R) newest closed
    directive: Directive
    risk_level: str
    risk_reasons: tuple[str, ...]
    account_started: bool
    account_return_pct: float | None
    benchmark_return_pct: float | None
    account_drawdown_pct: float | None
    sessions_behind: int
    holdings: tuple[HoldingView, ...]
    pending_fillins: int
    years: tuple[YearResult, ...]
    target_per_week: float
    target_per_year_pct: float
    benchmark_name: str
    idle_cash_in_index: bool = False  # idle cash already held in the index fund (approved)


@dataclass(frozen=True)
class Thresholds:
    filler_source: str
    recent_trades: int
    recent_decay_r: float
    account_drawdown_alert_pct: float
    lag_vs_benchmark_alert_pct: float
    stop_warning_atr: float
    min_weight_pct: float
    max_cash_pct: float
    min_positions: int


def _money(value: float, currency: str) -> str:
    return f"{value:,.0f} {currency}"


def build_alerts(s: Snapshot, t: Thresholds, names: Mapping[str, str]) -> list[Alert]:
    """The risk desk's alerts, most severe first. Wording is deliberately blunt."""
    out: list[Alert] = []
    name = names.get(s.strategy_key or "", s.strategy_key or "none")

    # The strategy the paper account uses.
    if s.strategy_key is not None:
        own = s.edges.get(s.strategy_key, Edge(0, None, None, TOO_FEW))
        if own.status == LOSING:
            out.append(
                Alert(
                    f"strategy-halted:{s.strategy_key}",
                    CRITICAL,
                    "BACKTEST",
                    f"{name} is losing money. New entries halted.",
                    f"Over the last year its trades averaged {own.text()} (BACKTEST, after "
                    "costs). The paper account opens nothing new with it until that turns "
                    "positive. Open positions keep their stops and targets.",
                    "Do not trade its signals with real money.",
                )
            )
        elif own.status == TOO_FEW:
            out.append(
                Alert(
                    f"strategy-halted:{s.strategy_key}",
                    HIGH,
                    "BACKTEST",
                    f"{name} has too few trades to judge. New entries halted.",
                    f"Only {own.trades} closed trades in the last year; nothing can be said "
                    "about its edge.",
                    "Wait for more evidence. Do not trade its signals with real money.",
                )
            )
        elif own.status == UNPROVEN:
            out.append(
                Alert(
                    f"strategy-unproven:{s.strategy_key}",
                    MEDIUM,
                    "BACKTEST",
                    f"{name}: edge unproven. Minimum size only.",
                    f"{own.text()} over the last year (BACKTEST). The lower bound is not above "
                    f"zero, so the real edge could be zero. New positions use the "
                    f"{t.min_weight_pct:g}% minimum.",
                    "Treat its signals as a test, not a reason to trade real money.",
                )
            )
        recent_n, recent_r = s.recent.get(s.strategy_key, (0, None))
        if (
            recent_r is not None
            and recent_n >= t.recent_trades
            and recent_r <= t.recent_decay_r
            and own.mean_r is not None
        ):
            out.append(
                Alert(
                    f"decay:{s.strategy_key}",
                    HIGH,
                    "BACKTEST",
                    f"{name} is getting worse.",
                    f"Its newest {recent_n} closed trades averaged {recent_r:+.2f} R, against "
                    f"{own.mean_r:+.2f} R over the year (BACKTEST). Whatever worked has stopped "
                    "working lately.",
                    "Expect the weekly re-choice to drop it. Do not add real money to it.",
                )
            )

    # Fill-ins.
    if not s.directive.fillins_allowed:
        source = s.edges.get(t.filler_source, Edge(0, None, None, TOO_FEW))
        pending = (
            f" {s.pending_fillins} fill-in orders decided earlier are still waiting."
            if s.pending_fillins
            else ""
        )
        out.append(
            Alert(
                "fillins-blocked",
                HIGH,
                "BACKTEST",
                "Fill-ins blocked. Cash may sit idle.",
                f"{names.get(t.filler_source, t.filler_source)} picks the fill-ins and is "
                f"{STATUS_TEXT[source.status]} over the last year ({source.text()}). Buying "
                f"stocks only to meet the {t.max_cash_pct:g}% cash limit and the "
                f"{t.min_positions}-stock minimum lost money, so both rules are suspended."
                + pending,
                "Nothing to do: the paper account obeys. Expect more cash and fewer holdings.",
            )
        )

    # No strategy at all has a proven edge.
    rated = [(k, e) for k, e in s.edges.items() if e.mean_r is not None and e.status != TOO_FEW]
    if rated and not any(e.status == PROVEN for _, e in rated):
        best_key, best = max(rated, key=lambda item: item[1].mean_r or -math.inf)
        out.append(
            Alert(
                "no-proven-strategy",
                HIGH,
                "BACKTEST",
                "No strategy has a proven edge.",
                f"None of the {len(s.edges)} strategies has a lower bound above zero over the "
                f"last year. The best is {names.get(best_key, best_key)} at {best.text()}.",
                "Do not trade any of these strategies with real money yet.",
            )
        )

    # The rules against simply holding the index, year by year.
    compared = [y for y in s.years if y.rules_pct is not None and y.benchmark_pct is not None]
    if compared:
        behind = [y for y in compared if (y.rules_pct or 0) < (y.benchmark_pct or 0)]
        detail = "; ".join(
            f"{y.start[:7]} to {y.end[:7]}: rules {y.rules_pct:+.1f}%, "
            f"{s.benchmark_name} {y.benchmark_pct:+.1f}%"
            for y in compared
        )
        if len(behind) == len(compared):
            out.append(
                Alert(
                    "trails-index",
                    HIGH,
                    "BACKTEST",
                    f"Holding the {s.benchmark_name} beat these rules in every year tested.",
                    f"Rules replayed from a fresh account, {len(compared)} years: {detail}.",
                    (
                        f"Idle cash is already held in a {s.benchmark_name} index fund. The "
                        "strategies themselves still trail the index: keep their sizes small."
                    )
                    if s.idle_cash_in_index
                    else (
                        f"Suggestion: park idle cash in a {s.benchmark_name} index fund instead "
                        "of leaving it idle. That changes the account's rules, so it needs your "
                        "approval."
                    ),
                )
            )
        elif len(behind) * 2 > len(compared):
            out.append(
                Alert(
                    "trails-index",
                    MEDIUM,
                    "BACKTEST",
                    f"The {s.benchmark_name} beat these rules in {len(behind)} of "
                    f"{len(compared)} years.",
                    f"Rules replayed from a fresh account: {detail}.",
                    "Judge the account against the index, not against the target line.",
                )
            )
        latest = compared[0]
        if latest.weeks and latest.weeks_at_target * 4 < latest.weeks:
            best_year = max(compared, key=lambda y: y.rules_pct or -math.inf)
            out.append(
                Alert(
                    "target-unrealistic",
                    HIGH,
                    "BACKTEST",
                    f"The {_money(s.target_per_week, s.currency)} a week target is not realistic.",
                    f"It needs about {s.target_per_year_pct:.0f}% a year. Replayed over the "
                    f"last year the rules reached it in {latest.weeks_at_target} of "
                    f"{latest.weeks} weeks. The best year tested returned "
                    f"{best_year.rules_pct:+.1f}%.",
                    "Judge the account against the index. Sizing never chases the target.",
                )
            )

    # The paper account itself.
    if s.account_started:
        if (
            s.account_drawdown_pct is not None
            and s.account_drawdown_pct >= t.account_drawdown_alert_pct
        ):
            out.append(
                Alert(
                    "account-drawdown",
                    CRITICAL,
                    "PAPER",
                    f"Paper account is {s.account_drawdown_pct:.1f}% below its peak.",
                    f"The alert level is {t.account_drawdown_alert_pct:g}%. Losses on this "
                    "scale mean the rules are not working in this market.",
                    "Stop and review before trusting any signal. Do not add real money.",
                )
            )
        if (
            s.account_return_pct is not None
            and s.benchmark_return_pct is not None
            and s.benchmark_return_pct - s.account_return_pct >= t.lag_vs_benchmark_alert_pct
        ):
            gap = s.benchmark_return_pct - s.account_return_pct
            out.append(
                Alert(
                    "account-lags-index",
                    HIGH,
                    "PAPER",
                    f"Paper account trails the {s.benchmark_name} by {gap:.1f} points.",
                    f"Since it opened: account {s.account_return_pct:+.1f}%, "
                    f"{s.benchmark_name} {s.benchmark_return_pct:+.1f}%.",
                    "The rules are costing money compared with doing nothing clever.",
                )
            )
        for h in s.holdings:
            if h.atr is None or h.atr <= 0 or h.close <= 0:
                continue
            gap_atr = (h.close - h.stop) / h.atr
            if gap_atr <= t.stop_warning_atr:
                pct = (h.close / h.stop - 1) * 100.0
                loss = h.shares * (h.close - h.stop)
                out.append(
                    Alert(
                        f"near-stop:{h.symbol}:{h.entry_date}",
                        HIGH,
                        "PAPER",
                        f"{h.symbol} is {pct:.1f}% above its stop.",
                        f"Close {h.close:,.2f}, stop {h.stop:,.2f} ({gap_atr:.1f} ATR away). "
                        f"Hitting it costs about a further {_money(loss, s.currency)}; a gap "
                        "below the stop costs more.",
                        "The paper account exits automatically. If you hold it for real, "
                        "check your own stop now.",
                    )
                )
        if s.sessions_behind >= 2:
            out.append(
                Alert(
                    "paper-stale",
                    HIGH,
                    "DATA",
                    f"Paper account is {s.sessions_behind} sessions behind.",
                    "Completed sessions have not been processed, so the account and these "
                    "alerts are out of date.",
                    "Check the scheduled job on GitHub (Actions tab).",
                )
            )
    if s.risk_level != "Normal" and s.risk_reasons:
        out.append(
            Alert(
                "defensive",
                MEDIUM,
                "RULE",
                "Risk level is Defensive.",
                "; ".join(s.risk_reasons).capitalize() + ". New positions use the minimum size "
                "and exposure is cut.",
                "Expect smaller positions until the warning clears.",
            )
        )
    return sorted(out, key=lambda a: (SEVERITY_ORDER[a.severity], a.key))


# -- approval gate for new strategies (strategy lab) -------------------------------------
#
# A strategy is approved only if (1) its development + validation trades clear an edge bar
# that rises with the number of ideas ever tried (Bonferroni: z = inverse normal of
# 1 - alpha / trials), it beats the current model in both periods, its profit is not carried
# by three stocks and most years are positive; and then (2) it holds up on the final test
# period, which no model has seen. Overlapping trades make the standard error too small, so
# even this bar is a minimum, not a guarantee.


@dataclass(frozen=True)
class GateRules:
    alpha: float
    min_trades: int
    min_edge_vs_baseline_r: float
    max_top3_profit_share: float
    min_positive_years_share: float
    final_min_trades: int
    final_keep_fraction: float


@dataclass(frozen=True)
class Screen:
    passed: bool
    trials: int
    z: float
    trades: int
    mean_r: float | None
    lower_bound_r: float | None
    checks: tuple[tuple[str, bool], ...]

    def failed(self) -> list[str]:
        return [text for text, ok in self.checks if not ok]


def trial_z(alpha: float, trials: int) -> float:
    """One-sided z for a family-wise error of `alpha` over `trials` ideas (Bonferroni)."""
    from statistics import NormalDist

    return NormalDist().inv_cdf(1 - alpha / max(1, trials))


def clustered_standard_error(values: Sequence[float], groups: Sequence[str]) -> float | None:
    """Standard error of the mean when values in the same group move together (cluster-robust,
    with the G / (G - 1) small-sample factor). Trades entered in the same week share the same
    market, so they are one group: 100 stocks bought on the same day are not 100 independent
    results. None with fewer than two groups."""
    n = len(values)
    clusters = set(groups)
    if n < 2 or len(clusters) < 2 or len(groups) != n:
        return None
    mean = statistics.fmean(values)
    sums: dict[str, float] = {}
    for value, group in zip(values, groups, strict=True):
        sums[group] = sums.get(group, 0.0) + (value - mean)
    g = len(clusters)
    variance = g / (g - 1) * sum(v * v for v in sums.values()) / (n * n)
    return math.sqrt(variance)


def screen(
    r_multiples: Sequence[float],
    edge_dev_r: float | None,
    edge_validation_r: float | None,
    top3_share: float | None,
    expectancy_by_year: Mapping[str, float],
    trials: int,
    rules: GateRules,
    groups: Sequence[str] | None = None,
) -> Screen:
    """`groups` (each trade's entry week) makes the standard error cluster-robust; the larger
    of that and the plain standard error is used, so grouping never loosens the bar."""
    z = trial_z(rules.alpha, trials)
    n = len(r_multiples)
    mean = statistics.fmean(r_multiples) if n else None
    lower = None
    if n >= 2 and mean is not None:
        plain = statistics.stdev(r_multiples) / math.sqrt(n)
        grouped = clustered_standard_error(r_multiples, groups) if groups is not None else None
        lower = mean - z * max(plain, grouped or 0.0)
    years = list(expectancy_by_year.values())
    positive_share = sum(1 for v in years if v > 0) / len(years) if years else 0.0
    checks = (
        (f"at least {rules.min_trades} closed trades (has {n})", n >= rules.min_trades),
        (
            f"edge bar for {trials} tests counted (ideas tried plus re-tests): mean R - {z:.2f} x "
            f"standard error{' (trades grouped by entry week)' if groups is not None else ''} above 0 "
            f"(lower bound {lower:+.3f}R)"
            if lower is not None
            else "edge bar: too few trades",
            lower is not None and lower > 0,
        ),
        (
            f"beats the current model on development by at least {rules.min_edge_vs_baseline_r:g}R "
            f"({edge_dev_r if edge_dev_r is not None else 'n/a'})",
            edge_dev_r is not None and edge_dev_r >= rules.min_edge_vs_baseline_r,
        ),
        (
            f"beats the current model on validation by at least {rules.min_edge_vs_baseline_r:g}R "
            f"({edge_validation_r if edge_validation_r is not None else 'n/a'})",
            edge_validation_r is not None and edge_validation_r >= rules.min_edge_vs_baseline_r,
        ),
        (
            f"best three stocks under {rules.max_top3_profit_share:.0%} of profit ({top3_share})",
            top3_share is not None and top3_share < rules.max_top3_profit_share,
        ),
        (
            f"at least {rules.min_positive_years_share:.0%} of years positive ({positive_share:.0%})",
            positive_share >= rules.min_positive_years_share,
        ),
    )
    return Screen(
        all(ok for _, ok in checks),
        trials,
        round(z, 3),
        n,
        round(mean, 4) if mean is not None else None,
        round(lower, 4) if lower is not None else None,
        checks,
    )


def final_test(
    r_multiples: Sequence[float], development_mean_r: float, rules: GateRules
) -> tuple[str, str]:
    """'approved', 'failed' or 'waiting' (too few final-test trades yet), with the reason."""
    n = len(r_multiples)
    if n < rules.final_min_trades:
        return (
            "waiting",
            f"only {n} closed trades in the final test period (needs {rules.final_min_trades})",
        )
    mean = statistics.fmean(r_multiples)
    floor = rules.final_keep_fraction * development_mean_r
    if mean <= 0:
        return "failed", f"final test average {mean:+.3f}R over {n} trades is not positive"
    if mean < floor:
        return "failed", (
            f"final test average {mean:+.3f}R is below {rules.final_keep_fraction:.0%} of the "
            f"development and validation average ({development_mean_r:+.3f}R)"
        )
    return "approved", f"final test average {mean:+.3f}R over {n} trades"


def entry_overlap(a: Mapping[str, set[str]], b: Mapping[str, set[str]]) -> float:
    """Jaccard overlap of two strategies' entries, as (stock, ISO week) pairs. 1 = identical."""
    left = {(s, w) for s, weeks in a.items() for w in weeks}
    right = {(s, w) for s, weeks in b.items() for w in weeks}
    if not left and not right:
        return 0.0
    return len(left & right) / len(left | right)
