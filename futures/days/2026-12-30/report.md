# Futures lab, 2026-12-30 (India)

Long and short stock futures, PAPER plan. Every number is a **BACKTEST** on 155 stocks after charges. Goal: 4% a month. Nothing is traded.

**On trial in the account now** (development period): 2.124% a month (best 23.37, worst -11.59), 36% of months reached the goal, worst fall 27.85%, 7004 trades, win rate 0.543, profit from longs 10,932,129 and shorts 6,822,517 INR.

## Today's ideas

| Id | By | Idea | Development, a month | Validation, a month | Months at goal | Worst fall | Trades |
|---|---|---|---:|---:|---:|---:|---:|
| T0046 | A | `average_gap(follow=1,gap_pct=8,market=3,window=20)|stop=2.5ATR|target=3R|hold=12` | -0.419% | 1.231% | 12% | 130.2% | 932 |
| T0047 | A | `season(days=20,market=4,share=0.1)|stop=2.5ATR|target=3R|hold=15` | -0.092% | 2.218% | 3% | 50.56% | 400 |
| T0048 | A | `unpredictable(follow=1,gap_pct=10,market=4,share=0.3)|stop=2ATR|target=3R|hold=10` | -0.481% | -0.623% | 6% | 115.43% | 256 |
| T0049 | B | `season(days=10,market=3,share=0.15)|stop=2.5ATR|target=3R|hold=12` | 0.13% | -1.249% | 6% | 38.93% | 884 |
| T0050 | B | `sector_spread(gap_pct=8,lookback=25)|stop=2.5ATR|target=3R|hold=15` | 0.408% | -0.445% | 21% | 58.53% | 1231 |
| T0051 | B | `momentum_skip(lookback=126,share=0.1)|stop=2.5ATR|target=3R|hold=15` | 0.215% | 0.689% | 20% | 48.66% | 1303 |
| T0052 | C | `sector_spread(gap_pct=8,lookback=20)|stop=2.5ATR|target=3R|hold=12` | 0.094% | -2.097% | 24% | 131.86% | 1512 |
| T0053 | C | `average_cross(fast=7,follow=1,market=1,slow=35)|stop=2.5ATR|target=3R|hold=12` | -0.326% | -0.663% | 4% | 93.39% | 736 |
| T0054 | C | `season(days=12,market=3,share=0.1)|stop=2.5ATR|target=3R|hold=12` | -0.121% | 0.117% | 7% | 44.76% | 891 |

- **T0046**: Stocks at least 8% from their 20-session average in a rising market continue in the direction of the deviation.
- **T0047**: Stocks that historically beat the market over the next 20 sessions at this time of year repeat that relative performance in falling markets.
- **T0048**: High-volatility stocks extended at least 10% from their 5-session average in a falling market continue in the direction of the move.
- **T0049**: Seasonal patterns strengthen when traded in the direction of the medium-term market trend.
- **T0050**: Larger relative deviations within a sector over a month represent clearer mean-reversion opportunities.
- **T0051**: The strongest momentum signals reside in the most extreme deciles; concentration captures them better than diversification.
- **T0052**: Sectors cyclically rotate, so when a stock lags peers by at least 8 points over 20 sessions, mean reversion typically occurs as institutional flows realign while the leader faces profit-taking, giving a balanced long/short edge.
- **T0053**: In calm markets, a fast-slow moving average cross signals a genuine trend inflection, and trading it in its direction captures the early leg of a new trend before broad participation, exploiting low volatility for cleaner signals.
- **T0054**: Indian large-cap stocks recur seasonal patterns tied to the fiscal year and festivals, so stocks that historically outperform the Nifty over the next 12 sessions at this calendar time tend to repeat, while underperformers revert, allowing a market-neutral long/short bias.

Members' votes: A: none, B: T0051, C: T0051/T0054.

## Gate

354 tests counted; every one raises the bar.
- **T0046** screened out: average -0.371% a month, lower bound -1.257%. Failed: average month minus 3.63 standard errors above zero; most years positive
- **T0047** screened out: average -0.034% a month, lower bound -0.538%. Failed: average month minus 3.63 standard errors above zero; most years positive
- **T0048** screened out: average -0.49% a month, lower bound -1.343%. Failed: average month minus 3.63 standard errors above zero; profit in the validation period; most years positive
- **T0049** screened out: average 0.087% a month, lower bound -0.615%. Failed: average month minus 3.63 standard errors above zero; profit in the validation period; most years positive
- **T0050** screened out: average 0.378% a month, lower bound -0.912%. Failed: average month minus 3.63 standard errors above zero; profit in the validation period
- **T0051** screened out: average 0.244% a month, lower bound -0.918%. Failed: average month minus 3.63 standard errors above zero
- **T0052** screened out: average 0.02% a month, lower bound -1.174%. Failed: average month minus 3.63 standard errors above zero; profit in the validation period; most years positive
- **T0053** screened out: average -0.34% a month, lower bound -0.94%. Failed: average month minus 3.63 standard errors above zero; profit in the validation period; most years positive
- **T0054** screened out: average -0.115% a month, lower bound -0.778%. Failed: average month minus 3.63 standard errors above zero; most years positive

Free OpenRouter requests: the lab used 15 today; 45 of the day's allowance left afterwards.

## Judge's verdict

Nine ideas were tested (T0046 to T0054). The gate screened out all nine with 354 tests counted (bar: 3.63 standard errors), and verify reproduced every result. Nothing new trades in PAPER; the nightly ranking stays alone.

No idea made money on both sides in development: shorts lost in all nine (BACKTEST). The best development average was T0050 at +0.408% a month with a 58.5% worst fall, and it lost 0.445% a month in validation (BACKTEST). T0051, voted for by B and C, made +0.689% a month in validation on only 38 trades with t 0.32, which is indistinguishable from zero, after +0.215% a month and a 48.7% fall in development (BACKTEST). T0047's +2.218% a month in validation rests on 27 trades over 7 months after a losing development (BACKTEST). Five ideas fell more than 90% in development (BACKTEST).

Disputed claims: C called T0054 an idea that consistently does not lose money; it lost 0.121% a month in development and its validation shorts lost 129,640 INR (BACKTEST). A said T0048 lost on both sides in validation; its longs made 142,920 INR (BACKTEST). B put T0046's development short loss at 3.1 crore; it was 30.9 lakh (BACKTEST).

Promoted to PAPER: none · Retired: none

Members (revealed): A = openrouter/nvidia/nemotron-3.5-super-vl:free, B = openrouter/nvidia/nemotron-3-ultra-550b-a55b:free, C = openrouter/nvidia/nemotron-3.5-lightning:free, D = openrouter/z-ai/glm-5.3:free
