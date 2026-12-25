import { useEffect, useState } from "react";
import { asFutures, screens, SNAPSHOT, type StatusResponse } from "./api";
import { formatInstant } from "./format";
import { AlertBanner, RiskDeskPanel } from "./components/RiskDesk";
import { DataStatus } from "./pages/DataStatus";
import { ExitAnalysis } from "./pages/Exits";
import { FuturesAccount, FuturesRisk, FuturesStrategies } from "./pages/Futures";
import { Paper } from "./pages/Paper";
import { Risk } from "./pages/Risk";
import { Stocks } from "./pages/Stocks";
import { Strategies } from "./pages/Strategies";
import { WrtOther } from "./pages/WrtOther";
import { updateIsLate } from "./siteStatus";
import { useLoad } from "./useLoad";

const VIEWS = [
  ["paper", "Paper trading"],
  ["stocks", "Stocks"],
  ["risk", "Risk desk"],
  ["exits", "Exit analysis"],
  ["strategies", "Strategies"],
  ["wrt", "WRT other"],
  ["data", "Data"],
] as const;
type View = (typeof VIEWS)[number][0];

const MARKETS = [
  ["US", "United States"],
  ["IN", "India"],
] as const;
export type MarketCode = (typeof MARKETS)[number][0];

function viewFromHash(): View {
  const name = window.location.hash.replace("#", "");
  return VIEWS.some(([key]) => key === name) ? (name as View) : "paper";
}

function SiteNote({ status, zone }: { status: StatusResponse | null; zone: string }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 60 * 1000);
    return () => window.clearInterval(timer);
  }, []);
  if (!SNAPSHOT) {
    return <>Scheduled monitoring is not active: data changes only when you refresh it. </>;
  }
  const snap = status?.snapshot;
  const when = snap ? formatInstant(snap.exported_at_utc, zone) : null;
  if (!snap?.scheduled) {
    return <>Read-only snapshot{when ? ` taken ${when}` : ""}. It does not update by itself. </>;
  }
  return (
    <>
      Updated by a scheduled GitHub job about every {snap.update_every_minutes} minutes while a
      market is open. Last update: {when}.{" "}
      {updateIsLate(status, now) && (
        <span className="stale">
          That is later than the schedule allows: updates may have stopped.{" "}
        </span>
      )}
    </>
  );
}

export function App() {
  const [view, setView] = useState<View>(viewFromHash);
  const [chosen, setChosen] = useState<MarketCode>("IN");
  const status = useLoad(screens.status, "status");
  const desk = useLoad(screens.riskdesk, "riskdesk");
  const account = useLoad(screens.account, "account");
  const futures = asFutures(account.data);
  // Only markets the backend serves (config/settings.yaml enabled_markets) can be chosen.
  const served = MARKETS.filter(([code]) =>
    status.data ? status.data.markets.some((m) => m.code === code) : code === "IN",
  );
  const market: MarketCode = served.some(([code]) => code === chosen)
    ? chosen
    : (served[0]?.[0] ?? "IN");
  const setMarket = setChosen;

  useEffect(() => {
    const onHash = () => setView(viewFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const go = (next: View) => {
    window.location.hash = next;
    setView(next);
  };
  const zone = market === "US" ? "America/New_York" : "Asia/Kolkata";

  return (
    <div className={`app market-${market}`}>
      <header className="masthead">
        <div className="masthead-row">
          <span className="wordmark">Short-Term Investment Intelligence</span>
          <nav aria-label="Screens">
            {VIEWS.map(([key, label]) => (
              <button
                key={key}
                type="button"
                className={key === view ? "nav-item active" : "nav-item"}
                aria-current={key === view ? "page" : undefined}
                onClick={() => go(key)}
              >
                {label}
              </button>
            ))}
          </nav>
          {served.length > 1 && (
            <div className="market-switch" role="group" aria-label="Market">
              {served.map(([code, label]) => (
                <button
                  key={code}
                  type="button"
                  className={
                    code === market ? `switch switch-${code} active` : `switch switch-${code}`
                  }
                  aria-pressed={code === market}
                  onClick={() => setMarket(code)}
                >
                  {label}
                </button>
              ))}
            </div>
          )}
        </div>
        <p className="standing-note">
          <SiteNote status={status.data} zone={zone} />
          Prices are delayed data from Yahoo Finance (unofficial); open and recently closed paper trades follow its live
          price stream. Indicators and suggestions use completed daily candles only. Decision support only, not financial advice.
          This tool never places orders.
        </p>
      </header>
      {view !== "risk" && <AlertBanner desk={desk.data} onOpen={() => go("risk")} />}
      <main key={view} className="view">
        {view === "paper" &&
          (futures ? (
            <FuturesAccount data={futures} />
          ) : account.data || account.error ? (
            <Paper />
          ) : (
            <p className="notice">Loading the paper account…</p>
          ))}
        {view === "stocks" && <Stocks market={market} />}
        {view === "risk" &&
          (futures ? (
            <>
              {desk.data && <RiskDeskPanel desk={desk.data} zone={zone} />}
              <FuturesRisk data={futures} />
            </>
          ) : (
            <Risk market={market} />
          ))}
        {view === "exits" && <ExitAnalysis />}
        {view === "strategies" &&
          (futures ? <FuturesStrategies data={futures} /> : <Strategies market={market} />)}
        {view === "wrt" && <WrtOther zone={zone} />}
        {view === "data" && <DataStatus />}
      </main>
    </div>
  );
}
