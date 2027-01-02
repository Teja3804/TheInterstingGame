# Short-Term Investment Intelligence

A paper-only trading system for Indian stock futures (US support is built but switched off:
`enabled_markets` in `config/settings.yaml`). Pages:

1. **Paper trading** (opens first): a simulated ₹50 lakh account that buys and shorts stock futures by
   itself, with at most ₹20 lakh of margin. Goal 4% a month; past tests averaged about half of that.
2. **WRT other**: a second ₹50 lakh paper account whose ranking also reads US, Asian and European markets,
   commodities, currencies and bonds, with the links that proved real.
3. **Results & deals**: two more ₹50 lakh paper accounts, one beside each of the first two, whose rankings
   also read company results and block deals from NSE's public website; with a side-by-side comparison.
4. **Options**: a ₹50 lakh paper account that sells a call and a put on Nifty the afternoon before its weekly
   expiry, when they cost more than Nifty's swings justify. Four earlier accounts on stock options are running off.
5. **Risk desk**: alerts, limits, the loss if every stop is hit, and the BACKTEST of the account's rules.
6. **Exit analysis**: what closed trades did afterwards, compared with what replaced them.
7. **Strategies**: tonight's ranking of about 150 stock futures, each stock's own rules, the live rules
   against a frozen Version 1, and the daily AI search.
8. **Data**: freshness, sources and warnings.

Every evening `ranking.yml` reads NSE's public files (futures, options, delivery, investor types), ranks the
stocks and tests the account's rules on 15 years of real futures prices. How it works, results and
limits: [`docs/FUTURES_PLAN.md`](docs/FUTURES_PLAN.md).

- **No live trading.** There are no broker connections and no order placement.
- Share prices come from Yahoo Finance through `yfinance`: unofficial, free, **delayed** (no API key).
  Open trades follow Yahoo's live price in the browser, for display only.
- **Runs in the browser.** A scheduled GitHub workflow fetches prices about every 15 minutes
  while the Indian market is open and republishes the site on GitHub Pages. The site
  shows its last update time and warns when updates are late. Nothing runs on your computer.
- Every performance number is labelled **BACKTEST**, **PAPER** or **ACTUAL**. A score is a ranking, not a probability.
- Not financial advice. The stock lists are a configurable selection, not recommendations.

Current progress and known limitations: [`docs/STATUS.md`](docs/STATUS.md).

## Use it in the browser (GitHub Pages)

`.github/workflows/publish-site.yml` does everything on GitHub's servers:

1. Restores the SQLite file from the `market-data` branch (stored gzip-compressed as `market.db.gz`;
   `.github/scripts/restore-db.sh` reads it).
2. Fetches new completed daily candles and the latest delayed price for every watchlist
   stock and benchmark (`python -m app.cli`).
3. Exports every page as JSON (`python -m app.export ... --scheduled`), builds the static
   dashboard (`VITE_STATIC=1`) and deploys it to GitHub Pages.
4. Saves the database back to `market-data` (public price data only: no positions, no
   secrets), with `fetch-report.txt` and `quotes.json` from that run.

