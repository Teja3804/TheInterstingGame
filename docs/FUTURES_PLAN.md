# The futures plan (PAPER)

Asked for by the owner on 21 Dec 2026: aim for 4% a month on ₹50 lakh (₹2 lakh), use only
₹10 lakh, buy or short stock futures, keep the rest as backup for losses.
Everything is simulated: no broker, no real orders. Settings: `config/futures.yaml`
(`enabled: false` brings the share account back exactly as it was left).

**A change to the project's rules.** INSTRUCTIONS.md rule A1 says "no leverage". Futures margin is
leverage on the ₹10 lakh, so the owner's request changes that rule for this paper account only.
Total contract value is capped at ₹50 lakh, so the account as a whole is never leveraged. Rule A1's
bans on live trading, broker APIs, options, averaging down and automatic rotation are unchanged.

**Limits widened by the owner, 21 Dec 2026:** any Nifty 100, Bank Nifty or well-known midcap stock,
as many positions as fit. The money limits stay: ₹10 lakh margin, ₹50 lakh of contracts, ₹2 lakh loss
a month, ₹5 lakh in total. Up to 8 stocks (4 long, 4 short); contract sizes make it 6 or 7 on average (about
₹40 lakh of contracts). A stock whose single contract needs more than about ₹1.56 lakh of margin is
skipped, so some evenings fill fewer places or lean to one side.

## How it trades (`app/core/futures.py`, the same code for backtest and paper)

- Signals after NSE's evening files, orders at the next open, stops and targets on the day's range
  (a stop counts first; a gap through a stop fills at the open).
- **Real NSE futures prices and contract sizes**, Zerodha margin rates, 0.05% estimated slippage each
  way. The futures premium is in the prices.
- **Charges, the owner's rates since 24 Dec 2026:** ₹350 for the first lot of a trade and ₹200 for each
  further one, paid on entry; none on exit. Earlier trades were charged again at these rates. The
  percentage estimate used before came to about ₹396 a trade, entry and exit together; the AI lab
  still uses it so that its older tests stay comparable. BACKTEST effect: none worth naming.
- A contract with at least 10 sessions left is used; a trade closes before its contract expires.
- A trade closes when its rank fades (a long below the best 35%, a short above the worst 35%), at
  its stop (3 times the usual daily range) or after 20 sessions.
- Down ₹2 lakh in a calendar month: close everything until next month. Down ₹5 lakh in total:
  stop until the owner decides.

## What it trades: a nightly ranking of every stock (on trial, NOT proven)

`app/nse.py` (workflow `ranking.yml`) runs each evening after about 18:30 IST:

1. **Data** (`providers/nse.py`): NSE's public files for futures, options, delivery and index futures
   by type of investor, every session since 2008, kept on the `nse-data` branch.
2. **Readings** (`core/nse_panels.py`): 74 per stock and 17 of the market.
3. **Each stock's own strategies** (`core/ranker.py`): about 40,000 rules a stock (one or two
   readings and a holding time); each year follows the 200 that worked best on that stock before.
4. **The model** ranks the 150 most traded stocks from all of it. A year is scored only by models
   trained on earlier years; a stored score is never changed.
5. **The owner's rule**: the 50 most traded names always; others only with moderate or high swings.
   Bid/ask gaps are not in any free data, so the 0.05% limit is not checked; the most-traded cut and
   the slippage charge stand in for it.

**The test is on every company that had futures on the day, including those that later failed**
(462 stocks, among them Satyam, Unitech, RCom, DHFL and Jet). Earlier tests used today's
survivors, which made them look better than they were.

Results, BACKTEST, 2012 to 18 Dec 2026, real futures prices, after charges:

| | Average month | Months at 4% | Worst fall |
|---|---:|---:|---:|
| The account's rules | **+1.78%** (about ₹89,000) | 32% | 29% |
| 8 repeats with slightly shaken scores | +1.43% to +1.92% | 31% | 32% |
| Same rules, random stocks (5 tries) | −0.45% | | |
| Holding Nifty futures | +0.64% | | |

14 of 15 years were positive (2019 lost 5.8%). **Since 2024 it is about +0.8% a month**
(+0.6% to +1.2% over 8 shaken repeats), and that is the fairer guide. In stress tests of the research version (about +1.5% a month): filled at the
day's average price instead of the open, +1.15%; orders a full day late, +0.99%; only the 75 most
traded stocks, +1.09%; prices alone without options, open interest and delivery, +0.79%.
Stocks with bigger swings earned more: the calmest third of stocks made little.

### What was tried and did not help

- Timing the Nifty or Bank Nifty from market conditions: no relation with the next move.
- Oil, the dollar, gold, copper, US shares and interest rates: nothing on top of the rest.
- Trading any one idea alone (moving-average gaps, crosses, seasons, dividends): the edge is about
  the size of the costs. They only pay together.
- Closing on a fixed day instead of when the rank fades: about a third less.
- **Entering or leaving in the middle of the day** (tested 23 Dec 2026 at the owner's request; hourly
  share prices of 240 stocks, 728 sessions from Jan 2024, BACKTEST, before charges). New picks move
  0.09% in our favour by 10:15 and 0.10% by 12:15, so waiting gives that up. Same-day trades: the best
  model made 0.07% a trade by the close, a round trip costs about 0.16%. Mixing the day's moves into
  the ranking at 10:15 only matched entering at the open (0.37% a trade over 5 sessions, both).
  Leaving at the open or later when a rank fades: no difference. Cutting trades that are far down by
  12:15: no reliable gain. Stops do act during the day.

## The AI lab under this plan (`app/lab/futures_lab.py`)

Same daily run and judge, new ledger in `research/futures/`. Free models propose long/short ideas
inside the menu, the code trades each alone by the account's rules, the models argue, then a gate
in code decides: at least 100 trades, average month minus z standard errors above zero (z rises
with every test; 225 hand tests count), profit in validation, most years positive, not a copy,
and profit in the period from 16 Jun 2026 that no model is shown. Approved ideas are served before
the trial plays.

Ideas are tested on share prices of the large companies in the database, with fixed test rules
(`lab.test_account`), so old and new ideas stay comparable. That list has only today's companies.

## Known limits

- About 100 set-ups were compared on this same history, so expect less than the table. Only new
  sessions test it.
- Results were much better before 2019 than since. Judge it on the recent years.
- Typical past falls are far bigger than the ₹5 lakh total loss limit, so expect that limit to be
  reached in some years even if the strategy works.
- Backtests use today's contract values at every date and do not reinvest profits. Margin rates are
  as of 21 Dec 2026 and must be refreshed; a stock without a rate is never traded.
- Intraday, open trades are shown with the share's delayed price; the evening file settles them.
- If NSE's files are late, the account waits and says so.
- The 2027 holiday list in `config/watchlists.yaml` is tentative until NSE publishes its circular.
