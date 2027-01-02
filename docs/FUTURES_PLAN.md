# The futures plan (PAPER)

Asked for by the owner on 21 Dec 2026: aim for 4% a month on ₹50 lakh (₹2 lakh), use only
₹10 lakh, buy or short stock futures, keep the rest as backup for losses.
Everything is simulated: no broker, no real orders. Settings: `config/futures.yaml`
(`enabled: false` brings the share account back exactly as it was left).

**A change to the project's rules.** INSTRUCTIONS.md rule A1 says "no leverage". Futures margin is
leverage on the ₹10 lakh, so the owner's request changes that rule for this paper account only.
Since the limits were raised (below), contracts can be worth up to twice the account. Rule A1's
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

**Raised again by the owner, 25 Dec 2026, for both accounts: ₹20 lakh of margin, ₹1 crore of contracts (twice the
account), up to 16 stocks (8 long, 8 short, 4 a sector) at the same size each.** Tests behind it: "More margin,
uneven sides, option hedges" below. The owner accepts a fall of ₹12 lakh; the critical alert is set there. That is
about the usual worst fall of the tests, not the worst possible: the worst of 24 repeats fell ₹15.5 lakh. The
monthly ₹2 lakh stop stays; it is reached in about 19% of months instead of 12%. The same rules with the old limits
keep running in the race on the Strategies page, to show on new days whether the raise pays.

## How it trades (`app/core/futures.py`, the same code for backtest and paper)

- Signals after NSE's evening files, orders at the next open, stops and targets on the day's range
  (a stop counts first; a gap through a stop fills at the open).
