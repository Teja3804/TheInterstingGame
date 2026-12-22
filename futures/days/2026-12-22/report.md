# Futures lab, 2026-12-22 (India)

Long and short stock futures, PAPER plan. Every number is a **BACKTEST** on 155 stocks after charges. Goal: 4% a month. Nothing is traded.

**On trial in the account now** (development period): 1.889% a month (best 13.53, worst -8.53), 30% of months reached the goal, worst fall 28.82%, 3264 trades, win rate 0.556, profit from longs 6,922,783 and shorts 8,872,570 INR.

## Today's ideas

| Id | By | Idea | Development, a month | Validation, a month | Months at goal | Worst fall | Trades |
|---|---|---|---:|---:|---:|---:|---:|
| T0007 | A | `blend(share=0.15)|stop=2.5ATR|target=3R|hold=15` | 0.46% | 0.702% | 21% | 65.42% | 1246 |
| T0008 | A | `average_gap(follow=0,gap_pct=5,market=0,window=20)|stop=2ATR|target=2.5R|hold=10` | -0.048% | -2.003% | 23% | 58.48% | 1748 |
| T0009 | A | `trend_pullback(dip=25,trend=126)|stop=2.5ATR|target=3R|hold=18` | 0.234% | -0.081% | 16% | 49.84% | 1051 |
| T0010 | B | `reversal(lookback=5,share=0.1)|stop=2ATR|target=2.5R|hold=7` | -0.52% | -1.12% | 18% | 157.99% | 2335 |
| T0011 | B | `trend_pullback(dip=20,trend=126)|stop=2ATR|target=3R|hold=15` | 0.244% | -3.699% | 15% | 42.58% | 1279 |
| T0012 | B | `average_gap(follow=0,gap_pct=8,market=1,window=20)|stop=2.5ATR|target=2R|hold=12` | -0.052% | 0.442% | 11% | 40.47% | 724 |
| T0013 | C | `momentum_skip(lookback=126,share=0.15)|stop=2.5ATR|target=3R|hold=15` | 0.243% | 1.106% | 17% | 46.71% | 1296 |
| T0014 | C | `reversal(lookback=10,share=0.15)|stop=2ATR|target=2.5R|hold=10` | 0.06% | -0.599% | 18% | 56.87% | 1771 |
| T0015 | C | `trend_pullback(dip=30,trend=63)|stop=2ATR|target=3R|hold=15` | 0.148% | -1.414% | 13% | 71.93% | 1394 |
| T0016 | D | `sector_spread(gap_pct=7,lookback=15)|stop=2.5ATR|target=3R|hold=12` | 0.087% | -0.171% | 20% | 98.31% | 1494 |
| T0017 | D | `average_cross(fast=10,follow=1,market=2,slow=30)|stop=2.5ATR|target=3R|hold=12` | 0.117% | -0.765% | 4% | 37.43% | 364 |
| T0018 | D | `shock_follow(atrs=2.5)|stop=2.5ATR|target=3R|hold=12` | -0.234% | 0.384% | 9% | 78.47% | 824 |

- **T0007**: Equal-weight blend of 63/126-session momentum and 5-session reversal rank produces symmetric long/short opportunities because it balances trend persistence with mean-reversion overreaction.
- **T0008**: Stocks >5% from their 20-session average in calm markets revert because institutional rebalancing and liquidity provision create symmetric pressure toward the mean.
- **T0009**: Pullbacks to 3-session RSI extremes in the direction of the 126-session trend capture institutional re-entry points, giving symmetric long/short setups with favorable risk/reward.
- **T0010**: Short-term overextensions in large caps tend to mean-revert quickly.
- **T0011**: Buying strength on a temporary weakness provides a better risk-reward ratio than chasing momentum.
- **T0012**: Stocks that deviate significantly from their monthly average in a calm market tend to return to the mean.
- **T0013**: Stocks ranked by momentum over the last six months excluding the most recent month continue their intermediate trend while avoiding short-term overreaction.
- **T0014**: The biggest losers over the last ten sessions bounce and the biggest winners fade as short-term overreaction reverses.
- **T0015**: Buying pullbacks above the 63-session average and selling rallies below it captures trend continuation at better prices than breakouts.
- **T0016**: Stocks that lag or lead their sector by at least 7 points over 15 sessions will revert toward the sector mean, generating profit on both sides.
- **T0017**: When the 10-session average crosses the 30-session average after at least 10 sessions on the other side, and the market is jumpy (2), the directional follow will produce profitable entries for both longs and shorts.
- **T0018**: A one-day move of 2.5× ATR on twice-usual volume will be followed by continuation in the same direction, allowing symmetric profit from both long and short entries with tight ATR stops.

