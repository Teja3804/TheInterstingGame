# Futures lab, 2026-12-21 (India)

Long and short stock futures, PAPER plan. Every number is a **BACKTEST** on the 20 stocks after charges. Goal: 4% a month. Nothing is traded.

**On trial in the account now** (development period): 0.273% a month (best 14.01, worst -8.59), 12% of months reached the goal, worst fall 29.61%, 1575 trades, win rate 0.504, profit from longs 3,436,224 and shorts -499,993 INR.

## Today's ideas

| Id | By | Idea | Development, a month | Validation, a month | Months at goal | Worst fall | Trades |
|---|---|---|---:|---:|---:|---:|---:|
| T0001 | A | `sector_spread(gap_pct=5,lookback=15)|stop=2ATR|target=3R|hold=10` | 0.731% | -1.273% | 18% | 28.42% | 1852 |
| T0002 | A | `shock_follow(atrs=2)|stop=1.5ATR|target=2.5R|hold=15` | 0.278% | 1.245% | 6% | 15.95% | 487 |
| T0003 | A | `market_direction(window=50)|stop=2ATR|target=3R|hold=12` | -0.192% | -0.614% | 9% | 105.26% | 959 |
| T0004 | B | `sector_spread(gap_pct=5,lookback=20)|stop=2ATR|target=2.5R|hold=10` | -0.061% | 0.339% | 11% | 44.7% | 1885 |
| T0005 | B | `strong_dip(lookback=126,share=0.15)|stop=2.5ATR|target=3R|hold=15` | -0.085% | -0.526% | 8% | 79.97% | 1170 |
| T0006 | B | `market_direction(window=63)|stop=2ATR|target=2R|hold=10` | -0.14% | -0.794% | 9% | 60.02% | 1115 |

- **T0001**: Sector-relative mean reversion captures mispriced stocks that adjust as sector sentiment shifts.
- **T0002**: ATR-volume shocks signal institutional flow alignment that often persists for several sessions, allowing directional profit on both sides.
- **T0003**: Market-trend-filtered side selection synchronizes long and short bets with the prevailing regime, enhancing cross-side consistency.
- **T0004**: Within the same sector, large-cap stocks share macro drivers, so a laggard-vs-leader spread should mean-revert while keeping net sector exposure near zero.
- **T0005**: Strong stocks that dip and weak stocks that bounce tend to resume their intermediate trend, so both legs trade with momentum rather than shorting into it.
- **T0006**: Aligning long/short selection with Nifty's medium-term trend avoids shorting into a bull market and buying into a bear market.

Members' votes: A: T0002, B: none.

## Gate

131 tests counted; every one raises the bar.
- **T0001** screened out: average 0.675% a month, lower bound -0.184%. Failed: average month minus 3.37 standard errors above zero; profit in the validation period
- **T0002** screened out: average 0.318% a month, lower bound -0.183%. Failed: average month minus 3.37 standard errors above zero
- **T0003** screened out: average -0.201% a month, lower bound -0.987%. Failed: average month minus 3.37 standard errors above zero; profit in the validation period; most years positive
- **T0004** screened out: average -0.061% a month, lower bound -0.813%. Failed: average month minus 3.37 standard errors above zero; most years positive
- **T0005** screened out: average -0.101% a month, lower bound -0.812%. Failed: average month minus 3.37 standard errors above zero; profit in the validation period; most years positive
- **T0006** screened out: average -0.142% a month, lower bound -1.032%. Failed: average month minus 3.37 standard errors above zero; profit in the validation period; most years positive

Free OpenRouter requests: the lab used 14 today; 40 of the day's allowance left afterwards.

## Judge's verdict

_Awaiting the judge._
