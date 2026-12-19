import {
  screens,
  type LabSummary,
  type PaperHolding,
  type PaperResponse,
} from "../api";
import { BacktestTag, Section, Stat } from "../components/bits";
import {
  ACTUAL_COLOR,
  EXPECTED_COLOR,
  ValueChart,
} from "../components/ValueChart";
import {
  formatDate,
  formatInstant,
  formatLocal,
  localClock,
  formatNumber,
  formatPercent,
  formatRupees,
  formatRupeesSigned,
  signClass,
} from "../format";
import { useLoad } from "../useLoad";

// Display only: every number on this page is computed by the backend (app.services.paper).

function PaperTag() {
  return (
    <span
      className="tag tag-paper"
      title="Simulated money. No order is sent anywhere."
    >
      PAPER
    </span>
  );
}

function Legend({ actual }: { actual: string }) {
  return (
    <p className="legend">
      <span className="legend-key" style={{ background: ACTUAL_COLOR }} />{" "}
      {actual}
      <span
        className="legend-key legend-dashed"
        style={{ borderColor: EXPECTED_COLOR }}
      />{" "}
      Target line: start capital + ₹50,000 a week
    </p>
  );
}

function Tone({
  value,
  children,
}: {
  value: number | null | undefined;
  children: string;
}) {
  return <span className={signClass(value)}>{children}</span>;
}

function Check({ ok }: { ok: boolean | null }) {
  if (ok === null)
    return <span className="chip chip-none">from next open</span>;
  return ok ? (
    <span className="chip chip-buy">met</span>
  ) : (
    <span className="chip chip-reject">not met</span>
  );
}

