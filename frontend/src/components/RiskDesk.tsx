// The risk desk: alerts, the directive the paper account follows, every strategy's edge,
// and the account's rules against the index. Display only: every figure comes from the
// backend (GET /api/riskdesk).
import type { ReactNode } from "react";
import type { RiskAlert, RiskDeskDirective, RiskDeskResponse, Severity } from "../api";
import { formatDate, formatInstant, formatNumber, signClass } from "../format";
import { BacktestTag, r, Section, signed } from "./bits";

const SEVERITY_WORD: Record<Severity, string> = {
  CRITICAL: "Critical",
  HIGH: "High",
  MEDIUM: "Medium",
  INFO: "Info",
};

const ENTRY_WORD: Record<RiskDeskDirective["entries"], string> = {
  normal: "normal size",
  minimum: "minimum size only",
  halted: "halted",
};

const STATUS_CHIP: Record<string, string> = {
  proven: "chip-buy",
  unproven: "chip-watch",
  losing: "chip-reject",
  too_few: "chip-none",
};

function LabelTag({ label }: { label: string }) {
  if (label === "BACKTEST") return <BacktestTag />;
  return <span className={`tag tag-${label.toLowerCase()}`}>{label}</span>;
}

export function AlertCard({ alert, zone }: { alert: RiskAlert; zone: string }) {
  return (
    <article className={`alert alert-${alert.severity.toLowerCase()}`}>
      <header className="alert-head">
        <span className={`severity severity-${alert.severity.toLowerCase()}`}>
          {SEVERITY_WORD[alert.severity]}
        </span>
        <h3>{alert.title}</h3>
        <LabelTag label={alert.label} />
      </header>
      <p>{alert.message}</p>
      <p className="alert-action">
        <strong>Do this:</strong> {alert.action}
      </p>
      {alert.first_seen_utc && (
        <p className="alert-meta">Raised {formatInstant(alert.first_seen_utc, zone)}</p>
      )}
    </article>
  );
}

/** One line at the top of every page when HIGH or CRITICAL alerts are active. */
export function AlertBanner({
  desk,
  onOpen,
}: {
  desk: RiskDeskResponse | null;
  onOpen: () => void;
}) {
  const alerts = (desk?.alerts ?? []).filter(
    (a) => a.severity === "CRITICAL" || a.severity === "HIGH",
  );
  if (alerts.length === 0) return null;
  const critical = alerts.some((a) => a.severity === "CRITICAL");
  return (
    <div className={`alert-banner ${critical ? "alert-banner-critical" : ""}`} role="alert">
      <strong>
        Risk desk: {alerts.length} {critical ? "critical / high" : "high"} alert
        {alerts.length === 1 ? "" : "s"}.
      </strong>{" "}
      <span>{alerts[0].title}</span>{" "}
      <button type="button" className="link-button" onClick={onOpen}>
        Read them
      </button>
    </div>
  );
}

