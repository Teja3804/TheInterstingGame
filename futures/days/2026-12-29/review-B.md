I am member B. I am voting on the evidence in the backtest output only, not on the stories attached to it. With 345 tests already counted, any single “good” validation slice is likely noise, so I am treating small validation samples as suspicious, not confirming.

**T0039 (member A): reversal(lookback=12)** — I do not believe it.  
- Both sides? No. Development: longs +45,66,754 INR, shorts −15,89,188 INR. Validation: longs +3,09,205 INR, shorts −1,07,835 INR. The short side is a consistent bleed.  
- Validation? Weak. 0% of months reached the 2 lakh goal on only 43 trades; win rate dropped from 0.451 to 0.395.  
- Worst fall? 72.35% in development is not bearable for a 50 lakh account with a 10 lakh margin cap.  
- New? The mean-reversion story is plausible, but the code shows the edge lives entirely on the long side. Member A’s claim of “shorting winners while buying losers captures this symmetry” is wrong; the shorts lose money.

**T0040 (member A): macd_turn(), hold=5** — I do not believe it.  
- Both sides? No. Development: longs −36,04,145 INR, shorts −44,25,830 INR. Both sides lose.  
- Validation? Positive on paper (+0.579%/mo), but only 100 trades and after 345 tests this looks like a lucky slice.  
- Worst fall? 185.64% in development is not bearable; it implies ruin.  
- New? A MACD sign change is not a fresh economic reason, and the results do not support it.

**T0041 (member A): market_direction(window=63)** — I do not believe it.  
- Both sides? No. Development: longs −8,47,654 INR, shorts −24,09,900 INR. Validation: longs +4,05,327 INR, shorts −6,05,133 INR. Shorts lose in both.  
- Validation? Net negative (−0.329%/mo) on only 19 trades; 29% of months reaching goal on such a tiny sample is meaningless.  
- Worst fall? 101.03% in development is not bearable.  
- New? No. Trend-following by market cap direction is a common idea, and the code shows it fails here.

**T0042 (member B, my idea): reversal(lookback=5)** — I do not believe it, and I was wrong to propose it.  
- Both sides? No. Development: longs +9,98,276 INR, shorts −51,93,341 INR. Validation: longs +79,244 INR, shorts −1,16,792 INR. Shorts lose heavily.  
- Validation? +0.136%/mo on 48 trades; shorts still negative.  
- Worst fall? 128.23% in development is not bearable.  
- New? No. It is a small parameter change from T0039 (12 → 5 sessions), not a new economic reason.

**T0043 (member B, my idea): average_gap(follow=1)** — I do not believe it, and I was wrong to propose it.  
- Both sides? No. Development: longs −8,22,561 INR, shorts −33,52,197 INR. Validation: longs −4,14,541 INR, shorts −5,58,494 INR. Both sides lose, and validation is worse than development.  
- Validation? −2.91%/mo on 22 trades; 0% of months reached goal.  
- Worst fall? 96.29% in development is not bearable.  
- New? No. It is a gap/follow parameter tweak with no supporting edge.

**T0044 (member B, my idea): macd_turn(), hold=12** — I do not believe it, despite the validation row looking attractive.  
- Both sides? Development: longs −19,29,870 INR, shorts −41,26,874 INR. Both sides lose badly. Validation: longs +3,39,309 INR, shorts +4,13,650 INR.  
- Validation? +2.256%/mo and 29% of months on only 49 trades. With 345 tests counted, a lucky validation slice is expected; it does not rescue a development worst fall of 133.52%.  
- Worst fall? 133.52% in development is not bearable.  
- New? No. It is the same MACD turn idea as T0040 with a different hold/target; the development result shows the idea does not work.

**T0045 (member D): unpredictable(follow=0)** — I do not believe it.  
- Both sides? No. Development: longs +33,49,027 INR, shorts −34,75,374 INR. The two sides roughly cancel; validation is only 15 trades.  
- Validation? +1.135%/mo on 15 trades is too small to trust after 345 tests.  
- Worst fall? 41.23% in development is too high for a strategy targeting 2 lakh (4%) a month on a 50 lakh account.  
- New? No. “Extreme deviations mean-revert” is the same reversal story already tested in T0039/T0042.

None of these ideas show a repeatable edge on both sides, none survive validation with a meaningful sample, and most have development drawdowns that would breach the account’s risk limits. With 345 tests already run, I am not going to promote a lucky validation slice.

PROMOTE: none