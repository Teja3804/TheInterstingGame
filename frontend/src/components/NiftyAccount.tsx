// The PAPER account on Nifty options. Display only: every figure comes from the backend (options.json).
import type { NiftyOptions, NiftyTest } from "../api";
import { formatDate, formatInstant, formatNumber, signClass } from "../format";
import { exact, inr, PaperTag, tone } from "../pages/Futures";
import { BacktestTag, Gauge, Section, signed, Stat } from "./bits";

const monthName = new Intl.DateTimeFormat("en-IN", { month: "long", year: "numeric", timeZone: "UTC" });
const points = (n: number) => formatNumber(n, 0);

type Open = NonNullable<NiftyOptions["open"]>;

/** Where Nifty stands between the strikes. For drawing only. */
function Ladder({ open, index }: { open: Open; index: number }) {
  const strikes = open.legs.map((leg) => leg.strike);
  const low = Math.min(...strikes, index);
  const width = Math.max(...strikes, index) - low || 1;
  const at = (x: number) => `${(100 * (x - low)) / width}%`;
  const sold = open.legs.filter((leg) => leg.shares < 0);
  const from = Math.min(...sold.map((leg) => leg.strike));
  const to = Math.max(...sold.map((leg) => leg.strike));
  return (
    <div className="ladder" aria-hidden="true">
      <div className="ladder-line">
        <i className="ladder-sold" style={{ left: at(from), width: `${(100 * (to - from)) / width}%` }} />
        {open.legs.map((leg) => (
          <i
            key={`${leg.kind}-${leg.strike}`}
            className={leg.shares < 0 ? "ladder-mark sold" : "ladder-mark"}
            style={{ left: at(leg.strike) }}
          />
        ))}
        <b className="ladder-now" style={{ left: at(index) }} />
      </div>
    </div>
  );
}

