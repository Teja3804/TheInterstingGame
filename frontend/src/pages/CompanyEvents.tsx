// "Results & deals": two PAPER accounts beside the ones we already run, whose ranking also reads company
// results and block deals. Display only.
import { useState } from "react";
import { screens, type EventMark, type EventsPair, type EventsResponse, type WorldSide } from "../api";
import { Section, signed } from "../components/bits";
import { RiskDeskPanel } from "../components/RiskDesk";
import { formatDate, formatInstant, formatNumber, signClass } from "../format";
import { useLoad } from "../useLoad";
import { FuturesAccount, inr, name, PaperTag } from "./Futures";

const BASE = { plain: "Paper trading", world: "WRT other" } as const;

type Tab = "compare" | EventsPair["key"];

function Compare({ data }: { data: EventsResponse }) {
  const sides = data.pairs.flatMap((p) => [
    { key: `${p.key}-with`, side: p.with_events },
    { key: `${p.key}-without`, side: p.without },
  ]);
  const row = (label: string, cell: (s: WorldSide) => string, sign?: (s: WorldSide) => number | null) => (
    <tr>
      <td>{label}</td>
      {sides.map(({ key, side }) => (
        <td key={key} className={`num ${sign ? signClass(sign(side)) : ""}`}>
          {cell(side)}
        </td>
      ))}
    </tr>
  );
  const from = data.pairs[0]?.from;
  return (
    <Section title="With and without the new data" aside={<PaperTag />}>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>₹50 lakh each, same rules</th>
              {data.pairs.flatMap((p) => [
                <th key={`${p.key}-with`} className="num">
                  {BASE[p.key]} + results &amp; deals
                </th>,
                <th key={`${p.key}-without`} className="num">
                  {BASE[p.key]}
                </th>,
              ])}
            </tr>
          </thead>
          <tbody>
            {from &&
              row(
                `Profit since ${formatDate(from)} (PAPER)`,
                (s) => inr(s.since_start, true),
                (s) => s.since_start,
              )}
            {row("Open trades", (s) => formatNumber(s.trades_open, 0))}
            {row("Loss if every stop is hit", (s) => inr(s.if_every_stop, true))}
            {row("Past test: average month since 2024 (BACKTEST)", (s) => signed(s.recent_month_pct, 2))}
            {row("Past test: average month since 2012 (BACKTEST)", (s) => signed(s.avg_month_pct, 2))}
            {row("Past test: worst fall (BACKTEST)", (s) =>
              s.worst_fall_pct === null ? "–" : `−${formatNumber(s.worst_fall_pct, 0)}%`,
            )}
          </tbody>
        </table>
      </div>
      <p className="footnote">
        The past gain is small and this mix was picked out of about 25, so only new trading days can show
        whether it is real. The new accounts started empty while the other two already held trades, so for the
        first weeks they also differ for that reason. Between results seasons the rankings are nearly the
        same; most results come from mid-January, April, July and October.
      </p>
      {data.pairs.map((p) => (
        <p key={p.key}>
          <b>{BASE[p.key]}:</b>{" "}
          {p.only_here.length === 0 && p.only_there.length === 0
            ? "both hold and order the same stocks."
            : `only with the new data: ${p.only_here.map(name).join(", ") || "none"}. Only without it: ${p.only_there.map(name).join(", ") || "none"}.`}
        </p>
      ))}
    </Section>
  );
}

function why(m: EventMark) {
  const parts = [];
  if (m.results) {
    parts.push(
      `${signed(m.results.moved_pct, 1)} against the market on its results, ${formatDate(m.results.reacted)}`,
    );
  }
  if (m.block) {
    parts.push(
      `funds sold ₹${formatNumber(m.block.sold_crore, 0)} crore in a block deal, ${formatDate(m.block.date)}`,
    );
  }
  return parts.join("; ");
}

function Marks({ events }: { events: NonNullable<EventsPair["events"]> }) {
  const [all, setAll] = useState(false);
  const rows = all ? events.stocks : events.stocks.slice(0, 15);
  const soon = events.upcoming.filter((u) => u.held);
  const { rules } = events;
  return (
    <Section title="Stocks the new data moves">
      <p>
        After its results a stock is pushed the way it reacted, for {rules.results_sessions} trading days.
        After funds sell more than ₹{formatNumber(rules.block_crore, 0)} crore of it in block deals it is
        pushed down for {rules.block_sessions}.
      </p>
      {rows.length === 0 ? (
        <p className="notice">None on {formatDate(events.day)}.</p>
      ) : (
        <div className="table-scroll stack">
          <table>
            <thead>
              <tr>
                <th>Stock</th>
                <th className="num">Rank with it</th>
                <th className="num">Without</th>
                <th>Because</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((m) => (
                <tr key={m.symbol}>
                  <td className="strong">
                    {name(m.symbol)} {m.held && <span className="tag">ours</span>}
                  </td>
                  <td className="num" data-label="rank">
                    {formatNumber(100 * m.rank, 0)}%
                  </td>
                  <td className="num" data-label="without">
                    {formatNumber(100 * m.rank_without, 0)}%
                  </td>
                  <td className="words">{why(m)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {events.stocks.length > 15 && (
        <button type="button" onClick={() => setAll(!all)}>
          {all ? "Show fewer" : `Show all ${events.stocks.length}`}
        </button>
      )}
      <p className="footnote">
        Rank 100% is the best buy, 0% the best sell. From NSE&apos;s public website, after the close of{" "}
        {formatDate(events.day)}.
      </p>
      <h3>Results coming up in our stocks</h3>
      <p>
        {soon.length === 0
          ? "None announced yet."
          : soon.map((u) => `${name(u.symbol)} ${formatDate(u.date)}`).join(", ") + "."}
      </p>
    </Section>
  );
}

export function CompanyEvents({ zone }: { zone: string }) {
  const load = useLoad(screens.events, "events");
  const [tab, setTab] = useState<Tab>("compare");
  if (load.error) return <p className="notice notice-error">Not available: {load.error}</p>;
  const data = load.data;
  if (!data) return <p className="notice">Loading the two accounts…</p>;
  const pair = data.pairs.find((p) => p.key === tab);
  const made = data.pairs.find((p) => p.events)?.events;
  const tabs: [Tab, string][] = [
    ["compare", "Side by side"],
    ...data.pairs.map((p): [Tab, string] => [p.key, `${BASE[p.key]} + results & deals`]),
  ];
  return (
    <>
      <Section title="Company results and block deals" aside={<PaperTag />}>
        <p>
          Two more ₹50 lakh paper accounts, one beside Paper trading and one beside WRT other, with the same
          rules and limits. Their ranking also reads how stocks reacted to their results and where funds sold
          big blocks. The two original accounts are not changed by this.
        </p>
        <p className="footnote">
          {made
            ? `Ranking made ${formatInstant(made.made_at_utc, zone)}.`
            : "The first ranking with this data has not been made yet."}
        </p>
      </Section>
      <div className="subtabs" role="tablist" aria-label="Results and deals">
        {tabs.map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={tab === key}
            className={tab === key ? "subtab active" : "subtab"}
            onClick={() => setTab(key)}
          >
            {label}
          </button>
        ))}
      </div>
      {pair ? (
        <>
          <FuturesAccount key={pair.key} data={pair.account} />
          {pair.events && <Marks events={pair.events} />}
          <RiskDeskPanel desk={pair.risk} zone={zone} pushed={false} />
        </>
      ) : (
        <>
          <Compare data={data} />
          {data.pairs[0]?.events && <Marks events={data.pairs[0].events} />}
        </>
      )}
    </>
  );
}