Members' votes: A: T0013/T0007, B: none, C: T0013, D: T0012/T0013.

## Gate

318 tests counted; every one raises the bar.
- **T0007** screened out: average 0.494% a month, lower bound -0.755%. Failed: average month minus 3.60 standard errors above zero
- **T0008** screened out: average -0.111% a month, lower bound -1.339%. Failed: average month minus 3.60 standard errors above zero; profit in the validation period; most years positive
- **T0009** screened out: average 0.229% a month, lower bound -0.684%. Failed: average month minus 3.60 standard errors above zero; profit in the validation period
- **T0010** screened out: average -0.551% a month, lower bound -1.688%. Failed: average month minus 3.60 standard errors above zero; profit in the validation period; most years positive
- **T0011** screened out: average 0.125% a month, lower bound -0.832%. Failed: average month minus 3.60 standard errors above zero; profit in the validation period; most years positive
- **T0012** screened out: average -0.037% a month, lower bound -0.862%. Failed: average month minus 3.60 standard errors above zero; most years positive
- **T0013** screened out: average 0.293% a month, lower bound -0.928%. Failed: average month minus 3.60 standard errors above zero; most years positive
- **T0014** screened out: average 0.048% a month, lower bound -1.124%. Failed: average month minus 3.60 standard errors above zero; profit in the validation period
- **T0015** screened out: average 0.103% a month, lower bound -0.794%. Failed: average month minus 3.60 standard errors above zero; profit in the validation period; most years positive
- **T0016** screened out: average 0.074% a month, lower bound -0.965%. Failed: average month minus 3.60 standard errors above zero; profit in the validation period; most years positive
- **T0017** screened out: average 0.101% a month, lower bound -0.475%. Failed: average month minus 3.60 standard errors above zero; profit in the validation period; most years positive
- **T0018** screened out: average -0.216% a month, lower bound -1.062%. Failed: average month minus 3.60 standard errors above zero; most years positive

Free OpenRouter requests: the lab used 16 today; 43 of the day's allowance left afterwards.

## Judge's verdict

Twelve ideas from all four members; B's review was lost to a rate limit. The gate screened out all twelve: nothing was approved, waiting or a copy, so the PAPER account still trades only the nightly ranking. All results reproduce on re-run, and the gate looks right. At 318 counted tests the bar is 3.60 standard errors, and the best lower bound was -0.475% a month (T0017, BACKTEST).

Three members voted for T0013 momentum_skip. Its validation was +1.106% a month with both sides profitable, but on 41 trades (t 0.47). Development was only +0.243% a month, and it failed "most years positive" (BACKTEST). T0012's +0.442% validation rests on 18 trades, and T0007's +0.702% on 33 (BACKTEST). 11 of 12 ideas lost money on the short side in development (BACKTEST).

The report's "on trial" line, +1.889% a month (BACKTEST), is the ranking on real futures prices since 2012. It is not under the lab's share-price test rules, so the two cannot be compared directly. A and C read T0008's market=0 as "calm", but it means any market. C reviewed most carefully. D believed T0012 and T0018 on thin, one-sided validation.

Promoted to PAPER: none · Retired: none

Members (revealed): A = openrouter/nvidia/nemotron-3-ultra-550b-a55b:free, B = openrouter/google/gemma-4-31b-it:free, C = openrouter/nvidia/nemotron-3.5-super-vl:free, D = openrouter/nvidia/nemotron-3.5-lightning:free
