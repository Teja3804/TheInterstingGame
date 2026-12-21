# The futures plan (PAPER)

Asked for by the owner on 21 Dec 2026: aim for 4% a month on ₹50 lakh (₹2 lakh), use only
₹10 lakh, buy or short stock futures in 2 to 4 stocks, keep the rest as backup for losses.
Everything is simulated: no broker, no real orders. Settings: `config/futures.yaml`
(`enabled: false` brings the share account back exactly as it was left).

**A change to the project's rules.** INSTRUCTIONS.md rule A1 says "no leverage". Futures margin is
leverage on the ₹10 lakh, so the owner's request changes that rule for this paper account only.
Total contract value is capped at ₹50 lakh, so the account as a whole is never leveraged. Rule A1's
bans on live trading, broker APIs, options, averaging down and automatic rotation are unchanged.

## How it trades (`app/core/futures.py`, the same code for backtest and paper)

- Signals at the daily close, orders at the next open, stops and targets on the day's range
  (a stop counts first; a gap through a stop fills at the open).
- Real NSE contract sizes, Zerodha margin rates and charges, 0.05% estimated slippage each way,
  8.5% a year futures premium (paid by longs, earned by shorts; measured on 21 Dec 2026).
- The contract always expires after the trade's time limit, so nothing is rolled.
- Up to 4 positions, at most 2 long and 2 short, at most 2 in a sector, ₹10 lakh margin.
- Down ₹2 lakh in a calendar month: close everything until next month. Down ₹5 lakh in total:
  stop until the owner decides.
- On opening, trades the strategies already had open with at least half their time left are joined.

## What it trades now (on trial, NOT proven)

125 setups were tried by hand on 21 Dec 2026 (11 long/short families, `app/core/
futures_strategies.py`). None came near 4% a month. The two kept were profitable in development,
validation and the last six months: **big move on heavy volume** (hold 5 sessions) and **gap to
sector peers** (hold 10). Together (BACKTEST, Dec 2007 to 21 Dec 2026): +0.34% a month (about
₹17,000), goal reached in 12% of months, 52% of months positive, worst month −8.6%, worst fall 30%,
t = 1.5. They were chosen after seeing all of that, so only new sessions test them.

## The AI lab under this plan (`app/lab/futures_lab.py`)

Same daily run and judge, new ledger in `research/futures/`. Free models propose long/short ideas
inside the menu, the code trades each alone by the account's rules, the models argue, then a gate
in code decides: at least 100 trades, average month minus z standard errors above zero (z rises
with every test; the 125 hand tests count), profit in validation, most years positive, not a copy,
and profit in the period from 16 Jun 2026 that no model is shown. Approved ideas are served before
the trial plays.

## Known limits

- Prices are the shares' own delayed prices plus an estimated premium; free futures prices are not
  available. Margins and lot sizes are as of 21 Dec 2026 and must be refreshed.
- Backtests use today's contract values at every date and do not reinvest profits. Today's large
  companies flatter longs and hurt shorts.
- The Stocks page still shows long-only suggestions from the old scoring model.
- The 2027 holiday list in `config/watchlists.yaml` is tentative until NSE publishes its circular.