It runs every 15 minutes while either market is open (and once more after the close buffer,
so the day's completed candle is picked up), and at least every 2 hours while both are
closed. GitHub's own cron is best-effort and can be hours late, so each run on the default
branch ends by waiting until the next one is due (`python -m app.next_run`) and starting it
itself; the cron lines in the workflow only restart that chain if it ever stops. A push to
the code or "Run workflow" in the Actions tab also starts a run. Only runs on the default
branch deploy the site.

One-time setup on github.com:

1. Settings → General → Danger Zone → **Change visibility** → Public. (GitHub Pages and
   unlimited Actions minutes are free only for public repositories.)
2. Settings → Pages → Build and deployment → Source: **GitHub Actions**.
3. Merge the branch with these changes into `main`. The first run deploys the site to
   `https://<owner>.github.io/<repository>/`.

## Requirements (optional local run)

Python 3.11+, Node 20+, and internet access to Yahoo Finance for refreshes. No API keys.

## Run locally (optional)

Backend (terminal 1):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python -m app.cli                 # first data fetch: 67 symbols, a few minutes
uvicorn app.main:app --reload --port 8000
```

Frontend (terminal 2):

```bash
cd frontend
npm install
npm run dev                       # http://localhost:5173
```

Open <http://localhost:5173>. "Refresh data now" on the Data screen runs the same fetch as
`python -m app.cli`. API docs: <http://localhost:8000/docs>.

`python -m app.cli --force` ignores the cache and re-downloads everything;
`python -m app.cli AAPL TCS.NS` limits the run to those symbols.

## Run with Docker

```bash
docker compose up --build
```

Dashboard at <http://localhost:5173>, API at <http://localhost:8000/api/health>. The SQLite file
is kept in `./data` (gitignored). Fetch data from the Data screen, or:

```bash
docker compose exec backend python -m app.cli
```

## Test and check

```bash
cd backend
pytest                      # unit tests, synthetic fixtures only, no network
pytest -m integration       # live checks against Yahoo Finance (needs network)
ruff check . && ruff format --check . && mypy

cd ../frontend
npm test && npm run lint && npm run typecheck
```

CI (`.github/workflows/ci.yml`) runs all of the above except the integration tests on every push.

## Paper trading (the older share account)

The futures account is live (`config/futures.yaml`, `docs/FUTURES_PLAN.md`). The share account below is used
only when `enabled: false` is set there, and it has no page any more: its figures are in `GET /api/paper`.

A **PAPER** account (simulated money; nothing is ever sent to a broker), rules in
`config/paper.yaml`, engine in `backend/app/core/paper.py`, service in
`backend/app/services/paper.py`.

- Starts with ₹50,00,000 on the first scheduled run after this is deployed. Decisions are made
  at each session's close from completed daily candles and fill at the next open with estimated
  slippage and costs; stops and targets are checked against the day's high and low.
- 5 to 10 holdings. Each new position is 10% to 20% of the account (sized so a stop-out costs
  about 0.75%); a holding above 20% is trimmed; a holding below 10% is not topped up (that would
  be averaging down). Each close's decisions bring free cash to 25% or less: when the strategy
  has too few signals, the best-scoring unrejected stocks are bought as labelled "fill-ins".
- The strategy is re-chosen each week from the six built-in ones (highest average net
  R over the last year, using only trades closed by then). The risk level turns **Defensive**
  when the Nifty regime is Bearish or Uncertain, or the account is 6% below its highest close of
  the last 20 sessions: exposure is cut toward 75% and new positions use the 10% minimum.
- With the `OPENROUTER_API_KEY` repository secret set, a free OpenRouter model writes a short
  OPINION on each strategy or risk change. It never changes a decision.
- `python -m app.paper` moves the account forward (the scheduled job runs it before exporting).
  Processed sessions are never re-run. The account lives in the database on the `market-data`
  branch; deleting that branch, or changing `account_key`, starts a new account.

## Configuration

Everything tunable is in `config/`:

| File | Contents |
|---|---|
| `watchlists.yaml` | Markets, time zones, currencies, calendars, symbols and benchmarks |
| `settings.yaml` | Provider pacing and retries, cache times, close buffer, data-quality thresholds, quote checks, site update timing, indicator parameters |
| `scoring.yaml` | Score weights, component scales, buy / exit thresholds, rejection rules, regime rules |
| `risk.yaml` | Older share account and share lab: risk per trade, stop / target / holding rules, cost estimates |
| `futures.yaml` | The live futures account: limits, trading rules, charges, frozen Version 1, AI lab and exit debate |
| `paper.yaml` | Older share account: capital, weekly target line, holdings and cash rules, risk triggers, strategy choice, AI review |
| `council.yaml` | Review council: free models and backups, rounds, Codex settings, files never sent |
| `strategy_lab.yaml` | Daily strategy lab: market, held-back sessions, allowed rule families and ranges, limits |

Optional environment variables are listed in `.env.example` (`STI_DATABASE_URL`,
`STI_CONFIG_DIR`, `STI_CORS_ORIGINS`). Never commit `.env`.

## API

| Route | Purpose |
|---|---|
| `GET /api/health` | Liveness, and that no scheduler is running |
| `GET /api/sources/status` | Market clocks, freshness counts, per-symbol fetch status |
| `GET /api/watchlists` | Watchlist rows with indicators, per market |
| `GET /api/symbols/{symbol}/prices` | Stored daily candles (`?sessions=N`) |
| `GET /api/symbols/{symbol}/indicators` | Indicator snapshot and series, support/resistance, warnings, profile |
| `GET /api/riskdesk` | Risk desk: alerts and the account against its limits and the index |
| `GET /api/quotes` | Latest stored delayed price per watchlist stock and benchmark |
| `POST /api/quotes/refresh` | Fetch latest prices now (`{"markets": ["US"]}`, optional) |
| `GET /api/paper` | Paper account: value, open trades, orders, history, ranking, rules, BACKTEST |
| `GET /api/world` | The second account ("WRT other") and the proven links to other markets |
| `GET /api/events` | The two accounts that also read company results and block deals |
| `GET /api/options` | The four accounts that sell options on ranked stocks |
| `GET /api/exits` | Exit analysis: closed trades, what replaced them, tests of exit rules |
| `POST /api/paper/update` | Move the paper account through completed sessions not yet processed |
| `POST /api/ingest` | Manual refresh (`{"symbols": [...], "force": false}`, both optional) |

## How prices are handled

- Only **completed** daily candles are stored. Today's bar is dropped until the session's close
  plus 30 minutes has passed.
- The **latest price** is Yahoo's `regularMarketPrice` with its `regularMarketTime`, stored
  per symbol and shown with that time in the market's zone ("Delayed price" during a session,
  "Closing price" after it). It is rejected if not a positive number or timed in the future,
  and flagged when its currency is unexpected, it moved more than `suspicious_move_pct`, or,
  after a close, it differs from the stored close for that session by more than
  `quotes.close_match_tolerance_pct`. A failed refresh keeps the previous quote and says so.
  Indicators, scores and suggestions never use it.
- `close` is split-adjusted as Yahoo reports it; `adj_close` is also dividend-adjusted. Both are
  stored, with splits and dividends in their own table. **Indicators use adjusted
  prices**; the "last close" figure is `close`.
- When a new split or dividend appears, the symbol's whole history is downloaded again, because
  adjusted prices change retroactively.
- Times are stored in UTC and shown in America/New_York (US) or Asia/Kolkata (India). USD and INR
  figures are never combined.
- Fresh = the latest stored candle is the last completed session on that market's calendar.
  Stale = a newer session has completed. Weekends and holidays never count as stale.

## One-off snapshot

To build a read-only snapshot of the pages from a local database:

```bash
cd backend && python -m app.export ../snapshot-data          # JSON for every page
cd ../frontend && VITE_STATIC=1 npx vite build --outDir ../site
cp -r ../snapshot-data ../site/data                           # then host the `site` folder
```

## Limitations

See [`docs/STATUS.md`](docs/STATUS.md) for the full list. The main ones: all results are
backtests on today's large companies (survivorship bias); earnings dates and news are not
available, so event risk is not checked; costs are estimates; yfinance can break without notice;
GitHub may start scheduled runs late; no alerts yet; the paper account's "live" value uses
prices delayed by about 15 minutes plus the update interval.

## Review council (development aid)

Free OpenRouter models, GPT (through the Codex CLI on a ChatGPT plan) and a Claude agent
answer a development question blind, debate it anonymously, and Claude judges and rates
them. Answers are opinions, never data, and nothing is traded. Setup, commands and
safeguards: [docs/COUNCIL.md](docs/COUNCIL.md).

```bash
cd backend
python -m app.council start "question" --context ../config/scoring.yaml
```

**Daily strategy lab (India):** every weekday, free models propose rule ideas for the Indian
watchlist from 18 tested families, the code backtests them, and the risk desk's approval gate
(a bar that rises with every idea tried, plus a final test period no model has seen) decides
what may trade. The paper account runs every approved strategy at once, each with its own
exits, at minimum size first. A Claude scheduled task judges each day and sends a phone
message. See [docs/STRATEGY_LAB.md](docs/STRATEGY_LAB.md).

Optional environment variable: `OPENROUTER_API_KEY` (free key, $0 limit), or put it in
`~/.config/council/.env`. Never in the repository.

## Layout

```
backend/app/core/        pure logic: indicators, scoring, futures engine, backtest, statistics
backend/app/providers/   MarketDataProvider interface + YFinanceProvider
backend/app/services/    ingestion, calendars, the paper accounts, risk desk, ranking
backend/app/api/         FastAPI routes
backend/app/council/     review council (other AI models debate, Claude judges)
backend/app/lab/         daily strategy lab for the Indian watchlist
backend/tests/           unit tests, synthetic fixtures, integration tests
frontend/                React + TypeScript dashboard (display only)
config/                  YAML settings
docs/STATUS.md           progress, verification, limitations, next steps
docs/COUNCIL.md          how to run the review council
docs/STRATEGY_LAB.md     the daily strategy lab and its judge
```
