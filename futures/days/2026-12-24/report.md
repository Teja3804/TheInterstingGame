# Futures lab, 2026-12-24 (India)

Long and short stock futures, PAPER plan. Every number is a **BACKTEST** on 155 stocks after charges. Goal: 4% a month. Nothing is traded.

**On trial in the account now** (development period): 1.793% a month (best 15.56, worst -8.53), 29% of months reached the goal, worst fall 28.39%, 3294 trades, win rate 0.56, profit from longs 6,344,990 and shorts 8,661,070 INR.

## Today's ideas

| Id | By | Idea | Development, a month | Validation, a month | Months at goal | Worst fall | Trades |
|---|---|---|---:|---:|---:|---:|---:|
| T0028 | C | `market_direction(window=63)|stop=2.5ATR|target=3R|hold=15` | -0.042% | -0.439% | 17% | 85.47% | 740 |
| T0029 | C | `strong_dip(lookback=126,share=0.1)|stop=2.5ATR|target=3R|hold=15` | 0.581% | -4.545% | 21% | 47.67% | 1259 |
| T0030 | C | `macd_turn()|stop=2ATR|target=3R|hold=10` | -0.377% | 0.376% | 13% | 88.27% | 1849 |
| T0031 | D | `market_direction(window=126)|stop=2ATR|target=3R|hold=15` | 0.125% | 0.973% | 17% | 61.18% | 789 |
| T0032 | D | `strong_dip(lookback=126,share=0.15)|stop=2.5ATR|target=3R|hold=12` | 0.377% | -0.444% | 19% | 38.34% | 1510 |
| T0033 | D | `unpredictable(follow=0,gap_pct=5,market=0,share=0.2)|stop=2ATR|target=2.5R|hold=10` | -0.666% | -0.817% | 15% | 175.43% | 1381 |

- **T0028**: Trading only with the Nifty trend—longs in strength above the average, shorts in weakness below it—should improve both legs by avoiding counter-trend trades.
- **T0029**: Buy strong stocks on a weekly dip and short weak stocks on a weekly bounce because trends tend to resume after short-term pullbacks.
- **T0030**: A MACD histogram sign change marks a shift in momentum, so entering in the new direction at the next open should capture the early leg of a trend change.
- **T0031**: When Nifty trends strongly, selecting stocks by momentum strength in the same direction captures sustained moves while filtering range‑bound noise.
- **T0032**: Temporary dips in strong stocks and short bounces in weak stocks create high‑probability mean‑reversion setups with defined risk on both sides.
- **T0033**: Extreme deviations from short‑term averages in volatile stocks are more likely to revert than continue, offering probabilistic edge on both long and short entries.

Members' votes: C: none, D: T0031/T0030.

## Gate

333 tests counted; every one raises the bar.
- **T0028** screened out: average -0.053% a month, lower bound -1.159%. Failed: average month minus 3.62 standard errors above zero; profit in the validation period; most years positive
- **T0029** screened out: average 0.44% a month, lower bound -0.706%. Failed: average month minus 3.62 standard errors above zero; profit in the validation period
- **T0030** screened out: average -0.356% a month, lower bound -1.321%. Failed: average month minus 3.62 standard errors above zero; most years positive
- **T0031** screened out: average 0.154% a month, lower bound -1.025%. Failed: average month minus 3.62 standard errors above zero; most years positive
- **T0032** screened out: average 0.374% a month, lower bound -0.783%. Failed: average month minus 3.62 standard errors above zero; profit in the validation period
- **T0033** screened out: average -0.689% a month, lower bound -1.784%. Failed: average month minus 3.62 standard errors above zero; profit in the validation period; most years positive

Free OpenRouter requests: the lab used 15 today; 22 of the day's allowance left afterwards.

## Judge's verdict

Six ideas, three from C and three from D; A and B gave no proposal or review because of rate limits (HTTP 429). All results reproduce on re-run. The gate screened out all six at 333 counted tests (z 3.62): nothing was approved, waiting or a copy, so the PAPER account still trades only the nightly ranking. The gate looks right; the best lower bound was T0029's -0.706% a month (BACKTEST).

D voted for T0031 and T0030. T0031's validation was +0.973% a month (BACKTEST) on only 23 trades and 7 months, its development only +0.125% a month with a 61.18% worst fall and shorts losing 723,319 INR (BACKTEST); it also failed 'most years positive'. T0030 lost -0.377% a month in development with an 88.27% worst fall (BACKTEST); its +0.376% validation rests on 60 trades. T0032 is a near copy of T0029 (share 0.15 vs 0.1), as C said. Shorts lost in development in five of six ideas (BACKTEST).

C read the numbers carefully and was hard on its own ideas. D quoted figures correctly but called T0029 a long/short 'flip' when both sides collapsed in validation, and praised its own T0031 while ignoring its development record.

Promoted to PAPER: none · Retired: none

Members (revealed): A = openrouter/google/gemma-4-31b-it:free, B = openrouter/z-ai/glm-5.3:free, C = openrouter/nvidia/nemotron-3.5-super-vl:free, D = openrouter/nvidia/nemotron-3.5-lightning:free
