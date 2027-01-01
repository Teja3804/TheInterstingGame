// Exit analysis (PAPER): what sold stocks did afterwards, against the trades that replaced them.
// Display only: figures come from exits.json, kept moving by ../live.
import { useState } from "react";
import {
  type ExitComparison,
  type ExitRow,
  type ExitsResponse,
  type ExitStudy,
  screens,
  type StudyCell,
} from "../api";
import { BacktestTag, Section, signed, Spark, Stat } from "../components/bits";
import { formatDate, formatNumber, signClass } from "../format";
import { useTicks, withLiveExits } from "../live";
import { useLoad } from "../useLoad";
import { exact, inr, LiveNote, name, PaperTag, SideChip, tone } from "./Futures";

const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);
const sessions = (n: number) => `${n} trading ${n === 1 ? "day" : "days"}`;

/** The average swap in the backtest, 10 sessions later. */
function usualSwap(study: ExitStudy | null) {
  const at = study?.swap_horizons?.indexOf(10) ?? -1;
  return at < 0 ? undefined : study?.swaps?.[0]?.moves[at];
}

function pastSentence(study: ExitStudy | null) {
  const swap = usualSwap(study);
  if (!swap || swap.mean === null) return null;
  const size = `${formatNumber(Math.abs(swap.mean), 1)} points`;
  if ((swap.t ?? 0) >= 2)
    return `In past tests exits were not too early on average: 10 trading days later the replacement was ${size} ahead of the stock we sold.`;
  if ((swap.t ?? 0) <= -2)
    return `In past tests we swapped too soon: 10 trading days later the stock we sold was ${size} ahead of its replacement.`;
  return "In past tests the stock we sold and its replacement did about the same.";
}

function Verdict({ data }: { data: ExitsResponse }) {
  const v = data.verdict;
  if (!v) return null;
  const now = data.exits.flatMap((e) => (e.kept_gain === null ? [] : [e.kept_gain]));
  const kept = sum(now);
  const headline = {
    "too few exits": `Too soon to say. ${v.judged} of the ${v.needed} exits needed are old enough to judge.`,
    "too early": "Our exits come too early.",
    right: "Our exits come at the right time.",
    "worth it": "The stocks we sold went on, but what replaced them did better.",
    "no pattern": "Our exits are neither too early nor too late on average.",
  }[v.state];
  const past = pastSentence(data.study);
  return (
    <Section title="Do we exit at the right time?" aside={<PaperTag />}>
      <p className="exit-verdict">{headline}</p>
      {past && <p>{past}</p>}
      <div className="stat-row">
        <Stat
          label="If we had kept them all"
          value={now.length ? inr(kept, true) : "–"}
          tone={tone(kept)}
          hint={kept > 0 ? "missed so far" : kept < 0 ? "loss avoided so far" : undefined}
        />
        <Stat label="Exits so far" value={v.exits} hint={`${v.judged} judged`} />
        <Stat label="Too early" value={v.too_early} hint={`missed ${inr(v.missed)}`} />
        <Stat label="Right" value={v.right} hint={`avoided ${inr(v.avoided)}`} />
        <Stat label="Made no difference" value={v.no_difference} />
      </div>
      <p className="footnote">
        Each exit is judged {sessions(data.judge_after)} later. A move counts only when it is more than a
        quarter of what that stock usually moves in that time, and at least{" "}
        {formatNumber(data.no_difference_pct, 0)}%.
      </p>
    </Section>
  );
}

function result(e: ExitRow, wait: number) {
  if (e.result === "waiting") return `day ${e.sessions} of ${wait}`;
  return e.result === "right" ? "right exit" : e.result;
}

