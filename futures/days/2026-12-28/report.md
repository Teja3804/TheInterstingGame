# Futures lab, 2026-12-28 (India)

Long and short stock futures, PAPER plan. Every number is a **BACKTEST** on 155 stocks after charges. Goal: 4% a month. Nothing is traded.

**On trial in the account now** (development period): 2.124% a month (best 23.37, worst -11.59), 36% of months reached the goal, worst fall 27.85%, 7004 trades, win rate 0.543, profit from longs 10,932,129 and shorts 6,822,517 INR.

## Today's ideas

| Id | By | Idea | Development, a month | Validation, a month | Months at goal | Worst fall | Trades |
|---|---|---|---:|---:|---:|---:|---:|
| T0034 | B | `average_gap(follow=1,gap_pct=6,market=4,window=12)|stop=2.5ATR|target=3R|hold=12` | -0.509% | -0.582% | 5% | 136.23% | 571 |
| T0035 | B | `season(days=15,market=3,share=0.1)|stop=2.5ATR|target=3R|hold=15` | -0.201% | -0.464% | 5% | 68.78% | 745 |
| T0036 | D | `reversal(lookback=3,share=0.1)|stop=2ATR|target=2.5R|hold=5` | -0.298% | -2.996% | 21% | 108.78% | 3176 |
| T0037 | D | `average_gap(follow=0,gap_pct=6,market=1,window=10)|stop=2ATR|target=3R|hold=10` | 0.399% | -1.791% | 14% | 32.1% | 895 |
| T0038 | D | `macd_turn()|stop=2ATR|target=3R|hold=15` | -0.401% | 2.179% | 15% | 114.4% | 1431 |

- **T0034**: In falling Indian large-cap futures, stocks gapping further below their 12-session average accelerate downward, offering profitable shorts, while extreme gaps above average provide mean-reversion longs when the market stabilizes, balancing the ledger.
- **T0035**: Over a 15-session holding period in a rising macro environment, seasonal winners among Nifty 50 constituents tend to outperform seasonal losers; going long the former and short the latter exploits this predictable seasonal alpha with built-in diversification.
- **T0036**: Short-term losers rebound and winners fade within a week because liquidity absorbs one-sided order flow.
- **T0037**: Prices extended from a short-term average in low-volatility regimes mean-revert as order flow normalizes.
- **T0038**: A change in MACD histogram direction signals a shift in short-term momentum that persists long enough to reach a 3R target.

Rejected: B: already tried: macd_turn()|stop=2ATR|target=3R|hold=10

Members' votes: B: T0038, D: none.

## Gate

338 tests counted; every one raises the bar.
- **T0034** screened out: average -0.515% a month, lower bound -1.279%. Failed: average month minus 3.62 standard errors above zero; profit in the validation period; most years positive
- **T0035** screened out: average -0.211% a month, lower bound -0.842%. Failed: average month minus 3.62 standard errors above zero; profit in the validation period; most years positive
- **T0036** screened out: average -0.39% a month, lower bound -1.575%. Failed: average month minus 3.62 standard errors above zero; profit in the validation period; most years positive
- **T0037** screened out: average 0.334% a month, lower bound -0.445%. Failed: average month minus 3.62 standard errors above zero; profit in the validation period
- **T0038** screened out: average -0.322% a month, lower bound -1.263%. Failed: average month minus 3.62 standard errors above zero; most years positive

Free OpenRouter requests: the lab used 14 today; 47 of the day's allowance left afterwards.

## Judge's verdict

Five ideas: two from B (a third was a repeat) and three from D; A and C gave nothing (HTTP 429). Results reproduce on re-run. The gate screened out all five at 338 counted tests (z 3.62): nothing was approved, waiting or a copy, so the PAPER account still trades only the nightly ranking. The gate looks right; the best lower bound was T0037's -0.445% a month (BACKTEST).

B voted for T0038. Its validation was +2.179% a month on 40 trades over 7 months, t 1.91 (BACKTEST), but development lost -0.401% a month, its shorts lost 5,733,178 INR and its worst fall was 114.4% of capital (BACKTEST); it also failed 'most years positive'. Among 338 tests, one such slice is expected by luck. T0037 was the only idea profitable on both sides in development (+0.399% a month, BACKTEST) but had no positive month in validation (-1.791% a month, BACKTEST). Shorts lost in development in four of five ideas; three had development worst falls above 100% of capital (BACKTEST).

D read the numbers correctly, rejected its own ideas and showed T0034's 'profitable shorts' claim was false. B quoted figures correctly but called T0038's validation an exceptional edge, ignoring the bar.

Promoted to PAPER: none · Retired: none

Members (revealed): A = openrouter/z-ai/glm-5.3:free, B = openrouter/nvidia/nemotron-3.5-lightning:free, C = openrouter/google/gemma-4-31b-it:free, D = openrouter/nvidia/nemotron-3.5-super-vl:free
