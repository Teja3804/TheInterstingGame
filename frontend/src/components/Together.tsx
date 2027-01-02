// Every PAPER account as if one person held them all. Display only (together.json).
import { screens } from "../api";
import { formatDate, signClass } from "../format";
import { inr, name, PaperTag } from "../pages/Futures";
import { useLoad } from "../useLoad";
import { Section } from "./bits";

const count = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

export function Together() {
  const { data, error } = useLoad(screens.together, "together");
  if (error) return <p className="notice notice-error">All accounts together: not available ({error})</p>;
  if (!data?.as_of) return null;
  return (
    <Section title={`All ${data.accounts.length} accounts together`} aside={<PaperTag />}>
      <p>
        The accounts are trials of different rankings, not one portfolio. But they hold many of the same
        stocks:{" "}
        <b>
          {data.trades} open trades are only {data.different} different bets
        </b>
        . If one person ran them all, they would use {inr(data.margin)} of margin.
      </p>
      <div className="pair">
        <div>
          <h3>One stock moves {data.one_stock_pct}% overnight</h3>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Stock</th>
                  <th>Held in</th>
                  <th className="num">Loss in all accounts</th>
                </tr>
              </thead>
              <tbody>
                {data.stocks.map((s) => (
                  <tr key={s.symbol}>
                    <td className="strong">{name(s.symbol)}</td>
                    <td>
                      {[s.futures && `${s.futures} futures`, s.options && `${s.options} options`]
                        .filter(Boolean)
                        .join(", ")}
                    </td>
                    <td className={`num ${signClass(s.worst)}`}>
                      {inr(s.worst, true)}
                      <div className="sub">if it {s.worst_if}</div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {data.more > 0 && <p className="footnote">{count(data.more, "more stock")} would lose less.</p>}
        </div>
        <div>
          <h3>Every stock moves {data.wide_pct}% at once</h3>
          <table>
            <tbody>
              <tr>
                <td>All fall</td>
                <td className={`num ${signClass(data.market_down)}`}>{inr(data.market_down, true)}</td>
              </tr>
              <tr>
                <td>All rise</td>
                <td className={`num ${signClass(data.market_up)}`}>{inr(data.market_up, true)}</td>
              </tr>
              <tr>
                <td className="strong">Each one against us</td>
                <td className={`num strong ${signClass(data.all_wrong)}`}>{inr(data.all_wrong, true)}</td>
              </tr>
            </tbody>
          </table>
          {!!data.orders && data.after_orders && (
            <p>
              Once the {count(data.orders, "waiting order")} are filled: {data.after_orders.trades} trades,{" "}
              {data.after_orders.different} different bets, {inr(data.after_orders.margin)} of margin, and{" "}
              <b className={signClass(data.after_orders.all_wrong)}>{inr(data.after_orders.all_wrong, true)}</b> if
              each one moves {data.wide_pct}% against us.
            </p>
          )}
          {data.nifty && (
            <p>
              This includes the Nifty options: {inr(data.nifty.falls, true)} if Nifty falls {data.wide_pct}%,{" "}
              {inr(data.nifty.rises, true)} if it rises.
            </p>
          )}
          <p className="footnote">
            At the {formatDate(data.as_of)} close. Sold options are valued with volatility jumping as on bad
            days. Nothing limits this total: each account only keeps to its own limits.
          </p>
        </div>
      </div>
    </Section>
  );
}