function Directive({ desk }: { desk: RiskDeskResponse }) {
  const d = desk.directive;
  if (!d) return null;
  const inForce = d.in_force;
  return (
    <div className="directive">
      <div className="directive-row">
        <div>
          <div className="stat-label">Fill-ins</div>
          <div className={`stat-value ${d.fillins_allowed ? "" : "down"}`}>
            {d.fillins_allowed ? "Allowed" : "Blocked"}
          </div>
          <div className="stat-hint">
            {d.fillins_allowed
              ? "cash and holdings rules apply"
              : "cash limit and 5-stock minimum suspended"}
          </div>
        </div>
        <div>
          <div className="stat-label">New entries: {desk.strategy_in_use?.name ?? "none"}</div>
          <div className={`stat-value ${d.entries === "normal" ? "" : "down"}`}>
            {ENTRY_WORD[d.entries]}
          </div>
          <div className="stat-hint">strategy the paper account uses now</div>
        </div>
        <div>
          <div className="stat-label">Exits</div>
          <div className="stat-value">Never blocked</div>
          <div className="stat-hint">stops, targets, time limit, exit signals</div>
        </div>
      </div>
      {d.reasons.length > 0 && (
        <ul className="findings">
          {d.reasons.map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
      )}
      <p className="footnote">
        Applies from {d.applies_from}.{" "}
        {inForce
          ? `In force on the paper account now: fill-ins ${
              inForce.fillins_allowed ? "allowed" : "blocked"
            }, entries ${ENTRY_WORD[inForce.entries]}.`
          : "The paper account has not processed a close under the risk desk yet."}
      </p>
    </div>
  );
}

function Strategies({ desk }: { desk: RiskDeskResponse }) {
  const rows = desk.strategies ?? [];
  return (
    <div className="table-scroll">
      <table className="compare desk-table">
        <thead>
          <tr>
            <th>Strategy</th>
            <th>Verdict</th>
            <th className="num">Trades</th>
            <th className="num">Average</th>
            <th className="num">Lower bound</th>
            <th className="num">Newest trades</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((s) => (
            <tr key={s.key} className={s.in_use ? "is-current" : undefined}>
              <td>
                {s.name}
                {s.in_use && <span className="tag tag-held">in use</span>}
                {s.filler_source && <span className="tag">picks fill-ins</span>}
              </td>
              <td>
                <span className={`chip ${STATUS_CHIP[s.status] ?? "chip-none"}`}>
                  {s.status_text}
                </span>
              </td>
              <td className="num">{s.trades}</td>
              <td className={`num ${signClass(s.mean_r)}`}>{r(s.mean_r)}</td>
              <td className={`num ${signClass(s.lower_r)}`}>{r(s.lower_r)}</td>
              <td className={`num ${signClass(s.recent_mean_r)}`}>
                {r(s.recent_mean_r)}
                <span className="muted"> ({s.recent_trades})</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Years({ desk }: { desk: RiskDeskResponse }) {
  const years = desk.years ?? [];
  if (years.length === 0) return <p className="notice">Not enough history to replay a year.</p>;
  const bench = desk.benchmark_name ?? "Index";
  return (
    <>
      <div className="table-scroll">
        <table className="compare desk-table">
          <thead>
            <tr>
              <th>Window</th>
              <th className="num">These rules</th>
              <th className="num">{bench}</th>
              <th className="num">Difference</th>
              <th className="num">Worst drop</th>
              <th className="num">Weeks at target</th>
            </tr>
          </thead>
          <tbody>
            {years.map((y) => (
              <tr key={y.start}>
                <td>
                  {formatDate(y.start)} to {formatDate(y.end)}
                </td>
                <td className={`num ${signClass(y.rules_pct)}`}>{signed(y.rules_pct)}</td>
                <td className={`num ${signClass(y.benchmark_pct)}`}>{signed(y.benchmark_pct)}</td>
                <td className={`num strong ${signClass(y.vs_benchmark_pts)}`}>
                  {y.vs_benchmark_pts === null
                    ? "–"
                    : `${y.vs_benchmark_pts > 0 ? "+" : "−"}${formatNumber(Math.abs(y.vs_benchmark_pts), 1)} pts`}
                </td>
                <td className="num down">
                  {y.max_drawdown_pct === null ? "–" : `−${formatNumber(y.max_drawdown_pct, 1)}%`}
                </td>
                <td className="num">
                  {y.weeks_at_target} of {y.weeks}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="footnote">{desk.years_note}</p>
    </>
  );
}

function Account({ desk }: { desk: RiskDeskResponse }) {
  const a = desk.account;
  if (!a) return null;
  if (!a.started) {
    return (
      <p className="notice">
        The paper account has not had its first fills yet, so there is no live result to judge.
        {desk.plan !== "futures" && "The table below is the replay of its rules."}
      </p>
    );
  }
  const bench = desk.benchmark_name ?? "the index";
  return (
    <p className="desk-account">
      Since it opened: account <strong className={signClass(a.return_pct)}>{signed(a.return_pct)}</strong>,{" "}
      {bench}{" "}
      <strong className={signClass(a.benchmark_return_pct)}>{signed(a.benchmark_return_pct)}</strong>
      {a.vs_benchmark_pts !== null && (
        <>
          {" "}
          ({a.vs_benchmark_pts >= 0 ? "ahead by" : "behind by"}{" "}
          {formatNumber(Math.abs(a.vs_benchmark_pts), 1)} points)
        </>
      )}
      . Fall from peak {formatNumber(a.drawdown_pct, 1)}%.{" "}
      <span className="tag tag-paper">PAPER</span>
    </p>
  );
}

export function RiskDeskPanel({ desk, zone }: { desk: RiskDeskResponse; zone: string }) {
  if (!desk.enabled || desk.unavailable_reason) {
    return <p className="notice notice-warn">Risk desk unavailable: {desk.unavailable_reason}</p>;
  }
  const alerts = desk.alerts ?? [];
  const counts = desk.counts;
  const summary: ReactNode =
    alerts.length === 0
      ? "No alerts. Nothing needs attention."
      : `${counts?.CRITICAL ?? 0} critical, ${counts?.HIGH ?? 0} high, ${counts?.MEDIUM ?? 0} medium.`;
  return (
    <>
      <Section
        title={`Alerts · ${desk.market_name ?? desk.market} · as of ${formatDate(desk.as_of)}`}
      >
        <p className="strong">{summary}</p>
        <div className="alert-list">
          {alerts.map((a) => (
            <AlertCard key={a.key} alert={a} zone={zone} />
          ))}
        </div>
        <p className="footnote">
          Alerts at {desk.push_min_severity} or above are also pushed to your phone once a day
          after the close, when the daily risk-desk task runs.
        </p>
      </Section>

      {desk.plan === "futures" ? (
        <Section title="Against simply holding the Nifty 50">
          <Account desk={desk} />
        </Section>
      ) : (
        <>
      <Section title="What the paper account is allowed to do">
        <Directive desk={desk} />
      </Section>

      <Section title="Is any strategy actually working?" aside={<BacktestTag />}>
        <Strategies desk={desk} />
        <p className="footnote">
          Net R per trade after estimated costs, on trades that entered in the last year and had
          closed by {formatDate(desk.as_of)}. Lower bound = average minus 1.645 standard errors;
          above zero means "edge above zero". Newest trades = the average of the most recent
          closed trades (count in brackets). R is the planned loss if the stop is hit.
        </p>
      </Section>

      <Section title={`The paper account's rules against simply holding the ${desk.benchmark_name}`}>
        <Account desk={desk} />
        <Years desk={desk} />
      </Section>
        </>
      )}

      {(desk.resolved?.length ?? 0) > 0 && (
        <Section title="Recently cleared alerts">
          <ul className="findings">
            {desk.resolved?.map((a) => (
              <li key={`${a.key}-${a.resolved_at_utc}`}>
                <span className="muted">{SEVERITY_WORD[a.severity]}:</span> {a.title}{" "}
                <span className="muted">
                  (raised {formatInstant(a.first_seen_utc, zone)}, cleared{" "}
                  {formatInstant(a.resolved_at_utc, zone)})
                </span>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {desk.notes.length > 0 && (
      <details className="warnings">
        <summary>How the risk desk works ({desk.notes.length} notes)</summary>
        <ul>
          {desk.notes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      </details>
      )}
    </>
  );
}
