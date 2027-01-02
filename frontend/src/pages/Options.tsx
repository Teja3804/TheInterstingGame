// "Options": the PAPER account on Nifty options, and below it the four earlier ones on ranked stocks.
// Display only: every figure comes from the backend (options.json).
import { useState } from "react";
import {
  screens,
  type OptionAccount,
  type OptionAccountKey,
  type OptionFill,
  type OptionOrder,
  type OptionPosition,
} from "../api";
import { BacktestTag, Gauge, Section, signed, Stat } from "../components/bits";
import { NiftyAccount } from "../components/NiftyAccount";
import { formatDate, formatInstant, formatNumber, signClass } from "../format";
import { useLoad } from "../useLoad";
import { exact, inr, name, PaperTag, tone } from "./Futures";

const NAMES: Record<OptionAccountKey, string> = {
  plain: "Paper trading",
  world: "WRT other",
  events: "Paper trading + results & deals",
  "world-events": "WRT other + results & deals",
};

const monthName = new Intl.DateTimeFormat("en-IN", {
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});
const month = (iso: string) => monthName.format(new Date(`${iso}-01T00:00:00Z`));

/** What was sold, and which way the stock should go. */
function Sold({ kind }: { kind: "put" | "call" }) {
  const put = kind === "put";
  return (
    <span
      className={`chip ${put ? "chip-long" : "chip-short"}`}
      title={put ? "Gains if the stock rises or stands still" : "Gains if the stock falls or stands still"}
    >
      {put ? "Put sold ↑" : "Call sold ↓"}
    </span>
  );
}

function Contract({ o }: { o: { strike: number; expiry: string } }) {
  return (
    <>
      ₹{formatNumber(o.strike, o.strike % 1 ? 2 : 0)}
      <div className="sub">{formatDate(o.expiry)}</div>
    </>
  );
}

function Compare({ accounts }: { accounts: OptionAccount[] }) {
  type Account = NonNullable<OptionAccount["account"]>;
  type Test = NonNullable<OptionAccount["backtest"]>;
  const now = (label: string, value: (a: Account) => number, money = true) => (
    <tr>
      <td>{label}</td>
      {accounts.map((x) => (
        <td key={x.key} className={`num ${x.account && money ? signClass(value(x.account)) : ""}`}>
          {!x.account ? "–" : money ? inr(value(x.account), true) : formatNumber(value(x.account), 0)}
        </td>
      ))}
    </tr>
  );
  const past = (label: string, cell: (t: Test) => string) => (
    <tr>
      <td>{label}</td>
      {accounts.map((x) => (
        <td key={x.key} className="num">
          {x.backtest ? cell(x.backtest) : "–"}
        </td>
      ))}
    </tr>
  );
  const heads = accounts.map((x) => (
    <th key={x.key} className="num">
      {NAMES[x.key]}
    </th>
  ));
  const test = accounts.find((x) => x.backtest)?.backtest;
  return (
    <>
      <Section title="The four accounts so far" aside={<PaperTag />}>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>₹20 lakh each, same rules</th>
                {heads}
              </tr>
            </thead>
            <tbody>
              {now("Profit since it opened", (a) => a.total_pnl)}
              {now("This month", (a) => a.month_pnl)}
              {now("From passing time (decay)", (a) => a.from_time)}
              {now("From share moves and volatility", (a) => a.from_moves)}
              {now("Charges and buy/sell gap", (a) => -a.costs)}
              <tr>
                <td>Open trades</td>
                {accounts.map((x) => (
                  <td key={x.key} className="num">
                    {x.positions?.length ?? "–"}
                  </td>
                ))}
              </tr>
              {now("Closed trades", (a) => a.closed, false)}
              {now("Of these won", (a) => a.won, false)}
            </tbody>
          </table>
        </div>
      </Section>
      {test && (
        <Section title="What the past test gave" aside={<BacktestTag />}>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>
                    {formatDate(test.first)} to {formatDate(test.last)}
                  </th>
                  {heads}
                </tr>
              </thead>
              <tbody>
                {past("Average month", (t) => inr(t.avg_month, true))}
                {past("Average month since 2024", (t) => inr(t.recent_month, true))}
                {past("Worst month", (t) => inr(t.worst_month, true))}
                {past("Worst fall", (t) => inr(-t.worst_fall, true))}
                {past("Months with a profit", (t) => `${t.months_up_pct}%`)}
                {past("Trades won", (t) => `${t.won_pct}%`)}
                {past("Trades a month", (t) => formatNumber(t.trades_per_month, 0))}
              </tbody>
            </table>
          </div>
          <p className="footnote">
            Made once on {formatDate(test.made_on)} with NSE&apos;s option prices, the average of{" "}
            {test.repeats} repeats with small changes in the ranking. Most of the profit came from the ranking
            being right, only a small part from decay. Differences between the four are too small to mean
            anything. The gap between buyers and sellers is an estimate.
          </p>
        </Section>
      )}
    </>
  );
}

