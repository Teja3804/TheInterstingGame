// "WRT other" (with respect to other markets): the second PAPER account, which also reads US,
// Asian and European markets, commodities, currencies and bonds. Display only.
import { useMemo, useState } from "react";
import {
  screens,
  type WorldDebate,
  type WorldEvidence,
  type WorldLink,
  type WorldResponse,
  type WorldSide,
} from "../api";
import { BacktestTag, pct, Section, signed, Stat } from "../components/bits";
import { RiskDeskPanel } from "../components/RiskDesk";
import { formatDate, formatInstant, formatNumber, signClass } from "../format";
import { useLoad } from "../useLoad";
import { ExitView } from "./Exits";
import { FuturesAccount, FuturesRisk, inr, name, PaperTag, tone, worldMove } from "./Futures";

type World = NonNullable<WorldResponse["world"]>;

const TABS = [
  ["account", "Account"],
  ["links", "Connections"],
  ["risk", "Risk"],
  ["exits", "Exits"],
  ["models", "What the models say"],
] as const;
type Tab = (typeof TABS)[number][0];

const GROUPS: Record<string, string> = {
  us: "US and emerging markets",
  twins: "Indian companies in New York",
  energy: "Oil",
  metals: "Metals",
  asia: "Japan, China, Hong Kong, Korea",
  europe: "UK and Germany",
  money: "Currencies and bonds",
};

function Compare({ data }: { data: WorldResponse }) {
  const { plain, world, from } = data.compare;
  const row = (label: string, cell: (s: WorldSide) => string, sign?: (s: WorldSide) => number | null) => (
    <tr>
      <td>{label}</td>
      {[world, plain].map((side, i) => (
        <td key={i} className={`num ${sign ? signClass(sign(side)) : ""}`}>
          {cell(side)}
        </td>
      ))}
    </tr>
  );
  return (
    <Section title="The two paper accounts side by side">
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>₹50 lakh each, same stocks and rules</th>
              <th className="num">WRT other</th>
              <th className="num">Current account</th>
            </tr>
          </thead>
          <tbody>
            {from && row(`Profit since ${formatDate(from)} (PAPER)`, (s) => inr(s.since_start, true), (s) => s.since_start)}
            {row("Open trades", (s) => formatNumber(s.trades_open, 0))}
            {row("Loss if every stop is hit", (s) => inr(s.if_every_stop, true))}
            {row("Past test: average month since 2024 (BACKTEST)", (s) => signed(s.recent_month_pct, 2))}
            {row("Past test: average month since 2012 (BACKTEST)", (s) => signed(s.avg_month_pct, 2))}
            {row("Past test: months at the 4% goal (BACKTEST)", (s) => pct(s.months_at_target))}
            {row("Past test: worst fall (BACKTEST)", (s) =>
              s.worst_fall_pct === null ? "–" : `−${formatNumber(s.worst_fall_pct, 0)}%`,
            )}
          </tbody>
        </table>
      </div>
      <p className="footnote">
        About a third of the better past result came from using more models, not from the other
        markets. Only new trading days can show whether the rest is real.
      </p>
    </Section>
  );
}

function Night({ world }: { world: World }) {
  const groups = Object.keys(GROUPS).filter((g) => world.markets.some((m) => m.group === g));
  return (
    <Section title="The world now">
      <p>
        {world.final
          ? `America has closed. These moves are in the orders for ${formatDate(world.opens)}.`
          : `Evening version. The orders are decided again when America has closed, before India opens on ${formatDate(world.opens)}.`}
      </p>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Market</th>
              <th className="num">Since India closed</th>
              <th className="num">Week</th>
              <th className="num">Month</th>
              <th className="num">Price of</th>
            </tr>
          </thead>
          <tbody>
            {groups.map((g) => [
              <tr key={g} className="group-row">
                <th colSpan={5}>{GROUPS[g]}</th>
              </tr>,
              ...world.markets
                .filter((m) => m.group === g)
                .map((m) => (
                  <tr key={m.key}>
                    <td>{m.name}</td>
                    <td className={`num ${signClass(m.day_pct)}`}>
                      {worldMove(m.day_pct, m.rate)}
                      {m.same_day && <div className="sub">latest day</div>}
                    </td>
                    <td className={`num ${signClass(m.week_pct)}`}>{worldMove(m.week_pct, m.rate)}</td>
                    <td className={`num ${signClass(m.month_pct)}`}>{worldMove(m.month_pct, m.rate)}</td>
                    <td className="num">{formatDate(m.price_date)}</td>
                  </tr>
                )),
            ])}
          </tbody>
        </table>
      </div>
      <p className="footnote">
        Yahoo Finance, free and delayed. Asian markets close before India does, so their figure is their
        latest day.
        {world.waiting.length > 0 && ` Still waiting for: ${world.waiting.join(", ")}.`}
      </p>
    </Section>
  );
}

