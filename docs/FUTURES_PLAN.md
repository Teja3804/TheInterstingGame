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

149 stocks (every large company in the data with futures), two strategies:

1. **Season, volatility and averages together** (`app/core/learned.py`). The owner asked for
   strategies that change with volatility and season. A gradient-boosted tree model reads about 35
   conditions per stock each evening: how the stock did at this time of year in earlier years, how
   unpredictable it is, distance from its 5, 50 and 200-day averages, the 5/10-day gap and fresh
   crosses, dividends just paid or expected, sector peers, trend, volume; and the market's own
   volatility and trend. It ranks stocks on expected return over 5, 10 and 20 sessions. The account
   buys the best two; it shorts the worst two only while the Nifty is below its 100-day average.
   Stop 3 ATR, closes after 10 sessions.
2. **Big move on heavy volume**: fills places left over, both directions, closes after 5 sessions.

The sector-gap strategy was dropped on 21 Dec 2026: on the wider list it lost money.

**No looking ahead.** The scores of a year come from models trained only on data that ended before
that year. A stored score is never changed later (`futures_model` table). Tests check both.

Results, BACKTEST, 2012 to 21 Dec 2026, real lots, margin and charges:

| | Average month | Months at 4% | Worst fall |
|---|---:|---:|---:|
| Both strategies (what the account does) | +0.96% (about ₹48,000) | 22% | 26% |
| The model alone | +0.93% | 18% | 21% |
| Big move alone | +0.08% | 16% | 66% |
| Same rules, random stocks (5 tries) | −0.15% | | |
| The earlier book on the 20 stocks (from 2012) | +0.14% | 11% | 44% |
| The Nifty itself, fully invested | +1.06% | | 38% |

How to read it:
- The picking adds about 1.1 points a month over random picks under the same rules. Random picks
  come from the same list, so today's-large-companies bias does not explain that gap.
- It has **not** beaten simply holding the Nifty with the whole ₹50 lakh; it earns about the same
  with ₹10 lakh of margin. It is far below the 4% goal.
- Nearly all of the model's profit is from buying. Shorts roughly break even.
- About 45 account settings were compared on this same history, so expect less than the table.
- A fall of 21% to 26% of the account is far more than the ₹5 lakh total loss limit. In about 1
  in 7 twelve-month stretches the limit would have been reached and trading stopped.

### Each idea on its own (BACKTEST, market-relative, before charges, 100 stocks, 19 years)

| Idea | Found |
|---|---|
| 5% or more below the 5-day average | +0.26% over 5 days; unpredictable stocks +0.45% |
| 5% or more above it | −0.28% over 5 days, but the reverse since 2017 |
| 5 and 10-day averages more than 5% apart | nothing reliable |
| 5-day just fell below the 10-day after 10+ days above | +0.15% over 5 days: it tends to recover |
| Very calm market | the steadiest stocks lag by 0.55% over 20 days; 3-month winners do slightly better |
| Jumpy market | 3-month winners +0.60% over 10 days, unpredictable stocks +1.28% over 20 days |
| Dividends | +0.27% in the 10 days before; −0.43% in the 5 days after a large one since 2017 |
| Havells | beats the market in March (58% of years) and August (68%), lags in October (32%) |

A round trip costs about 0.15% to 0.2%, so most of these lose money when traded alone. They only
paid when combined.

## The AI lab under this plan (`app/lab/futures_lab.py`)

Same daily run and judge, new ledger in `research/futures/`. Free models propose long/short ideas
inside the menu, the code trades each alone by the account's rules, the models argue, then a gate
in code decides: at least 100 trades, average month minus z standard errors above zero (z rises
with every test; 225 hand tests count), profit in validation, most years positive, not a copy,
and profit in the period from 16 Jun 2026 that no model is shown. Approved ideas are served before
the trial plays.

Since 21 Dec 2026 ideas are tested on the 149 stocks, and the menu has the owner's ideas as families
(`average_gap`, `average_cross`, `season`, `unpredictable`), each limited to calm, jumpy, rising or
falling markets if wanted. Each lab day stores its stock list, so older days re-check on their own.

## Known limits

- Real ex-dividend dates are not known in advance in the free data; last year's date is used.

- Prices are the shares' own delayed prices plus an estimated premium; free futures prices are not
  available. Margins and lot sizes are as of 21 Dec 2026 and must be refreshed.
- Backtests use today's contract values at every date and do not reinvest profits. Today's large
  companies flatter longs and hurt shorts.
- The Stocks page still shows long-only suggestions from the old scoring model.
- The 2027 holiday list in `config/watchlists.yaml` is tentative until NSE publishes its circular.