function OpenTrades({ rows }: { rows: OptionPosition[] }) {
  if (rows.length === 0) return <p className="notice">No open trades.</p>;
  return (
    <div className="table-scroll stack">
      <table>
        <thead>
          <tr>
            <th>Stock</th>
            <th className="num">Strike</th>
            <th className="num">Sold at</th>
            <th className="num">Now</th>
            <th className="num">Profit</th>
            <th className="num">From decay</th>
            <th className="num">Future now</th>
            <th className="num">Loses</th>
            <th className="num">Days left</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((p) => (
            <tr key={p.symbol}>
              <td>
                <span className="strong">{name(p.symbol)}</span> <Sold kind={p.kind} />
                <div className="sub">
                  {formatNumber(p.shares, 0)} shares, since {formatDate(p.entry_date)}
                </div>
              </td>
              <td className="num" data-label="strike">
                <Contract o={p} />
              </td>
              <td className="num" data-label="sold at">
                {exact(p.sold_at)}
              </td>
              <td className="num" data-label="now">
                {exact(p.price)}
                {p.estimate && <div className="sub">estimate, not traded today</div>}
                {p.no_price > 0 && <div className="sub">no price at the last close</div>}
              </td>
              <td className={`num strong ${signClass(p.pnl)}`} data-label="profit">
                {inr(p.pnl, true)}
              </td>
              <td className={`num ${signClass(p.time_pnl)}`} data-label="from decay">
                {inr(p.time_pnl, true)}
              </td>
              <td className="num" data-label="future now">
                {exact(p.future)}
              </td>
              <td className="num" data-label="loses">
                {p.kind === "put" ? "below " : "above "}
                {exact(p.loses_beyond)}
              </td>
              <td className="num" data-label="days left">
                {p.days_left}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Orders({ rows, next, zone }: { rows: OptionOrder[]; next?: string | null; zone: string }) {
  if (rows.length === 0) return <p className="notice">None.</p>;
  return (
    <div className="table-scroll stack">
      <table>
        <thead>
          <tr>
            <th>Stock</th>
            <th>Order</th>
            <th className="num">Strike</th>
            <th className="num">Last price</th>
            <th className="num">Size</th>
            <th className="num">Margin</th>
            <th>Why</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((o) => (
            <tr key={`${o.symbol}-${o.action}`}>
              <td className="strong">{name(o.symbol)}</td>
              <td>{o.action === "open" ? `Sell a ${o.kind}` : `Buy the ${o.kind} back`} </td>
              <td className="num" data-label="strike">
                <Contract o={o} />
              </td>
              <td className="num" data-label="last price">
                {exact(o.price)}
              </td>
              <td className="num" data-label="size">
                {formatNumber(o.shares, 0)} shares
              </td>
              <td className="num" data-label="margin">
                {o.action === "open" ? inr(o.margin) : "freed"}
              </td>
              <td className="words">{o.reason}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {next && (
        <p className="footnote">
          Filled at each option&apos;s first trade from {formatInstant(next, zone)}. An option nobody trades
          that day is not sold.
        </p>
      )}
    </div>
  );
}

function History({ rows }: { rows: OptionFill[] }) {
  if (rows.length === 0) return <p className="notice">No trades filled yet.</p>;
  return (
    <div className="table-scroll stack">
      <table>
        <thead>
          <tr>
            <th>Date</th>
            <th>Trade</th>
            <th className="num">Strike</th>
            <th className="num">Shares</th>
            <th className="num">Price</th>
            <th className="num">Profit / loss</th>
            <th>Why</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((f) => (
            <tr key={`${f.date}-${f.symbol}-${f.action}`}>
              <td>{formatDate(f.date)}</td>
              <td>
                {f.action === "open" ? "Sold" : "Bought back"} {f.kind}{" "}
                <span className="strong">{name(f.symbol)}</span>
              </td>
              <td className="num" data-label="strike">
                <Contract o={f} />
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
  );
}

function Risk({ data }: { data: OptionAccount }) {
  if (!data.positions?.length) return null;
  return (
    <Section title="If prices jump overnight" aside={<PaperTag />}>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>All our stocks move</th>
              {data.shocks?.map((s) => (
                <th key={s.move_pct} className="num">
                  {signed(s.move_pct, 0)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Profit or loss</td>
              {data.shocks?.map((s) => (
                <td key={s.move_pct} className={`num ${signClass(s.pnl)}`}>
                  {inr(s.pnl, true)}
                </td>
              ))}
            </tr>
            <tr>
              <td>Margin then needed</td>
              {data.shocks?.map((s) => (
                <td key={s.move_pct} className="num">
                  {inr(s.margin)}
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
      {data.all_wrong && (
        <p>
          If every stock moved 5% against us at once: <b>{inr(data.all_wrong.pnl, true)}</b>. The account
          would be worth {inr(data.all_wrong.value)} and need {inr(data.all_wrong.margin)} of margin
          {data.all_wrong.margin > data.all_wrong.value && ", so some trades would have to close"}.
        </p>
      )}
      <p className="footnote">
        A sold option earns at most its premium and can lose many times that. Volatility is assumed to jump as
        on the worst tenth of such days since 2013.
      </p>
    </Section>
  );
}

function Account({ data, zone }: { data: OptionAccount; zone: string }) {
  const a = data.account;
  if (!a) {
    return (
      <Section title={NAMES[data.key]} aside={<PaperTag />}>
        <p className="notice">Not open.</p>
        <ul className="findings">
          {data.rules.map((rule) => (
            <li key={rule}>{rule}</li>
          ))}
        </ul>
      </Section>
    );
  }
  return (
    <>
      <section className="hero">
        <div className="hero-head">
          <h2>{NAMES[data.key]}: options sold</h2>
          <PaperTag />
        </div>
        {a.halted && (
          <p className="notice notice-warn">
            The monthly loss limit was reached. Everything closes and nothing new opens until next month.
          </p>
        )}
        <div className="stat-row">
          <Stat
            label="Account value"
            value={inr(a.value)}
            hint={a.seen_at_utc ? "with today's prices" : `at the ${formatDate(a.as_of)} close`}
          />
          <Stat
            label="Since it opened"
            value={inr(a.total_pnl, true)}
            tone={tone(a.total_pnl)}
            hint={`${signed(a.total_pnl_pct, 2)} since ${formatDate(a.opened)}`}
          />
          <Stat
            label="This month"
            value={inr(a.month_pnl, true)}
            tone={tone(a.month_pnl)}
            hint={`stops at ${inr(-data.month_loss_limit)}`}
          />
          <Stat
            label="Margin used"
            value={inr(a.margin_used)}
            hint={
              <>
                <Gauge part={a.margin_used} whole={data.margin_cap} />
                of {inr(data.margin_cap)}; controls {inr(a.contract_value)} of stock
              </>
            }
          />
        </div>
      </section>
      <Section title="Open trades" aside={<PaperTag />}>
        <OpenTrades rows={data.positions ?? []} />
        {a.seen_at_utc && (
          <p className="footnote">NSE&apos;s prices of {formatInstant(a.seen_at_utc, zone)}.</p>
        )}
      </Section>
      <Section title="Orders for the next open" aside={<PaperTag />}>
        <Orders rows={data.orders ?? []} next={data.next_open_utc} zone={zone} />
      </Section>
      <div className="pair">
        <Section title="Where the money came from" aside={<PaperTag />}>
          <table>
            <tbody>
              <tr>
                <td>Passing time (decay)</td>
                <td className={`num ${signClass(a.from_time)}`}>{inr(a.from_time, true)}</td>
              </tr>
              <tr>
                <td>Share moves and volatility</td>
                <td className={`num ${signClass(a.from_moves)}`}>{inr(a.from_moves, true)}</td>
              </tr>
              <tr>
                <td>Charges and buy/sell gap</td>
                <td className={`num ${signClass(-a.costs)}`}>{inr(-a.costs, true)}</td>
              </tr>
              <tr>
                <td className="strong">Total</td>
                <td className={`num strong ${signClass(a.total_pnl)}`}>{inr(a.total_pnl, true)}</td>
              </tr>
            </tbody>
          </table>
          <p className="footnote">
            Decay is always a gain for a seller. Share moves usually take most of it back, so only the total
            says whether selling pays.
          </p>
          {data.gap && (
            <p className="footnote">
              Gap to the best buyer or seller now, over {data.gap.options} of our options:{" "}
              {formatNumber(data.gap.real_pct, 3)}% of the stock price. We charge{" "}
              {formatNumber(data.gap.charged_pct, 3)}%.
            </p>
          )}
        </Section>
        <Section title="Month by month" aside={<PaperTag />}>
          <table>
            <tbody>
              {data.months?.map((m) => (
                <tr key={m.month}>
                  <td>{month(m.month)}</td>
                  <td className={`num ${signClass(m.pnl)}`}>{inr(m.pnl, true)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Section>
      </div>
      <Risk data={data} />
      <Section title="Rules in force">
        <ul className="findings">
          {data.rules.map((rule) => (
            <li key={rule}>{rule}</li>
          ))}
        </ul>
      </Section>
      <Section title="Trade history" aside={<PaperTag />}>
        <History rows={data.fills ?? []} />
      </Section>
    </>
  );
}

/** The four accounts on ranked stocks: their open trades run off, nothing new is sold. */
function StockAccounts({ accounts, zone }: { accounts: OptionAccount[]; zone: string }) {
  const [tab, setTab] = useState<"compare" | OptionAccountKey>("compare");
  const one = accounts.find((x) => x.key === tab);
  const open = accounts.reduce((n, x) => n + (x.positions?.length ?? 0), 0);
  return (
    <details className="old-accounts">
      <summary>
        Stock options: the four earlier accounts, {open ? `${open} trades still open` : "all closed"}
      </summary>
      <p>
        These sold options on our best and worst ranked stocks. Since 2 January 2027 they sell nothing new.
        What is open is bought back by their usual rules.
      </p>
      <div className="subtabs" role="tablist" aria-label="Stock option accounts">
        {(["compare", ...accounts.map((x) => x.key)] as const).map((key) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={tab === key}
            className={tab === key ? "subtab active" : "subtab"}
            onClick={() => setTab(key)}
          >
            {key === "compare" ? "Side by side" : NAMES[key]}
          </button>
        ))}
      </div>
      {one ? <Account key={one.key} data={one} zone={zone} /> : <Compare accounts={accounts} />}
    </details>
  );
}

export function Options({ zone }: { zone: string }) {
  const load = useLoad(screens.options, "options");
  if (load.error) return <p className="notice notice-error">Not available: {load.error}</p>;
  if (!load.data) return <p className="notice">Loading the option accounts…</p>;
  const { nifty, accounts } = load.data;
  return (
    <>
      {nifty && <NiftyAccount data={nifty} zone={zone} />}
      {accounts.length > 0 && <StockAccounts accounts={accounts} zone={zone} />}
    </>
  );
}
