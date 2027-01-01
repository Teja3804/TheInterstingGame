// The long/short futures plan (PAPER): account, risk limits and strategies. Display only: every
// figure comes from the backend (paper.json while config/futures.yaml is enabled), except the
// live profit of open trades, which ../live works out from the price stream.
import { useEffect, useState } from "react";
import type { FuturesOutlook, FuturesResponse, FuturesTest, OutlookRow, SeasonRow, WorldShock } from "../api";
import { along, BacktestTag, Gauge, pct, Section, signed, Stat, Swing, Warnings } from "../components/bits";
import { formatDate, formatNumber, signClass } from "../format";
import { useTicks, withLive } from "../live";

const ZONE = "Asia/Kolkata";

const priceTime = new Intl.DateTimeFormat("en-IN", {
  timeZone: ZONE,
  hour: "numeric",
  minute: "2-digit",
  second: "2-digit",
});
export const exact = (value: number) =>
  `₹${value.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export const inr = (value: number | null | undefined, sign = false) => {
  if (value === null || value === undefined) return "–";
  const text = Math.abs(Math.round(value)).toLocaleString("en-IN");
  return `${value < 0 ? "−" : sign && value > 0 ? "+" : ""}₹${text}`;
};
export const name = (symbol: string) => symbol.replace(".NS", "");
export const tone = (value: number) => (value > 0 ? "up" : value < 0 ? "down" : undefined);

export function PaperTag() {
  return <span className="tag tag-paper">PAPER</span>;
}

export function SideChip({ side }: { side: "long" | "short" }) {
  return (
    <span
      className={`chip ${side === "long" ? "chip-long" : "chip-short"}`}
      title={side === "long" ? "Gains when the price rises" : "Gains when the price falls"}
    >
      {side === "long" ? "Long ↑" : "Short ↓"}
    </span>
  );
}

function Orders({ data }: { data: FuturesResponse }) {
  const orders = data.orders ?? [];
  const [now] = useState(() => Date.now());
  const opened = !!data.next_open_utc && now >= Date.parse(data.next_open_utc);
  if (orders.length === 0)
    return (
      <p className="notice">
        {data.session_seen
          ? "None yet. This morning's orders are filled. New ones come after tonight's ranking, at about 7 to 8 PM India time."
          : "No orders for the next open."}
      </p>
    );
  return (
    <div className="table-scroll stack">
      {opened && (
        <p className="notice">
          The market has opened. These fill at today&apos;s opening price and move to the lists around this
          one within about 15 to 30 minutes.
        </p>
      )}
      <table>
        <thead>
          <tr>
            <th>Stock</th>
            <th>Order</th>
            <th className="num">Size</th>
            <th>Contract</th>
            <th>Why</th>
          </tr>
        </thead>
        <tbody>
          {orders.map((o) => (
            <tr key={`${o.symbol}-${o.action}`}>
              <td className="strong">{name(o.symbol)}</td>
              <td>
                {o.action === "open" ? "Open " : "Close "}
                <SideChip side={o.side} />
              </td>
              <td className="num">
                {o.lots} {o.lots === 1 ? "lot" : "lots"}
                {o.shares > 0 && <div className="sub">{formatNumber(o.shares, 0)} shares</div>}
              </td>
              <td data-label="contract">{formatDate(o.contract)}</td>
              <td className="words">
                {o.strategy_name}
                <div className="sub">{o.reason}</div>
                {o.exit_check?.replaces && (
                  <div className="sub">Takes the place of {name(o.exit_check.replaces)}</div>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

type Position = NonNullable<FuturesResponse["positions"]>[number];

/** When a trade ends without a stop: by its place in the nightly ranking, not at a price. */
function RankExit({ p }: { p: Position }) {
  if (p.rank === null || p.rank === undefined || !p.keep_rank) return null;
  const long = p.side === "long";
  const end = long ? "top" : "bottom";
  const place = Math.max(1, Math.round(100 * (long ? 1 - p.rank : p.rank)));
  return (
    <div className="sub">
      ranks in the {end} {place}%, closes outside {Math.round(100 * (1 - p.keep_rank))}%
    </div>
  );
}

function pastStop(p: Position) {
  return p.side === "long" ? p.price <= p.stop : p.price >= p.stop;
}

/** Whether the figures are moving with the market, and as of when. */
export function LiveNote({ last, open }: { last: number | null; open: boolean }) {
  const [started] = useState(() => Date.now());
  const [now, setNow] = useState(started);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 5000);
    return () => window.clearInterval(timer);
  }, []);
  if (!open) return null;
  if (last !== null && now - last < 3 * 60 * 1000)
    return (
      <p className="live-note" role="status">
        <span className="live-dot" aria-hidden="true" /> Live. Last price {priceTime.format(last)} India time.
      </p>
    );
  return (
    <p className="live-note" role="status">
      {last === null && now - started < 15_000
        ? "Connecting to live prices…"
        : "Not moving now: the market is closed or the live prices are not reachable."}
    </p>
  );
}

/** The price between the stop (left end) and the entry (middle). Drawing only. */
function StopTrack({ p }: { p: Position }) {
  const at = along((p.price - p.entry_price) / (p.entry_price - p.stop || 1), 1);
  return (
    <span className="stop-track" aria-hidden="true">
      <i className={at < 50 ? "down" : "up"} style={{ left: `${at}%` }} />
    </span>
  );
}

function Positions({ data }: { data: FuturesResponse }) {
  const rows = data.positions ?? [];
  if (rows.length === 0)
    return <p className="notice">No open trades. The orders below fill at the next open.</p>;
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Stock</th>
            <th className="num">Profit / loss</th>
            <th className="num">Price</th>
            <th>Side</th>
            <th className="num">Entry</th>
            <th className="num">Stop</th>
            <th>Target</th>
            <th className="num">Margin used</th>
            <th>Closes by</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((p) => (
            <tr key={p.symbol}>
              <td>
                <span className="strong">{name(p.symbol)}</span>
                <div className="sub">
                  {p.lots} {p.lots === 1 ? "lot" : "lots"}, {formatNumber(p.shares, 0)} shares
                </div>
              </td>
              <td className={`num strong ${signClass(p.pnl)}`}>
                {inr(p.pnl, true)}
                <StopTrack p={p} />
              </td>
              <td className="num">
                {exact(p.price)}
                <div className="sub">
                  {p.price_as_of_utc ? priceTime.format(Date.parse(p.price_as_of_utc)) : "last close"}
                </div>
              </td>
              <td>
                <SideChip side={p.side} />
              </td>
              <td className="num">
                {exact(p.entry_price)}
                <div className="sub">{formatDate(p.entry_date)}</div>
              </td>
              <td className="num">
                {exact(p.stop)}
                <div className="sub">
                  {pastStop(p) ? "reached: closing" : `${inr(p.loss_at_stop, true)} if hit`}
                </div>
              </td>
              <td>
                {p.target === null ? "none" : exact(p.target)}
                <RankExit p={p} />
              </td>
              <td className="num">{inr(p.margin)}</td>
              <td>
                day {p.sessions} of {p.max_hold}
                <div className="sub">contract {formatDate(p.contract)}</div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="footnote">
        The line under each profit starts at the stop on the left; the mark in the middle is the entry.
      </p>
    </div>
  );
}

/** The open trades added up. Moves with the live prices, like the table above it. */
function OpenTotal({ rows }: { rows: Position[] }) {
  const net = rows.reduce((sum, p) => sum + p.pnl, 0);
  const charges = rows.reduce((sum, p) => sum + p.charges, 0);
  const side = (want: Position["side"]) =>
    rows.filter((p) => p.side === want).reduce((sum, p) => sum + p.pnl, 0);
  const up = rows.filter((p) => p.pnl > 0).length;
  const down = rows.filter((p) => p.pnl < 0).length;
  return (
    <div className="totals">
      <h3>Net profit or loss on open trades</h3>
      <div className="stat-row">
        <Stat label="Net" value={inr(net, true)} tone={tone(net)} hint="after charges" />
        <Stat
          label="Before charges"
          value={inr(net + charges, true)}
          tone={tone(net + charges)}
          hint={`charges ${inr(charges)}`}
        />
        <Stat label="Longs" value={inr(side("long"), true)} tone={tone(side("long"))} />
        <Stat label="Shorts" value={inr(side("short"), true)} tone={tone(side("short"))} />
        <Stat label="In profit" value={`${up} of ${rows.length}`} hint={`${down} at a loss`} />
      </div>
    </div>
  );
}

function Charges({ data }: { data: NonNullable<FuturesResponse["charges"]> }) {
  const [all, setAll] = useState(false);
  const rows = all ? data.rows : data.rows.slice(0, 10);
  return (
    <Section title="Charges" aside={<PaperTag />}>
      <div className="stat-row">
        <Stat label="This month" value={inr(data.month)} />
        <Stat
          label="Since it opened"
          value={inr(data.total)}
          hint={`${data.trades} ${data.trades === 1 ? "trade" : "trades"}`}
        />
      </div>
      <p className="footnote">
        {data.first_lot !== null &&
          `${inr(data.first_lot)} for the first lot and ${inr(data.extra_lot)} for each further lot, paid on entry. No charge on exit. `}
        Already taken out of every profit on this page.
      </p>
      {rows.length > 0 && (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Trade</th>
                <th className="num">Lots</th>
                <th className="num">Charge</th>
                <th>Date</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((f) => (
                <tr key={`${f.date}-${f.symbol}-${f.action}`}>
                  <td>
                    <span className="strong">{name(f.symbol)}</span> <SideChip side={f.side} />
                  </td>
                  <td className="num">{f.lots}</td>
                  <td className="num">{inr(f.charges)}</td>
                  <td>{formatDate(f.date)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data.rows.length > 10 && (
        <button type="button" onClick={() => setAll(!all)}>
          {all ? "Show fewer" : `Show all ${data.rows.length}`}
        </button>
      )}
    </Section>
  );
}

function MonthTable({
  rows,
  target,
}: {
  rows: { month: string; profit: number; pct: number | null }[];
  target: number;
}) {
  const newest = rows[rows.length - 1]?.month;
  const most = Math.max(...rows.map((m) => Math.abs(m.profit)));
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Month</th>
            <th className="num">Profit / loss</th>
            <th className="num">Of the account</th>
            <th>Goal</th>
          </tr>
        </thead>
        <tbody>
          {[...rows].reverse().map((m) => (
            <tr key={m.month}>
              <td>{formatDate(`${m.month}-01`).slice(2)}</td>
              <td className={`num ${signClass(m.profit)}`}>
                {rows.length > 2 ? (
                  <Swing value={m.profit} most={most}>
                    {inr(m.profit, true)}
                  </Swing>
                ) : (
                  inr(m.profit, true)
                )}
              </td>
              <td className={`num ${signClass(m.pct)}`}>{signed(m.pct, 2)}</td>
              <td>{m.profit >= target ? "reached" : m.month === newest ? "in progress" : "missed"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** This month's profit on a line that ends at the goal. The figures stay in words beside it. */
function MonthScale({ profit, goal, left }: { profit: number; goal: number; left: number }) {
  const at = along(profit, goal);
  return (
    <div className="month">
      <div className="month-figure" style={{ left: `${at}%`, transform: `translateX(-${at}%)` }}>
        <span className="stat-label">This month</span>
        <span className={`month-value ${tone(profit) ?? ""}`}>{inr(profit, true)}</span>
      </div>
      <div className="month-line" aria-hidden="true">
        <i
          className={profit < 0 ? "month-fill down" : "month-fill up"}
          style={{ left: `${Math.min(at, 50)}%`, width: `${Math.abs(at - 50)}%` }}
        />
        <b style={{ left: `${at}%` }} />
      </div>
      <div className="month-ends">
        <span aria-hidden="true">{inr(-goal)}</span>
        <span aria-hidden="true">₹0</span>
        <span>
          goal {inr(goal)}, {inr(left)} to go
        </span>
      </div>
    </div>
  );
}

export function FuturesAccount({ data: published }: { data: FuturesResponse }) {
  const { ticks, last } = useTicks((published.positions ?? []).map((p) => p.symbol));
  const data = withLive(published, ticks);
  const a = data.account;
  if (!a) return <p className="notice notice-warn">{data.unavailable_reason ?? "No account yet."}</p>;
  const by = data.by_strategy;
  return (
    <>
      {a.stopped && (
        <p className="notice notice-error">
          Trading is stopped: the total loss limit was reached. It stays off until you decide.
        </p>
      )}
      {a.paused_this_month && !a.stopped && (
        <p className="notice notice-warn">
          Paused until next month: this month&apos;s loss limit was reached.
        </p>
      )}
      <section className="hero">
        <div className="hero-head">
          <h2>Futures account, long and short</h2>
          <PaperTag />
          <LiveNote last={last} open={(data.positions?.length ?? 0) > 0} />
        </div>
        <MonthScale profit={a.month_pnl} goal={data.target_per_month} left={a.month_left_to_target} />
        <div className="stat-row">
          <Stat
            label="Account value"
            value={inr(a.value)}
            hint={a.live ? "with today's prices" : `at the ${formatDate(a.as_of)} close`}
          />
          <Stat
            label="Since it opened"
            value={inr(a.total_pnl, true)}
            tone={tone(a.total_pnl)}
            hint={`${signed(a.total_pnl_pct, 2)} since ${formatDate(a.opened)}`}
          />
          <Stat
            label="Money at work"
            value={inr(a.margin_used)}
            hint={
              <>
                <Gauge part={a.margin_used} whole={data.margin_cap} />
                of {inr(data.margin_cap)} margin; controls {inr(a.contract_value)} of stock
              </>
            }
          />
          <Stat label="Backup" value={inr(a.backup)} hint="covers losses; not used for new trades" />
        </div>
      </section>
      <Section title="Open trades" aside={<PaperTag />}>
        <Positions data={data} />
        {(data.positions?.length ?? 0) > 0 && <OpenTotal rows={data.positions ?? []} />}
      </Section>
      <Section title="Orders for the next open" aside={<PaperTag />}>
        <Orders data={data} />
      </Section>
      {by && (
        <Section title="Profit and loss by strategy" aside={<PaperTag />}>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Strategy</th>
                  <th className="num">Closed trades</th>
                  <th className="num">Won</th>
                  <th className="num">Closed profit</th>
                  <th className="num">Open profit</th>
                  <th className="num">Total</th>
                </tr>
              </thead>
              <tbody>
                {by.rows.map((s) => (
                  <tr key={s.key}>
                    <td>
                      {s.name} <span className="tag">{s.status === "trial" ? "on trial" : s.status}</span>
                    </td>
                    <td className="num">{s.closed}</td>
                    <td className="num">{s.wins}</td>
                    <td className={`num ${signClass(s.realised)}`}>{inr(s.realised, true)}</td>
                    <td className={`num ${signClass(s.open)}`}>{inr(s.open, true)}</td>
                    <td className={`num strong ${signClass(s.total)}`}>{inr(s.total, true)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      )}
      <div className="pair">
        {data.charges && <Charges data={data.charges} />}
        <div>
          {(data.months?.length ?? 0) > 0 && (
            <Section title="Month by month" aside={<PaperTag />}>
              <MonthTable rows={data.months ?? []} target={data.target_per_month} />
            </Section>
          )}
          <Section title="Rules in force">
            <ul className="findings">
              {data.rules.map((rule) => (
                <li key={rule}>{rule}</li>
              ))}
            </ul>
          </Section>
        </div>
      </div>
      <Section title="Trade history" aside={<PaperTag />}>
        {(data.fills?.length ?? 0) === 0 ? (
          <p className="notice">No trades filled yet.</p>
        ) : (
          <div className="table-scroll stack">
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Trade</th>
                  <th className="num">Shares</th>
                  <th className="num">Price</th>
                  <th className="num">Profit / loss</th>
                  <th>Why</th>
                </tr>
              </thead>
              <tbody>
                {data.fills?.map((f) => (
                  <tr key={`${f.date}-${f.symbol}-${f.action}`}>
                    <td>{formatDate(f.date)}</td>
                    <td>
                      {f.action === "open" ? "Opened" : "Closed"} <SideChip side={f.side} />{" "}
                      <span className="strong">{name(f.symbol)}</span>
                    </td>
                    <td className="num" data-label="shares">
                      {formatNumber(f.shares, 0)}
                    </td>
                    <td className="num" data-label="price">
                      {exact(f.price)}
                      {f.estimate && <div className="sub">estimate until tonight</div>}
                    </td>
                    <td className={`num ${signClass(f.pnl)}`}>{f.pnl === null ? "" : inr(f.pnl, true)}</td>
                    <td className="words">{f.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>
    </>
  );
}

/** The recent years next to the whole test: they are the fairer guide. */
function TestTable({ data }: { data: FuturesResponse }) {
  const test = data.backtest;
  const recent = test?.recent;
  if (!test) return null;
  const columns: [string, FuturesTest][] = [
    ...(recent ? ([[`Since ${recent.from.slice(0, 4)}`, recent]] as [string, FuturesTest][]) : []),
    [`Since ${test.from.slice(0, 4)}`, test.book],
  ];
  // One run can be lucky; the average of the repeats is the fairer figure.
  const typical = (t: FuturesTest) => (t === recent ? recent.shaken_avg_pct : test.shaken.avg_month_pct);
  const line = (label: string, cell: (t: FuturesTest) => string) => (
    <tr>
      <td>{label}</td>
      {columns.map(([name, t]) => (
        <td key={name} className="num">
          {cell(t)}
        </td>
      ))}
    </tr>
  );
  return (
    <div className="pair">
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Past test</th>
              {columns.map(([name]) => (
                <th key={name} className="num">
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {line("Average month, all repeats", (t) => signed(typical(t), 2))}
            {line("In rupees", (t) => inr((typical(t) / 100) * data.capital, true))}
            {line("Average month, this one run", (t) => signed(t.avg_month_pct, 2))}
            {line("Months at the goal", (t) => pct(t.months_at_target))}
            {line("Months that made money", (t) => pct(t.months_positive))}
            {line("Best month", (t) => signed(t.best_month_pct))}
            {line("Worst month", (t) => signed(t.worst_month_pct))}
            {line("Worst fall from a high", (t) => `−${formatNumber(t.worst_fall_pct, 0)}%`)}
            {line("Trades", (t) => formatNumber(t.trades, 0))}
            {line("Profit from longs", (t) => inr(t.profit_by_side.long, true))}
            {line("Profit from shorts", (t) => inr(t.profit_by_side.short, true))}
          </tbody>
        </table>
      </div>
      <div>
        <p className="footnote">
          We repeat the test {test.shaken.runs} times with slightly changed scores, because one run can be
          lucky. The rows below the first two are for one run. The recent years are the better guide.
        </p>
        {test.redrawn && (
          <p>
            If the years since {test.from.slice(0, 4)} came in another mix, the average month would be between{" "}
            {signed(test.redrawn[0], 1)} and {signed(test.redrawn[1], 1)} (19 times out of 20). Expect less in
            real life: the rules were picked after seeing these same years.
          </p>
        )}
        {test.fresh && test.fresh.lowest_pct !== undefined && (
          <p>
            We also opened a new account at the start of each month since {test.from.slice(0, 4)},{" "}
            {test.fresh.accounts} in all. On average the first year made{" "}
            {signed(test.fresh.year_pct ?? null, 1)}; {pct(test.fresh.lost ?? null)} ended it in loss, the
            worst at {signed(test.fresh.worst_year_pct ?? null, 1)}. The deepest any of them went below its
            start was {inr((test.fresh.lowest_pct / 100) * data.capital, true)}.
          </p>
        )}
      </div>
    </div>
  );
}

/** Frozen rules against the live ones, on new sessions only. */
function Race({ race }: { race: NonNullable<NonNullable<FuturesResponse["backtest"]>["race"]> }) {
  return (
    <Section title="Live rules against older versions" aside={<PaperTag />}>
      {race.sessions < 1 ? (
        <p>
          Starts with the first session after {formatDate(race.start)}. Version 1 and the same rules with ₹15
          lakh stay frozen, so every later change has to prove itself on days nobody has seen.
        </p>
      ) : (
        <>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Rules</th>
                  <th className="num">Profit / loss</th>
                  <th className="num">Of the account</th>
                  <th className="num">Worst fall</th>
                  <th className="num">Closed trades</th>
                </tr>
              </thead>
              <tbody>
                {race.runners.map((r) => (
                  <tr key={r.key}>
                    <td>{r.name}</td>
                    <td className={`num ${signClass(r.profit)}`}>{inr(r.profit, true)}</td>
                    <td className={`num ${signClass(r.pct)}`}>{signed(r.pct, 2)}</td>
                    <td className="num">−{formatNumber(r.worst_fall_pct, 1)}%</td>
                    <td className="num">{r.trades}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="footnote">
            {race.sessions} {race.sessions === 1 ? "session" : "sessions"} since {formatDate(race.start)}. All
            start with an empty ₹50 lakh account and get the same prices and costs, so the figures differ from
            the account above.
          </p>
        </>
      )}
    </Section>
  );
}

function TestStats({ test, capital }: { test: FuturesTest; capital: number }) {
  const average = test.avg_month_pct ?? 0;
  return (
    <div className="stat-row">
      <Stat
        label="Average month"
        value={signed(test.avg_month_pct, 2)}
        tone={tone(average)}
        hint={inr((average / 100) * capital, true)}
      />
      <Stat
        label="Months at the goal"
        value={pct(test.months_at_target)}
        hint={`${pct(test.months_positive)} made money`}
      />
      <Stat
        label="Best / worst month"
        value={`${signed(test.best_month_pct)} / ${signed(test.worst_month_pct)}`}
      />
      <Stat
        label="Worst fall"
        value={`−${formatNumber(test.worst_fall_pct, 0)}%`}
        tone="down"
        hint="from a high to the next low"
      />
      <Stat
        label="Trades"
        value={formatNumber(test.trades, 0)}
        hint={`longs ${inr(test.profit_by_side.long, true)}, shorts ${inr(test.profit_by_side.short, true)}`}
      />
    </div>
  );
}

/** Below the alerts on the Risk desk page: the limits, and what the rules did in the past. */
/** Points for a yield, percent for everything else. */
export const worldMove = (value: number | null | undefined, rate: boolean, digits = 1) =>
  value == null
    ? "–"
    : rate
      ? `${value > 0 ? "+" : value < 0 ? "−" : ""}${formatNumber(Math.abs(value), 2)} points`
      : signed(value, digits);

function Shocks({ rows }: { rows: WorldShock[] }) {
  const worst = Math.max(...rows.map((s) => Math.abs(s.effect ?? 0)));
  return (
    <Section title="If the world moves against us" aside={<PaperTag />}>
      <p>
        What one bad week in each market would do to the trades open now, going by how each stock moved with
        it over the last three years.
      </p>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Market</th>
              <th className="num">A big week that hurts</th>
              <th className="num">Our trades</th>
              <th>Hit hardest</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((s) => (
              <tr key={s.key}>
                <td>{s.name}</td>
                <td className="num">{worldMove(s.move_pct, s.rate)}</td>
                <td className={`num ${signClass(s.effect)}`}>
                  <Swing value={s.effect} most={worst}>
                    {inr(s.effect, true)}
                  </Swing>
                </td>
                <td>{s.most ? name(s.most) : "–"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="footnote">Each market alone. They often move together, so do not add the rows up.</p>
    </Section>
  );
}

export function FuturesRisk({ data }: { data: FuturesResponse }) {
  const test = data.backtest;
  const bestYear = Math.max(...(test?.years ?? []).map((y) => Math.abs(y.profit)));
  return (
    <>
      {data.account && data.positions && data.positions.length > 0 && (
        <Section title="Risk right now" aside={<PaperTag />}>
          <div className="stat-row">
            <Stat
              label="If every stop is hit"
              value={inr(data.account.if_every_stop ?? null, true)}
              tone="down"
              hint="from here, without price gaps"
            />
            <Stat
              label="Contracts held"
              value={inr(data.account.contract_value)}
              hint={`${data.positions.length} trades`}
            />
            <Stat
              label="Leaning"
              value={inr(Math.abs(data.account.leaning ?? 0))}
              hint={(data.account.leaning ?? 0) >= 0 ? "more long than short" : "more short than long"}
            />
            <Stat label="Margin used" value={inr(data.account.margin_used)} />
          </div>
        </Section>
      )}
      <div className="pair">
        {(data.shocks?.length ?? 0) > 0 && <Shocks rows={data.shocks ?? []} />}
        <Section title="Limits the account obeys">
          <ul className="findings">
            {data.rules.map((rule) => (
              <li key={rule}>{rule}</li>
            ))}
          </ul>
        </Section>
      </div>
      {test && (
        <Section
          title={`These exact rules on past prices, ${formatDate(test.from)} to ${formatDate(test.to)}`}
          aside={<BacktestTag />}
        >
          <TestTable data={data} />
          <p>
            For comparison, over the same months the Nifty itself averaged{" "}
            {signed(test.compare.index_month_pct, 2)} a month
            {test.compare.random_month_pct !== undefined && (
              <>
                , and the same rules with randomly picked stocks averaged{" "}
                {signed(test.compare.random_month_pct, 2)} (best of {test.compare.random_runs} tries{" "}
                {signed(test.compare.random_best_pct, 2)})
              </>
            )}
            . With the scores slightly shaken, {test.shaken.runs} repeats averaged{" "}
            {signed(test.shaken.low, 2)} to {signed(test.shaken.high, 2)}: that spread is luck.
          </p>
          <div className="pair">
            <div>
              <h3>Last 24 months</h3>
              <MonthTable rows={test.months} target={data.target_per_month} />
            </div>
            <div>
              <h3>Every year</h3>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Year</th>
                      <th className="num">Profit / loss</th>
                      <th className="num">Of the account</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[...test.years].reverse().map((y) => (
                      <tr key={y.year}>
                        <td>{y.year}</td>
                        <td className={`num ${signClass(y.profit)}`}>
                          <Swing value={y.profit} most={bestYear}>
                            {inr(y.profit, true)}
                          </Swing>
                        </td>
                        <td className={`num ${signClass(y.pct)}`}>{signed(y.pct)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
          <Warnings
            items={[
              "Every trade uses the real contract of its day: price, size and an estimated margin and trading cost. Profits are not reinvested.",
              "The monthly loss limit is on, as in the account. There is no limit on the total loss.",
              `Real NSE futures prices for the ${test.ever} stocks that were liquid at some time, including companies that later failed.`,
              "Each year is scored by models trained only on earlier years, but the set-up was chosen after seeing these results, so expect less in future.",
            ]}
          />
        </Section>
      )}
    </>
  );
}

const MONTHS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

function Ranking({ title, rows, of }: { title: string; rows: OutlookRow[]; of: number }) {
  return (
    <>
      <h3>{title}</h3>
      <div className="table-scroll stack">
        <table>
          <thead>
            <tr>
              <th className="num">Rank of {of}</th>
              <th>Stock</th>
              <th>What stands out</th>
              <th>Its own best strategy</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.symbol}>
                <td className="num" data-label="rank">
                  {r.place}
                </td>
                <td className="strong">{name(r.symbol)}</td>
                <td className="words">{r.stands_out || "nothing single; a mix of small things"}</td>
                <td className="words" data-label="Its own best strategy:">
                  {r.own ?? "too little history"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function Season({ title, rows }: { title: string; rows: SeasonRow[] }) {
  return (
    <div>
      <h3>{title}</h3>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Stock</th>
              <th className="num">Average against the market</th>
              <th className="num">Years it beat the market</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.symbol}>
                <td className="strong">{name(r.symbol)}</td>
                <td className={`num ${signClass(r.avg_pct)}`}>{signed(r.avg_pct)}</td>
                <td className="num">
                  {r.beat} of {r.years}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Outlook({ view }: { view: FuturesOutlook }) {
  const month = MONTHS[view.season.month - 1];
  return (
    <>
      <Section title={`Today's ranking, ${formatDate(view.day)} close`}>
        <p>
          The market is {view.market.swings === "normal" ? "neither calm nor jumpy" : view.market.swings} and{" "}
          {view.market.rising ? "above" : "below"} its 100-day average. The account buys from the top and
          shorts from the bottom. A rank is not a chance of profit.
        </p>
        <Ranking title="Candidates to buy" rows={view.best} of={view.stocks} />
        <Ranking title="Candidates to short" rows={view.worst} of={view.stocks} />
      </Section>
      <Section title={`${month} in past years`}>
        <p className="footnote">
          Each stock against the average stock. With {view.stocks} stocks some look seasonal by luck, so this
          is one input to the ranking and never a reason to trade by itself.
        </p>
        <div className="pair">
          <Season title={`Usually strong in ${month}`} rows={view.season.best} />
          <Season title={`Usually weak in ${month}`} rows={view.season.worst} />
        </div>
      </Section>
    </>
  );
}

