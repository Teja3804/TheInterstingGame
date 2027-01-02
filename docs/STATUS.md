# Status

Last updated: 2027-01-02. Futures plan (PAPER) run by a nightly ranking of
every liquid stock future, on real NSE futures prices. PRs #5 to #45 merged before it.
Earlier, on request, the one-phase-at-a-time rule was set aside to build a first version of
three screens that span Phases 2, 2b and 4 (branch `three-screens`, merged).

## 2027-01-02: one PAPER account on Nifty options, no new stock options

Asked for by the owner after the tests in `docs/FUTURES_PLAN.md`, "Nifty options".

- New: `core/nifty_options.py`, `core/nifty_swings.py`, `services/nifty_options.py`, `providers/nse_intraday.py`, past test `app/nifty_test.py`, settings `nifty_options:`,
  page Options (`options.json`, key `nifty`). Account `IN-nifty-options-50L`, ₹50 lakh, up to 15 lots.
- The four stock-option accounts sell nothing new (`options.new_trades: false`). Open trades are bought back by their old rules; the accounts stay on the page, folded.
- Data made by hand on branch `nse-data` (the nightly job passes the first two on): `nifty-swings.parquet`, `nifty-option-tests.json`, `nifty-eves.parquet`.
- Risk desk page: the combined view counts the Nifty account when the whole market moves.
- Verified by running it: 450 backend and 17 frontend tests, linters, type checks; the past test with the account's own code; the same code on NSE's real charts of 1 Jan 2027 (prices,
  times and Nifty's swing agree with the stored history); the page at 1280 and 390 pixels.
- Not seen yet: a real trade. The first decision is on 4 Jan 2027, 15:20 India time.
- Limits: depends on NSE's public charts, which can change or fail; margin and the buy/sell gap are estimates; lot size (65) and NSE's price scan (9.3%) are typed in the settings. No phone alerts.

## 2027-01-01: the second look of the outside review

What held is fixed: `docs/FUTURES_PLAN.md`, "The second look".

- Past option test: 820 of 46,140 fills had an invented price. NSE's real ones added (`far_*.parquet` on `nse-options`), no fill without a trade.
- 29 newer stocks can be traded from the next ranking on, at NSE's own margin (`contracts.rate` in `app/config.py`); their groups are in `config/futures.yaml`.
- Options settle at the share's price, follow an expiry moved by a holiday, and keep the free tenth at the open too. Option prices up to 50% away are kept each night (25% before).
- Risk desk page: the combined view also shows the accounts once the waiting orders are filled.
- Verified by running it: 431 backend tests, linters, type checks; the past test on GitHub with the real prices (each of its 45,763 fills checked against NSE's files); the combined view on a copy of the live data.

## 2026-12-31 night: an outside review, checked claim by claim and fixed

About 45 points from another model. What held is fixed, what did not is answered with numbers: `docs/FUTURES_PLAN.md`, "An outside review, claim by claim".

- Found and removed: two places where the past test knew a day too much, in WRT other and in results & deals. Both rankings were made again.
- New data: NSE Clearing's real margins since 2011 (branch `nse-data`, `margin_*.parquet`; workflow "Past margins" collects past weeks) and strike
  prices since 2012 (branch `nse-options`, **do not delete**).
- Option accounts: margin worked out every evening, 10% kept free, no buy-back without a seller, settlement at expiry, harsher shocks.
- Exit page: fairer verdict, causes and timing split. Risk desk page: all eight accounts as one (`together.json`, `/api/together`).
- The trading rules of the four futures accounts did not change; past trades and results were not touched.
- Verified by running it: 427 backend and 15 frontend tests, linters and type checks; every fix has a test with the case that showed it
  (`tests/test_review_fixes.py`, `test_events.py`, `test_options.py`, `test_exits.py`, `test_world.py`, `test_margins.py`); the ranking job on GitHub.
- Still open: two scheduled tasks describe the old limits (12 stocks, ₹15 lakh) in their instructions; the phone alerts cover only the first two accounts.

## 2026-12-31: Options page, four PAPER accounts that sell options

Asked for by the owner after the test below. Page "Options" (`#options`), one section per ranking: Paper trading, WRT other, and both with
results & deals. Each has its own ₹20 lakh and ₹2 lakh monthly stop; the four futures accounts are untouched.

- Code: `core/option_math.py` (Black 76, implied volatility, NSE margin scan, costs), `core/options.py` (one evening and one session at a time),
  `services/option_prices.py` (NSE's prices), `services/options.py` (account and page), `GET /api/options`, `options.json`, settings `options:` in
  `config/futures.yaml`.
- Nightly: `ranking.yml` keeps the last 10 sessions of traded strikes in `option-prices.parquet` on branch `nse-model`. A session without them is
  never skipped: the accounts wait.
- During the session: last price, first trade and best buyer and seller of our options from NSE's website (`live_options`), for the page only.
- The page splits the profit into decay, share moves and costs, and shows the real gap between buyers and sellers beside the one we charge.
- Verified: 15 years of NSE prices replayed through the account's own code (results in `docs/FUTURES_PLAN.md`); the four accounts walked from 9
  to 24 Dec on real files in a scratch copy, Bosch's 20:1 split included; tests in `tests/test_options.py`.
- Limits: the past test on the page was made once (31 Dec 2026, file `option-tests.json` on `nse-data`), not every night. Margin is
  worked out at the sale and not raised later. No phone alerts for these accounts.

## 2026-12-31: option selling tested

Before it was built. Pure time decay does not pay after costs; options sold on the ranked stocks do, at about half of what futures make. Results:
`docs/FUTURES_PLAN.md`, "Selling options for time decay".

## 2026-12-31: entry prices checked, today's now come from NSE

Asked for by the owner. All 105 recorded fills of the four accounts were compared with NSE's file of their day: each is that day's first
futures trade plus the estimated cost, a stop inside the day's range, or the 21 Dec close (owner's request). Nothing to correct; the marks
of all open trades equal NSE's closes. The first futures trade was also fair: over 50 fills it was +0.03% in our favour against the share's
opening price and the usual gap (standard error 0.09%).

- Fills of 22 to 24 Dec used a flat 0.05% cost, the rule then; today's cost per contract would take ₹6,400 more. Left as recorded.
- Until the evening file, today's fills were guessed from the share's opening price (up to 0.8% off). They now use the future's own first
  trade, high and low from NSE's website, the numbers the evening file will hold.

## 2026-12-31: futures prices during the session were off by about 0.6%

Reported by the owner. The page moved each future's last close by the share's move since its last close. Since 3 Aug 2026 a share's
close comes from an auction (15:15 to 15:35) while futures trade until 15:40, so the two closes can stand apart: on 30 Dec 60% of stocks
were more than 0.5% from the usual gap. Measured on 46 stocks at 10:15 on 31 Dec against NSE's own prices: median error 0.63%, worst
2.8%; the profit shown was up to ₹52,000 too high (Results & deals accounts).

- Now: NSE's own futures price for every stock held or ordered, read at each site update from its public website
  (`providers/nse_live.py`, table `live_futures`), moved with the share in between.
- Without it (NSE does not answer, or before the first update of the day): share price plus the stock's usual gap over 10 sessions
  (`core/futures_gap.py`); median error 0.17%, worst 0.84%.
- Page only. Trades, stops and results are decided by NSE's evening file with real futures prices, as before.
- Between two site updates the browser still follows the share, so a small difference remains.

## 2026-12-31: false "had no futures price" alerts after the open

At 9:16 four held stocks had no first price of the day from the free feed yet, and the page's estimate for the running session
counted that as a session without a futures price: 8 HIGH alerts. Only the evening file counts those now. The stored accounts,
orders and trades were never affected. Test added.

## 2026-12-30: quick exits checked on all four accounts, nothing changed

No leak found: exits by the ranking earn money, the stops cost it. Results: `docs/FUTURES_PLAN.md`, "Quick exits".

## 2026-12-28 night: 1 to 2 day trades on ₹10 lakh tested, nothing changed

Catching 0.5% or 1% in 1 or 2 days loses after costs in every version. Results: `docs/FUTURES_PLAN.md`, "Buy today, sell today or
tomorrow".

## 2026-12-28 late night: ranking at 14:45 and trading at the close tested, nothing changed

It makes about half as much as now on both accounts. Results: `docs/FUTURES_PLAN.md`, "Other times of the day".

## 2026-12-29: two more paper accounts, with company results and block deals

Asked for by the owner after the tests below. New page **Results & deals** (`events.json`, `/api/events`): one account
beside Paper trading, one beside WRT other; same ₹50 lakh, limits, exits and prices, so only the new data differs.

- `providers/events.py` reads board meetings, result filings (old and new list) and block deals from www.nseindia.com, one
  month at a time; daily totals per stock, no names. Stored on `nse-data` as `events-*.parquet`.
- `core/events.py`: score + 0.2 x the reaction to results for 20 sessions (fading to half) − 0.3 for 20 sessions after funds
  sold more than ₹10 crore in block deals, in units of the day's spread of scores.
- `services/events_model.py` makes the two rankings after the ones they stand on, in the evening and again in the
  morning for WRT other. If NSE's website does not answer they wait; the first two accounts are never held back.
- A new account opens only before an open, never with orders for an open that is already known.
- With the production code the past gain is smaller than in the first test: +2.09% a month against +2.07%, and +2.42%
  against +2.37% (BACKTEST, average of 8 repeats since 2012), with slightly deeper worst falls (24.5% against 23.6%,
  22.2% against 20.6%). The single main run is lower with the new data (2.16% against 2.19%, 2.40% against 2.62%). Since
  2024 it is better: +2.64% against +2.39%, +2.89% against +2.56%. Not proven: only new days count.
- Their alerts are on their own page, not in the phone message or the site's banner.

Verified by running it: tests, linters, type checks; both rankings on NSE's stored tables; both accounts opened on a copy of
the live database; then live on 29 Dec: NSE history read on GitHub, both accounts opened with 15 orders each for the 29 Dec
open, the first two accounts identical to before, the published page without errors at 1280 and 390 pixels (PR #53).

## 2026-12-28 night: results dates, dividends, elections, big deals and insider trades tested, nothing changed

Results: `docs/FUTURES_PLAN.md`, "Known dates and big deals". One mix gave a small gain on both accounts (follow the reaction to
results, mark down stocks a fund sold in a block deal); not proven. The dates and daily totals per stock are on the
`explore-data` test branch (public NSE data, no names of people).

## 2026-12-28: winners against losers, and a common account: tested, nothing changed

Asked for: a third account of the trades both accounts share, then why trades win or lose, the right stop, and more
winning trades. Results: `docs/FUTURES_PLAN.md`, "Winners against losers". Nothing beat the present rules on both accounts.

## 2026-12-28 morning: stocks only WRT other trades had no price during the session

At the open CGPOWER and INDIGO stayed "waiting" on WRT other while the other 12 orders showed as filled: prices during
the session were fetched only for the main account's stocks. Now both accounts' stocks are fetched. Only the page was
affected: the evening file decides every fill and already covered all stocks. Test added.

## 2026-12-25 late night: the site looks different, nothing else changed

Website only (`frontend/`): no rule, figure or data file changed. New type (Anek Latin, stored in `src/fonts`), indigo and
marigold; green and red now mean profit and loss only, so Long is a solid chip and Short a hollow one. This month sits on a
line that ends at the goal, each open trade shows where its price is between the stop and the entry, and small bars stand
beside monthly and yearly results. Short sections stand side by side; reasons are no longer cut off; on a phone the menu
stays at the top and long lists become blocks. PAPER and BACKTEST labels are where they were.

Verified by running it: tests, linter, type check; every word and number of the six old pages is still there (compared by
script on the same data); all pages and tabs at 1280 and 390 pixels without sideways scrolling; text contrast 5 to 1 or more.

## 2026-12-25 night: entry and exit times tested, nothing changed

Asked for: entries and exits at 9:30, 10:00, 14:00, every mix, and extra checks inside the session, with a new page for
whatever is better. Nothing beat overnight ranking plus 9:15 on either account, so no new page was made.
Results and limits: `docs/FUTURES_PLAN.md`, "Other times of the day".
Later the same night 9:20 and 9:30 were tested up to 2026 with more minute prices: both lose to 9:15.

## 2026-12-25 evening: ₹20 lakh of margin and 16 stocks for both accounts

At the owner's request, after the tests below: `margin_cap` ₹20 lakh, `notional_cap` ₹1 crore, 16 stocks, 8 a side.
Critical alert at a fall of ₹12 lakh, the most the owner accepts (it warns, it does not stop). The limits are now part
of what makes a ranking out of date, so the tests on the site are made again and Monday's waiting orders are
decided again. New runner in the race: the same rules with the old limits.
GitHub: a waiting "Publish site" job now ends as a success when a newer run has started; before, the newer run
cancelled it, which looked like a failure.

Verified by running it: tests, linters, type checks; the nightly job (13 minutes) and both accounts on a copy of
the live data: every waiting order kept, 3 new ones in each account.

## 2026-12-25 afternoon: margin, sides and option hedges tested

Asked for: is ₹10, 15 or 20 lakh of margin best, must it be 6 buys and 6 sells, would option hedges help at prices
a real trader gets. Results: `docs/FUTURES_PLAN.md`, "More margin, uneven sides, option hedges". Fixed on the way: a download NSE cuts off half way is now tried again instead of stopping the job.

## 2026-12-25: menu reordered, Stocks page removed, clean-up

- **WRT other** now sits beside **Paper trading** in the menu.
- The **Stocks** page is gone. It scored 20 shares with the first version's rules; neither paper account ever
  used that score. Old `#stocks` links open Paper trading.
- Removed with it: the old share Paper, Risk and Strategies pages (never shown since the futures plan), the
  chart library, their API routes and exported files, position sizing, hold/exit advice and hedge estimates for
  shares, unused settings in `risk.yaml` and `scoring.yaml`, and unused styles.
- On the Data page the two long tables (latest prices, stored data by symbol) open when clicked.
- Trading rules, ranking, both accounts, orders and stored data are unchanged.
- Kept: the old share account's engine (`services/paper.py`), because the AI lab uses parts of it and it is the
  fallback when `enabled: false` is set in `futures.yaml`. It has no page any more.

Sections further down describe the pages as they were at the time.

## 2026-12-25: second paper account, "WRT other"

Asked for: relate NSE stocks to foreign markets, commodities, currencies and bonds, check that the links are not
luck, let other models argue, and run a second ₹50 lakh account on it with its own risk and exits. Method,
results and what was dropped: `docs/FUTURES_PLAN.md`, "The second account".

- New page **WRT other** (`world.json`, `/api/world`): account, connections, risk, exits, the models' views.
- The nightly job makes a second file, `futures-world.json`, in the evening and again after America closes
  (`python -m app.nse due|update --world`). World prices are kept as `world.parquet` on `nse-data`.
- Risk desk: what a bad week in each other market would do to the open trades, for both accounts.

Verified by running it: tests, linters, type checks; evening and morning runs on real data; both accounts on a
copy of the live database; every tab in a browser at two widths.
Known limits: the free source is sometimes hours late with American closing prices (the job waits up to two
hours, then uses what it has); the morning run depends on GitHub starting in time.

## 2026-12-24 late night: no stop on the total loss

At the owner's request the ₹5 lakh total loss limit is off (`risk.total_loss_limit: null`). The monthly
₹2 lakh pause stays. New CRITICAL alert when the account falls ₹12.5 lakh from its highest value, deeper
than any past test; it warns, it does not stop. Numbers: `docs/FUTURES_PLAN.md`, "When to stop trading".

## 2026-12-24 night: a second outside review, 21 claims checked

What was fixed and what it changed: `docs/FUTURES_PLAN.md`, "Corrected again". In short: the exit study was
wrong since the afternoon (my mistake), smaller gaps between test and account closed, one sector list
for all 197 stocks, results led by the average of repeats, a test with new accounts and every limit on.
Exit page: how far each trade went for and against us, what the replacement made against keeping it,
and a verdict that allows for how jumpy the stock is. New alert when a held stock has no price.

Left as it is, on purpose:

- Charges applied to earlier paper trades: the owner asked for it.
- Which trade replaced which is worked out by rule (same side, oldest first). Places are not tied to a
  stock, so there is no truer answer to store.
- Following a sold stock does not replay a whole account that kept it. Rule changes are decided only by
  replays of the whole account, which do include places, margin, stops and charges.
- A stock without any price for 3 sessions is closed at its last price (6 of 5,655 past trades, 5 of them at
  the end of their contract). Now it raises an alert first.
- F&O ban days: still not in the test or the account (no data).

Verified by running it: all tests, linters and type checks; the nightly job and the account on copies of
the live data; every page in a browser at two widths.

## 2026-12-24 evening: the past test corrected, new trading rules, race against Version 1

An outside review (another model) was checked claim by claim. What was right was fixed, what did not
help was dropped. Results, reasons and rejected ideas: `docs/FUTURES_PLAN.md`.

- Backtest and paper account now use the same contract, that day's contract size, a cost per
  contract, and no fill on days without trades. Headline went from +2.75% to +1.86% a month (BACKTEST).
- New rules: nearest contract with 9 days left, score less cost, a slightly larger share of margin a trade.
- Rules changed after the close: ranking rebuilt and waiting orders decided again before the open.
- Site: results since 2024 beside all years, live rules against a frozen Version 1, loss if every stop is
  hit, long/short lean, dates of the files behind the ranking, and a note on the Stocks page that its
  score and the account's ranking are separate systems.
- The exit debate retests rules on the corrected engine; older tests still count toward its bar.

Verified by running it: all tests, linters and type checks; the full nightly job on NSE's files up to
24 Dec (3 minutes); the account on a copy of the live database with the old and the new ranking; every
page in a browser at desktop and phone width.
Not done: F&O ban days (no stored history), measured bid/ask gaps (no free source).

## 2026-12-24: exit department and the ₹15 lakh limit

Asked for: a page that follows exited trades and compares them with their replacements, a debate
between models about our exits, exits feeding into new trades, and ₹15 lakh of margin instead of 10.
Rules, results and reasons: `docs/FUTURES_PLAN.md`.

- New page **Exit analysis** (`frontend/src/pages/Exits.tsx`, `/api/exits`, `exits.json`), with live prices.
- Exit rules are one object (`core/exits.py`) shared by the backtest and the account.
- `python -m app.lab exits` (daily debate) and `exits-judge`; results on the `research` branch in `exits/`.
- Margin ₹15 lakh, contracts up to ₹75 lakh, up to 12 stocks. Loss limits unchanged. The strategy lab's
  test account keeps the old limits so its results stay comparable.

Verified by running it: unit tests and CI; the page on the live site in a real browser (desktop and phone
width, prices moving); a real debate (23 Dec candle: 3 of 10 free models answered, 9 rules tested so
far, none approved, judged); the nightly ranking and its tests with the new code on the stored NSE data.
Not yet seen in production: the first evening update under the new limits (24 Dec close, for 28 Dec).

Known limits: free models are often busy, so few may answer on a given day; replacements are matched by rule, since the account does not store which sale paid for
which purchase; exits of the current day are estimates until NSE's evening file; the account's own
exits need months before they can give a verdict.

## 2026-12-21 late night: nightly ranking on real NSE futures data

Asked for: explore far beyond the listed ideas, a strategy for each stock, any Nifty 100, Bank Nifty
or liquid midcap stock. Results and limits: `docs/FUTURES_PLAN.md`.

- **New data:** NSE's public files since 2008: real futures prices, open interest, options, delivery,
  index futures by investor type (`providers/nse.py`, branch `nse-data`).
- **Failed companies are now in the test** (462 stocks). On that honest data the model shipped
  earlier the same evening would have made about 0.5% to 0.8% a month, not the 0.96% reported.
- **New ranking** (`core/nse_panels.py`, `core/ranker.py`, `services/nse_model.py`, `app/nse.py`,
  workflow `ranking.yml`, branch `nse-model`): about 40,000 rules tried per stock, then one model over
  everything. BACKTEST 2012 to 2026: +1.78% a month, about +0.8% since 2024; random picks −0.45%.
- The account trades up to 8 stocks (12 since 24 Dec) at real futures prices and closes a trade when its rank fades.
  The season/volatility model (`core/learned.py`) and big move were replaced.
- A bug found by a test before release: training on every second row skipped the same stocks each
  day. Fixed and everything re-scored.
- Site: candidates with reasons, each stock's own strategies, comparison with luck and random picks.

Run on GitHub: the first ranking (21 Dec close, 3 minutes) and the switch of the account. Orders for
the 22 Dec open: long APOLLOHOSP; short POLICYBZR, MAZDOCK, MARUTI, BDL (about ₹28 lakh of contracts;
the other top buys have contracts too large for one place).

**One-off, at the owner's request (22 Dec, about an hour after the open):** these orders were entered
at the 21 Dec close instead of the 22 Dec open (`python -m app.paper enter-at-close`, publish
workflow switch). The fills and the account log say they are backdated, and the next evening's log
records what that changed in rupees. Later orders fill at the next open as before.

**Live profit and loss (22 Dec):** while the paper page is open, open trades follow Yahoo's public price
stream (unofficial, free, no key), read by the browser (`frontend/src/live.ts`). Measured from the
site's address on 22 Dec during the session: about 1.5 seconds behind the trade. The futures price is
estimated from the share's move since the last close; nothing live is stored and no decision uses
it. If the stream is unreachable, the 15-minute figures stay. This is a second place where the page
does arithmetic (with `positionMath.ts`), because the prices never pass through the backend.

**Today's fills on the page (24 Dec):** the account is processed once a day, after NSE's evening files,
so during the session the page used to show trades that had already been closed at the open, and new
ones as still waiting. The page now estimates the session so far from share prices: orders filled at
the open, stops reached, the rest at the latest price (`FuturesService._so_far`, fetched with each
15-minute update; table `session_ranges`). Nothing of the estimate is stored; the evening file decides.

**Charges and net profit (24 Dec):** flat charges at the owner's rates (`first_lot`, `extra_lot` in
`config/futures.yaml`), a Charges section, and the net result of the open trades, which moves live.

**Why there is no profit target** (BACKTEST, 6 shaken runs each, average month): none +1.72%; at 0.5,
1, 1.5, 2 and 3 times the risk +1.66%, +1.81%, +1.95%, +1.76%, +1.72%. The runs of each overlap, so the
differences are luck-sized. Nothing was changed.

Not yet run: the first normal fills and the first judge run under this plan.

## 2026-12-21 night: strategies that change with season and volatility

Asked for: stop using one fixed strategy; use season, volatility, moving-average gaps, unpredictable
stocks and dividends. Results and limits: `docs/FUTURES_PLAN.md`.

- **149 stocks** (was 20), including Havells, Voltas, Blue Star and Crompton (PR #24 added the data).
- **New learned strategy** (`core/learned.py`, `services/futures_model.py`, new dependency
  scikit-learn): one model over about 35 conditions, trained for each year only on earlier years.
  BACKTEST 2012 to 2026 with the account's rules: +0.96% a month with big move, against +0.14% for
  the earlier book, −0.15% for random picks and +1.06% for the Nifty itself. The 4% goal was
  reached in 22% of months. On trial, not proven.
- The sector-gap strategy was dropped. When strategies change before the next open, unfilled orders
  of a dropped one are cancelled and the new ones fill the places; open positions are not touched.
- Site: today's ranking with what stands out, next month's seasonal record, and the comparison
  with the Nifty and random picks. Live delayed prices are also fetched for whatever is held.
- AI lab: tests on the 149 stocks, four new families from the owner's ideas, 225 prior tests counted.

Not yet run: the first fills (22 Dec open) and the first judge run under this plan.

## 2026-12-21: the long/short futures plan (PAPER)

Asked for: 4% a month on ₹50 lakh, using only ₹10 lakh, buy or short stock futures in 2 to 4
stocks, the rest as backup; change the risk side, the AI debate and the site to match. Details,
rules and results: `docs/FUTURES_PLAN.md`.

- New engine, 11 long/short families, account service, risk alerts, daily AI lab with its own
  ledger, and Paper, Risk desk and Strategies pages. `paper.json` and `riskdesk.json` carry the
  plan, so the phone messages keep working.
- The share account is frozen, not deleted (₹49,99,004, LT.NS open; its queued index fund order
  was never filled). The backup stays in cash, not in the index fund.
- **Deviation, at the owner's request:** futures margin is leverage, which rule A1 forbade.
- Found on the way, fixed: Indian calendar data ended on 31 Dec 2026, which would have stopped the
  site and account in January. A tentative 2027 list now covers it.

Verified by running: backend 338 tests, ruff, mypy; frontend 20 tests, eslint, tsc, build; the
account, export and pages on the real database in headless Chrome (desktop and phone width); one
live lab day on a scratch copy (6 ideas, none approved, 14 free requests).

Not yet run: the first fills (22 Dec open), the first lab day and judge under this plan on GitHub.

## 2026-12-18 late night: systematic sweep; entry at Friday's close when something passes

Asked for: one or a few working strategies by the end of the weekend; anything that passes is
bought in the paper account at Friday's (18 Dec) closing price.

- **Sweep** (PR #18, `python -m app.lab sweep`, lab workflow `task=sweep`): 178 ideas generated
  by code (each family's middle setting and each parameter at a low and a high value, under the
  "any" and "not bearish" filters), no model requests, same backtests, ledger and gate. Run on
  GitHub (run 50438229102, about 20 minutes): 178 screened out; 210 ideas tried, 262 tests
  counted, z = 3.55. BACKTEST, 100 stocks, development + validation, errors grouped by week:
  best lower bounds −0.022R (sector rotation, lookback 63, +0.067R over 7,812 trades), −0.023R,
  −0.025R. **18 ideas pass every check except the edge bar** (they beat the current model in
  both periods, are spread across stocks and positive in most years): four sector-rotation and
  momentum-rank settings near +0.055 to +0.069R a trade, turn of month, volume breakout, gap
  continuation and RSI reversion settings. Nearly all lost in the validation period.
- **Entry at the close** (PR #19, `python -m app.paper enter-at-close`, publish workflow switch
  `enter_at_close`, manual only): strategies approved after the last processed close have that
  close's buy signals entered at the closing price (NSE's closing-price session; costs, no
  slippage), probation size, their own stop, target and time limit; they join the approved
  list, so a second run enters nothing; logged as a decision. Tested end to end on synthetic
  data; not yet run on the real account (nothing is approved).

Verified by running: backend 318 tests, ruff, ruff format, mypy; the sweep on GitHub.

You chose the strict gate ("don't fake them") and asked to keep trying.

- **Refinement round** (PR #21, `python -m app.lab refine`, run 50443367279): variations of the 8
  best ideas under the current gate (exits, market filter, each setting one step either side):
  101 ideas; 311 ideas tried, 363 tests counted, z = 3.64. Wider exits were the lever: **11
  ideas cleared the whole screen** (edge bar with week-grouped errors, beats the current model
  in both periods, spread across stocks, most years positive), e.g. the score model (buy 62,
  exit below 45) with a 4R target and 30-session limit: +0.138R over 7,731 trades, lower bound
  +0.026R; momentum rank (63 sessions) with the same exits: +0.148R over 4,744 trades
  (BACKTEST, development + validation). **All 11 then failed the final test** on the unseen
  period from 16 Jun 2026: averages −0.03R to −0.21R over 139 to 297 trades. They are rejected.
- What this means: the gate worked as designed. Strategies with a long-run edge in these stocks
  lost money in the last six months, which is what the paper account would have done with them.
  Searching on until something passes the same final period would fit that period (the 11
  attempts already used it); the honest out-of-sample test from here is new data. The daily
  lab keeps running; no further sweeps on the same period without new data or your decision.

## 2026-12-18 night: Nifty 100 for testing, idle cash in the index fund, honest errors

Asked for (you said yes to both): test strategies on the Nifty 100; hold idle PAPER cash in a
Nifty 50 index fund. Paper only.

Built:

- **Research list** (PR #14): the 80 other Nifty 100 stocks (NSE list after the 30 Sep 2026
  rebalance) in `watchlists.yaml` `research_symbols`. Fetched after the screens' symbols with a
  6-hour cache, never shown on the screens, never traded. The lab tests ideas on all 100; ranks
  are taken across all 100, and the paper account uses the same wide ranks for an approved lab
  strategy but buys only its 20. 80 of 80 fetched with 19 years where Yahoo has them (6 recent
  listings have under 4 years).
- **Stricter counting**: ideas are re-tested when the data changes (history or stock list) and
  every re-test now counts toward the bar (`tests_counted`: 32 ideas + 52 re-tests = 84,
  z = 3.24).
- **Idle cash in NIFTYBEES** (PR #14, `config/paper.yaml` `idle_cash`): cash above a 2% reserve
  that no strategy position uses is held in the fund; no stop, target or time limit; outside
  the holdings count, sizes, trims and cuts; sold only as far as strategy buys need the cash;
  rebalanced when the gap reaches 3%; its own P/L row. Replay of the last year on the real
  database, nothing approved (BACKTEST): one fund buy, held; −0.24% vs Nifty 50 −0.90%. The
  live account's first fund order is decided at the next processed close (Mon 21 Dec) and fills
  at the open after it (sessions are never re-run).
- **Database compressed** (PR #15, #16): with 112 symbols over 19 years the file reached 94.5 MB
  of GitHub's 100 MB limit. The publish job saves `market.db.gz` (24 MB);
  `.github/scripts/restore-db.sh` reads either format. The plain `market.db` is also kept while
  under 103 MB, because the "Risk desk daily alerts" scheduled task still reads it: updating its
  prompt to the script was blocked by auto mode and needs your approval. At about 6 MB a year
  the plain file passes 103 MB in roughly 8 months; then only the compressed one is saved.
  The judge and phone-message tasks now use the script.
- **Grouped errors in the gate** (this branch): the edge bar treated every trade as independent.
  On 100 stocks, families that buy many stocks in the same week (turn of month, sector rotation)
  have thousands of trades that move together. The standard error is now cluster-robust by
  entry week (the larger of that and the plain one), so grouping never loosens the bar.

Result, re-test on 100 stocks (GitHub run 50431745084, BACKTEST, development + validation):
26 eligible ideas, all screened out. With the plain error four cleared the edge bar (turn of
month +0.044R over 7,928 trades; RSI reversion +0.088R over 1,541; sector rotation +0.052R over
6,869 and +0.051R over 6,023) but each failed "beats the current model" in one period. Grouped
by week (computed in this session, same data): their lower bounds are −0.084R, −0.035R,
−0.026R and −0.035R; turn of month's 7,928 trades fall in 130 weeks (error 4.5 times larger).
None passes. The current model on 100 stocks: +0.059R over 6,945 development trades, −0.202R in
validation.

Verified by running: backend 315 tests (new: research-only fetch order and cache, wide ranks,
on-demand load, re-test on a wider list, re-tests counted, 5 engine tests for the fund, fund on
the paper page end to end, grouped error by hand, screen using the larger error); ruff, ruff
format, mypy clean; frontend 20 tests, eslint, tsc, build. On GitHub: the backfill (112 ok,
0 failed), the compressed save, the re-test run; `restore-db.sh` against both formats.

Not yet run: the gate with grouped errors on GitHub (next lab day); the fund's first live order
(Mon 21 Dec close); the Paper page's fund row in a browser.

## 2026-12-18: the paper account was wiped by an outage; 19 years of history (PR #12)

Asked for: the account still had no holdings; keep searching until the risk desk accepts a
strategy, however long it takes.

Found:

- **Data loss, fixed.** At 20:07 UTC a GitHub 503 while fetching `market-data` made the publish
  job think the branch did not exist; it started from an empty database and force-pushed it.
  The PAPER account (LT.NS bought 17 Dec, decisions, alerts) was wiped and reopened with cash.
  Both workflows now check branches with `.github/scripts/branch-state.sh`: a branch is missing
  only when GitHub says so; network errors retry, then stop the job. The lab's `research`
  checkout had the same weakness (a fresh ledger would have reset the count of ideas tried).
  The database of 13:01 UTC was recovered from GitHub by commit id and restored (paper account
  with LT.NS, 5 sessions, decision log, alerts); nothing after it was lost.
- **Why nothing passes.** With 4.5 years of 20 stocks an idea had about 400 trades, so the
  noise (about ±0.06R a trade) was far above any realistic edge once the bar is about 3
  standard errors. More model ideas cannot fix that; more data can.

Built:

- `history_years: 19`: every stock from 4 Dec 2007 (about 4,690 sessions each), the Nifty 50
  too; sector indices from 2010–2011 (their Yahoo history starts there). New `history_floors`
  table so a symbol whose provider history starts later is not re-downloaded in full on every
  run. Survivorship bias grows with the window: these are today's large companies.
- Lab: earlier ideas tested on a shorter history are tested again once on the history stored
  now and go through the gate. Same ideas on more data, so the count of ideas tried (and the
  bar) is unchanged. `python -m app.lab retest`; the lab workflow has a `task` input.
- The approval gate is unchanged.

Result of the re-test on GitHub (run 50411106232, BACKTEST, development + validation):
26 eligible ideas, all screened out at z = 2.96 for 32 ideas tried. Best lower bounds about
−0.03R: turn of month (2,398 trades, +0.016R), RSI reversion (458 trades, +0.091R; 1,093
trades, +0.038R), sector rotation (1,762 trades, +0.030R). Every idea lost heavily in the
validation period (Dec 2025 – Jun 2026: −0.23R to −0.55R; the current model −0.57R). The
current model on development: 2,044 trades, +0.026R. With precise numbers, these long-only
swing rules on these 20 stocks show at most a very small edge after costs.

Verified by running: backend 304 tests (new: late-starting history not re-downloaded, longer
window backfills, re-test once with the count unchanged, retest command); ruff, ruff format,
mypy clean; CI green; branch check script against a present branch, a missing branch and an
unreachable host. On GitHub: the publish run restored the recovered database, backfilled 32 of
32 symbols and kept the paper account; the re-test run above.

Not yet run: the first lab day with models on the long history (next Indian candle, Mon 21
Dec), the judge and phone message on it.

## 2026-12-17: strategy discovery (PR #10, merged)

Asked for: take charge of strategy discovery; keep searching every weekday until the risk desk
approves a strategy; more families as tested code; an approval bar that rises with the ideas
tried, a final untouched test period, minimum size before full size; several approved
strategies at once in the paper account with their own exits and profit/loss per strategy;
use the 50 free requests well; a daily phone message. Paper only. See `docs/STRATEGY_LAB.md`.

- **Families**: 13 new (`app/core/families.py`, cross-sectional features in
  `app/core/features.py`): Bollinger reversion, RSI reversion, volume breakout, near the high,
  volatility squeeze, relative strength vs the Nifty, momentum rank, sector rotation, and from
  the review council (run 20261217T0429): NR breakout, capitulation reversal, sector-laggard
  reversal, turn of the month, gap continuation. Ideas may carry their own stop, target and
  holding limit.
- **Approval gate** (`app/core/riskdesk.py`): fixed periods (development to 9 Dec 2025,
  validation to 15 Jun 2026, final test from 16 Jun 2026, never shown to models); edge bar
  mean R − z·SE > 0 with z = Φ⁻¹(1 − 0.05 / ideas tried); beats the current model in both
  periods; top-3 profit share < 50%; most years positive; then the final test (≥ 20 trades,
  average > 0 and ≥ half the earlier one; otherwise the idea waits for more unseen data);
  near copies (entry overlap > 50%) are not added. Approvals are automatic; the judge can no
  longer promote. Ideas whose newest-year results were shown on 16 Dec (T0006 to T0011) are
  not eligible.
- **Paper account, multi mode** (`config/paper.yaml` `strategy.mode: multi`, engine
  `app/core/paper.py`): approved = gate-approved lab strategies from their approval date plus
  built-ins whose last-365-day edge clears the same trial-adjusted bar; any approved strategy's
  entry signal can buy (highest priority wins; near copies count as one); its own stop,
  target, holding limit and size; minimum size until 20 closed PAPER trades with a positive
  total, then full size, else suspended. Per-strategy closed trades, wins and P/L are kept in
  the account state; the Paper page shows the approved list and a P/L table per strategy.
- **Timing**: the lab now runs from the publishing job's chain when a new Indian candle has
  no lab day (`python -m app.lab due`); GitHub had started its own schedule 9 hours late on
  16 Dec. `strategy-lab.yml` is called by it (no schedule of its own).
- **Requests**: 4 seats, 3 ideas each; every call is counted and the day's report says how
  many were used. Meta Muse Ember (no longer offered) was removed from the free models.

Verified by running:

- Backend: 298 tests pass (new: 14 family/feature tests with hand-checked values and a
  no-look-ahead check, 8 approval-gate tests, 6 multi-strategy engine and service tests, number
  parsing); `ruff`, `ruff format --check`, `mypy --strict` clean. Frontend: 20 tests,
  `eslint`, `tsc --noEmit` clean.
- Real data, development period (BACKTEST): every new family trades (168 to 555 trades with
  one sensible setting each); none clearly beats the current model.
- A live lab day in the cloud session (scratch copy, not pushed): 4 free models proposed 9
  ideas, 6 valid and backtested on development and validation; the gate screened out all six
  (best: NR breakout +0.036R over 551 trades, lower bound −0.086R at z = 2.75 for 17 ideas;
  three stocks made 55% of its profit). 15 free requests used. It found a bug, fixed: lookbacks
  written as text ("63") were rejected.
- Multi mode on the real database: no strategy is approved, so the paper rules replayed over
  the last year stay in cash (0.0%, Nifty −0.9%; BACKTEST).

- On GitHub after merging (17 Dec, 05:5x UTC): CI green on `main`; the publishing run built,
  ran the paper step in multi mode ("Exported 0 paper idea(s), rule change: none"), checked
  whether the lab was due and correctly skipped it (the 16 Dec candle already had a lab day);
  a manual run of `strategy-lab.yml` in its new reusable form restored the database, found
  nothing new to do and saved nothing.
- Claude scheduled tasks: the judge's prompt was updated (it can no longer approve; it checks
  the gate's results); a new task "Strategy lab daily phone message (India)" runs weekdays at
  14:43 UTC with push notifications, without per-run approval.

Written but not run or not checked:

- The first lab run started by the publishing chain (after the 17 Dec Indian close), the
  judge's next run (13:47 UTC) and the first phone message (14:43 UTC).
- The Paper page's new cards in a browser.
- The risk desk's alerts about "the strategy in use" still look at the weekly pick, which multi
  mode no longer trades; its fill-in directive and account alerts apply as before.

## 2026-12-16: risk desk with authority over the paper account (branch `risk-desk`)

Asked for: the risk side must track what is live, analyse it, keep suggesting, send hard
messages, and drive the paper account. Decisions you made (asked first): when no strategy has
an edge, the risk desk blocks fill-ins and losing strategies and **cash may sit idle** (the
25% cash limit and 5-stock minimum are suspended); hard messages go to the site and to your
phone daily.

What was wrong (found on the real database, BACKTEST unless marked):

- The Risk page analysed only the original scoring model. It never looked at the strategy
  the paper account uses, at the account itself, or at fill-ins, and gave no verdicts.
- The paper account ignored risk: its six opening orders on 15 Dec were all fill-ins picked
  by the scoring model, the worst of the six strategies over the last year (−0.32 R, 80
  trades). In the 12-month replay, fill-ins made 139 of 207 sales (24% winners) and lost
  about ₹11.4 lakh of the ₹13.5 lakh realised loss.
- **Bug, fixed:** stored prices are already split-adjusted, but the paper engine applied
  splits to holdings again (Kotak 5-for-1 on 14 Jan 2026 would have turned 2,346 shares
  into 11,730, a fake ₹35.8 lakh gain). It did not affect the published −25% replay; it
  would corrupt any replay holding a stock through a split. A split is now applied only to a
  holding bought on the pre-split price scale.
- **The same bug corrupted the strategy lab's desk facts (PR #8).** Its replays use the same
  engine. With the bug: current settings −25.3%, **+18.4%**, +15.9%, +2.8% and "no
  fill-ins" **+64.6%**, +19.0%, +10.1%, −2.5% (newest year first). With the fix: current
  −25.3%, **−4.1%**, +15.9%, +2.8%; no fill-ins −5.4%, −0.5%, +10.1%, −2.5% (BACKTEST,
  risk desk off, real data). The "+22.8% a year" for no fill-ins and any lab verdict built on
  the 2024–25 window, including the vote for "defensive at 4% drawdown", should be redone
  after this merge; the lab's replays are correct from its next run.

Built:

- `app/core/riskdesk.py` (pure): edge verdicts per strategy (proven / unproven / losing /
  too few) on trades that closed by the decision date; directives; alert rules with
  CRITICAL / HIGH / MEDIUM severity, a plain instruction and a BACKTEST / PAPER / RULE /
  DATA label.
- Directives the paper engine obeys at every close (logged as decisions when they change):
  fill-ins only when the scoring model has a proven edge, otherwise blocked and the cash
  and holdings rules suspended; the chosen strategy's new entries at normal size (proven),
  minimum 10% size (unproven) or halted (losing / too few trades). Exits are never blocked.
- `app/services/riskdesk.py`: tracks the strategy in use, every strategy's edge and its
  newest 20 trades, the account against the Nifty 50 since it opened, holdings near their
  stops, processing lag, and the rules replayed over the last four years; deduplicated
  alert history in a new `risk_alerts` table (resolved alerts kept).
- `GET /api/riskdesk`; `riskdesk.json` in the export; `python -m app.paper` records alerts
  after each paper update (the scheduled workflow already runs it, no workflow change).
- Site: the Risk page opens with the risk desk (alerts, what the account may do, strategy
  verdicts, rules vs Nifty by year); HIGH/CRITICAL alerts show as a banner on every page;
  the paper page shows the directive and marks suspended rules.
- New paper account key `IN-paper-50L-riskdesk`: the 15 Dec account (no fills yet) is left
  in the database and replaced. The new one opens at the first scheduled run after merging.
- Claude scheduled task "Risk desk daily alerts (India)": weekdays 16:43 IST, rebuilds the
  risk desk from the `market-data` database and pushes HIGH and CRITICAL alerts to your
  phone. It runs without per-run approval.

The rules with the risk desk, replayed from ₹50 lakh in each window (BACKTEST, real data):

| Window | Nifty 50 | Rules before | Rules with risk desk |
|---|---|---|---|
| 10 Dec 2025 – 15 Dec 2026 | +0.6% | −25.3% (worst fall 32.7%) | −7.2% (worst fall 8.4%) |
| 9 Dec 2024 – 9 Dec 2025 | +5.0% | −4.1% | −3.4% |
| 1 Dec 2023 – 6 Dec 2024 | +21.8% | +15.9% | +7.4% |
| 28 Nov 2022 – 30 Nov 2023 | +8.5% | +2.8% | −0.1% |

Smaller losses and drawdowns in weak years, less upside in the strong one, and still behind
the index in every window. The risk desk was designed after seeing the latest year, so that
year is not an independent test; no thresholds were tuned to these numbers.

Alerts on the real data at 15 Dec close: HIGH fill-ins blocked; HIGH no strategy has a
proven edge (best: MACD turn +0.08 R over 170 trades, lower bound −0.07 R); HIGH the
₹50,000-a-week target is not realistic (1 of 53 weeks); HIGH the Nifty 50 beat these rules
every year tested (suggestion: park idle cash in an index fund, needs your approval);
MEDIUM MACD turn edge unproven, minimum size only.

Verified by running:

- After merging `main` (PR #7, #8): backend 270 tests pass, frontend 20; CI green on the
  branch; the paper update, export and both pages re-checked on the real database.
- Backend: 262 tests pass before the merge (new: split scale check, no double split, edge statuses by hand,
  directive rules, engine obeying blocked / minimum / halted, directive JSON round trip,
  alert rules, alert history dedup and resolve, API and export end to end). `ruff`,
  `ruff format --check`, `mypy --strict` clean.
- Frontend: 20 tests, `eslint`, `tsc --noEmit`, production build clean.
- On the real database from `market-data` (16 Dec 03:47 UTC): `python -m app.paper` opened
  the new account at the 15 Dec close with no orders (fill-ins blocked, MACD turn gave no
  signal) and recorded five alerts; the static site built from that export opened in
  headless Chrome (Paper trading with the banner, Risk desk page).
- The GitHub Pages site answers at https://teja3804.github.io/TheInterstingGame/.

Written but not run or not checked:

- Not yet run on GitHub Actions; it starts after `risk-desk` is merged.
- With the lab's rule changes: the risk desk's directive is applied on top of any rule change
  the lab's judge applies, so a lab change that relies on fill-ins has no effect while the
  risk desk blocks them.
- The daily phone task has not fired yet (first run 16 Dec 16:43 IST). Before the merge it
  only reports that the risk desk is not merged.
- The lower bound treats trades as independent; overlapping trades make the real
  uncertainty larger, so "proven" is a minimum bar.

## 2026-12-15 night: the lab reviews the paper account, and the paper account uses the lab

Asked for (bluntly): the lab was not tracking or analysing the live paper account, only said
"promote none", and the paper account did not use it. Both were true. Changes:

- **Desk review** (`app/lab/desk.py`, `config/strategy_lab.yaml` `desk:`): every lab day replays
  the paper rules over four separate one-year windows with the current settings and variants,
  breaks last year's losses down (fill-ins vs strategy signals, exits, stocks, costs) and
  writes facts. Members must write a blunt DESK NOTE, may propose one rule change as data
  (validated knobs, replayed by the code) and vote APPLY. Ideas are now also backtested on the
  held-back recent year.
- **Judge**: writes a message for you, may apply a rule change only if it stays inside your
  account limits, wins at least 3 of 4 years and does not deepen the average worst fall
  (enforced in code), may recommend one that needs your OK, or revert.
- **Paper account uses the lab**: the publishing job exports the lab's results
  (`python -m app.lab export`) before the paper step; judge-promoted ideas join the weekly
  strategy choice under the same rule; an applied rule change is checked again against your
  limits and used from the next session; the Paper page opens with the judge's message, the
  facts, the change in force and a link to the report.
- **Paper engine**: new `filler_mode` (`any` = unchanged default, `min_score_only`, `off`).

Verified by running:

- Backend: 258 tests pass (new: desk logic on hand-built fills, knob validation, your-rules
  conflicts, auto-apply checks, a lab day with a fake desk, judge apply/recommend checks,
  export, the paper service applying or refusing a change, filler modes); `ruff`, `ruff
  format --check`, `mypy --strict` clean. Frontend: 18 tests, `eslint`, `tsc --noEmit` clean.
- On the real database (latest candle 2026-12-15), BACKTEST replays of the paper rules:
  current settings -25.3%, +18.4%, +15.9%, +2.8% in the four years (newest first; Nifty
  +0.6%, +5.0%, +21.8%, +8.5%). Last year fill-ins lost ₹11.5 lakh over 135 exits, positions
  from strategy signals ₹2.0 lakh; stop-outs lost ₹22.2 lakh, targets made ₹7.6 lakh. "No
  fill-ins" averaged +22.8% a year but won only 2 of 4 years and breaks your cash rule;
  "defensive at 4% drawdown" is the only variant inside your rules that won 3 of 4 years
  (+3.8% vs +2.9% average).
- A live lab day in the cloud session with the desk: all three free models wrote desk notes
  from the computed numbers and all voted to apply V6 (defensive at 4% drawdown).

Written but not run or not checked:

- The desk inside the GitHub workflow and the export step in the publishing job (first run
  after merging). The Paper page card was type-checked and linted, not opened in a browser.
- An applied rule change changes the paper account's future decisions only; the page states
  it, but the account's decision log does not yet record the change as its own entry.

## 2026-12-15: India only, and a paper-trading page (branch `paper-trading`)

Asked for: India only; a new page with a ₹50 lakh PAPER account averaging a ₹50,000-a-week
target (a straight line, about 52% a year, not compounded), shown as a chart of account value
against that line; live P/L; current strategy; 5 to 10 holdings, each 10% to 20%, cash at most
25%; trade history; account value; entry date, price, target and estimated days per holding;
picks driven by the strategies and the risk analysis, adjusting when risk warns.

Decisions you made (asked first): the 10% to 20% limits apply when buying (a holding above 20%
is trimmed; one below 10% is never topped up, because that is averaging down); the rules pick
and size trades and AI models only write a second opinion; the target is tracked, never chased
by sizing; US is hidden, not deleted.

- **India only**: `enabled_markets: [IN]` in `config/settings.yaml`. US stays in
  `watchlists.yaml` and is neither fetched nor shown; the market switch hides itself.
- **Paper engine** (`app/core/paper.py`, pure): one completed session at a time, same execution
  as the backtest simulator (close decisions, next-open fills, stops and targets on the day's
  range, gaps fill at the open, costs and slippage from `risk.yaml`), plus splits and dividends.
- **Allocation**: see the rules above. When the strategy has too few signals, the best-scoring
  unrejected stocks are bought as labelled fill-ins to meet the holdings and cash rules; they
  leave only by stop, target or time limit. A 40% sector cap applies, but yields to the holdings
  and cash rules.
- **Strategy**: re-chosen at the first session of each week from the six strategies (highest
  average net R over the last 365 days, trades closed by then only, 30-trade minimum, 0.05 R
  switching margin). Open holdings keep the exits of the strategy that bought them.
- **Risk**: Defensive when the Nifty regime is Bearish or Uncertain, or the account is 6% below
  its highest close of the last 20 sessions. Then exposure is cut toward 75% (the cash rule
  stops it going lower) and new positions use the 10% minimum.
- **Estimated days to target**: median sessions that the same strategy's past trades took to
  reach their target (BACKTEST, last year); shown as a date next to the 21-session time limit.
- **Service** (`app/services/paper.py`): state and append-only history in four new tables
  (`paper_accounts`, `paper_fills`, `paper_days`, `paper_decisions`), stored with prices on the
  `market-data` branch. A session is processed only when the held stocks and 80% of the list
  have its candle. Processed sessions are never re-run. Live value uses the delayed quote when
  it is newer than the last processed close.
- **AI review**: with an `OPENROUTER_API_KEY` repository secret, a free OpenRouter model writes a
  short OPINION on each strategy or risk change (one call per update at most). Without it the
  page says so. It never changes a decision.
- **Page** (opens first): value, total, today, against-target and cash figures; value vs target
  chart; strategy and risk cards; rules check; holdings; orders for the next open; week by week;
  trade history; decision log; and the same rules replayed over the last 250 sessions (BACKTEST).
- Workflow: `python -m app.paper` runs after fetching and before export. Routes
  `GET /api/paper`, `POST /api/paper/update`; export writes `paper.json`.

Verified by running:

- Backend: 229 tests pass (17 engine tests with hand-built prices: sizing, fills, stop, gap,
  target, exit signal, time limit, trim, no top-up, defensive cut without churn, drawdown window,
  sector cap, fill-ins, max 10, split, dividend, missing bar, costs, JSON round trip, strategy
  choice without look-ahead; 2 service tests end to end; config tests). `ruff`, `ruff format
  --check` clean. `mypy --strict`: no new errors; this sandbox's newer pandas stubs report 39
  errors in untouched test files that were there before (CI pins Python 3.12).
- Frontend: 18 tests, `eslint`, `tsc --noEmit`, production build clean.
- On the real database from `market-data` (fetched 2026-12-16 01:04 UTC): the account opened at
  the 15 Dec 2026 close with six buy orders for the next open; the static site built from that
  export opened in headless Chrome (Paper trading and Stocks pages, India only). A separate
  throwaway account opened on 16 Nov was used to check the page with holdings, history and the
  chart; it was not saved anywhere.
- First real-data replay found two faults, both fixed and covered by tests: a drawdown trigger
  measured from the all-time peak kept the account Defensive on 217 of 250 days, and defensive
  cuts and fill-ins traded against each other (147 cut sells); fill-ins also churned on score
  exit signals.

BACKTEST of the same rules, 10 Dec 2025 to 15 Dec 2026, real data: ₹50 lakh became about
₹37.4 lakh (−25%), average week −₹25,000, ₹50,000 or more in 6 of 53 weeks, worst fall from a
peak 33%, while the Nifty 50 was +0.6%. 102 stop exits lost about ₹22 lakh, 22 target exits
gained about ₹7.6 lakh; estimated costs were a large share of the loss. The rules were not
tuned to this result (that would be fitting to the same data the council warned about).

Written but not run or not checked:

- The paper step has not run on GitHub Actions yet; it starts after `paper-trading` is merged.
- The AI review has not called a real model (no key in this session); only a fake reviewer.
- The account will open at the first run after merging, not on 15 Dec.

## 2026-12-15: daily strategy lab for the Indian watchlist (branch `council`)

Asked for: run the council on GitHub so it keeps trying new strategies daily, only for the
selected Indian stocks. Chosen with you: a Claude scheduled task judges each day; ChatGPT is
left out of the daily runs (its sign-in would have to be stored on GitHub); reports are
public on a `research` branch; the free OpenRouter key goes in a GitHub secret. See
`docs/STRATEGY_LAB.md`.

- `backend/app/lab/` (`python -m app.lab daily|verify|judge|status`): free models propose
  ideas as data only (a family from the existing strategy catalogue, numbers inside
  `config/strategy_lab.yaml` ranges, optional Nifty-regime and score filters); the code
  backtests each on the development period with the newest 250 sessions held back; every
  idea ever tried is counted in `ledger.json`; members review and vote; the judge promotes
  ideas to PAPER tracking (simulated forward from the freeze date), retires them, rates
  members and benches models. Model names are kept out of the report for blind judging.
- `.github/workflows/strategy-lab.yml`: weekdays 12:23 UTC, saves to the `research` branch.
- Claude scheduled task "Strategy lab judge (India)": weekdays 13:47 UTC, runs without
  per-run approval; verifies the backtests, records the verdict, pushes it.
- Council model order changed: GLM 5.3 and Gemma 4 31B (always rate-limited on 2026-12-15)
  are now backups.

Verified by running:

- Backend: 230 tests pass (21 new lab tests on synthetic series: validation, parsing,
  filters, development cut-off, paper-after-freeze, a full day with fake members, judging,
  verify); `ruff`, `ruff format --check`, `mypy --strict` clean.
- One live lab day in this cloud session on the real database (latest candle 2026-12-15):
  three free models proposed 6 valid ideas, all backtested; every idea did worse than the
  current scoring model on the development period (BACKTEST: current model +0.063R over 409
  trades; ideas from -0.067R to +0.026R), and every member voted to promote none.

- On GitHub Actions (push to `council`, 2026-12-16 02:40 UTC, run 49703479114): the lab
  ran with the `OPENROUTER_API_KEY` secret, backtested 5 new ideas (one duplicate proposal
  refused), all below the current model (BACKTEST: -0.119R to -0.044R vs current), every
  member voted none, and the day was pushed to the new `research` branch. `verify` in this
  session reproduced every result.

Written but not run or not checked:

- The daily schedule: GitHub runs it only from `main`, so it starts after the merge.
- The scheduled judge's first run (2026-12-16 13:47 UTC) will judge the 2026-12-15 day.
- PAPER tracking has no promoted idea yet, so its forward results are untested on real data
  (covered by unit tests only).

Deviation to know about: the `research` branch holds generated BACKTEST and PAPER results,
which INSTRUCTIONS.md rule A7 keeps out of code branches. Like `market-data`, it is a
separate data branch, chosen with you, and never merged into code.

## 2026-12-15: review council (branch `council`)

Asked for: every question goes to several AI models (ChatGPT on the existing plan, free
open models through OpenRouter, a Claude agent), they debate, and Claude judges and may
include or exclude models. Free only. A development aid, not a product feature: it adds
no screen and is not part of the trading logic. See `docs/COUNCIL.md`.

- `backend/app/council/` (`python -m app.council`): blind round, up to two anonymous
  debate rounds with early stop on consensus, file-based Claude member, judge verdict with
  0–5 ratings and a running scorecard; `retry` and blind-round seat swapping for busy free
  models; cut-off and empty answers treated as failures.
- Safeguards: only `:free` OpenRouter models; seats planned against the free requests left
  today; private paths and anything that looks like a key are refused as context; Codex
  runs read-only and ephemeral; transcripts and scorecard in gitignored `council-runs/`.
- `config/council.yaml`; `.env.example` gains an `OPENROUTER_API_KEY` placeholder.
- Separate fix: `mypy --strict` failed on unchanged code with current numpy and
  pandas-stubs; type-check target is now Python 3.12 (as in CI and Docker), with explicit
  casts in the Yahoo provider and calendar service.

Verified by running:

- Backend: 209 tests pass (37 new council tests with fake members, transports and Codex
  runner; no network); `ruff`, `ruff format --check`, `mypy --strict` clean.
- A live council in this cloud session (2026-12-16 01:49 UTC): GPT through Codex on the
  ChatGPT plan, three free models (two seats were rate-limited and given to backups), and
  a Claude member answered the question "how to validate and tune the score weights",
  debated once, and were judged. Ratings: Claude member 5, GPT 4, Muse Ember 4, Nemotron
  Ultra 3, Nemotron Super 2. Free OpenRouter requests used: 9 of the day's 50.
- The judge checked members' code claims against the repository before ruling (see the
  findings under Known limitations).

Written but not run or not checked:

- The council has not been run on GitHub Actions or on your own machine; it runs in the
  cloud session after the one-time setup in `docs/COUNCIL.md`.
- No model has been benched yet: one council is too few to judge a model.

Council verdict on the score weights (OPINION, not yet acted on): do not tune yet. First
build daily marked-to-market portfolio returns, a paired block bootstrap, score-based
tie-breaking for comparisons and a ranking (IC) report; then test at most about 10
pre-registered weight sets with purged walk-forward folds, require a win over both the
current and equal weights in both markets, and confirm with forward PAPER tracking,
because the last 12 months were already shown on the Risk screen.

## 2026-11-20: browser-only site with latest delayed prices (branch `data`)

Asked for: nothing on your computer; track, view and analyse everything in a web browser;
prices from a live free API (delayed is fine, accurate is required). Chosen: GitHub Pages
with a public repository, Yahoo Finance only (no API keys).

- **Latest delayed price** per watchlist stock and benchmark: Yahoo `regularMarketPrice`
  with its own `regularMarketTime`, checked (positive, not in the future, expected currency,
  move size, and after a close, agreement with the stored close within 0.5%), stored in
  `latest_quotes`, and shown on the stock list, stock detail and Data screen with its time
  in the market's zone. A failed refresh keeps the previous quote and says so. Indicators,
  scores and suggestions still use completed daily candles only.
- **Scheduled publishing** (`.github/workflows/publish-site.yml`): every 15 minutes during
  each market's session plus once a day, GitHub fetches candles and quotes, exports every
  screen, builds the static dashboard and deploys it to GitHub Pages (default branch only).
  The database is kept on the `market-data` branch between runs. This replaces the manual
  `fetch-data.yml` workflow.
- **The open page updates itself**: it checks for a newer build every two minutes and
  reloads the data. The header shows the last update time and warns when it is later than
  the schedule allows (60 minutes during a session, or more than a day).
- New API routes for the optional local app: `GET /api/quotes`, `POST /api/quotes/refresh`.

Verified by running:

- Backend: 163 tests pass (new: quote checks, quote service, provider parsing including
  yfinance 1.x's lazy metadata, API routes, export); `ruff`, `ruff format --check`,
  `mypy --strict` clean. Frontend: 17 tests, `eslint`, `tsc --noEmit`, production build clean.
- On GitHub Actions (push to `data`, 2026-11-20 19:41 UTC): 67 of 67 symbols' candles fetched
  and 44 of 44 latest prices fetched, 0 failed, no quote warnings. (The first run found every
  quote failing on yfinance 1.x's metadata type; fixed and re-run.)
- Accuracy spot check against news reports for 20 Nov 2026: the S&P 500's previous close
  implied by the quote (about 7,176) matches the reported Thursday close 8.2% below the
  7,818.93 record (about 7,178), and the day's moves (S&P 500 down about 2 to 3%, Nasdaq-100
  down about 4%, chip stocks down sharply) match the reports.
- The static site built from that real data opened in headless Chrome: Stocks and Data
  screens show the latest prices with their times.

Written but not run or not checked:

- The open page noticing a newer build and reloading (logic is unit-tested in part only).

### Fix, same evening: the site stopped updating

After the merge (20:07 UTC) the site deployed once and then never updated: GitHub started
**none** of the 7 cron runs due between 20:15 and 21:45 UTC, although the workflow was
active and the repository public (checked through the GitHub API). GitHub's cron is
best-effort and can be hours late or skip runs, especially for a newly added schedule.

Change: every run on the default branch now ends with a `next` job that works out when the
next run is due (`app/services/schedule.py`, `python -m app.next_run`): 15 minutes after this
run started while a market is open or within the close buffer plus one interval after the
close; otherwise at the next session open, but at most `site.idle_max_minutes` (120) later.
It waits, then starts the next run with `workflow_dispatch` unless another run is already
queued or running. A newer waiting job cancels an older one, so only one chain exists. The
cron lines stay as a backup that restarts the chain.

Verified by running: 9 new unit tests for the timing (sessions, after-close run, idle limit,
next open, weekend); all backend checks pass (172 tests). Not yet seen working on GitHub:
the chain starts with the first run on `main` after this is merged.

## What exists

Three screens you switch between, plus a Data screen, with a United States / India switch:

1. **Stocks**: 20 US and 20 Indian stocks with price history. Selecting one shows the
   rule-based suggestion (Buy candidate, Watch, No trade, Rejected), the score breakdown with
   its inputs, a trade plan (entry, stop, target, size, three scenarios), a place to record
   your own position (hold / exit / hedge advice, unrealised result, hedge estimate),
   stronger alternatives, and how the current strategy did on that stock.
2. **Risk analysis**: the current strategy (the spec's scoring model) backtested: results,
   chances over the next 20 trades, results split by volatility, market regime and period,
   harsher-conditions stress cases, and how large a loss can get.
3. **Strategies**: five alternative rule sets run under identical execution and compared
   with the current one, with return curves and what each says on the latest candle.

Ways to see it:

- **GitHub Pages site** (after the one-time setup in the README): updated by the scheduled
  job, nothing to run. Positions you enter are kept in that browser only.
- **Hosted snapshot** (a private page on claude.ai): read-only data frozen at export time,
  now superseded by the site. Positions you enter there are saved with the page.
- **The app itself** (README, optional): backend + frontend with manual refresh.

## Phase 1 exit criteria

| # | Criterion | State |
|---|---|---|
| 1 | Tests, linters, type checks pass | Verified |
| 2 | Real data fetched for every symbol and benchmark | **Verified on GitHub Actions**: 67 of 67 symbols fetched, 0 failed, about 5 years each. `^CNXMEDIA` returned only 1 row, so it is unusable (see limitations). |
| 3 | Backend and frontend run; pages show real data | Verified in the build environment using that real database (copied from the `market-data` branch). Not yet run on your own machine. |
| 4 to 6 | README, STATUS, small commits | Done |

## Verified by running

- Backend: 138 tests pass; `ruff`, `ruff format --check`, `mypy --strict` clean. New tests cover
  position sizing (hand-worked), the trade simulator (hand-built price paths: next-open fills,
  stops, gaps, targets, time and signal exits, costs), statistics and resampling, scoring,
  regime, suggestions, strategy rules, no look-ahead, and the new API routes end to end.
- Frontend: 10 tests, `eslint`, `tsc --noEmit`, production build clean.
- Real data: the `Fetch market data` workflow ran on GitHub and fetched all 67 symbols.
- All screens opened in headless Chrome from a static build fed with the real data.
- The snapshot export (`python -m app.export`) ran on the real database.

## Written but not run or not checked

- The hosted page itself could not be opened from the build environment. The identical build
  was checked locally, but saving positions through the hosted page's database is unverified.
- `docker compose up`: no Docker daemon was available.
- The app has not been run on your machine.
- The live "Refresh data now" button against Yahoo (Yahoo is blocked in the build environment;
  the same ingestion code ran successfully on GitHub Actions).

## Deviations from INSTRUCTIONS.md to know about

- **Several phases at once**, at your request. Each part is a first version, not a finished phase.
- **Arithmetic in the page for positions.** Positions live with the viewer (hosted page or
  browser), so quantity x price, unrealised result, sessions held and hedge value are computed
  in `frontend/src/positionMath.ts` (tested). Everything else is computed by the backend.
- **A `market-data` branch** holds the fetched SQLite file (public price candles and the
  simulated PAPER account; no real positions, no secrets). The repository is public, so the
  paper account is public too. The scheduled publishing job keeps its database there between runs,
  so do not delete it. `data/` and `*.db` stay gitignored on code branches.
- **Example portfolio sizes** (10,000 USD and 500,000 INR) in `config/risk.yaml` drive the
  position-size illustrations. Replace them with your own.

## Known limitations

- Found by the review council and confirmed in the code (2026-12-15): with the 4-position
  limit a slot counts as free from the open of the day its trade exits, even when that trade
  exits later the same day (`stats.apply_position_cap`); competing signals are taken in
  alphabetical order, which can decide results when comparing settings; nothing computes
  daily marked-to-market portfolio returns or a Sharpe ratio; drawdown is on equity
  compounded trade by trade.
- Everything on the Risk and Strategies screens is a **BACKTEST** on past data. It does not
  predict results.
- **Survivorship bias**: the lists are today's large companies, which flatters past results.
- The score weights are the spec's untested starting values. Nothing was fitted, so there is
  no out-of-sample period; first-half and second-half results are shown instead.
- Probabilities come from resampling past trades and assume independence; real losses cluster.
- **No earnings dates or news.** Event risk inside the holding window is not checked, in
  suggestions or in backtests. The screens say so.
- Costs and slippage are estimates in `config/risk.yaml`.
- Per-trade statistics count every signal. "Return with limits" allows at most 4 positions at
  once and takes competing signals in date then alphabetical order.
- The per-stock size shown does not know your other holdings, so the sector and open-risk
  limits are applied as if the portfolio were empty.
- The 20-stock lists are a hand-picked selection of large companies, not a live ranking.
- Sector alignment: `^CNXMEDIA` (Communication Services, India) returned 1 row, so that
  component is unavailable for Bharti Airtel and its score uses the remaining weights.
- Indian sessions use the BSE calendar for NSE symbols; calendar mismatches appear as
  data-quality warnings. The library's Indian holiday data ends 2026-12-31.
- The claude.ai hosted snapshot does not update by itself; the GitHub Pages site does.
- **Indian calendar data ends 2026-12-31** in the installed `exchange_calendars`. The
  workflow installs the newest release on every run, so it recovers once the library
  publishes 2027 data; until then, Indian freshness and market status are unreliable from
  1 Jan 2027.
- Right after the Indian close, Yahoo's daily candle for that session can arrive with no
  close. It is rejected as a data-quality issue and those stocks show as stale until Yahoo
  fills it in on a later run; the latest price still shows.
- Updates depend on the chain of runs: if a run cannot start (GitHub outage), the backup
  cron restarts it when GitHub gets to it. GitHub turns cron schedules off in a public
  repository after 60 days with no activity (re-enable from the Actions tab). Each run on
  GitHub's servers takes a few minutes, so updates land about every 15 to 20 minutes. The
  header warns when updates are late.
- Latest prices are delayed (Yahoo: about 15 minutes for many exchanges) and come from one
  source; there is no second source to cross-check them.
- On the GitHub Pages site, positions are kept per browser, not across devices.
- Suggestions use daily candles only and are rule outputs, not advice.
- yfinance is unofficial, delayed and can break without notice.
- `close` is split-adjusted by the provider; true unadjusted prices are not stored separately.

## Not built

Alerts, portfolio-level risk across your real holdings,
correlation and concentration analysis, earnings and news, Settings screen, FX reporting,
a second price source for cross-checking, tuning or validating the score weights.

## Next steps (only when asked)

000. Risk desk: merge PR #9, then watch the first alerts and the phone push. Re-check the
     strategy lab's desk verdict on its next run (its earlier facts had the split bug).
     Decide on the risk desk's suggestion to park idle cash in a Nifty 50 index fund
     (needs a tradable ETF such as NIFTYBEES.NS added to the fetch list).

00. Paper trading: merge PR #6. Optionally keep the `OPENROUTER_API_KEY` secret (the paper
    page's AI review shares the key's 50 free requests a day with the lab and councils). Watch
    the first weeks. The backtest above says the rules lose money in a flat market while forced
    75%+ invested: decide whether to keep the 25% cash limit, and test any change on
    walk-forward data, not on this year.

0. Strategy lab (PR #5, merged): confirm the first scheduled run and the judge's verdict on
   the `research` branch. Review council: before the score weights are tuned, build
   the measurement pieces the council's verdict lists (daily portfolio returns, block
   bootstrap, score-based tie-breaks, ranking report) and fix the same-day slot timing.
1. One-time setup (README): make the repository public, set Pages to GitHub Actions, merge
   `data` into `main`. Then confirm the site deploys and updates during a session.
2. Optional: add free Finnhub / Twelve Data keys as GitHub secrets to cross-check US prices.
3. Enter your real portfolio sizes in `config/risk.yaml`.
4. Add earnings dates (needs a data source decision) so event risk can be checked.
5. Alerts (Phase 3).
