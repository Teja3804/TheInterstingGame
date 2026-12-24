# The futures plan (PAPER)

Asked for by the owner on 21 Dec 2026: aim for 4% a month on ₹50 lakh (₹2 lakh), use only
₹10 lakh, buy or short stock futures, keep the rest as backup for losses.
Everything is simulated: no broker, no real orders. Settings: `config/futures.yaml`
(`enabled: false` brings the share account back exactly as it was left).

**A change to the project's rules.** INSTRUCTIONS.md rule A1 says "no leverage". Futures margin is
leverage on the ₹10 lakh, so the owner's request changes that rule for this paper account only.
Since the limit was raised to ₹15 lakh (below), contracts can be worth up to 1.5 times the account. Rule A1's
bans on live trading, broker APIs, options, averaging down and automatic rotation are unchanged.

**Limits widened by the owner, 21 Dec 2026:** any Nifty 100, Bank Nifty or well-known midcap stock,
as many positions as fit. The money limits stay: ₹10 lakh margin, ₹50 lakh of contracts, ₹2 lakh loss
a month, ₹5 lakh in total. Up to 8 stocks (4 long, 4 short); contract sizes make it 6 or 7 on average (about
₹40 lakh of contracts). A stock whose single contract needs more than about ₹1.56 lakh of margin is
skipped, so some evenings fill fewer places or lean to one side.

**Limit raised by the owner, 24 Dec 2026: ₹15 lakh of margin instead of ₹10 lakh.** The account already
used ₹9.8 lakh of margin for about ₹46 lakh of contracts, so the old ₹50 lakh cap on contracts would
have made the higher margin limit nearly useless (BACKTEST +0.1 points a month). The cap is now
₹75 lakh, **1.5 times the account**, and up to 12 stocks (6 long, 6 short, 4 a sector) at the same size
each. More stocks did better than bigger trades (+2.66% a month against +2.03%). The loss limits did
not move: ₹2 lakh a month (reached in 21% of past months, 18% before) and ₹5 lakh in total (reached
within a year of starting in 13% of cases, as before).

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

## The exit department (Exit analysis page, since 24 Dec 2026)

Asked for by the owner: follow what we sell, compare it with what replaced it, find out whether we
leave at the right time, let the models fight over it, and let new trades use the answer.

- **Following** (`core/exit_review.py`, `services/exit_review.py`): every closed trade keeps its price path
  for 60 sessions, splits undone, chained into the next contract when its own expires. An exit is
  judged after 10 sessions; under 1% either way is no difference. No verdict on the account's own
  exits before 30 are judged. A verdict of "too early" raises a HIGH risk alert.
- **Comparing**: a new trade takes the place of the oldest trade closed in the last week, on the same
  side if there is one. It is always compared with that trade, and with an earlier one only if that
  one did better than the trade in between (Reliance, SBI, Tata Motors). Same days, own sizes, INR.
- **Past exits** (`study` in the nightly tests): what happened after about 5,700 exits and 3,900 swaps.
- **The debate** (`lab/exit_lab.py`, in `strategy-lab.yml` after the daily lab, once a trading day): every
  free model on offer (up to 12) uses whatever free requests are left; busy ones are asked again each
  round. They propose exit rules as numbers from a menu
  of 12 settings, the code tests each one in the account's engine, and they argue until the requests
  run out or two rounds bring nothing new. They see statistics only, never stocks, sizes or profits.
- **The gate**: better than the current rule by more than luck (the bar rises with every rule ever
  tried), in 3 of 4 periods, not worse since 2024 or in the unseen months, and no clearly bigger fall.
  An approved rule is used by the account from its next update (`data/futures-exits.json`), and the
  judge can undo it (`python -m app.lab exits-judge`).
- **New trades**: every order carries the stock it replaces and how such swaps did before. A fading
  stock that still ranks in the right half is sold only when its replacement ranks at least 20
  points better (`swap_lead`); this changed nothing in the past test, so it is a safeguard.

What 15 years of exits say (BACKTEST, about 45 exit rules tried by hand before the first debate):

- On average we do not leave too early: 10 sessions later the replacement was 0.58 points ahead of the
  sold stock (t 4.3). Since 2024 it was 0.38 ahead, which is not clear of luck (t 1.8).
- Stocks sold at a profit do go on rising a little (+0.72% in 20 sessions, t 3.0), but keeping winners longer
  made the account worse (−0.4 to −0.8 points a month), because the money did better elsewhere.
- One kind of exit did look early: stocks that drop out of the list of 150 (about 4% of exits) gained
  another 1.7% in 10 sessions. Waiting for them did not improve the account.
- Waiting for confirmation, resting after a loss, wider or trailing stops: no better, or worse.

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
| **Rules since 24 Dec 2026 (₹15 lakh, 12 stocks)**, to 23 Dec 2026 | **+2.75%** (about ₹1,38,000) | 42% | 25% |
| 8 repeats with slightly shaken scores | +2.39% to +2.96% | 40% | 27% |
| Same rules, random stocks (5 tries) | −0.81% | | |
| Before the limit was raised: the account's rules | **+1.78%** (about ₹89,000) | 32% | 29% |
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