function OpenTrade({ open, index }: { open: Open; index: number | null | undefined }) {
  return (
    <>
      <p>
        Sold on {formatDate(open.opened)} for the expiry of {formatDate(open.expiry)}, {open.lots} lots.
        {open.gauge !== null && <> D was {formatNumber(open.gauge, 2)}.</>}{" "}
        {index && (
          <>
            Nifty is at <b>{points(index)}</b>; the sold strikes move if it goes below{" "}
            {points(open.shift_low)} or above {points(open.shift_high)}.
          </>
        )}
      </p>
      {index && <Ladder open={open} index={index} />}
      <div className="table-scroll stack">
        <table>
          <thead>
            <tr>
              <th>Option</th>
              <th className="num">Strike</th>
              <th className="num">Shares</th>
              <th className="num">Price then</th>
              <th className="num">Price now</th>
              <th className="num">Profit / loss</th>
            </tr>
          </thead>
          <tbody>
            {open.legs.map((leg) => (
              <tr key={`${leg.kind}-${leg.strike}`}>
                <td className="strong">
                  {leg.shares < 0 ? "Sold" : "Bought"} {leg.kind}
                  {leg.shares > 0 && <div className="sub">protection</div>}
                </td>
                <td className="num" data-label="strike">
                  {points(leg.strike)}
                </td>
                <td className="num" data-label="shares">
                  {points(Math.abs(leg.shares))}
                </td>
                <td className="num" data-label="price then">
                  {exact(leg.entry)}
                </td>
                <td className="num" data-label="price now">
                  {exact(leg.price)}
                </td>
                <td className={`num strong ${signClass(leg.pnl)}`}>{inr(leg.pnl, true)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {open.shocks.length > 0 && (
        <>
          <h3>If Nifty jumped now</h3>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Move</th>
                  {open.shocks.map((s) => (
                    <th key={s.move_pct} className="num">
                      {signed(s.move_pct, 0)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Profit or loss</td>
                  {open.shocks.map((s) => (
                    <td key={s.move_pct} className={`num ${signClass(s.pnl)}`}>
                      {inr(s.pnl, true)}
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
          <p className="footnote">Before the rules could act. The bought options limit the loss.</p>
        </>
      )}
    </>
  );
}

function Next({ data }: { data: NiftyOptions }) {
  const next = data.next_sale;
  if (!next) return <p className="notice">NSE&apos;s next expiry dates are not available yet.</p>;
  return (
    <>
      <p>
        {data.open ? "The next decision after this trade" : "The next decision"}: <b>{formatDate(next.date)}</b> at{" "}
        {next.time}, for the expiry of {formatDate(next.expiry)}. We sell if D is{" "}
        {formatNumber(data.sell_from, 1)} or more.
      </p>
      {data.gauge_now !== null && data.gauge_now !== undefined && (
        <p>
          D right now: <b>{formatNumber(data.gauge_now, 2)}</b>. Only its value at {next.time} counts.
        </p>
      )}
    </>
  );
}

function PastTest({ test }: { test: NiftyTest }) {
  return (
    <Section title="What the past test gave" aside={<BacktestTag />}>
      <div className="pair">
        <table>
          <tbody>
            {(
              [
                ["Average month", test.avg_month],
                ["Average month since 2024", test.recent_month],
                ["Worst month", test.worst_month],
                ["Worst day", test.worst_day],
                ["Worst fall", -test.worst_fall],
              ] as const
            ).map(([label, value]) => (
              <tr key={label}>
                <td>{label}</td>
                <td className={`num ${signClass(value)}`}>{inr(value, true)}</td>
              </tr>
            ))}
            <tr>
              <td>Months with a profit</td>
              <td className="num">{test.months_up_pct}%</td>
            </tr>
            <tr>
              <td>Trades won</td>
              <td className="num">
                {test.won_pct}% of {test.trades}
              </td>
            </tr>
          </tbody>
        </table>
        <table>
          <tbody>
            {Object.entries(test.years).map(([year, value]) => (
              <tr key={year}>
                <td>
                  {year}
                  {year === test.first.slice(0, 4) && <span className="sub"> from {formatDate(test.first)}</span>}
                  {year === test.last.slice(0, 4) && <span className="sub"> to {formatDate(test.last)}</span>}
                </td>
                <td className={`num ${signClass(value)}`}>{inr(value, true)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="footnote">
        This account&apos;s own code on real prices by the minute, {test.lots} lots, costs included. Drawn again
        at random from the same months, the average lies between {inr(test.low_month, true)} and{" "}
        {inr(test.high_month, true)} nine times out of ten. With twice the estimated gap between buyers and
        sellers it is {inr(test.double_gap_month, true)}. The rules were chosen on these same years, so expect
        less. Far protection is priced from NSE&apos;s closing prices, not by the minute.
      </p>
    </Section>
  );
}

export function NiftyAccount({ data, zone }: { data: NiftyOptions; zone: string }) {
  const a = data.account;
  return (
    <>
      <section className="hero">
        <div className="hero-head">
          <h2>Nifty options</h2>
          <PaperTag />
        </div>
        {data.problem && (
          <p className="notice notice-warn">
            NSE&apos;s prices could not be read at the last update ({data.problem}). The next one tries again and
            replays the whole day.
          </p>
        )}
        {a ? (
          <div className="stat-row">
            <Stat
              label="Account value"
              value={inr(a.value)}
              hint={a.as_of_time ? `${formatDate(a.as_of)}, ${a.as_of_time}` : `at the ${formatDate(a.as_of)} close`}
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
              hint={a.closed ? `${a.won} of ${a.closed} trades won` : "no finished trade yet"}
            />
            <Stat
              label="Margin used"
              value={inr(a.margin_used)}
              hint={
                <>
                  <Gauge part={a.margin_used} whole={data.margin_cap} />
                  of {inr(data.margin_cap)}, estimate
                </>
              }
            />
          </div>
        ) : (
          <p className="notice">Not open yet. It opens with the next update.</p>
        )}
      </section>
      <Section title={data.open ? "Open trade" : "No trade open"} aside={<PaperTag />}>
        {data.open && <OpenTrade open={data.open} index={data.index} />}
        {data.waiting_for_price && (
          <p className="notice">An order is waiting for NSE&apos;s next prices.</p>
        )}
        <Next data={data} />
        {a && <p className="footnote">Last checked {formatInstant(a.checked_at_utc, zone)}.</p>}
      </Section>
      <Section title="Trades" aside={<PaperTag />}>
        {data.trades?.length ? (
          data.trades.map((week) => (
            <details key={week.expiry} className="week" open={week === data.trades?.[0]}>
              <summary>
                Expiry {formatDate(week.expiry)}:{" "}
                {week.pnl === null ? "open" : <b className={signClass(week.pnl)}>{inr(week.pnl, true)}</b>}
              </summary>
              <div className="table-scroll stack">
                <table>
                  <thead>
                    <tr>
                      <th>When</th>
                      <th>Order</th>
                      <th className="num">Shares</th>
                      <th className="num">Price</th>
                      <th>Why</th>
                    </tr>
                  </thead>
                  <tbody>
                    {week.orders.map((o, i) => (
                      <tr key={i}>
                        <td>
                          {formatDate(o.date)} <span className="sub">{o.time}</span>
                        </td>
                        <td>
                          {o.action === "sell" ? "Sell" : "Buy"}{" "}
                          <span className="strong">
                            {points(o.strike)} {o.kind}
                          </span>
                        </td>
                        <td className="num" data-label="shares">
                          {points(o.shares)}
                        </td>
                        <td className="num" data-label="price">
                          {exact(o.price)}
                        </td>
                        <td className="words">{o.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          ))
        ) : (
          <p className="notice">No trades yet.</p>
        )}
        {!!data.notes?.length && (
          <ul className="findings">
            {data.notes.map((n) => (
              <li key={n.date + n.title}>
                {formatDate(n.date)}: {n.title}
              </li>
            ))}
          </ul>
        )}
      </Section>
      {!!data.months?.length && (
        <Section title="Month by month" aside={<PaperTag />}>
          <table>
            <tbody>
              {data.months.map((m) => (
                <tr key={m.month}>
                  <td>{monthName.format(new Date(`${m.month}-01T00:00:00Z`))}</td>
                  <td className={`num ${signClass(m.pnl)}`}>{inr(m.pnl, true)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Section>
      )}
      <Section title="Rules in force">
        <ul className="findings">
          {data.rules.map((rule) => (
            <li key={rule}>{rule}</li>
          ))}
        </ul>
        <p className="footnote">
          Trades are replayed from NSE&apos;s prices of the day (about every 10 seconds): each order gets the
          first trade after its minute, less an estimated gap and charges. The page follows a few minutes later.
        </p>
      </Section>
      {data.backtest && <PastTest test={data.backtest} />}
    </>
  );
}