function OwnStrategies({ rows }: { rows: NonNullable<FuturesResponse["own_strategies"]> }) {
  const [find, setFind] = useState("");
  const shown = rows.filter((r) => name(r.symbol).includes(find.trim().toUpperCase()));
  return (
    <Section title="Each stock's own strategies">
      <p className="footnote">
        For every stock about 40,000 rules were tried on its own past, and this year&apos;s are the ones that
        worked best before this year. Alone they are weak; the ranking uses 200 per stock together with
        everything else.
      </p>
      <label className="find">
        Find a stock <input value={find} onChange={(e) => setFind(e.target.value)} placeholder="HAVELLS" />
      </label>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Stock</th>
              <th>Rule</th>
              <th className="num">Past cases</th>
            </tr>
          </thead>
          <tbody>
            {(find ? shown : shown.slice(0, 15)).flatMap((r) =>
              r.rules.map((rule, i) => (
                <tr key={`${r.symbol}-${rule.words}`}>
                  <td className="strong">{i === 0 ? name(r.symbol) : ""}</td>
                  <td className="words">{rule.words}</td>
                  <td className="num">{rule.cases}</td>
                </tr>
              )),
            )}
          </tbody>
        </table>
      </div>
      {!find && shown.length > 15 && (
        <p className="footnote">Showing 15 of {shown.length} stocks. Type a name to see another.</p>
      )}
    </Section>
  );
}

