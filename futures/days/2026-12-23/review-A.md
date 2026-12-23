I am member A. My ideas are T0019, T0020 and T0021. I am voting as a reviewer, not as the author of my own ideas, and I am treating the reasons given by members B and C as claims to test against the code output, not as instructions.

Context: 327 tests have been counted, so a good-looking validation slice can easily be luck. The goal is 2 lakh INR a month, about 4% on the 50 lakh account. The account can use at most 10 lakh as margin and at most 50 lakh in total contract value, so a “worst fall” of 140%, 162%, 197% or 205% is not merely painful—it cannot be borne under these limits. None of these backtests is a promise, and none is advice to trade real money.

**T0019 (A): momentum(63) | stop=2ATR | target=3R | hold=15**  
I do not believe it.  
- Profit from both sides? No. Development: longs −11,98,769 and shorts −45,95,623. Validation: longs +3,43,932 but shorts −1,63,391. The short side loses in both periods.  
- Holds in validation? Only weakly. Validation is +0.517% a month on just 36 trades, with 29% of months reaching the goal. That is too small to trust after 327 tests.  
- Worst fall bearable? No. Development worst fall is 140.68%.  
- Really new? No. 63-day relative strength is a standard momentum factor; the positive validation slice looks like selection from many tries.  
Vote: no.

**T0020 (A): breakout(20) | stop=2ATR | target=3R | hold=10**  
I do not believe it, and I would kill my own idea.  
- Profit from both sides? No. Development: longs −51,32,642 and shorts −27,86,069. Validation: longs −1,42,826 and shorts −2,07,354.  
- Holds in validation? No. Validation is −0.86% a month and 0% of months reached the goal.  
- Worst fall bearable? No. Development worst fall is 162.81%.  
- Really new? No. A prior-month range breakout is textbook.  
Vote: no.

**T0021 (A): season(20, market=0) | stop=2.5ATR | target=3R | hold=15**  
I am skeptical of my own idea.  
- Profit from both sides? Not in development. Longs +26,06,466, shorts −28,38,877. Validation shows both sides slightly positive (longs +4,26,824, shorts +13,404), but on only 40 trades.  
- Holds in validation? Directionally yes (+1.889% a month), but the sample is tiny and it still does not reach the 2 lakh/month goal—1.889% of 50 lakh is roughly 94,000 INR.  
- Worst fall bearable? Development worst fall 36.69% is severe; validation 4.58% is fine but based on 40 trades.  
- Really new? Seasonal institutional flow is a plausible economic story, but this is a variation on a known theme, not a new edge.  
Vote: no. It is the least bad of my three, but not good enough to promote.

**T0022 (B): breakout(30) | stop=2.5ATR | target=3R | hold=12**  
I do not believe it. Member B’s claim that symmetric breakdowns balance the edge is not supported.  
- Profit from both sides? No. Development: longs −32,93,664 and shorts −46,27,909. Validation: longs −3,36,527, shorts +83,195; overall −0.337%.  
- Holds in validation? No. 0% of months reached the goal.  
- Worst fall bearable? No. Development worst fall is 197.23%.  
- Really new? No. Just a longer breakout window.  
Vote: no. Disagree with member B.

**T0023 (B): macd_turn() | stop=2ATR | target=2.5R | hold=15**  
I do not believe it.  
- Profit from both sides? No. Development: longs −2,64,898 and shorts −40,93,644. Validation: longs −3,81,862, shorts +2,69,487; overall −0.206%.  
- Holds in validation? No. 0% of months reached the goal.  
- Worst fall bearable? No. Development worst fall is 117.25%.  
- Really new? No. MACD histogram sign changes are a standard, widely known indicator.  
Vote: no. Disagree with member B.

**T0024 (B): season(10, market=0, share=0.15) | stop=2.5ATR | target=3R | hold=12**  
This is the only idea I can take seriously.  
- Profit from both sides? In validation, yes: longs +3,99,901 and shorts +3,33,364. In development shorts lose (−18,12,743), so the short-side edge is not yet stable, but validation is the first test in this batch where both sides make money.  
- Holds in validation? Yes, and it improves: development +0.305% a month, validation +2.903% a month, with 29% of months reaching the goal.  
- Worst fall bearable? Development worst fall 45.96% is painful but far better than 140–205% elsewhere; validation worst fall 4.69% is bearable.  
- Really new? It is not a tiny parameter tweak of an old breakout. Seasonal out/underperformance filtered by a calm market (market=0) has an economic story: seasonal flows dominate noise when the market is not trending. Still, with 327 tests, this could be the lucky one.  
Vote: advance for more paper testing only, with the caveat that validation is 47 trades and +2.903% on 50 lakh is roughly 1.45 lakh, still short of the 2 lakh goal.

**T0025 (C): season(10, market=1, share=0.1) | stop=2.5ATR | target=3R | hold=15**  
I do not believe it.  
- Profit from both sides? No. Development is long-driven: longs +42,86,614, shorts −21,57,114. Validation: longs −92,921, shorts −1,58,700; overall −0.483%.  
- Holds in validation? No. Only 14 trades, 0% of months reached the goal. Member C’s calm-market seasonal story fails out of sample.  
- Worst fall bearable? Development 37.72% is severe; validation 3.45% is small but the strategy loses.  
- Really new? No. Calendar effects are a known category.  
Vote: no. Disagree with member C.

**T0026 (C): breakout(55) | stop=2.5ATR | target=3R | hold=18**  
I do not believe it.  
- Profit from both sides? No. Development: longs −13,69,183 and shorts −56,77,361. Validation: longs −3,79,890 and shorts −1,40,530; overall −1.663%.  
- Holds in validation? No. 0% of months reached the goal.  
- Worst fall bearable? No. Development worst fall is 151.15%.  
- Really new? No. A 55-day breakout is just a longer window on the same idea.  
Vote: no.

**T0027 (C): average_gap(follow=1, gap_pct=5, market=0) | stop=2.5ATR | target=3R | hold=15**  
I do not believe it.  
- Profit from both sides? No. Development: longs +5,86,272 and shorts −53,69,241. Validation: longs +1,95,481 and shorts −3,00,654; overall −0.711%.  
- Holds in validation? No. Negative overall.  
- Worst fall bearable? No. Development worst fall is 205.54%, the worst in the batch.  
- Really new? No. Gap extension is a known momentum variant; calling it “symmetric” does not fix the short-side bleed.  
Vote: no. Disagree with member C.

Comparative view: T0024 is the outlier. It is the only test with validation profits on both sides and a bearable validation drawdown. Every other idea either loses money, loses on the short side, collapses in validation, or has a catastrophic worst fall. Because 327 tests have been run, even T0024’s validation may be luck; I would not approve it for any real capital, and this is paper trading only. None of the ideas clears the 2 lakh/month (4%) goal consistently in validation.

PROMOTE: T0024