- **Real NSE futures prices and contract sizes.** The past test uses the contract size of that day
  (worked out from NSE's traded value and contracts, `core/futures_contracts.py`) and NSE Clearing's own
  margin of that week (since 31 Dec 2026; an estimate before). The paper account uses the higher of Zerodha's list and NSE's rate of the evening.
- **Slippage depends on the contract**: 0.03% plus more when the order is large against the day's
  trading or the stock swings a lot. It is an estimate, not a measured bid/ask gap.
- **No trade in the contract that day: no fill.** The order waits. A stock without any price for 3
  sessions is closed at its last price.
- **Charges, the owner's rates since 24 Dec 2026:** ₹350 for the first lot of a trade and ₹200 for each
  further one, paid on entry; none on exit. Earlier trades were charged again at these rates. The
  percentage estimate used before came to about ₹396 a trade, entry and exit together; the AI lab
  still uses it so that its older tests stay comparable. BACKTEST effect: none worth naming.
- The nearest contract with at least 9 days left is used, because it is the most traded one. A trade
  closes when 2 sessions are left before expiry.
- A new trade is chosen by its score less the estimated cost of trading that contract.
- A trade closes when its rank fades (a long below the best 35%, a short above the worst 35%), at
  its stop (3 times the usual daily range) or after 20 sessions.
- Down ₹2 lakh in a calendar month: close everything until next month. Checked at the
  close, acts at the next open, so the final loss can be larger than the limit.
- **No stop on the total loss** (the owner's decision, 24 Dec 2026; it was ₹5 lakh). A fall of ₹12 lakh
  from the highest value raises a CRITICAL alert and trading goes on.
- When a rule changes after the close, the evening's ranking is made again and the waiting orders are
  decided again before the open. Open trades are not touched.

## An outside review, claim by claim (31 Dec 2026)

Another model reran the four futures accounts from the stored scores (same results) and raised about 45 points. Each was checked
against the code and the data. All numbers BACKTEST.

**Right, and fixed**

- *Future data in WRT other*: the cleaning of foreign prices looked at the next day to tell a bad print from a real move. 13 readings on 6 days,
  most of them on 12 March 2020. Now a bad print is left out only once the next price has shown it. Retrained: no change beyond luck (+2.21% to +2.33%
  a month, 8 repeats each).
- *Future data in results & deals*: a filing that came a day or two after the meeting moved the reaction day backwards in time. Now only what was
  filed by each evening counts; a test rebuilds every evening from scratch and compares.
- *Estimated margins*: NSE Clearing still publishes its real margin files since 2011. One a week is now stored (`services/margins.py`, tables
  `margin_*.parquet`), 98% of ranked stock-days are covered, and each session adds its own. The estimate was too **high**: 25% to 26% in 2012 to 2015
  against 16% to 18% in reality; only 2020 to 2022 come close. The accounts use the higher of NSE's rate of the evening and the list on file.
  Not in the files: the extra 15 points NSE asks at times for about a tenth of the stocks. Put on a random tenth since 2020: −0.06 points a month.
- *Waiting orders and splits, contract sizes at a split, price impact of several contracts, 196 past companies without a sector*: fixed. Together
  −0.1 points a month on the first account.
- *Option accounts*: margin is checked again at the open, worked out again every evening, and the weakest trades are bought back if the account cannot
  carry it. Filling the margin to the brim would have meant about 170 such calls in 15 years; with 10% kept free 6 or 7. Nothing is bought back that
  nobody sold that day; at expiry the option is settled at what it is in the money; shocks let volatility jump as on the worst tenth of such days.
- *Option test not repeatable*: the strike history is on branch `nse-options`; `python -m app.option_test` or the workflow "Past test of the option
  accounts" makes the page's numbers again and stores every trade. (Its past prices still had a gap: "The second look".)
- *Exit verdict*: one replacement that did ₹1 better could turn "too early" into "worth it". It now needs replacements for 70% of the judged exits, at
  least 30, ahead beyond luck. Forced exits are no longer mixed (contract end, monthly limit, left trading), swaps are split by timing and side, and
  "all sold against all bought, per morning" needs no guess about who replaced whom.
- *No view of all accounts*: the Risk desk page shows them as one. On 31 Dec, 58 open trades were 22 different bets.
- *Calendar test* broke with a library update that knows 2027; its holidays equal our list.

**Checked and not confirmed**

- *The monthly stop makes falls worse* (one run: 28% with, 19% without). With 8 repeats the worst fall is larger without it: 26.9% against 24.4%, and 30.9%
  against 26.4% for WRT other; the worst month −14% against −8%. The average gains 0.1 points. It stays.
- *Late replacements bring nothing*: with repeats +0.37 points after 10 sessions (t 2.6), same-morning ones +0.46 (t 3.8).
- *Random stocks are an unfair comparison*: random stocks of the same volatility fifth and trading third lose 1.1% a month. The ranking's lead is about
  3 points either way.
- *Margins 25% higher*: with the real ones raised by 25%, +1.71% / +2.21%.
- *The live account picks from other stocks than the test*: wrongly answered here at first; it was right (see "The second look"). Leaving
  out companies that have since left futures (his 1.52%) is a bias of its own.
- *Flat charges*: his own run shows no difference.

**Right, and only time can settle it**: hundreds of choices were made on the same years, and nobody knows what an order at the open really gets. When whole
years are drawn again at random the first account averages between +1.3% and +2.8% a month; that does not include the choice of rules.

**Results with everything fixed** (2012 to 31 Dec 2026, 8 repeats): +1.94% / +2.57% / +2.22% / +2.61% a month (Paper trading, WRT other, both with results &
deals; before: +2.02% / +2.35% / +2.15% / +2.41%), worst fall 28.6% / 27.3% / 28.1% / 25.6% (before 21% to 26%): real margins were lower, so the test holds
more at once. That is ₹13 to ₹14 lakh, above the ₹12 lakh the owner accepts.

Option accounts, with real margins, 10% kept free, margin calls and the new exits (8 repeats, run on GitHub): +₹64,500 / +₹70,100 / +₹64,100 /
+₹69,800 a month, since 2024 +₹56,800 / +₹68,900 / +₹58,100 / +₹71,000, worst fall ₹8.6 / ₹9.5 / ₹9.6 / ₹9.6 lakh, 66% won, 5 to 9 margin calls. Replaced by the numbers in "The second look" below.

### The second look (1 Jan 2027)

The same model checked the fixes, ran the option test itself (same numbers) and found more. Each point checked again:

- *Invented option prices in the past test*: right, and the answer above was wrong for the past test. A strike the stock had moved more than
  15.5% away from was not stored, and the test filled in a price worked out from that day's close: 820 of 46,140 past fills, nearly all
  buy-backs. The live accounts never did this. NSE's real prices of 1.9 million such options were added (`far_<year>.parquet`, branch
  `nse-options`; the overlap with what was stored agrees to the last digit). Without a real trade there is now no fill.
  Results on GitHub (BACKTEST, 8 repeats; before in brackets): +₹61,200 (64,500) / +₹65,300 (70,100) / +₹62,100 (64,100) / +₹66,400 (69,800) a
  month, since 2024 +₹54,800 / +₹65,500 / +₹57,100 / +₹73,200, worst fall ₹9.4 (8.6) / ₹10.3 (9.5) / ₹10.0 (9.6) / ₹10.8 (9.6) lakh, worst month −₹4.3 to −₹5.6 lakh. On 15
  to 21 evenings in 15 years an account needed more margin than it had, at worst about ₹7 lakh more. All 45,763 fills of the main runs equal
  the first trade in NSE's files. Its own estimate (worst falls ₹11 to ₹13 lakh) refused every one of those fills; most had a real price.
- *The accounts could not trade newer stocks*: right. 29 stocks with liquid futures were missing from the broker's margin list of 21 Dec, so
  they were ranked but never traded; 13 of 15 evenings would have had another list (IDEA on 31 Dec in all four rankings). They are now traded at
  NSE's own margin of the evening. The past test always included such stocks, so it does not change.
- *Settlement at expiry* used the future's last price; NSE uses the share's. *An expiry moved by a holiday* (Tata Steel, June 2023) was not
  followed. Both fixed, for the live accounts too.
- *The tenth kept free* is now also checked at the open: same profit, a quarter fewer evenings short of margin. Those evenings are now
  counted beside the margin calls.
- *The higher exposure margin* started on 21 January 2019 (circular CMPT39766), not in July 2018. Four *meetings* in NSE's list are dated years before their own
  notice: left out. Neither moves the results.
- *Waiting orders* are now part of the combined view on the Risk desk page.
- Left as it is: a foreign market that joins later has no reading before that, so nothing leaks; one margin file a week for the past; the older
  parts of the option margin formula stay an estimate; the exit verdict. Rules chosen on the same years they are tested on: only new days help.
- It now agrees with the monthly stop (16 of 16 pairs) and with the late replacements.

## The exit department (Exit analysis page, since 24 Dec 2026)

Asked for by the owner: follow what we sell, compare it with what replaced it, find out whether we
leave at the right time, let the models fight over it, and let new trades use the answer.

- **Following** (`core/exit_review.py`, `services/exit_review.py`): every closed trade keeps its price path
  for 60 sessions, splits undone, chained into the next contract when its own expires. An exit is
  judged after 10 sessions; a move under a quarter of what the stock usually does in that time (at least
  1%) is no difference. No verdict on the account's own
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

- On average we do not leave too early: 10 sessions later the replacement was 0.43 points ahead of the
  sold stock (t 4.6); since 2024, 0.32 ahead (t 2.2). (Study corrected on 25 Dec 2026.)
- Stocks sold at a profit do go on rising a little (+0.47% in 20 sessions, t 2.3), but keeping winners longer
  made the account worse (−0.4 to −0.8 points a month), because the money did better elsewhere.
- After a stop the replacement did no better than the stopped stock (−0.22 points, t −0.6): no pattern.
- A trade was 4.3% ahead at best and 3.5% behind at worst on average, and closed 0.6% ahead. Rules that
  protect that best profit (trailing exits, targets) made the account no better.
- Waiting for confirmation, resting after a loss, wider or trailing stops: no better, or worse.

## More margin, uneven sides, option hedges (tested 25 Dec 2026; ₹20 lakh and 16 places chosen)

All BACKTEST since 2012 on ₹50 lakh, charges and estimated slippage in, with the ₹2 lakh monthly stop.

**Margin** (12 repeats for 15 and 20 lakh, 6 for the rest; first account / WRT other):

| Margin, contracts, places | Average month | Worst fall |
|---|---:|---:|
| ₹10 lakh, ₹50 lakh, 8 | +1.26% / +1.42% | 14% / 15% |
| ₹15 lakh, ₹75 lakh, 12 (until 25 Dec) | +1.72% / +2.05% | 18% / 19% |
| **₹20 lakh, ₹1 crore, 16 (live)** | +2.07% / +2.38% | 25% / 23% |
| ₹20 lakh, ₹1 crore, 12 bigger trades | +2.05% / +2.25% | 30% / 24% |
| ₹30 lakh, ₹1.5 crore, 12 bigger trades | +2.96% / +3.27% | 36% / 39%, one run 64% |

₹20 lakh with 16 places beats 15 by +0.35 / +0.32 points (t 3.0 / 2.7), in all three five-year periods. Profit
per rupee of fall is no better: it is more borrowing, not better trading. More places beat bigger trades.

**Sides**: at most 6 and 6 is a ceiling, not a duty (usually 5 and 5). At most 9 on one side: +0.09 / −0.05 points
and falls of 21% / 20% instead of 17% / 19%. No side limit: +0.11 / −0.09, falls 23% / 20%. With 20 lakh too, 8 and 8
beat 10 or 13 on one side for the first account and matched them for the second. The balance is the hedge: on
the 13 days the Nifty fell more than 4%, the accounts made +1.6% / +1.3% on average. Even sides stay.

**Options**: 23,838 past trades with NSE's own prices, volumes and open interest of every strike near the price,
same expiry as the future, only strikes with 50 or more contracts the evening before (about 60% of the trades,
95% since 2024; the rest stay unhedged), prices held inside the range really traded that day. The cost of a fill comes from how far calls and puts of one strike stray from the
future (4 to 25 hundredths of a percent of the share price, by volume). No free source has past bid/ask quotes.

| On every trade (4 repeats, simplified monthly stop) | Average month | Worst fall | Margin of a trade |
|---|---:|---:|---:|
| Futures only | +1.75% / +1.98% | 21% / 20% | 23% |
| Sell a call (put for shorts) 5% away | +1.48% / +1.63% | 18% / 18% | 26% |
| the same, 8% away | +1.52% / +1.69% | 19% / 18% | 27% |
| Buy a put (call for shorts) 5% away | +0.87% / +1.05% | 26% / 25% | 12% |
| the same, sized up to use the same margin | +1.09% / +1.26% | 38% / 37% | |
| Both (collar, 5%) | +0.82% / +1.01% | 23% / 19% | 12% |
| At-the-money option instead of the future | +0.82% / +0.99% | 26% / 22% | 6% |

- Selling an option raises the margin; only buying one lowers it (NSE's 16 price cases plus 3.5%).
- Even with free fills, selling 8% away only equals futures alone, and protection still loses.
- Only when options are cheap, dear, very liquid, close to expiry, or only for longs or shorts: nothing beats
  futures alone by more than 0.05% a trade over all years, which is noise among about 100 such cuts.

## Other times of the day (tested 25 Dec 2026: nothing changed)

Asked for by the owner: later entries, later exits, every mix of the two, checks at 10:00 and 14:00 with or
without the overnight one. BACKTEST with the live limits, both accounts. Inside the day the futures price is the
share's price times that day's futures/share ratio: minute prices of about 100 of the stocks 2017 to 2020 (public GitHub
copy of a Kaggle set; the first year is not counted), hourly prices of 240 stocks 2024 to 2026 (Yahoo). At 9:15 the real futures price is used.
There is no free set here for 2021 to 2023. Change in points a month against now (first account / WRT other):

| What | 2018 to 2020 | 2024 to 2026 |
|---|---:|---:|
| Now: overnight ranking, exit and enter at 9:15 | +1.27% / +1.12% | +2.43% / +2.86% |
| Exit and enter at 9:30 | −0.49 / −0.32 | see below |
| Exit and enter at 10:00 (10:15 in 2024 to 2026) | −0.42 / +0.03 | −0.48 / −0.87 |
| Exit at 9:15, enter at 10:15 | −0.21 / −0.11 | −0.39 / −0.74 |
| Exit at 10:15, enter at 9:15 | −0.56 / −0.35 | +0.02 / −0.60 |
| Only one check, at 10:15, with the day's moves | −0.84 / −0.26 | −0.77 / −0.74 |
| Only one check, at 14:15, with the day's moves | −1.61 / −1.10 | −1.39 / −1.15 |
| Overnight plus re-ranking at 10:15 and 14:15 | −0.88 / −0.80 | −0.22 / −0.50 |

- The first minutes are wild (a normal minute swings 0.72% at 9:15, 0.19% at 9:30, 0.11% at midday), but as
  often for us as against us. After an entry's 9:15 the stock runs our way without
  us: 0.14% to 0.16% by 10:15 and 0.24% by 14:15 (2024 to 2026).
- Exits do not care: on real futures since 2012, leaving at that day's close instead of its open costs 0.00% and
  0.03%, entering at the close costs 0.20% and 0.24%.
- If a 9:15 fill really cost 0.05% more than assumed, the accounts would make 0.6 to 0.7 points a month less.
- Ideas from three free models: wait only when a stock gaps at the open, cut trades that lose one daily range in
  the day, refill free places at the checks. First look +0.03 to +0.26; on 8 fresh repeats −0.01 to +0.16, t at most 1.8
  among about 30 ideas. Noise.
- Stocks that open against us tend to come back the same day (since 2012, every period), but later profits even
  it out, and part of it is only the first futures price being off.

**9:20 and 9:30 up to 2026** (added the same night with two more public GitHub sets: minute prices of all stocks from
Nov 2024 to Sep 2026, continued with Yahoo's 5-minute prices, and of 33 large stocks from 2015 to Oct 2026).
BACKTEST, 8 repeats, change in points a month against 9:15 for both (first account / WRT other):

| | 2018 to 2020, about 100 stocks | 2021 to Nov 2024, 33 stocks | Nov 2024 to Dec 2026, all | Joined | t |
|---|---:|---:|---:|---:|---:|
| Exit and enter 9:20 | −0.08 / −0.01 | −0.41 / −0.49 | −0.50 / −0.70 | −0.32 / −0.38 | 3.0 / 3.4 |
| Exit and enter 9:30 | −0.40 / −0.36 | −0.54 / −0.68 | −0.58 / −0.76 | −0.50 / −0.59 | 3.9 / 5.3 |
| Exit 9:15, enter 9:20 | +0.02 / +0.11 | −0.22 / −0.23 | −0.25 / −0.15 | −0.14 / −0.10 | 1.7 / 1.1 |
| Exit 9:15, enter 9:30 | −0.19 / −0.18 | −0.24 / −0.38 | −0.34 / −0.40 | −0.25 / −0.32 | 2.2 / 3.4 |
| Exit 9:30, enter 9:15 | −0.47 / −0.35 | 0.00 / −0.03 | −0.19 / −0.79 | −0.20 / −0.31 | 1.4 / 2.3 |

About 0.16 of each gap for later fills comes from estimating futures prices from share prices, not from the time. 9:30 would
win only if a real 9:15 fill were about 0.02% to 0.04% worse than a real 9:30 fill, and 9:20 if about 0.01% to 0.03%.

**Ranking at 14:45, exit and enter at that day's close** (asked for on 28 Dec 2026, not adopted). The model was trained again
for this timing: today's prices so far, NSE's evening files a day old (today's are not out yet), foreign markets as known by
then. BACKTEST, 180 months, 8 repeats, first account / WRT other:

| | Now: evening ranking, 9:15 | 14:45 ranking, at the close |
|---|---:|---:|
| Average month since 2012 | +1.99% / +2.28% | +1.14% / +1.17% (t of the gap 4.2 / 5.4) |
| Average month since 2024 | +2.20% / +2.57% | +1.23% / +1.46% |
| Swing of a month (standard deviation) | 5.1 / 5.3 | 4.7 / 4.9 |
| Months down 4% or more | 19% / 17% | 25% / 24% |
| Worst fall | 23.8% / 23.4% | 26.1% / 32.0% |
| Trades won | 54.1% / 54.7% | 51.9% / 52.3% |

- Since 2012 the closing price stands in for the 14:45 price. With real 14:45 prices (2017 to 2020 and Dec 2024 to Dec 2026)
  the gap is the same size: −0.65 to −0.75 points a month.
- The night between close and open earns the picks nothing (−0.04% to 0.00% a trade); the next day from the open earns +0.15% to
  +0.19%. Even with the full evening files at 14:45, which is impossible, the first account made +1.69%.
- Last evening's ranking traded a day later at the close: +0.64% / +0.79%.

## Nifty options (tested 1 Jan 2027, PAPER account since 2 Jan 2027: page "Options")

Asked for by the owner: stop the stock options, sell Nifty or Bank Nifty options instead, with a formula that says when to sell what, when to
shift strikes, and whether to hold overnight. ₹50 lakh, ₹20 to ₹30 lakh of it in use.

**The gauge.** D = (straddle / 0.798 / Nifty)² / variance expected until expiry. The straddle is the at-the-money call plus put; the expected variance comes from a
regression on Nifty's swings of the last 1, 5 and 22 sessions (5-minute moves), its nights and recent falls, learned only from earlier half-years
(`core/nifty_swings.py`). Above 1, options cost more than the usual swings justify.

**The rule** (`core/nifty_options.py`, settings `nifty_options:`). At 15:20 on the last session before the weekly expiry, if D is 1 or more: sell the call 100 points
above and the put 100 points below the at-the-money strike, buy a call and a put 3% away. Out at 9:20 the next morning if D is below 0.8. Both sold strikes
move when Nifty is 150 points from the centre. Out for the day after losing 0.4% of Nifty's value. All closed at 15:20 on expiry day. 15 lots, fewer if the
estimated margin passes ₹30 lakh.

**Past test with the account's own code** (BACKTEST, 17 Nov 2021 to 13 Nov 2026, minute prices, each order one minute after its signal, costs in): +₹52,800 a month, +₹57,900
since 2024, 69% of months up, 74% of 148 trades won, worst month −₹1.3 lakh, worst day −₹1.7 lakh, worst fall ₹2.5 lakh, every year up. Redrawn months: +₹35,000 to
+₹71,100. Twice the estimated gap: +₹48,900. At today's Nifty level the rupees would be about a sixth higher, gains and losses alike. Run it again:
`python -m app.nifty_test` (sources in its first lines).

**Checks on data not used to find it**: Sensex weeklies 2023 to 2026, same rule: +0.22% of the index a month, every year up. Bank Nifty weeklies 2020 to 2024, sold the evening before
and held to settlement, no gauge: up every year (t 3.7 over 265 expiries, the monthly ones since included). The gauge did not help there, so it only skips cheap weeks.

**What it can lose**: a 5% gap overnight costs about ₹5 lakh with the protection, ₹10 lakh without. After strikes have moved, one side's protection is further away.

**Tried and left out** (1 bp = 0.01% of Nifty)

- Selling every day: inside the day -0.1 bp a day, overnight about 0 after costs; worst night -370 bp (7 Apr 2025).
- Shifting every 25 or 50 points: costs eat it (-11.7 and -2.7 bp a day). 100 to 200 points work about equally.
- Calendars (sell this week, buy 3 to 4 weeks away): -2.7 bp a day on other days; +4.2 on the day before expiry against +13.7 for the strangle.
- Nine-strike ladder: +12.3 against +13.7, one and a half times the costs in orders. Tight protection (300 points): takes most of the profit.
- Single options off the Black-Scholes curve: gain 0.0 to 0.4 points, cost about 1 point.
- Buying options when D is low: loses over the long run.
- Bank Nifty now: no weeklies since Nov 2024; monthly expiries 2025 +25, 2026 -17 bp a trade (24 in all).
- The gauge above 1.4 did not help on Bank Nifty weeklies, so it is used only to skip cheap days.

About 120 versions were compared on the same five years, so expect less than the past test.

**How the account trades** (`services/nifty_options.py`, `providers/nse_intraday.py`): NSE's website shows each option's price of the day about every 10 seconds. Every site update replays
the whole session from those charts, so a late update gives the same trades as a punctual one; the day is stored once it is over. An order gets the first
trade after its minute, less an estimated gap and charges. Margin is an estimate of NSE's formula. If a whole day's charts are missed, nothing is traded and
an option that ended that day is settled at Nifty's close.

## Selling options for time decay (tested and built 31 Dec 2026; no new trades since 2 Jan 2027)

Asked for by the owner: an options account beside each of the four, living from time decay, with ₹20 lakh of margin. BACKTEST on NSE's own
daily prices of every strike within 16% of the share, 2012 to 24 Dec 2026, costs by traded volume, NSE's margin formula, out at least 5 days
before expiry. A sale is priced with that day's own implied volatility: with the evening's before, stray closing prices of "dear" options
made the result look 0.4 points a month better than it was.

- Options are too dear: shares moved 85% to 89% of what they implied. Before costs a sold straddle, strangle, put or call earns; costs take it.
- Pure decay (straddles, strangles; ₹20 lakh, own ranking for options trained on earlier years): +0.4% to +1.0% of ₹20 lakh a month, not beyond
  luck, random stocks +0.3% to +0.5%; falls of ₹12 to ₹15 lakh. Condors and spreads lose in all periods: four legs cost too much.
- Calm stocks are the worst to sell, jumpy ones with unusually dear options the best; results inside the trade lose.
- Nifty monthly straddles, strangles and condors: about zero, March 2020 −25% to −27% of the contract value. Selling dear and buying cheap: about zero.
- **What works**: sell the at-the-money put on the top 6% and the at-the-money call on the bottom 6%, out when the rank fades, ₹20 lakh of
  margin, ₹2 lakh monthly stop, 8 repeats:

| | Average month | Since 2024 | Worst month | Worst fall |
|---|---:|---:|---:|---:|
| Paper trading ranking | +₹58,800 | +₹61,000 | −₹3.6 lakh | ₹8.1 lakh |
| WRT other | +₹59,500 | +₹61,000 | −₹3.7 lakh | ₹9.3 lakh |
| Paper trading + results & deals | +₹61,500 | +₹57,000 | −₹3.6 lakh | ₹8.6 lakh |
| WRT other + results & deals | +₹58,200 | +₹59,000 | −₹3.7 lakh | ₹9.5 lakh |

- Random stocks, same structure: −₹25,000 a month. t about 5, 14 of 15 years up. With costs 1.5 times: +₹43,000; entry 0.1% of the share price
  worse: +₹37,000.
- It is mostly the ranking, not decay: since 2024 a sale earns 0.27% before costs, 0.25% from the ranking and 0.02% from decay.
- Built as four PAPER accounts. Their own code replayed on the same years, sold at each option's real first trade, nearest month, never more
  margin than the account is worth, 4 repeats (BACKTEST): +₹66,300 / +₹63,700 / +₹61,400 / +₹62,400 a month in the order above, since 2024
  +₹62,300 / +₹71,000 / +₹59,300 / +₹66,400, worst fall ₹7.8 / ₹9.9 / ₹7.9 / ₹10.3 lakh, 66% won.
- Real gap between buyers and sellers, 35 stocks from both ends of the rankings, three nearest strikes, 31 Dec 12:57: half of it is 0.020% of the
  share price on average where 50 or more contracts had traded; the accounts are charged 0.056% there. The open is wider than midday, so the charge stays.
- Futures on the same margin make ₹1.0 to ₹1.15 lakh a month. Correlation of the months with the futures account 0.68. Both together:
  about ₹1.56 / ₹1.74 lakh a month, worst fall ₹16 / ₹18 lakh.

## Quick exits: are we leaving too fast? (checked 30 Dec 2026: nothing changed)

The owner saw trades sold after a day or two without touching the stop. Checked on all four accounts and on past data (BACKTEST).

- The ranking is steady enough: of the stocks in the best or worst 5%, 93% are still ranked well enough to keep a day later (90% since
  2024), 76% (72%) after 5 days. A rank usually changes because the price has moved: the day before a quick exit the stock had moved 0.6% to 1% our way.
- Exits by the ranking after 1 or 2 days win 57% to 61% and earn ₹47,000 to ₹53,000 a month; after we sell at a loss the stock
  goes nowhere on average (−0.1% over 5 sessions since 2012, +0.15% since 2024, neither beyond luck).
- The losses are the stops: about 3 a month, ₹50,000 each. After a gap through the stop the stock wins back about 0.6% by that close;
  too rare to matter.
- 28 changes tried on the first two rankings (4 repeats): minimum holding times, more room for losers, 2 or 3 evenings to confirm, averaged
  ranks, entry only if ranked well the day before too, other rank limits, stops of 2 to 5 daily ranges. Confirming, averaging and never
  selling a loser by rank cost 0.2 to 1.0 points a month. The best six were run again with 8 fresh repeats on all four accounts: −0.03 to +0.07
  points, none beyond luck.
- "The ranking may not close a losing trade in its first 2 days" makes the same money with fewer than half the quick losses
  (5.8 to 2.5 a month) and 2 points more winners. A matter of comfort, not of profit.

## Buy today, sell today or tomorrow, on ₹10 lakh (tested 28 Dec 2026: not adopted)

Asked for by the owner: 2 or 3 trades at a time, held 1 or 2 days, to catch 0.5% or 1%. BACKTEST on minute prices, entry at
9:20, 2018 to 2020 (about 100 stocks) and Dec 2024 to Dec 2026 (all); contracts of about ₹10 lakh each; usual costs.

- The move is there: 99% of stock-days touch 0.5% one way or the other the same day. But up and down are equally common (73%
  and 74%), and half of the days touch both. Nothing tried told the side well enough.
- Target 0.5% within 2 days, 2024 to 2026: random stocks reach it 75% of the time, WRT other's ranking 77%, a model made for it
  84%. It needs 82% to 87% to pay, because a miss costs 2% to 3% (₹20,000 to ₹31,000) and a hit makes ₹4,500. All lose.
- Target 1% within 2 days: 57% to 71% reached, 63% to 74% needed. Stops of 1% and 2% and targets up to 2% lose as well.
  Target 3% with a 1.5% stop: +0.4% and +3.0% a month, one of about 60 versions, not beyond luck.
- Models for 1 and 2 days, rankings made at 9:20, 9:30, 10:15, 11:15 and 13:45 from the first minutes, 12 simple patterns
  (big movers, gaps, highs and lows, first 5 minutes) and results days: the best 3 a day made 0.05% to 0.14% in 2024 to 2026,
  costs are 0.16%.
- Two mirages found on the way. The futures' first print at 9:15 is often 0.5% off the share price: "knowing the gap" made 17% to 40% a
  month on it, and lost with prices one minute later. A gap measured with that day's closing ratio let the future in.
- What pays is time: same stocks, same ₹10 lakh, 3 places, 9:15 fills since 2012 (first account / WRT other): sold after 1 session
  −2.0% / −1.5% a month, after 2 sessions +1.9% / +1.8%, held while the ranking is good (8 or 9 trades a month) +3.2% / +4.2%. But
  with 3 trades the worst fall is 70% of the capital, the worst month −29% / −33%.

## Winners against losers, and a common account (tested 28 Dec 2026: nothing changed)

BACKTEST, 2012 to 24 Dec 2026, live rules and limits, about 7,700 trades in each account. Asked for by the owner: why
do trades win or lose, is the stop right, and can more of them win? 68 other rule sets were replayed on the whole
account, each with 5 repeats, the wider stops with 13. Change in rupees a month, Paper trading / WRT other:

| What | Trades won | Change a month |
|---|---:|---:|
| Now (stop 3 daily ranges, 9.8% on average) | 54% / 55% | |
| Stop 3% / 5% / 6% | 43% / 50% / 52% | −21,600 / −23,900; −10,100 / −16,200; −9,000 / −9,300 |
| Stop 7.5% / 10% | 53% / 54% | −6,000 / −8,200; −1,900 / −5,400 |
| Stop 15% / 20% | 55% / 55% | +7,300 / −900; +3,800 / +5,200 (noise, worse worst months) |
| Profit target 1% / 2% / 3% / 5% | 81% / 70% / 64% / 58% | −1,54,000 / −1,64,000; −78,600 / −94,800; −49,400 / −55,900; −18,900 / −23,400 |
| Out when losing after 3 / 5 days | 43% / 48% | −22,300 / −32,500; −10,500 / −11,500 |
| Only the top 1% / 2% ranks | 55% / 55% | −39,700 / −61,200; −7,700 / −30,900 |
| Hold at least 5 days | 53% / 54% | −10,200 / −29,600 |

- Winners keep 68% of their best move (half of them more than 70%). After the sale they go nowhere on average
  (−0.02% in 5 sessions, +0.02% in 10), so the rest was not there to be had by a rule.
- 188 readings of the evening before (each also seen from the trade's side): none separates winners from losers
  beyond luck (no |t| above 3). A model trained only on earlier years scores 0.50 to 0.51, a coin toss.
- Losers: the market went against 71% of them (35% of winners), 25% had a day of 4% or more against them (7% of
  winners), and those hold 44% of the rupees lost. But days of 4% and more help more than they hurt (+₹583 lakh, −₹452 lakh).
- A trade that loses up to 4% on its first day still makes about 0.5% afterwards, so cutting it early costs money.
- Not chasing strong days, weekly moves or closes, delivery, market trend, calmer or jumpier stocks, picks seen 2 or
  3 evenings, resting after a loss, trailing: nothing helped both accounts.
- Entries need to win 49% to break even at the present sizes of wins and losses.

**A third account that holds only what both hold on the same side** (no monthly stop): ₹165.7 lakh in 6,352 trades, 54%
won, against ₹207.2 and ₹237.1 lakh for the two. Same profit for each rupee of margin as WRT other. The two share about
72% of their holdings and were never on opposite sides. Not added.

## Known dates and big deals (tested 28 Dec 2026: nothing changed)

BACKTEST, 2012 to 24 Dec 2026, live rules, both accounts, 6 to 15 repeats. Change in rupees a month, Paper trading / WRT other (t).
Sources: NSE's public website (board meetings and result filings since 2011, bulk and block deals since 2011, insider trades
since Nov 2015), dividends from the stored Yahoo data (stocks still listed only), election counting days by hand.

| Rule added | Change a month | t |
|---|---:|---:|
| Results: no entry in the 5 days before | −2,600 / −8,300 | −0.6 / −1.9 |
| Results: no entry before, and out before the day | −2,700 / −8,000 | −0.5 / −1.4 |
| Results: no entry in the 5 days after | +2,400 / −1,900 | 0.4 / −0.4 |
| Results: no entry against a big reaction (20 days) | −5,500 / −3,300 | −1.2 / −0.8 |
| Results: score follows the reaction, weight 0.2, 20 days | +6,000 / +600 | 1.6 / 0.2 |
| Block deal with a fund selling: score 0.3 lower for 20 days | +1,000 / +2,800 | 0.7 / 1.5 |
| Bulk or block deal: score 0.3 lower | +100 / +3,300 | 0.0 / 0.9 |
| Insider trades in the score, weight 0.2 | −900 / −100 | −0.3 / 0.0 |
| Results 0.2 and block 0.3 together | +5,400 / +4,800 | 1.4 / 1.2 |
| Results, block and insider together | +4,900 / −200 | 1.1 / 0.0 |
| Dividend: no entry in the 5 days before | +1,800 / −9,700 | 0.7 / −3.9 |
| Election in the home state: out before counting | +1,100 / +700 | 0.6 / 0.4 |
| Any state or central election: out before counting | −8,100 / −12,900 | −2.5 / −3.3 |

- What the stocks do, against the market: after a reaction of more than one daily range to results they drift the same way,
  +0.38% in 5 sessions and +0.78% in 20 (2,590 cases, t 4.4 and 4.7), but +0.05% and +0.54% since 2024 (t 0.4, 1.7). After a
  fund sells in a block deal: −1.03% in 20 sessions (773 cases, t −4.2). After insiders other than promoters sell: −0.47% (t −1.8).
- Trades won stay at 54% to 55% whatever is added.
- The best mix (results and block deals) was picked out of about 25 rules, so its small gain may be luck. Only new days can tell.
- Since 29 Dec 2026 this mix runs on paper in two accounts of its own (page "Results & deals"). In the production code, with
  more exact filing times, its past gain is +0.02 and +0.05 points a month, smaller than in the table.
- Analyst estimates: no free history. Yahoo gives today's estimates and the last 12 quarters only.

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

### Results with the corrected test (BACKTEST, 2012 to 24 Dec 2026, after charges and slippage)

| | Since 2024 | Since 2012 |
|---|---:|---:|
| **Live rules, average month of 8 repeats** | **+2.02%** (about ₹1,01,000) | **+1.80%** (about ₹90,000) |
| Range of the repeats | | +1.61% to +1.96% |
| The one run with unchanged scores | +1.77% | +1.44% |
| Months at 4%, average of the repeats | | 29% |
| Worst fall, average of the repeats | | 18% |
| Same rules, random stocks (5 tries) | | −0.82% |
| Holding Nifty futures | | +0.63% |

The repeats change every score a little; the site leads with their average, because one run can be lucky.

**When to stop trading** (BACKTEST, 24 Dec 2026). By month, 9 runs, average net since 2012 / worst month:
₹1.5 lakh +₹150 lakh / −₹3.3 lakh; ₹2 lakh (live) +₹159 lakh / −₹3.7 lakh; ₹2.5 lakh +₹163 lakh / −₹4.1 lakh;
₹3 lakh +₹165 lakh / −₹4.3 lakh; none +₹164 lakh / −₹5.5 lakh. Only ₹1.5 lakh is clearly different (worse).
In total, 288 accounts followed for 3 years: no limit +₹27.4 lakh on average, a ₹5 lakh limit +₹24.5 lakh.
13% reached −₹5 lakh and 95% of those were above their start again by the end of the 3 years. The lowest
point was −₹10.7 lakh, the biggest fall from a high ₹11.4 lakh, all with ₹15 lakh of margin. All this
holds only while the ranking keeps working, and the past test cannot show the day it stops.

**The 4% goal is not reached on average.** 2023 lost 8%. About 60 more settings were tried on this
same history on 24 Dec, so expect less than the table.

**The +2.75% published on 24 Dec was too high.** An outside review pointed at several places where the
test differed from what the account can do; checked on the code and data, these were right:

- Every past trade used today's contract sizes and margins. A new list of sizes changed old results.
- The test entered some trades in a different expiry month than the account would have (38% of them).
- Trades could fill on days when nobody traded that contract, and the ₹75 lakh cap was not checked at the open.
- A flat 0.05% slippage was too low for next month's contracts, which cost about 0.2%.
- Found on the way: a stock that left futures while held blocked its place for ever.

The same rules on the corrected test made +1.06% a month (+1.73% since 2024). These changes then helped:
the nearest contract with 9 days left (+0.25 points, t 3.0), and choosing by score less cost with 1.5
instead of 1.25 times the average margin per trade (about +0.35 points over 4 differently trained models,
next to nothing since 2024, so it may be less).

**Corrected again on 25 Dec 2026** after a second outside review. Together these changed the average of
the repeats by about −0.03 points a month (1.78% to 1.75% in the same 9 runs); the single run fell
from +1.86% to +1.44%, which shows how much luck one run holds:

- The exit study compared real contract prices with the long price series, which has another scale (a
  mistake made on 24 Dec). Its figures on the site were wrong for a few hours. No trade used them and
  no exit debate ran on them.
- Slippage and margin at the open used that same day's trading and swings; now the evening before's.
- The ₹75 lakh cap counted held contracts at the last close; now at the open (passed on 5 of 2,451 days,
  by 0.3% at most).
- A contract nobody trades is no longer closed early at a settlement price; it waits, and the exchange
  settles it on its last day. This had not happened once in 5,655 trades.
- The limit of 4 stocks a sector was missing from the test. And 48 of the 197 tradable stocks had no
  sector on file, so the account's own limit passed over them. Both use one full list now (`contracts.sectors`).
- Stops were left out of the swap study, and orders replacing a stopped stock were shown the average of
  all swaps instead.

**How much the margin estimate matters:** with past margins 25% higher the average falls to +1.24% a month
(+1.04% since 2024); 20% lower gives +1.89%. Real past rates are not published in one place.

Tested and rejected on the corrected test: rolling into the next contract at expiry (−0.23, t −2.6), caps
on the long/short balance, skipping costly contracts, 14 or 16 places, other rank limits, smoothing,
stops of 2 or 4 daily ranges, 10-day holding, larger trades (worst fall 32% to 44%); and as models:
no per-stock rules, 20 instead of 200 rules a stock, quarterly instead of yearly training, forgetting old
years, a 7-year window, other targets, a linear model, a neural network, a ranking objective and
mixes of these. None was clearly better than the live model.

**Version 1 stays in the race.** The rules of 24 Dec 2026 (`race:` in `config/futures.yaml`) are frozen and
followed next to the live rules and random picks on every session after that day. The Strategies page
shows it. This is the only comparison on days nobody has seen.

### Older results (before the correction, kept for the record: too high)

BACKTEST, 2012 to 18 Dec 2026, real futures prices, after charges:

| | Average month | Months at 4% | Worst fall |
|---|---:|---:|---:|
| **Rules since 24 Dec 2026 (₹15 lakh, 12 stocks)**, to 23 Dec 2026 | **+2.75%** (about ₹1,38,000) | 42% | 25% |
| 8 repeats with slightly shaken scores | +2.39% to +2.96% | 40% | 27% |
| Same rules, random stocks (5 tries) | −0.81% | | |
| Before the limit was raised: the account's rules | **+1.78%** (about ₹89,000) | 32% | 29% |
| 8 repeats with slightly shaken scores | +1.43% to +1.92% | 31% | 32% |
| Same rules, random stocks (5 tries) | −0.45% | | |
| Holding Nifty futures | +0.64% | | |

For the rules before the limit was raised, 2024 onward was about +0.8% a month. In stress tests of the research version (about +1.5% a month): filled at the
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

## The second account: "WRT other" (since 25 Dec 2026)

Asked for by the owner: a second ₹50 lakh paper account that trades the same liquid stocks with the same
rules, but also relates them to other markets. It has its own ranking, orders, risk alerts, exit review and
page. Settings: `world:` in `config/futures.yaml`. Code: `core/world.py`, `services/world_model.py`.

- **What it reads** (Yahoo Finance, free, delayed, since 2006): S&P 500, Nasdaq 100, US sectors, fear
  index and risky bonds; Indian companies listed in New York; Brent, US oil companies; gold, silver, copper,
  steel, mining, aluminium; Japan, Hong Kong, China, Korea; UK, Germany; emerging markets; the dollar index,
  rupee, yen and US 10-year yield. 33 series.
- **Links**: each stock's own move (without the Nifty's part) against every market, learned on the 750
  sessions before, refreshed monthly.
- **When it decides**: a price counts only once that market had closed. The evening ranking uses what is
  known then; when America has closed the ranking is made again and the waiting orders are decided again
  before India opens. If that run fails, the evening's orders stand.
- **The score** is half the plain ranking, half a model that also reads these conditions.
- **Exits**: the same rules; the rank that decides them includes the other markets. The daily exit debate
  concerns the first account only.
- **Risk desk**: for both accounts, what a bad week in each other market would do to the open trades. Alerts
  about its PAPER trades also appear on the main risk desk, starting with "WRT other:".

**Which connections are real** (weekly moves since 2009, BACKTEST). Of about 4,850 pairs, 10% have a strong link
(z above 3) against 0.2% by luck. About 200 pass everything: stronger than the strongest lucky pair, the same
way in 3 of 4 years, and still there lately. Oil companies rise with oil; paint and adhesive makers fall;
Hindalco, Vedanta, Tata Steel, Hindustan Zinc, NMDC follow metals and miners; IT follows US IT services;
Muthoot Finance follows gold; Tata Motors follows US and German cars. **Reliance has no link with oil.** The
rupee, US yields and China move the Nifty more than single stocks.

**Does it predict?** (rank correlation with the move after the next open; the plain ranking has 0.057)

| | Next day | 10 days |
|---|---:|---:|
| Known by the Indian evening | 0.00 | 0.01 |
| Overnight abroad | **0.030** (t 12) | **0.017** (t 6) |
| Check: the night before | 0.00 | 0.01 |
| Check: links of a wrong stock | 0.00 | 0.00 |

Positive in every year since 2012. It comes from New York listings, metals, US shares and oil; not from Europe,
currencies or bonds. Alone it is about as large as the costs, so it is only used on top of the ranking.

**The account** (BACKTEST, 7 repeats): +2.09% a month since 2012 against +1.76%, and +2.35% against +1.97% since
2024 (t 3.0). A control with as many extra models but no other markets made +1.88%, so about a third of the gain is
only that; the lead over the control has t 1.8, which is not beyond doubt. Its worst fall was no smaller.

Monthly stop at ₹2, 3, 4 lakh or none: the average month is the same within 0.06 points, while the worst
month and the worst fall grow without a stop. ₹2 lakh stays.

Tried on top and dropped: enter only when the night agrees (−0.19 a month, smaller falls), skip names the night is
against (+0.03), more weight on the night (−0.01), close when the night is against a trade (−0.23), other rank
limits and stop distances (none better). Left out of the data: natural gas (the free series jumps with every
contract change), cotton, sugar, soybean oil (no links).

**The models' debate** (25 Dec 2026, two rounds, 5 of 10 free models answered, statistics only): first 4 no and
1 partly; after seeing the tests 4 said run it on paper. Of the 21 links they named, 4 are clear and 5 likely.
Stored in `research/world/debate.json`, shown on the page.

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
- Falls of ₹5 to ₹11 lakh from a high are normal for these rules, and nothing stops trading for good.
- The exchange's position limits (F&O ban days) are not in the test or the account: the ban history is
  not in the stored data. Slippage is an estimate; past margins are NSE's, without its extra
  margins for single stocks. Profits are not reinvested.
- The account's margin rates are as of 21 Dec 2026 and must be refreshed; a stock without
  one is traded at NSE's own rate of the evening.
- Intraday, open trades are shown with the share's delayed price; the evening file settles them.
- If NSE's files are late, the account waits and says so.
- The 2027 holiday list in `config/watchlists.yaml` is tentative until NSE publishes its circular.
