import type { ReactNode } from "react";

/** Tiny line of recent closes. Shape only: no axis, no values. */
export function Spark({ values }: { values: (number | null)[] | undefined }) {
  const points = (values ?? []).filter((v): v is number => v !== null);
  if (points.length < 2) return null;
  const low = Math.min(...points);
  const span = Math.max(...points) - low || 1;
  const path = points
    .map((v, i) => `${(i / (points.length - 1)) * 100},${28 - ((v - low) / span) * 26}`)
    .join(" ");
  const rising = points[points.length - 1] >= points[0];
  return (
    <svg className={rising ? "spark up" : "spark down"} viewBox="0 0 100 30" aria-hidden="true">
      <polyline points={path} fill="none" stroke="currentColor" strokeWidth="1.6" />
    </svg>
  );
}

/** Where a value sits on a line from -most to +most, in percent. For drawing only. */
export const along = (value: number, most: number) =>
  50 + 50 * Math.max(-1, Math.min(1, most ? value / most : 0));

/** A figure with a small bar left or right of zero before it. */
export function Swing({
  value,
  most,
  children,
}: {
  value: number | null;
  most: number;
  children: ReactNode;
}) {
  const at = along(value ?? 0, most);
  return (
    <>
      <span className="swing" aria-hidden="true">
        <i style={{ left: `${Math.min(at, 50)}%`, width: `${Math.abs(at - 50)}%` }} />
      </span>
      <span className="swing-figure">{children}</span>
    </>
  );
}

/** How much of a limit is in use. */
export function Gauge({ part, whole }: { part: number; whole: number }) {
  return (
    <span className="gauge" aria-hidden="true">
      <i style={{ width: `${Math.min(100, whole ? (100 * part) / whole : 0)}%` }} />
    </span>
  );
}

export function Stat({
  label,
  value,
  hint,
  tone,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  tone?: "up" | "down";
}) {
  return (
    <div className="stat">
      <div className="stat-label">{label}</div>
      <div className={`stat-value ${tone ?? ""}`}>{value}</div>
      {hint && <div className="stat-hint">{hint}</div>}
    </div>
  );
}

export function Section({
  title,
  aside,
  children,
}: {
  title: string;
  aside?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="panel">
      <div className="panel-head">
        <h2>{title}</h2>
        {aside}
      </div>
      {children}
    </section>
  );
}

export function BacktestTag() {
  return (
    <span className="tag tag-backtest" title="What the rules would have done on past data">
      BACKTEST
    </span>
  );
}

export function Warnings({ items }: { items: string[] }) {
  return (
    <details className="warnings">
      <summary>How to read these numbers ({items.length} cautions)</summary>
      <ul>
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </details>
  );
}

export const r = (value: number | null | undefined, digits = 2) =>
  value === null || value === undefined
    ? "–"
    : `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(digits)} R`;

export const pct = (fraction: number | null | undefined, digits = 0) =>
  fraction === null || fraction === undefined ? "–" : `${(fraction * 100).toFixed(digits)}%`;

export const signed = (value: number | null | undefined, digits = 1) =>
  value === null || value === undefined
    ? "–"
    : `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(digits)}%`;
