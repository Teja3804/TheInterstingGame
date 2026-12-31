# Futures lab, 2026-12-31 (India)

Long and short stock futures, PAPER plan. Every number is a **BACKTEST** on 155 stocks after charges. Goal: 4% a month. Nothing is traded.

**On trial in the account now** (development period): 2.124% a month (best 23.37, worst -11.59), 36% of months reached the goal, worst fall 27.85%, 7004 trades, win rate 0.543, profit from longs 10,932,129 and shorts 6,822,517 INR.

## Today's ideas

| Id | By | Idea | Development, a month | Validation, a month | Months at goal | Worst fall | Trades |
|---|---|---|---:|---:|---:|---:|---:|
| T0055 | A | `market_direction(window=126)|stop=2.5ATR|target=3R|hold=15` | 0.245% | -0.06% | 19% | 56.64% | 706 |
| T0056 | A | `average_cross(fast=10,follow=1,market=0,slow=63)|stop=2.5ATR|target=3R|hold=15` | -0.328% | -0.825% | 11% | 119.96% | 1085 |
| T0057 | A | `shock_follow(atrs=4)|stop=1.5ATR|target=2.5R|hold=15` | -0.171% | -1.095% | 3% | 45.67% | 311 |
| T0058 | B | `market_direction(window=63)|stop=2.5ATR|target=3R|hold=12` | -0.193% | -0.712% | 17% | 123.9% | 851 |
| T0059 | B | `average_cross(fast=10,follow=1,market=0,slow=50)|stop=2ATR|target=3R|hold=18` | -0.058% | -1.875% | 11% | 79.13% | 1121 |
| T0060 | C | `average_cross(fast=10,follow=1,market=0,slow=50)|stop=2.5ATR|target=3R|hold=15` | -0.88% | -3.75% | 6% | 209.31% | 1119 |
| T0061 | C | `momentum(lookback=63,share=0.1)|stop=2.5ATR|target=3R|hold=15` | -0.496% | -1.022% | 18% | 151.85% | 1262 |
| T0062 | D | `sector_spread(gap_pct=10,lookback=20)|stop=2.5ATR|target=3R|hold=15` | 0.563% | -0.396% | 24% | 65.41% | 1272 |
| T0063 | D | `average_cross(fast=5,follow=1,market=2,slow=35)|stop=2ATR|target=3R|hold=12` | -0.062% | -0.864% | 5% | 50.95% | 373 |
| T0064 | D | `shock_follow(atrs=1.5)|stop=1.5ATR|target=2.5R|hold=10` | -0.091% | 1.813% | 13% | 66.04% | 1750 |

- **T0055**: Weak large caps fall most reliably when the Nifty itself is below its half-year average, so gating the side on the index trend removes the headwind that has made shorts lose money in most tests.
- **T0056**: The first cross of the 10-session average past the 63-session one after at least 10 sessions on the other side marks a genuine trend change, and slow repositioning by anchored investors makes prices drift in the new direction.
- **T0057**: If shock profits come from slow diffusion of surprising news, a 4-ATR move on twice the usual volume should drift at least as profitably per trade as the already-validated 2-ATR version.
- **T0058**: Trading only with the Nifty regime improves both long and short edge because large caps move with the index.
- **T0059**: A fast average crossing a slow one after a sustained opposite move signals a new trend worth riding.
- **T0060**: Trend-following crossover captures persistent moves on both sides within the holding period.
- **T0061**: Intermediate momentum without the skip captures stronger continuing trends on both long and short sides.
- **T0062**: Sectors that have underperformed peers by ≥10% over 20 sessions will mean-revert as institutional flows rebalance.
- **T0063**: A fast MA crossing above a slow MA in a jumpy market filters noise and provides timely long entries with limited whipsaw.
- **T0064**: High‑volume, high‑ATR one‑day moves signal institutional flow; trading their direction captures brief momentum before reversal.

Rejected: B: already tried: momentum(lookback=63,share=0.1)|stop=2ATR|target=3R|hold=15; C: already tried: market_direction(window=63)|stop=2.5ATR|target=3R|hold=15

Members' votes: A: none, B: none, C: T0064, D: T0064/T0062.

## Gate

364 tests counted; every one raises the bar.
- **T0055** screened out: average 0.238% a month, lower bound -1.006%. Failed: average month minus 3.64 standard errors above zero; profit in the validation period; most years positive
- **T0056** screened out: average -0.348% a month, lower bound -1.259%. Failed: average month minus 3.64 standard errors above zero; profit in the validation period; most years positive
- **T0057** screened out: average -0.202% a month, lower bound -0.714%. Failed: average month minus 3.64 standard errors above zero; profit in the validation period; most years positive
- **T0058** screened out: average -0.21% a month, lower bound -1.328%. Failed: average month minus 3.64 standard errors above zero; profit in the validation period; most years positive
- **T0059** screened out: average -0.098% a month, lower bound -1.024%. Failed: average month minus 3.64 standard errors above zero; profit in the validation period; most years positive
- **T0060** screened out: average -0.965% a month, lower bound -1.791%. Failed: average month minus 3.64 standard errors above zero; profit in the validation period; most years positive
- **T0061** screened out: average -0.512% a month, lower bound -1.675%. Failed: average month minus 3.64 standard errors above zero; profit in the validation period; most years positive
- **T0062** screened out: average 0.534% a month, lower bound -0.681%. Failed: average month minus 3.64 standard errors above zero; profit in the validation period
- **T0063** screened out: average -0.078% a month, lower bound -0.652%. Failed: average month minus 3.64 standard errors above zero; profit in the validation period; most years positive
- **T0064** screened out: average -0.033% a month, lower bound -0.953%. Failed: average month minus 3.64 standard errors above zero; most years positive

Free OpenRouter requests: the lab used 17 today; 42 of the day's allowance left afterwards.

## Judge's verdict

Ten ideas were tested (T0055 to T0064). The gate screened out all ten with 364 tests counted (bar: 3.64 standard errors), and verify reproduced every result. Nothing new trades in PAPER; the nightly ranking stays alone.

Only T0055 made money on both sides in development, at +0.245% a month with a 56.64% worst fall, and its validation shorts lost 557,032 INR on 18 trades (BACKTEST). The best development average was T0062 at +0.563% a month, carried by longs (+10,521,049 INR) while shorts lost 4,517,592 INR; validation lost 0.396% a month (BACKTEST). T0064, voted for by C and D, made +1.813% a month in validation on 52 trades over 7 months, t 1.34, after losing 0.091% a month (t -0.36) with a 66.04% fall in development, and the paying side flipped between periods (BACKTEST). That is not evidence of an edge after 364 tests.

Disputed claims: D said T0062 made money on both sides in development; its shorts lost 4,517,592 INR (BACKTEST). D said T0056 lost on both sides in validation; its longs made 125,251 INR (BACKTEST). C called T0064's development long loss good evidence; the development total was negative (BACKTEST).

Promoted to PAPER: none · Retired: none

Promoted to PAPER: none · Retired: none

Members (revealed): A = openrouter/z-ai/glm-5.3:free, B = openrouter/nvidia/nemotron-3.5-super-vl:free, C = openrouter/nvidia/nemotron-3-ultra-550b-a55b:free, D = openrouter/nvidia/nemotron-3.5-lightning:free