function Holdings({
  rows,
  zone,
  limit,
}: {
  rows: PaperHolding[];
  zone: string;
  limit: number;
}) {
  if (rows.length === 0) return <p className="muted">Nothing is held yet.</p>;
  return (
    <div className="table-scroll">
      <table className="compare paper-holdings">
        <thead>
          <tr>
            <th>Stock</th>
            <th>Entry</th>
            <th className="num">Shares</th>
            <th className="num">Price now</th>
            <th className="num">Value · weight</th>
            <th className="num">Profit / loss</th>
            <th className="num">Stop</th>
            <th className="num">Target</th>
            <th>Target expected by</th>
            <th>Sell by (time limit)</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((h) => (
            <tr key={h.symbol}>
              <td>
                <span className="strong">{h.symbol.replace(".NS", "")}</span>
                <div className="sub">{h.name ?? h.sector ?? ""}</div>
                <div className="sub">
                  {h.park ? (
                    <span
                      className="tag"
                      title="Idle cash held in the Nifty 50 index fund; outside the holdings and size rules"
                    >
                      idle cash · index fund
                    </span>
                  ) : h.filler ? (
                    <span
                      className="tag"
                      title="Bought to meet the holdings and cash rules"
                    >
                      fill-in
                    </span>
                  ) : (
                    h.strategy_name
                  )}
                </div>
              </td>
              <td>
                {formatDate(h.entry_date)}
                <div className="sub">
                  {h.entry_time_local
                    ? `${localClock(h.entry_time_local)} IST, at the open`
                    : "at the open"}
                </div>
                <div className="sub">
                  {formatRupees(h.entry_price, 2)} · {formatNumber(h.entry_weight_pct, 1)}% at entry
                </div>
              </td>
              <td className="num">{h.shares.toLocaleString("en-IN")}</td>
              <td className="num">
                {formatRupees(h.price, 2)}
                <div className="sub">
                  {h.price_kind === "delayed quote" ? "delayed" : "close"}{" "}
                  {formatLocal(h.price_time_local, "IST")}
                </div>
              </td>
              <td className="num">
                {formatRupees(h.value)}
                <div className="sub">{formatNumber(h.weight_pct, 1)}%</div>
              </td>
              <td className="num">
                <Tone value={h.unrealized_pnl}>
                  {formatRupeesSigned(h.unrealized_pnl)}
                </Tone>
                <div className="sub">
                  <Tone value={h.unrealized_pct}>
                    {formatPercent(h.unrealized_pct)}
                  </Tone>
                </div>
              </td>
              <td className="num">
                {h.park ? "none" : formatRupees(h.stop, 2)}
                <div className="sub">{h.park ? "" : formatPercent(h.stop_pct, 1)}</div>
              </td>
              <td className="num">
                {h.park ? "none" : formatRupees(h.target, 2)}
                <div className="sub">{h.park ? "" : formatPercent(h.target_pct, 1)}</div>
              </td>
              <td title={h.est_basis}>
                {h.est_target_date ? formatDate(h.est_target_date) : "–"}
                <div className="sub">
                  {h.park
                    ? "sold only when a strategy needs the cash"
                    : !h.est_sessions_to_target
                    ? "no estimate"
                    : h.est_target_date_passed
                      ? "passed without reaching it"
                      : `about ${h.est_sessions_to_target} sessions, if it gets there`}
                </div>
              </td>
              <td>
                {h.park ? "no time limit" : formatDate(h.time_exit_date)}
                <div className="sub">
                  {h.park
                    ? `held ${h.sessions_held} sessions`
                    : `held ${h.sessions_held} of ${limit} sessions`}
                  {h.dates_approximate ? " · approx." : ""}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="footnote">
        Zone {zone}. "Target expected by" is the median number of sessions that
        past trades of the same strategy took to reach their target (BACKTEST,
        last 12 months), counted from the entry. Most trades never reach the
        target: they leave by the stop, an exit signal or the time limit. A
        stock bought to meet the holdings and cash rules ("fill-in") leaves only
        by stop, target or time limit. Dates marked approx. count weekdays
        because the holiday calendar ends earlier.
      </p>
    </div>
  );
}

function Account({ data }: { data: PaperResponse }) {
  const a = data.account;
  if (!a) return null;
  const zone = data.timezone;
  const strategy = data.strategy;
  return (
    <>
      <div className="stat-row paper-stats">
        <Stat
          label="Account value"
          value={formatRupees(a.value)}
          hint={`cash + holdings, at ${a.valued_with}`}
        />
        <Stat
          label="Total profit / loss"
          value={formatRupeesSigned(a.total_pnl)}
          tone={
            a.total_pnl && a.total_pnl < 0
              ? "down"
              : a.total_pnl
                ? "up"
                : undefined
          }
          hint={`${formatPercent(a.total_pnl_pct)} since ${formatDate(a.inception_session)}`}
        />
        <Stat
          label="Today"
          value={a.today_pnl === null ? "–" : formatRupeesSigned(a.today_pnl)}
          tone={
            a.today_pnl && a.today_pnl < 0
              ? "down"
              : a.today_pnl
                ? "up"
                : undefined
          }
          hint={a.today_note}
        />
        <Stat
          label="Against the target line"
          value={formatRupeesSigned(a.vs_target)}
          tone={
            a.vs_target && a.vs_target < 0
              ? "down"
              : a.vs_target
                ? "up"
                : undefined
          }
          hint={`target now ${formatRupees(a.expected_now)} after ${formatNumber(a.weeks_elapsed, 1)} weeks`}
        />
        <Stat
          label="Free cash"
          value={formatRupees(a.cash)}
          hint={`${formatNumber(a.cash_pct, 1)}% of the account · ${formatNumber(a.invested_pct, 1)}% invested`}
        />
      </div>
      <p className="footnote">
        Realised {formatRupeesSigned(a.realized_pnl)} · unrealised{" "}
        {formatRupeesSigned(a.unrealized_pnl)} · dividends{" "}
        {formatRupees(a.dividends)} · drawdown from peak{" "}
        {formatNumber(a.drawdown_pct, 1)}%. Last processed session{" "}
        {formatDate(a.last_session)}; updated{" "}
        {formatInstant(a.updated_at_utc, zone)}.
      </p>

      <Section
        title="Account value against ₹50,000 a week"
        aside={<PaperTag />}
      >
        <Legend actual="Account value (PAPER)" />
        <ValueChart
          points={data.series ?? []}
          label="Paper account value and target line"
        />
        {(data.series?.length ?? 0) < 3 && (
          <p className="footnote">
            The account opened on {formatDate(a.inception_session)}, so the
            chart has only a few points. The replay of the same rules over the
            past year is further down.
          </p>
        )}
      </Section>

      {strategy && (
        <div className="split-even">
          <Section title={strategy.mode === "multi" ? "Strategies" : "Current strategy"}>
            {strategy.mode === "multi" ? (
              <>
                <p>
                  {strategy.approved && strategy.approved.length > 0 ? (
                    strategy.approved.map((a) => (
                      <span key={a.key} className="lab-chip">
                        {a.name} <span className="muted">({a.stage ?? "probation"})</span>
                      </span>
                    ))
                  ) : (
                    <span className="strong">
                      No strategy is approved yet: no strategy entries until the risk desk approves one.
                    </span>
                  )}
                </p>
                <p className="footnote">
                  A stock is bought when any approved strategy signals; that strategy&apos;s own stop,
                  target, holding limit and size apply. New strategies trade at the minimum size until
                  20 closed PAPER trades show a profit. Near copies count as one.
                </p>
              </>
            ) : null}
            <p hidden={strategy.mode === "multi"}>
              <span className="strong">{strategy.name ?? "none yet"}</span>
              {strategy.since && (
                <span className="muted">
                  {" "}
                  · since {formatDate(strategy.since)}
                </span>
              )}
            </p>
            {strategy.rule && strategy.mode !== "multi" && <p>{strategy.rule}</p>}
            {strategy.reason && (
              <p className="footnote">Why: {strategy.reason}</p>
            )}
            <p className="footnote">{strategy.reviewed}</p>
          </Section>
          <Section title="Risk level">
            <p>
              <span
                className={`chip ${strategy.risk_level === "Defensive" ? "chip-warn" : "chip-buy"}`}
              >
                {strategy.risk_level}
              </span>
              <span className="muted">
                {" "}
                · market regime {strategy.regime ?? "unavailable"}
              </span>
            </p>
            <p>
              {strategy.risk_reasons.length
                ? strategy.risk_reasons.join("; ")
                : "No risk warning is active."}
            </p>
            <p className="footnote">
              Defensive when the {data.rules.defensive_when}.
            </p>
            {strategy.risk_desk && (
              <>
                <p>
                  <span className="strong">Risk desk: </span>
                  fill-ins {strategy.risk_desk.fillins_allowed ? "allowed" : "blocked"}; new
                  entries{" "}
                  {strategy.risk_desk.entries === "normal"
                    ? "at normal size"
                    : strategy.risk_desk.entries === "minimum"
                      ? "at the minimum size only"
                      : "halted"}
                  .
                </p>
                {strategy.risk_desk.reasons.length > 0 && (
                  <p className="footnote">{strategy.risk_desk.reasons.join(" ")}</p>
                )}
                <p className="footnote">
                  The risk desk overrules the cash and holdings rules. Details and alerts are on
                  the Risk desk page.
                </p>
              </>
            )}
          </Section>
        </div>
      )}

      <Section title="Rules check">
        <div className="table-scroll">
          <table className="compare">
            <tbody>
              {(data.compliance ?? []).map((c) => (
                <tr key={c.rule}>
                  <td>{c.rule}</td>
                  <td>{c.value}</td>
                  <td>
                    <Check ok={c.ok} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="footnote">{data.compliance_note}</p>
      </Section>

      <Section
        title={`Holdings (${data.holdings?.length ?? 0})`}
        aside={<PaperTag />}
      >
        <Holdings
          rows={data.holdings ?? []}
          zone={zone}
          limit={data.rules.time_limit_sessions}
        />
      </Section>

      {(data.pending_orders?.length ?? 0) > 0 && (
        <Section title="Orders waiting to fill" aside={<PaperTag />}>
          <div className="table-scroll">
            <table className="compare paper-holdings">
              <thead>
                <tr>
                  <th>Stock</th>
                  <th>Side</th>
                  <th className="num">Shares</th>
                  <th className="num">Price now</th>
                  <th className="num">About</th>
                  <th>Fills at</th>
                  <th>Why</th>
                </tr>
              </thead>
              <tbody>
                {data.pending_orders!.map((o) => (
                  <tr key={`${o.symbol}-${o.side}`}>
                    <td>
                      <span className="strong">{o.symbol.replace(".NS", "")}</span>
                      <div className="sub">{o.name ?? ""}</div>
                    </td>
                    <td className={o.side === "buy" ? "up" : "down"}>{o.side}</td>
                    <td className="num">{o.shares.toLocaleString("en-IN")}</td>
                    <td className="num">
                      {formatRupees(o.price_now, 2)}
                      <div className="sub">
                        {o.price_now_kind === "delayed quote" ? "delayed" : "close"}{" "}
                        {formatLocal(o.price_now_time_local, "IST")}
                      </div>
                    </td>
                    <td className="num">{formatRupees(o.approx_value)}</td>
                    <td>
                      {o.fills_at_local ? formatLocal(o.fills_at_local, "IST") : "next open"}
                      <div className="sub">decided at the {formatDate(o.decided_on)} close</div>
                    </td>
                    <td>{o.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="footnote">
            Simulated orders. Each fills at that session's opening price (plus estimated slippage
            and costs), and moves to Holdings with its exact entry price, stop and target once the
            session closes and its daily candle is complete, about 15 to 45 minutes after the close.
            "About" is shares × the price now, a guide only.
          </p>
        </Section>
      )}

      {data.by_strategy && (data.by_strategy.rows.length > 0 || strategy?.mode === "multi") && (
        <Section title="Profit and loss by strategy" aside={<PaperTag />}>
          {data.by_strategy.rows.length === 0 ? (
            <p className="footnote">No trades yet.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Strategy</th>
                    <th>Stage</th>
                    <th className="num">Closed</th>
                    <th className="num">Wins</th>
                    <th className="num">Realised</th>
                    <th className="num">Open</th>
                    <th className="num">Unrealised</th>
                    <th className="num">Total</th>
                  </tr>
                </thead>
                <tbody>
                  {data.by_strategy.rows.map((r) => (
                    <tr key={r.key}>
                      <td className="strong">
                        {r.name}
                        {r.fill_ins > 0 && <div className="sub">{r.fill_ins} fill-in holding(s)</div>}
                      </td>
                      <td>{r.approved ? (r.stage ?? "probation") : "not approved"}</td>
                      <td className="num">{r.closed}</td>
                      <td className="num">{r.wins}</td>
                      <td className={`num ${(r.realized_pnl ?? 0) >= 0 ? "up" : "down"}`}>{formatRupees(r.realized_pnl)}</td>
                      <td className="num">{r.open_positions}</td>
                      <td className={`num ${(r.unrealized_pnl ?? 0) >= 0 ? "up" : "down"}`}>{formatRupees(r.unrealized_pnl)}</td>
                      <td className={`num strong ${(r.total_pnl ?? 0) >= 0 ? "up" : "down"}`}>{formatRupees(r.total_pnl)}</td>
                    </tr>
                  ))}
                  <tr>
                    <td className="strong">Total</td>
                    <td />
                    <td className="num">{data.by_strategy.total.closed}</td>
                    <td className="num">{data.by_strategy.total.wins}</td>
                    <td className="num">{formatRupees(data.by_strategy.total.realized_pnl)}</td>
                    <td />
                    <td className="num">{formatRupees(data.by_strategy.total.unrealized_pnl)}</td>
                    <td className="num strong">{formatRupees(data.by_strategy.total.total_pnl)}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          )}
          <p className="footnote">Every trade records the strategy that bought it. Simulated money.</p>
        </Section>
      )}

      <Section title="Week by week">
        {(data.weekly?.length ?? 0) === 0 ? (
          <p className="muted">No completed sessions yet.</p>
        ) : (
          <div className="table-scroll">
            <table className="compare">
              <thead>
                <tr>
                  <th>Week of</th>
                  <th className="num">Value at week end</th>
                  <th className="num">Profit / loss</th>
                  <th className="num">Against ₹50,000</th>
                </tr>
              </thead>
              <tbody>
                {[...data.weekly!].reverse().map((w) => (
                  <tr key={w.week_start}>
                    <td>
                      {formatDate(w.week_start)}
                      {w.partial && <span className="muted"> · part week</span>}
                    </td>
                    <td className="num">{formatRupees(w.equity)}</td>
                    <td className="num">
                      <Tone value={w.pnl}>{formatRupeesSigned(w.pnl)}</Tone>
                    </td>
                    <td className="num">
                      <Tone value={w.vs_target}>
                        {formatRupeesSigned(w.vs_target)}
                      </Tone>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      <Section title="Trade history" aside={<PaperTag />}>
        {(data.fills?.length ?? 0) === 0 ? (
          <p className="muted">No fills yet.</p>
        ) : (
          <div className="table-scroll">
            <table className="compare">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Stock</th>
                  <th>Side</th>
                  <th className="num">Shares</th>
                  <th className="num">Price</th>
                  <th className="num">Value</th>
                  <th className="num">Costs</th>
                  <th className="num">Realised</th>
                  <th>Why</th>
                </tr>
              </thead>
              <tbody>
                {data.fills!.map((f, i) => (
                  <tr key={`${f.date}-${f.symbol}-${f.side}-${i}`}>
                    <td>{formatDate(f.date)}</td>
                    <td className="strong">{f.symbol.replace(".NS", "")}</td>
                    <td className={f.side === "buy" ? "up" : "down"}>
                      {f.side}
                    </td>
                    <td className="num">{f.shares.toLocaleString("en-IN")}</td>
                    <td className="num">{formatRupees(f.price, 2)}</td>
                    <td className="num">{formatRupees(f.value)}</td>
                    <td className="num">{formatRupees(f.costs)}</td>
                    <td className="num">
                      <Tone value={f.realized_pnl}>
                        {formatRupeesSigned(f.realized_pnl)}
                      </Tone>
                    </td>
                    <td>
                      {f.reason}
                      <div className="sub">{f.strategy}</div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      <Section title="Decision log">
        <p className="footnote">
          AI second opinion: {data.ai_review_status}. It is an OPINION from a
          free model, shown beside the decision; it never changes what the rules
          do.
        </p>
        <ul className="decisions">
          {(data.decisions ?? []).map((d, i) => (
            <li key={`${d.date}-${i}`}>
              <div>
                <span className="muted">{formatDate(d.date)}</span>{" "}
                <span className="strong">{d.title}</span>
              </div>
              <div>{d.detail}</div>
              {d.ai_review && (
                <blockquote className="ai-review">
                  <span className="tag">AI opinion · {d.ai_model}</span>{" "}
                  {d.ai_review}
                </blockquote>
              )}
              {!d.ai_review && d.ai_error && (
                <div className="sub">AI review unavailable: {d.ai_error}</div>
              )}
            </li>
          ))}
        </ul>
      </Section>
    </>
  );
}

function Preview({ data }: { data: PaperResponse }) {
  const p = data.backtest_preview;
  if (!p) return null;
  return (
    <Section title="The same rules over the past year" aside={<BacktestTag />}>
      <div className="stat-row paper-stats">
        <Stat
          label="End value"
          value={formatRupees(p.final_value)}
          tone={(p.total_pnl ?? 0) < 0 ? "down" : "up"}
          hint={`${formatRupeesSigned(p.total_pnl)} (${formatPercent(p.total_return_pct, 1)})`}
        />
        <Stat
          label="Target line at the end"
          value={formatRupees(p.expected_at_end)}
          hint={`${formatDate(p.from)} to ${formatDate(p.to)}`}
        />
        <Stat
          label="Average week"
          value={formatRupeesSigned(p.average_week_pnl)}
          tone={(p.average_week_pnl ?? 0) < 0 ? "down" : "up"}
          hint={`₹50,000 or more in ${p.weeks_at_or_above_target} of ${p.weeks} weeks`}
        />
        <Stat
          label="Worst fall from a peak"
          value={`${formatNumber(p.max_drawdown_pct, 1)}%`}
          hint={`${p.benchmark} over the same dates: ${formatPercent(p.benchmark_return_pct, 1)}`}
        />
      </div>
      <Legend actual="Replayed account value (BACKTEST)" />
      <ValueChart
        points={p.series}
        label="Backtest of the paper rules against the target line"
      />
      <p className="footnote">
        {p.sells} sells, {p.winning_sells} at a profit; {p.strategy_switches}{" "}
        strategy choices or switches; {formatNumber(p.average_invested_pct, 0)}%
        invested on average. {p.note}
      </p>
    </Section>
  );
}

function LabDesk({ lab }: { lab: LabSummary | undefined }) {
  if (!lab) return null;
  if (lab.status !== "ok")
    return (
      <Section title="Strategy lab">
        <p className="footnote">{lab.note}</p>
      </Section>
    );
  const message = lab.message;
  const applied = lab.applied_rule_change;
  return (
    <Section
      title={`Strategy lab: desk note for ${formatDate(message?.day ?? lab.latest_day ?? null)}`}
    >
      {message ? (
        <p className="lab-message">
          <strong>{message.text}</strong>
        </p>
      ) : (
        <p className="footnote">The judge has not written a message yet.</p>
      )}
      {lab.facts && lab.facts.length > 0 && (
        <ul className="lab-facts">
          {lab.facts.map((f) => (
            <li key={f}>{f}</li>
          ))}
        </ul>
      )}
      <p className="footnote">
        Rule change in force:{" "}
        {applied
          ? `${applied.name} (${Object.entries(applied.knobs)
              .map(([k, v]) => `${k} = ${v}`)
              .join(
                ", ",
              )}), applied by the lab's judge on ${formatDate(applied.day)}`
          : lab.rule_change_ignored
            ? "the judge's change was ignored because it breaks the account's limits"
            : "none"}
        .{" "}
        {message?.recommend &&
          `Recommended but needs your OK: ${message.recommend.name} (beat the current rules in ${message.recommend.vs_current.windows_won} of ${message.recommend.vs_current.windows} past years${message.recommend.conflicts.length ? "; breaks your limits" : ""}). `}
        Lab ideas in the weekly strategy choice:{" "}
        {lab.paper_ideas?.length ? lab.paper_ideas.join(", ") : "none yet"} (
        {lab.ideas_tried ?? 0} ideas tried in total). {lab.label}{" "}
        {lab.report_url && (
          <a href={lab.report_url} target="_blank" rel="noreferrer">
            Full report
          </a>
        )}
      </p>
    </Section>
  );
}

export function Paper() {
  const { data, error } = useLoad(screens.paper, "paper");
  if (error)
    return (
      <p className="notice notice-error">
        Could not load the paper account ({error}).
      </p>
    );
  if (!data) return <p className="notice">Loading the paper account…</p>;
  const rules = data.rules;
  return (
    <>
      <div className="page-head">
        <h1>
          Paper trading <PaperTag />
        </h1>
        <p>
          {formatRupees(rules.start_capital)} of simulated money in Indian
          large-cap stocks. Target line: {formatRupees(rules.target_per_week)} a
          week on average (about {formatNumber(rules.target_per_year_pct, 0)}% a
          year on the starting capital, not compounded). {rules.min_positions}{" "}
          to {rules.max_positions} holdings, each {rules.min_weight_pct}% to{" "}
          {rules.max_weight_pct}% of the account when bought, at most{" "}
          {rules.max_cash_pct}% in cash. Stop {rules.stop}; target{" "}
          {rules.target}; sold after {rules.time_limit_sessions} sessions at the
          latest. New positions are {rules.sizing}.{" "}
          <strong>
            The risk desk overrules these rules: when no strategy has an edge
            it blocks fill-ins (cash may then sit idle and fewer than{" "}
            {rules.min_positions} stocks may be held) and shrinks or halts new
            entries.
          </strong>
          {rules.idle_cash ? <> {rules.idle_cash} PAPER only.</> : null}
        </p>
        <details className="warnings">
          <summary>How to read this page ({data.notes.length} notes)</summary>
          <ul>
            {data.notes.map((n) => (
              <li key={n}>{n}</li>
            ))}
          </ul>
        </details>
      </div>
      <LabDesk lab={data.lab} />
      {data.account ? (
        <Account data={data} />
      ) : (
        <p className="notice">{data.unavailable_reason}</p>
      )}
      <Preview data={data} />
    </>
  );
}