export function FuturesStrategies({ data }: { data: FuturesResponse }) {
  return (
    <>
      {data.outlook?.day && <Outlook view={data.outlook} />}
      {(data.plays ?? []).map((play) => (
        <Section key={play.key} title={play.name} aside={<BacktestTag />}>
          <p>
            {play.description}{" "}
            <span className="tag">{play.status === "trial" ? "on trial, not proven" : "approved"}</span>
          </p>
          <p className="footnote">
            Stop {play.stop_atr} times the usual daily range;{" "}
            {play.target_r ? `target ${play.target_r} times the risk` : "no fixed target"}; closes after{" "}
            {play.max_hold} trading days.
          </p>
          {play.backtest ? (
            <TestStats test={play.backtest} capital={data.capital} />
          ) : (
            <TestTable data={data} />
          )}
        </Section>
      ))}
      {data.backtest?.race && <Race race={data.backtest.race} />}
      {data.own_strategies && <OwnStrategies rows={data.own_strategies} />}
      <Section title="Daily AI search">
        {data.lab ? (
          <>
            <p>
              {data.lab.ideas_tried} long/short ideas tried, {data.lab.approved} approved. Latest day:{" "}
              {formatDate(data.lab.latest_day)}.
            </p>
            {data.lab.message && <p className="lab-message">{data.lab.message}</p>}
            {data.lab.report_url && (
              <p>
                <a href={data.lab.report_url}>Read the full debate and results</a>
              </p>
            )}
          </>
        ) : (
          <p className="notice">The search under the futures plan has not run yet.</p>
        )}
      </Section>
    </>
  );
}
