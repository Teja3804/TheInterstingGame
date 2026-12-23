# Futures lab, 2026-12-23 (India)

Long and short stock futures, PAPER plan. Every number is a **BACKTEST** on 155 stocks after charges. Goal: 4% a month. Nothing is traded.

**On trial in the account now** (development period): 1.872% a month (best 13.96, worst -8.53), 30% of months reached the goal, worst fall 29.25%, 3257 trades, win rate 0.558, profit from longs 6,463,596 and shorts 9,188,888 INR.

## Today's ideas

| Id | By | Idea | Development, a month | Validation, a month | Months at goal | Worst fall | Trades |
|---|---|---|---:|---:|---:|---:|---:|
| T0019 | A | `momentum(lookback=63,share=0.1)|stop=2ATR|target=3R|hold=15` | -0.526% | 0.517% | 18% | 140.68% | 1418 |
| T0020 | A | `breakout(window=20)|stop=2ATR|target=3R|hold=10` | -0.733% | -0.86% | 12% | 162.81% | 1753 |
| T0021 | A | `season(days=20,market=0,share=0.1)|stop=2.5ATR|target=3R|hold=15` | -0.022% | 1.889% | 9% | 36.69% | 963 |
| T0022 | B | `breakout(window=30)|stop=2.5ATR|target=3R|hold=12` | -0.734% | -0.337% | 12% | 197.23% | 1405 |
| T0023 | B | `macd_turn()|stop=2ATR|target=2.5R|hold=15` | -0.4% | -0.206% | 12% | 117.25% | 1464 |
| T0024 | B | `season(days=10,market=0,share=0.15)|stop=2.5ATR|target=3R|hold=12` | 0.305% | 2.903% | 13% | 45.96% | 1159 |
| T0025 | C | `season(days=10,market=1,share=0.1)|stop=2.5ATR|target=3R|hold=15` | 0.189% | -0.483% | 7% | 37.72% | 556 |
| T0026 | C | `breakout(window=55)|stop=2.5ATR|target=3R|hold=18` | -0.644% | -1.663% | 12% | 151.15% | 1012 |
| T0027 | C | `average_gap(follow=1,gap_pct=5,market=0,window=20)|stop=2.5ATR|target=3R|hold=15` | -0.433% | -0.711% | 18% | 205.54% | 1229 |

- **T0019**: Intermediate-term relative strength persists in large Indian caps as institutional flows chase recent outperformers.
- **T0020**: Breaks above or below the prior month's range capture emerging trends in liquid large caps before the broader market reacts.
- **T0021**: Seasonal institutional flows create repeatable relative strength and weakness in large Indian caps at this time of year.
- **T0022**: Breakouts capture directional conviction from congestion resolution; shorting symmetric breakdowns balances the edge across long and short sides.
- **T0023**: MACD histogram sign change mechanically identifies momentum shifts, providing a balanced long/short entry point without look-ahead bias.
- **T0024**: Seasonal tendencies in Indian large-caps cause predictable out/underperformance versus the market at specific times of year, offering a neutral-alpha edge.
- **T0025**: Indian calendar effects (budget, monsoon, festivals, earnings) persist when traded only in calm markets that let seasonal flows dominate noise.
- **T0026**: Quarterly-range breakouts capture institutional repositioning momentum; symmetric rules ensure shorts contribute equally in downtrends.
- **T0027**: Trend-following extensions (gap from 20-day average in trend direction) exploit institutional chasing and short-covering; symmetric long/short avoids the long-only bias of prior tests.

Members' votes: A: T0024, B: T0024/T0021, C: T0024.

## Gate

327 tests counted; every one raises the bar.
- **T0019** screened out: average -0.49% a month, lower bound -1.643%. Failed: average month minus 3.61 standard errors above zero; most years positive
- **T0020** screened out: average -0.733% a month, lower bound -1.731%. Failed: average month minus 3.61 standard errors above zero; profit in the validation period; most years positive
- **T0021** screened out: average 0.025% a month, lower bound -0.732%. Failed: average month minus 3.61 standard errors above zero; most years positive
- **T0022** screened out: average -0.729% a month, lower bound -1.683%. Failed: average month minus 3.61 standard errors above zero; profit in the validation period; most years positive
- **T0023** screened out: average -0.401% a month, lower bound -1.258%. Failed: average month minus 3.61 standard errors above zero; profit in the validation period; most years positive
- **T0024** screened out: average 0.372% a month, lower bound -0.451%. Failed: average month minus 3.61 standard errors above zero
- **T0025** screened out: average 0.169% a month, lower bound -0.346%. Failed: average month minus 3.61 standard errors above zero; profit in the validation period; most years positive
- **T0026** screened out: average -0.66% a month, lower bound -1.584%. Failed: average month minus 3.61 standard errors above zero; profit in the validation period; most years positive
- **T0027** screened out: average -0.435% a month, lower bound -1.513%. Failed: average month minus 3.61 standard errors above zero; profit in the validation period; most years positive

Free OpenRouter requests: the lab used 15 today; 45 of the day's allowance left afterwards.

## Judge's verdict

Nine ideas from A, B and C; D's proposal was lost to a rate limit (HTTP 429) and D wrote no review. The gate screened out all nine: nothing was approved, waiting or a copy, so the PAPER account still trades only the nightly ranking. All results reproduce on re-run and the gate looks right: at 327 counted tests z is 3.61, and T0024's lower bound of -0.451% a month (BACKTEST) follows from its 224 months.

All three members voted for T0024 season(10). Its validation was +2.903% a month with both sides profitable (BACKTEST), but on 7 months and 47 trades (t 2.16), far short of the bar; development was only +0.305% a month with shorts losing 1,812,743 INR (BACKTEST). T0021's validation short profit was 13,404 INR (BACKTEST), effectively nothing, as C said. All nine ideas lost on the short side in development, and six had development worst falls above 100% of test capital (BACKTEST), which would have ruined the account.

A and B read market=0 as "calm"; it means any market, and B built its case for T0024 on that. C read most carefully.

Promoted to PAPER: none · Retired: none

Members (revealed): A = openrouter/nvidia/nemotron-3.5-super-vl:free, B = openrouter/nvidia/nemotron-3.5-lightning:free, C = openrouter/nvidia/nemotron-3-ultra-550b-a55b:free, D = openrouter/z-ai/glm-5.3:free
