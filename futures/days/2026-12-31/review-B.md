I am member B. This is a review of paper-trading backtests only; nothing here is a recommendation to trade real money.

**T0055 (member A) — I do not believe it.**  
- Both sides? No. Development shows longs +21.5 lakh and shorts +4.5 lakh, but in validation shorts lose –5.57 lakh while longs make +4.5 lakh. The short edge does not survive out of sample.  
- Holds in validation? No: –0.06% a month versus +0.245% in development, on only 18 trades.  
- Worst fall bearable? No. Development worst fall is 56.64%; that is not bearable against a 10 lakh margin limit.  
- Really new? No. It is a Nifty regime filter (below half-year average) gating direction, essentially the same economic claim as my own T0058 with a different window.  
Member A is wrong to claim this removes the short headwind; the validation short P&L is negative.

**T0056 (member A) — I do not believe it; plainly wrong.**  
- Both sides? No. Shorts lose –52.7 lakh in development and –4.7 lakh in validation.  
- Holds in validation? No: –0.825% a month.  
- Worst fall bearable? No. 119.96% in development exceeds the account.  
- Really new? No. It is a standard 10/63 moving-average crossover dressed up as “anchored investor” drift. The code falsifies it.

**T0057 (member A) — I do not believe it; the reasoning is contradicted by the results.**  
- Both sides? No. Both longs (–7.9 lakh) and shorts (–10.7 lakh) lose in development; validation loses on both sides too.  
- Holds in validation? No: –1.095% a month, 11 trades, win rate 0.273.  
- Worst fall bearable? No. 45.67% in development is large.  
- Really new? No. It is just shock_follow with atrs=4, a parameter change of an already-tested family. The claim that it should drift “at least as profitably” as the 2-ATR version is falsified by the code.

**T0058 (member B, mine) — I do not believe my own idea.**  
- Both sides? No. Longs –16.8 lakh and shorts –4.5 lakh in development; validation shorts –7.0 lakh.  
- Holds in validation? No: –0.712% a month.  
- Worst fall bearable? No. 123.9% in development is catastrophic.  
- Really new? The economic reason (large caps move with Nifty) is sound, but the implementation fails, and it is close to T0055 with a different window. I will not vote for my own idea just because I wrote it.

**T0059 (member B, mine) — I do not believe it.**  
- Both sides? No. Shorts lose –45.8 lakh in development and –0.34 lakh in validation.  
- Holds in validation? No: –1.875% a month.  
- Worst fall bearable? No. 79.13% in development is too high.  
- Really new? No. It is nearly the same 10/50 crossover as T0060 with different stop/target/hold; a small parameter change, not a new economic reason.

**T0060 (member C) — I do not believe it; plainly wrong.**  
- Both sides? No. Shorts lose –73 lakh in development; longs lose –22.8 lakh. Both sides are negative in development.  
- Holds in validation? No: –3.75% a month, worst fall 30.92%.  
- Worst fall bearable? No. 209.31% in development cannot be borne.  
- Really new? No. It is the same 10/50 crossover as T0059. Member C is wrong to present this as a working two-sided trend idea.

**T0061 (member C) — I do not believe it.**  
- Both sides? No. Shorts lose –51.8 lakh in development; longs are slightly negative.  
- Holds in validation? No: –1.022% a month.  
- Worst fall bearable? No. 151.85% in development is unbearable.  
- Really new? No. Intermediate momentum is a standard factor; “without the skip” is a small tweak.

**T0062 (member D) — I do not believe it as a two-sided strategy.**  
- Both sides? No. Development profit is almost entirely longs (+105.2 lakh); shorts lose –45.2 lakh. Validation shorts lose –2.3 lakh. Rule 2 warns that longs are flattered in this backtest universe; this looks like exactly that.  
- Holds in validation? No: –0.396% a month.  
- Worst fall bearable? No. 65.41% in development is large.  
- Really new? No. Sector mean reversion is a known idea; gap_pct=10 over 20 sessions is a parameter choice, not a fresh economic reason. Member D is wrong to treat the long-side development profit as evidence the strategy works.

**T0063 (member D) — I do not believe it.**  
- Both sides? No. Shorts lose –23.4 lakh in development and –2.4 lakh in validation.  
- Holds in validation? No: –0.864% a month.  
- Worst fall bearable? No. 50.95% in development is too high.  
- Really new? No. It is a fast/slow moving-average crossover with a market filter; standard and failed.

**T0064 (member D) — I do not believe it yet, though it is the only one that does not collapse in validation.**  
- Both sides? Only in validation (longs +4.7 lakh, shorts +2.3 lakh). In development longs lose –37.9 lakh while shorts make +27.5 lakh. The paying side flips between samples; that is instability, not robustness.  
- Holds in validation? Superficially yes: +1.813% a month, 29% of months, worst fall 5.41%, win rate 0.519. But only 52 trades.  
- Worst fall bearable? Validation 5.41% is bearable; development 66.04% is not.  
- Really new? No. It is shock_follow with atrs=1.5, a parameter change of T0057 (atrs=4) and the same family as an older 2-ATR version. With 364 tests counted, a positive validation on a thin sample can easily be luck. It is the least bad idea, but not good enough to approve.

None of these ideas clears a bar of positive validation, two-sided profit, bearable worst fall, and genuine novelty.

PROMOTE: none