function Effects({ world }: { world: World }) {
  const [all, setAll] = useState(false);
  const rows = world.effects.filter((e) => e.held || all).slice(0, 60);
  return (
    <Section title="What that means for our stocks">
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Stock</th>
              <th className="num">Push from abroad</th>
              <th>Because</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((e) => (
              <tr key={e.symbol}>
                <td className="strong">{name(e.symbol)}</td>
                <td className={`num ${signClass(e.effect_pct)}`}>{signed(e.effect_pct, 2)}</td>
                <td className="words">
                  {e.from.length === 0
                    ? "no proven link moved"
                    : e.from.map((f) => `${f.name} ${signed(f.moved_pct, 1)}`).join(", ")}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <button type="button" onClick={() => setAll(!all)}>
        {all ? "Only stocks we hold or ordered" : "Show the biggest pushes in all stocks"}
      </button>
      <p className="footnote">
        The move of the stock itself, on top of the Nifty, that its past links stand for. A small part of
        the ranking, not a forecast.
      </p>
    </Section>
  );
}

function strength(corr: number) {
  const c = Math.abs(corr);
  return c >= 0.5 ? "very strong" : c >= 0.35 ? "strong" : c >= 0.25 ? "clear" : "weak but steady";
}

function Links({ world }: { world: World }) {
  const [stock, setStock] = useState("");
  const [group, setGroup] = useState("all");
  const [more, setMore] = useState(false);
  const market = useMemo(() => new Map(world.markets.map((m) => [m.key, m])), [world.markets]);
  const c = world.connections;
  const wanted = stock.trim().toUpperCase();
  const rows = c.links.filter((l) => {
    const g = market.get(l.market)?.group;
    return (
      (group === "all" ? g !== "twins" || wanted !== "" : g === group) &&
      (wanted === "" || l.stock.includes(wanted))
    );
  });
  const linked = new Set(c.links.map((l) => l.stock));
  return (
    <Section title="Which stock really moves with which market" aside={<BacktestTag />}>
      <p>
        We compared {formatNumber(c.stocks, 0)} stocks with {world.markets.length} markets, week by week since{" "}
        {c.from.slice(0, 4)}, after taking out the Nifty. {formatNumber(c.links.length, 0)} of{" "}
        {formatNumber(c.pairs, 0)} pairs passed: stronger than luck gives, and the same way in most years. {linked.size} stocks have at least one.
      </p>
      <div className="toggles link-filter">
        <label>
          Stock{" "}
          <input value={stock} onChange={(e) => setStock(e.target.value)} placeholder="RELIANCE" />
        </label>
        <label>
          Market{" "}
          <select value={group} onChange={(e) => setGroup(e.target.value)}>
            <option value="all">All</option>
            {Object.entries(GROUPS).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </div>
      {rows.length === 0 ? (
        <p className="notice">
          {wanted ? `${wanted}: no link here is stronger than luck.` : "No link here is stronger than luck."}
        </p>
      ) : (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Stock</th>
                <th>Market</th>
                <th className="num">When it rises 10%</th>
                <th>Link</th>
                <th className="num">Same way in</th>
              </tr>
            </thead>
            <tbody>
              {(more ? rows : rows.slice(0, 25)).map((l: WorldLink) => {
                const m = market.get(l.market);
                return (
                  <tr key={l.stock + l.market}>
                    <td className="strong">{l.stock}</td>
                    <td>{m?.name ?? l.market}</td>
                    <td className={`num ${signClass(l.effect_pct)}`}>
                      {signed(l.effect_pct, 1)}
                      {m?.rate && <div className="sub">per quarter point</div>}
                    </td>
                    <td>{strength(l.corr)}</td>
                    <td className="num">
                      {Math.round(l.same_years * l.years)} of {l.years} years
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {rows.length > 25 && (
        <button type="button" onClick={() => setMore(!more)}>
          {more ? "Show fewer" : `Show all ${rows.length}`}
        </button>
      )}
      <p className="footnote">
        The move is the stock&apos;s own, on top of the Nifty, in the same week. Moving together does not
        mean one can be traded from the other: see below.
      </p>
    </Section>
  );
}

function Nifty({ world }: { world: World }) {
  const names = new Map(world.markets.map((m) => [m.key, m]));
  const rows = world.connections.nifty.filter(
    (n) => n.corr !== null && names.get(n.market)?.group !== "twins",
  );
  return (
    <Section title="The Nifty itself against each market" aside={<BacktestTag />}>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Market</th>
              <th>Goes with the Nifty</th>
              <th className="num">Since {world.connections.from.slice(0, 4)}</th>
              <th className="num">Last three years</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((n) => (
              <tr key={n.market}>
                <td>{names.get(n.market)?.name ?? n.market}</td>
                <td>
                  <span className="link-bar" aria-hidden="true">
                    <i
                      className={(n.corr ?? 0) < 0 ? "minus" : "plus"}
                      style={{
                        width: `${50 * Math.abs(n.corr ?? 0)}%`,
                        [(n.corr ?? 0) < 0 ? "right" : "left"]: "50%",
                      }}
                    />
                  </span>
                </td>
                <td className="num">{n.corr?.toFixed(2).replace("-", "−")}</td>
                <td className="num">{n.last3 === null ? "–" : n.last3.toFixed(2).replace("-", "−")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="footnote">
        1 means always together, 0 no link, −1 always opposite. Same weeks.
      </p>
    </Section>
  );
}

const PLAIN: Record<string, string> = {
  us: "US and emerging markets",
  twins: "Indian companies in New York",
  energy: "oil",
  metals: "metals",
  europe: "UK and Germany",
  money: "currencies and bonds",
};

function Evidence({ world }: { world: World }) {
  const table = (rows: WorldEvidence[], head: string) => (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>{head}</th>
            <th className="num">Next day</th>
            <th className="num">3 days</th>
            <th className="num">10 days</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.name}>
              <td>{PLAIN[r.name] ?? r.name}</td>
              {r.cells.map((cell) => (
                <td key={cell.sessions} className={`num ${Math.abs(cell.t) >= 3 ? "strong" : "muted"}`}>
                  {(100 * cell.corr).toFixed(1).replace("-", "−")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
  const years = Object.values(world.evidence.years);
  return (
    <Section title="Can we trade on it?" aside={<BacktestTag />}>
      <p>
        What other markets did by the Indian evening is already in our prices. What they do overnight is
        not fully: linked stocks go on moving that way after our open. It helped in{" "}
        {years.filter((y) => y > 0).length} of {years.length} years.
      </p>
      {table(world.evidence.rows, "How well it orders stocks after our open (100 = perfectly, 0 = no use)")}
      <h3>Which markets the overnight help comes from</h3>
      {table(world.evidence.groups, "Overnight move of")}
      <p className="footnote">
        Bold is clear of luck. The two checks should be near zero, and are. The effect is small, about as
        large as trading costs, so it only helps on top of the normal ranking.
      </p>
    </Section>
  );
}

function Stops({ world, capital }: { world: World; capital: number }) {
  const lakh = (value: number) => `${value < 0 ? "−" : ""}₹${formatNumber(Math.abs(value) / 1e5, 1)} lakh`;
  return (
    <Section title="Which monthly stop fits this account?" aside={<BacktestTag />}>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Stop for the month at</th>
              <th className="num">Net profit</th>
              <th className="num">Average month</th>
              <th className="num">Since 2024</th>
              <th className="num">Worst month</th>
              <th className="num">Worst fall</th>
            </tr>
          </thead>
          <tbody>
            {world.stops.map((s) => (
              <tr key={s.limit ?? "none"} className={s.live ? "strong" : undefined}>
                <td>
                  {s.limit === null ? "no stop" : `−₹${formatNumber(s.limit / 1e5, 0)} lakh`}
                  {s.live && " (in use)"}
                </td>
                <td className="num">{lakh(s.net)}</td>
                <td className="num">{signed(s.avg_month_pct, 2)}</td>
                <td className="num">{signed(s.recent_month_pct, 2)}</td>
                <td className="num">{lakh((s.worst_month_pct / 100) * capital)}</td>
                <td className="num">{lakh((-s.worst_fall_pct / 100) * capital)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="footnote">Average of {world.stops[0]?.runs ?? 0} repeats, 2012 to now.</p>
    </Section>
  );
}

function Models({ debate }: { debate: WorldDebate | null }) {
  if (!debate) return <p className="notice">The models have not discussed this yet.</p>;
  return (
    <>
      <Section title="What the other AI models say">
        <p className="exit-verdict">{debate.summary}</p>
        <div className="exit-voices">
          {debate.members.map((m) => (
            <div key={m.name}>
              <h4>{m.name}</h4>
              <p>
                <b>
                  First: {m.first}. After seeing the tests: {m.last}.
                </b>
              </p>
              <p>{m.says}</p>
              {m.judge && (
                <p className="footnote">
                  <b>Checked:</b> {m.judge}
                </p>
              )}
            </div>
          ))}
        </div>
        <p className="footnote">
          Free AI models, {formatDate(debate.date)}, two rounds; {debate.members.length} of {debate.asked}{" "}
          answered. Opinions, which can be wrong. They saw statistics only, never our trades.
        </p>
      </Section>
      <Section title="Links they named, tested" aside={<BacktestTag />}>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Stock</th>
                <th>Market</th>
                <th>They said</th>
                <th>Our data</th>
              </tr>
            </thead>
            <tbody>
              {debate.links.map((l) => (
                <tr key={l.stock + l.market}>
                  <td className="strong">{l.stock}</td>
                  <td>{l.market}</td>
                  <td>{l.said === "+" ? "moves with it" : "moves against it"}</td>
                  <td className="words">{l.result}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
      <Section title="Trading ideas they named, tested" aside={<BacktestTag />}>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Idea</th>
                <th className="num">A month, against without it</th>
                <th>Decision</th>
              </tr>
            </thead>
            <tbody>
              {debate.ideas.map((i) => (
                <tr key={i.idea}>
                  <td className="words">{i.idea}</td>
                  <td className={`num ${signClass(i.month_pct)}`}>{signed(i.month_pct, 2)}</td>
                  <td className="words">{i.result}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
    </>
  );
}

export function WrtOther({ zone }: { zone: string }) {
  const load = useLoad(screens.world, "world");
  const [tab, setTab] = useState<Tab>("account");
  if (load.error) return <p className="notice notice-error">Not available: {load.error}</p>;
  const data = load.data;
  if (!data) return <p className="notice">Loading the second account…</p>;
  const { world, compare } = data;
  return (
    <>
      <Section title="With respect to other markets" aside={<PaperTag />}>
        <p>
          A second ₹50 lakh paper account. It trades like the current one, but its ranking also reads US,
          Asian and European markets, metals, oil, currencies and bonds.
        </p>
        <div className="stat-row">
          <Stat label="Account value" value={inr(compare.world.value)} />
          <Stat
            label="Since it opened"
            value={inr(compare.world.total_pnl, true)}
            tone={tone(compare.world.total_pnl ?? 0)}
          />
          <Stat
            label="Past average month"
            value={signed(compare.world.avg_month_pct, 2)}
            hint={`current account ${signed(compare.plain.avg_month_pct, 2)} (BACKTEST)`}
          />
          <Stat
            label="Proven links"
            value={world ? formatNumber(world.connections.links.length, 0) : "–"}
            hint="stock and market pairs"
          />
        </div>
        {world && (
          <p className="footnote">
            Ranking made {formatInstant(world.made_at_utc, zone)}
            {world.final ? ", final for the next open." : ", evening version."}
          </p>
        )}
      </Section>
      <div className="subtabs" role="tablist" aria-label="WRT other">
        {TABS.map(([key, label]) => (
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
      {tab === "account" && (
        <>
          <Compare data={data} />
          <FuturesAccount data={data.account} />
        </>
      )}
      {tab === "links" &&
        (world ? (
          <>
            <Links world={world} />
            <Night world={world} />
            <Effects world={world} />
            <Evidence world={world} />
            <Nifty world={world} />
          </>
        ) : (
          <p className="notice">The first ranking with other markets has not run yet.</p>
        ))}
      {tab === "risk" && (
        <>
          <RiskDeskPanel desk={data.risk} zone={zone} />
          {world && <Stops world={world} capital={data.account.capital} />}
          <FuturesRisk data={data.account} />
        </>
      )}
      {tab === "exits" && <ExitView published={data.exits} debated={false} />}
      {tab === "models" && <Models debate={data.debate} />}
    </>
  );
}
