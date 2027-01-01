import { useEffect, useRef, useState } from "react";
import { asFutures, screens, SNAPSHOT, type StatusResponse } from "./api";
import { formatInstant } from "./format";
import { AlertBanner, RiskDeskPanel } from "./components/RiskDesk";
import { Together } from "./components/Together";
import { DataStatus } from "./pages/DataStatus";
import { CompanyEvents } from "./pages/CompanyEvents";
import { ExitAnalysis } from "./pages/Exits";
import { FuturesAccount, FuturesRisk, FuturesStrategies } from "./pages/Futures";
import { Options } from "./pages/Options";
import { WrtOther } from "./pages/WrtOther";
import { updateIsLate } from "./siteStatus";
import { useLoad } from "./useLoad";

const VIEWS = [
  ["paper", "Paper trading"],
  ["wrt", "WRT other"],
  ["events", "Results & deals"],
  ["options", "Options"],
  ["risk", "Risk desk"],
  ["exits", "Exit analysis"],
  ["strategies", "Strategies"],
  ["data", "Data"],
] as const;
type View = (typeof VIEWS)[number][0];
/** Pages drawn from the current paper account's file. */
const FROM_ACCOUNT: View[] = ["paper", "risk", "strategies"];

const ZONE = "Asia/Kolkata";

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
      Updated by a scheduled GitHub job about every {snap.update_every_minutes} minutes while a market is
      open. Last update: {when}.{" "}
      {updateIsLate(status, now) && (
        <span className="stale">That is later than the schedule allows: updates may have stopped. </span>
      )}
    </>
  );
}

export function App() {
  const [view, setView] = useState<View>(viewFromHash);
  const status = useLoad(screens.status, "status");
  const desk = useLoad(screens.riskdesk, "riskdesk");
  const account = useLoad(screens.account, "account");
  const futures = asFutures(account.data);
  useEffect(() => {
    const onHash = () => setView(viewFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  // On a phone the menu scrolls sideways: keep the page you are on in sight.
  const menu = useRef<HTMLElement>(null);
  useEffect(() => {
    const row = menu.current;
    const item = row?.querySelector<HTMLElement>(".active");
    if (row && item) row.scrollLeft = item.offsetLeft - (row.clientWidth - item.clientWidth) / 2;
  }, [view]);

  const go = (next: View) => {
    window.location.hash = next;
    setView(next);
  };

  return (
    <div className="app market-IN">
      <header className="masthead">
        <span className="wordmark">Short-Term Investment Intelligence</span>
        <nav aria-label="Screens" ref={menu}>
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
      </header>
      <p className="standing-note">
        <SiteNote status={status.data} zone={ZONE} />
        Simulated trades only.
      </p>
      {view !== "risk" && <AlertBanner desk={desk.data} onOpen={() => go("risk")} />}
      <main key={view} className="view">
        {FROM_ACCOUNT.includes(view) &&
          (futures ? (
            <>
              {view === "paper" && <FuturesAccount data={futures} />}
              {view === "risk" && (
                <>
                  {desk.data && <RiskDeskPanel desk={desk.data} zone={ZONE} />}
                  <Together />
                  <FuturesRisk data={futures} />
                </>
              )}
              {view === "strategies" && <FuturesStrategies data={futures} />}
            </>
          ) : account.error || account.data ? (
            <p className="notice notice-error">
              The paper account is not available
              {account.error ? `: ${account.error}` : "."}
            </p>
          ) : (
            <p className="notice">Loading the paper account…</p>
          ))}
        {view === "wrt" && <WrtOther zone={ZONE} />}
        {view === "events" && <CompanyEvents zone={ZONE} />}
        {view === "options" && <Options zone={ZONE} />}
        {view === "exits" && <ExitAnalysis />}
        {view === "data" && <DataStatus />}
      </main>
      <footer className="site-foot">
        Simulated trades only: this tool never places orders, and nothing here is financial advice. Open and
        recently closed trades follow Yahoo Finance&apos;s live prices (unofficial).
      </footer>
    </div>
  );
}
