// The risk desk: its alerts and the account against the index. Display only: every figure
// comes from the backend (GET /api/riskdesk).
import type { ReactNode } from "react";
import type { RiskAlert, RiskDeskResponse, Severity } from "../api";
import { formatDate, formatInstant, formatNumber, signClass } from "../format";
import { BacktestTag, Section, signed } from "./bits";

const SEVERITY_WORD: Record<Severity, string> = {
  CRITICAL: "Critical",
  HIGH: "High",
  MEDIUM: "Medium",
  INFO: "Info",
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
export function AlertBanner({ desk, onOpen }: { desk: RiskDeskResponse | null; onOpen: () => void }) {
  const alerts = (desk?.alerts ?? []).filter((a) => a.severity === "CRITICAL" || a.severity === "HIGH");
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

function Account({ desk }: { desk: RiskDeskResponse }) {
  const a = desk.account;
  if (!a) return null;
  if (!a.started) {
    return (
      <p className="notice">
        The paper account has not had its first fills yet, so there is no live result to judge.
      </p>
    );
  }
  const bench = desk.benchmark_name ?? "the index";
  return (
    <p className="desk-account">
      Since it opened: account <strong className={signClass(a.return_pct)}>{signed(a.return_pct)}</strong>,{" "}
      {bench} <strong className={signClass(a.benchmark_return_pct)}>{signed(a.benchmark_return_pct)}</strong>
      {a.vs_benchmark_pts !== null && (
        <>
          {" "}
          ({a.vs_benchmark_pts >= 0 ? "ahead by" : "behind by"}{" "}
          {formatNumber(Math.abs(a.vs_benchmark_pts), 1)} points)
        </>
      )}
      . Fall from peak {formatNumber(a.drawdown_pct, 1)}%. <span className="tag tag-paper">PAPER</span>
    </p>
  );
}

/** `pushed`: this account's alerts are in the daily phone message. */
export function RiskDeskPanel({
  desk,
  zone,
  pushed = true,
}: {
  desk: RiskDeskResponse;
  zone: string;
  pushed?: boolean;
}) {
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
      <div className="pair">
        <Section title={`Alerts for ${desk.market_name ?? desk.market}, as of ${formatDate(desk.as_of)}`}>
          <p className="strong">{summary}</p>
          <div className="alert-list">
            {alerts.map((a) => (
              <AlertCard key={a.key} alert={a} zone={zone} />
            ))}
          </div>
          <p className="footnote">
            {pushed
              ? `Alerts at ${desk.push_min_severity} or above are also pushed to your phone once a day after the close, when the daily risk-desk task runs.`
              : "Shown here only: this account's alerts are not in the phone message."}
          </p>
        </Section>

        <div>
          <Section title="Against simply holding the Nifty 50">
            <Account desk={desk} />
          </Section>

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
        </div>
      </div>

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