function Exited({ data }: { data: ExitsResponse }) {
  const [all, setAll] = useState(false);
  const rows = all ? data.exits : data.exits.slice(0, 15);
  return (
    <Section title="After we exited" aside={<PaperTag />}>
      {rows.length === 0 ? (
        <p className="notice">No trade has been closed yet.</p>
      ) : (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Closed trade</th>
                <th className="num">If we had kept it</th>
                <th>Verdict</th>
                <th className="num">Exit price</th>
                <th className="num">Price now</th>
                <th className="num">Profit we took</th>
                <th className="num">Best and worst while held</th>
                <th>Since the exit</th>
                <th>Replaced by</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((e) => (
                <tr key={e.key}>
                  <td>
                    <span className="strong">{name(e.symbol)}</span> <SideChip side={e.side} />
                    <div className="sub">
                      {formatDate(e.closed)}, {e.reason}
                    </div>
                  </td>
                  <td className={`num ${signClass(e.kept_gain)}`}>
                    <span className="strong">{inr(e.kept_gain, true)}</span>
                    <div className="sub">{signed(e.move_pct, 1)}</div>
                  </td>
                  <td>{result(e, data.judge_after)}</td>
                  <td className="num">
                    {exact(e.exit_price)}
                    {e.estimate && <div className="sub">estimate until tonight</div>}
                  </td>
                  <td className="num">{e.price === null ? "–" : exact(e.price)}</td>
                  <td className={`num ${signClass(e.pnl)}`}>{inr(e.pnl, true)}</td>
                  <td className="num">
                    {e.best_pct == null || e.worst_pct == null
                      ? "–"
                      : `${signed(e.best_pct, 1)} / ${signed(e.worst_pct, 1)}`}
                    {e.made_pct != null && <div className="sub">sold at {signed(e.made_pct, 1)}</div>}
                  </td>
                  <td>{e.path.length > 1 ? <Spark values={e.path.map((p) => p[1])} /> : "–"}</td>
                  <td>
                    {e.replaced_by ? name(e.replaced_by) : "nothing yet"}
                    {e.replacement_ahead != null && (
                      <div className="sub">
                        {inr(Math.abs(e.replacement_ahead))} {e.replacement_ahead >= 0 ? "better" : "worse"}{" "}
                        than keeping it
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data.exits.length > 15 && (
        <button type="button" onClick={() => setAll(!all)}>
          {all ? "Show fewer" : `Show all ${data.exits.length}`}
        </button>
      )}
      <p className="footnote">
        A plus means staying in would have made more money. We follow each stock for{" "}
        {sessions(data.follow_sessions)}.
      </p>
    </Section>
  );
}

function Comparison({ c }: { c: ExitComparison }) {
  const known = c.rivals.filter((r) => r.gain !== null);
  const best = known.reduce<(typeof known)[number] | null>(
    (top, r) => (top === null || (r.gain ?? 0) > (top.gain ?? 0) ? r : top),
    null,
  );
  const gap = best ? c.pnl - (best.gain ?? 0) : null;
  return (
    <>
      <tr className="exit-new">
        <td>
          <span className="strong">{name(c.symbol)}</span> <SideChip side={c.side} />
          <div className="sub">
            opened {formatDate(c.opened)}
            {c.closed ? `, closed ${formatDate(c.closed)}` : ", still open"}
          </div>
          <div>
            {gap === null || !best
              ? "No price yet"
              : gap >= 0
                ? `${inr(gap)} ahead: the swap ${c.closed ? "paid" : "is paying"}`
                : `${inr(-gap)} behind ${name(best.symbol)}`}
          </div>
        </td>
        <td className={`num strong ${signClass(c.pnl)}`}>{inr(c.pnl, true)}</td>
      </tr>
      {c.rivals.map((r) => (
        <tr key={r.symbol + r.closed}>
          <td className="exit-old">
            {name(r.symbol)} <SideChip side={r.side} />
            <div className="sub">
              {r.direct ? "the trade it replaced" : "an earlier one that had done better"}, if we had kept it
              over the same days
            </div>
          </td>
          <td className={`num ${signClass(r.gain)}`}>{inr(r.gain, true)}</td>
        </tr>
      ))}
    </>
  );
}

function Comparisons({ data }: { data: ExitsResponse }) {
  const [all, setAll] = useState(false);
  const rows = all ? data.comparisons : data.comparisons.slice(0, 10);
  return (
    <Section title="New trade against the one we sold" aside={<PaperTag />}>
      {rows.length === 0 ? (
        <p className="notice">No sold trade has been replaced yet.</p>
      ) : (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Trade</th>
                <th className="num">Profit / loss</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((c) => (
                <Comparison key={c.key} c={c} />
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data.comparisons.length > 10 && (
        <button type="button" onClick={() => setAll(!all)}>
          {all ? "Show fewer" : `Show all ${data.comparisons.length}`}
        </button>
      )}
      <p className="footnote">
        Say we sold Reliance for SBI, then SBI for Tata Motors. Tata Motors is always compared with SBI. It is
        compared with Reliance too only if Reliance did better than SBI, so that extra comparison is made with
        hindsight.
      </p>
    </Section>
  );
}

const SOLD = "#257de0";
const BOUGHT = "#f47230";

/** Average move of the sold stock and of its replacement after a swap. */
function SwapChart({ study }: { study: ExitStudy }) {
  const [over, setOver] = useState<number | null>(null);
  const group = study.swaps?.[0];
  const days = [0, ...(study.swap_horizons ?? [])];
  if (!group || days.length < 2) return null;
  const line = (key: "old" | "new") => [0, ...group.moves.map((m) => m[key] ?? 0)];
  const lines = [
    { label: "Its replacement", color: BOUGHT, values: line("new") },
    { label: "The stock we sold", color: SOLD, values: line("old") },
  ];
  const every = lines.flatMap((l) => l.values);
  const high = Math.max(0.5, Math.ceil(Math.max(...every) * 2) / 2);
  const least = Math.min(...every);
  const low = least > -0.1 ? 0 : Math.floor(least * 2) / 2;
  const last = days[days.length - 1] ?? 1;
  const x = (d: number) => 44 + (d / last) * 380;
  const y = (v: number) => 16 + ((high - v) / (high - low)) * 170;
  const ticks = Array.from({ length: Math.round((high - low) / 0.5) + 1 }, (_, i) => low + i / 2);
  const shown = over ?? days.length - 1;
  return (
    <figure className="swap-chart">
      <div className="swap-legend">
        {lines.map((l) => (
          <span key={l.label}>
            <i style={{ background: l.color }} aria-hidden="true" /> {l.label}
          </span>
        ))}
      </div>
      <svg
        viewBox="0 0 440 222"
        role="img"
        aria-label="Average move after a swap: the sold stock and its replacement. The table below has the same numbers."
        onPointerLeave={() => setOver(null)}
      >
        {ticks.map((t) => (
          <g key={t}>
            <line x1="44" x2="424" y1={y(t)} y2={y(t)} className={t === 0 ? "axis" : "grid"} />
            <text x="38" y={y(t) + 4} textAnchor="end">
              {signed(t, 1)}
            </text>
          </g>
        ))}
        {days.map((d) => (
          <text key={d} x={x(d)} y="206" textAnchor="middle">
            {d === 0 ? "swap" : `day ${d}`}
          </text>
        ))}
        {over !== null && (
          <line x1={x(days[over] ?? 0)} x2={x(days[over] ?? 0)} y1="16" y2="186" className="axis" />
        )}
        {lines.map((l) => (
          <g key={l.label}>
            <polyline
              points={l.values.map((v, i) => `${x(days[i] ?? 0)},${y(v)}`).join(" ")}
              fill="none"
              stroke={l.color}
              strokeWidth="2"
            />
            {l.values.map((v, i) => (
              <circle
                key={days[i]}
                cx={x(days[i] ?? 0)}
                cy={y(v)}
                r={i === over ? 5.5 : 4}
                fill={l.color}
                stroke="#fff"
                strokeWidth="2"
              />
            ))}
          </g>
        ))}
        {days.map((d, i) => (
          <rect
            key={d}
            x={x(d) - 40}
            y="0"
            width="80"
            height="222"
            fill="transparent"
            onPointerEnter={() => setOver(i)}
            onPointerDown={() => setOver(i)}
          />
        ))}
      </svg>
      <figcaption className="footnote" aria-live="polite">
        {days[shown] === 0
          ? "The day of the swap: both start at zero."
          : `Day ${days[shown]}: replacement ${signed(lines[0]?.values[shown] ?? null, 2)}, sold stock ${signed(lines[1]?.values[shown] ?? null, 2)}.`}
      </figcaption>
    </figure>
  );
}

function Cells({ moves, show }: { moves: StudyCell[]; show: number[] }) {
  return (
    <>
      {show.map((i) => {
        const m = moves[i];
        const clear = Math.abs(m?.t ?? 0) >= 2;
        return (
          <td key={i} className={`num ${clear ? `strong ${signClass(m?.mean ?? null)}` : "muted"}`}>
            {signed(m?.mean ?? null, 2)}
          </td>
        );
      })}
    </>
  );
}

function Study({ study }: { study: ExitStudy }) {
  const at = (list: number[] | undefined) => [5, 10, 20].map((h) => (list ?? []).indexOf(h));
  return (
    <Section
      title={`${formatNumber(study.exits, 0)} exits in the past, ${formatDate(study.from ?? null)} to ${formatDate(study.to ?? null)}`}
      aside={<BacktestTag />}
    >
      <p>Average after each swap, by the same rules the account uses.</p>
      <div className="pair">
        <SwapChart study={study} />
        <div>
          <h3>How far the replacement was ahead of the stock we sold</h3>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Why we sold</th>
                  <th className="num">After 5 days</th>
                  <th className="num">10 days</th>
                  <th className="num">20 days</th>
                  <th className="num">Swaps</th>
                </tr>
              </thead>
              <tbody>
                {study.swaps?.map((g) => (
                  <tr key={g.group}>
                    <td>{g.group}</td>
                    <Cells moves={g.moves} show={at(study.swap_horizons)} />
                    <td className="num">{formatNumber(g.swaps, 0)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
      <div className="pair">
        <div>
          <h3>What we would have gained by staying</h3>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Why we sold</th>
                  <th className="num">After 5 days</th>
                  <th className="num">10 days</th>
                  <th className="num">20 days</th>
                  <th className="num">Exits</th>
                </tr>
              </thead>
              <tbody>
                {study.after?.map((g) => (
                  <tr key={g.group}>
                    <td>{g.group}</td>
                    <Cells moves={g.moves} show={at(study.horizons)} />
                    <td className="num">{formatNumber(g.exits, 0)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        {study.after?.some((g) => g.best != null) && (
          <div>
            <h3>How far trades went while we held them</h3>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Why we sold</th>
                    <th className="num">At best</th>
                    <th className="num">At worst</th>
                    <th className="num">At the exit</th>
                  </tr>
                </thead>
                <tbody>
                  {study.after.map((g) => (
                    <tr key={g.group}>
                      <td>{g.group}</td>
                      <td className="num">{signed(g.best ?? null, 1)}</td>
                      <td className="num">{signed(g.worst ?? null, 1)}</td>
                      <td className="num">{signed(g.made ?? null, 1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
      <p className="footnote">
        The averages use {study.runs ?? 1} repeats of the test; the counts are those of one run. Bold numbers
        are clear of luck by themselves; grey ones are not. With this many rows a few bold ones still appear
        by chance. Before charges.
      </p>
    </Section>
  );
}

const SETTING: Record<string, string> = {
  keep_rank: "rank needed to stay",
  winner_slack: "extra room for winners",
  loser_slack: "extra room for losers",
  winner_from: "profit that makes a winner",
  confirm: "evenings to confirm",
  unranked: "evenings without a rank",
  swap_lead: "lead a replacement needs",
  cooldown: "days before buying a loser again",
  trail: "profit it may give back",
  stop_atr: "stop distance",
  target_r: "profit target",
  max_hold: "longest hold",
};

function Debate({ data }: { data: ExitsResponse }) {
  const d = data.debate;
  return (
    <Section title="The models' fight over our exits" aside={<BacktestTag />}>
      {!d ? (
        <p className="notice">The first debate has not run yet. It runs once every trading day.</p>
      ) : (
        <>
          <p>
            {d.approved
              ? `Rule ${d.approved} passed every check, so the account now uses it.`
              : "No new exit rule passed the checks, so the rule stays as it is."}
          </p>
          <div className="stat-row">
            <Stat
              label="Latest debate"
              value={formatDate(d.day)}
              hint={`${d.rounds} ${d.rounds === 1 ? "round" : "rounds"}`}
            />
            <Stat
              label="Models that answered"
              value={`${d.models} of ${d.invited}`}
              hint={`${d.requests} free requests made`}
            />
            <Stat label="Rules tested" value={d.tested} hint={`${d.tested_ever} so far`} />
          </div>
          {d.judge && <p className="lab-message">{d.judge}</p>}
          {d.conclusions.length > 0 && (
            <>
              <h3>What went wrong and how to prevent it</h3>
              <div className="exit-voices">
                {d.conclusions.map((c) => (
                  <div key={c.label}>
                    <h4>Model {c.label}</h4>
                    {c.timing && <p>{c.timing}</p>}
                    {c.wrong && (
                      <p>
                        <b>Goes wrong:</b> {c.wrong}
                      </p>
                    )}
                    {c.prevent && (
                      <p>
                        <b>Prevent:</b> {c.prevent}
                      </p>
                    )}
                  </div>
                ))}
              </div>
              <p className="footnote">
                Opinions of free AI models, which can be wrong. Only the tests decide.
              </p>
            </>
          )}
          {d.best.length > 0 && (
            <>
              <h3>Best rules tested that day</h3>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Change</th>
                      <th className="num">A month, against now</th>
                      <th className="num">Worst fall</th>
                      <th>Checks</th>
                    </tr>
                  </thead>
                  <tbody>
                    {d.best.map((b) => (
                      <tr key={b.id}>
                        <td>
                          {Object.entries(b.change)
                            .map(([k, v]) => `${SETTING[k] ?? k} ${v}`)
                            .join(", ")}
                        </td>
                        <td className={`num ${signClass(b.gain_pct)}`}>{signed(b.gain_pct, 2)}</td>
                        <td className="num">−{formatNumber(b.worst_fall_pct, 0)}%</td>
                        <td>{b.result === "approved" ? "passed" : `not ${b.failed[0] ?? "passed"}`}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
          {d.report_url && (
            <p>
              <a href={d.report_url}>Read the full debate</a>
            </p>
          )}
        </>
      )}
    </Section>
  );
}

function Usage({ data }: { data: ExitsResponse }) {
  return (
    <Section title="How new trades use this" aside={<PaperTag />}>
      <ul className="findings">
        {data.rule.map((r) => (
          <li key={r}>{r}</li>
        ))}
        {data.rule_changed_on && (
          <li>Changed by the models&apos; debate on {formatDate(data.rule_changed_on)}.</li>
        )}
      </ul>
      {data.orders.length > 0 && (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Order for the next open</th>
                <th>Takes the place of</th>
                <th>Such swaps in the past</th>
              </tr>
            </thead>
            <tbody>
              {data.orders.map((o) => (
                <tr key={o.symbol}>
                  <td>
                    <span className="strong">{name(o.symbol)}</span> <SideChip side={o.side} />
                  </td>
                  <td>
                    {o.exit_check?.replaces ? name(o.exit_check.replaces) : "a free place"}
                    {o.exit_check?.why_sold && <div className="sub">{o.exit_check.why_sold}</div>}
                  </td>
                  <td className="words">
                    {o.exit_check?.past
                      ? `new stock ${signed(o.exit_check.past.better_by_pct, 2)} against the old one after ${o.exit_check.past.sessions} days (BACKTEST)`
                      : o.exit_check?.replaces
                        ? "too few to compare"
                        : "–"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Section>
  );
}

export function ExitAnalysis() {
  const load = useLoad(screens.exits, "exits");
  if (load.error) return <p className="notice notice-error">Exit analysis unavailable: {load.error}</p>;
  if (!load.data) return <p className="notice">Loading the exit analysis…</p>;
  return <ExitView published={load.data} />;
}

/** `debated`: the models argue about this account's exits every day. */
export function ExitView({ published, debated = true }: { published: ExitsResponse; debated?: boolean }) {
  const symbols = [
    ...published.exits.slice(0, 40).map((e) => e.symbol),
    ...published.comparisons.flatMap((c) => (c.position ? [c.symbol] : [])),
  ];
  const { ticks, last } = useTicks([...new Set(symbols)]);
  const data = withLiveExits(published, ticks);
  return (
    <>
      {data.unavailable_reason && <p className="notice notice-warn">{data.unavailable_reason}</p>}
      <LiveNote last={last} open={data.exits.length > 0} />
      <Verdict data={data} />
      <Exited data={data} />
      <Comparisons data={data} />
      {debated && <Debate data={data} />}
      {data.study && data.study.exits > 0 && <Study study={data.study} />}
      <Usage data={data} />
    </>
  );
}
