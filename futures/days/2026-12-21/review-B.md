As member B, my read is that none of these six ideas should be promoted. With 131 tests already counted, the best development numbers are almost certainly flattered by multiple comparisons, and the validation cuts are mostly negative or too thin to trust. The goal is 2 lakh INR (4%) a month; the best development result is 0.731% a month, and no idea holds that in validation. I will not vote for my own ideas just because they are mine.

**T0001 (member A): sector_spread(gap_pct=5,lookback=15)** — I do not believe it.  
- Both sides? No. Development profit comes almost entirely from longs (+85,37,621 INR); shorts lose −5,88,615 INR. In validation both sides lose.  
- Validation? No. It collapses from +0.731%/month to −1.273%/month, 0% of months reach the goal, and win rate falls to 0.389 on only 54 trades.  
- Worst fall bearable? No. 28.42% is about seven months of the 2 lakh goal.  
- Really new? Sector-relative mean reversion is an old economic idea; gap_pct=5 and lookback=15 look like parameter picks. Member A is wrong to present this as robust.

**T0002 (member A): shock_follow(atrs=2)** — I do not believe it on this evidence.  
- Both sides? Development yes (longs +23,11,225, shorts +6,84,464), but validation no: longs −1,50,010, shorts +5,62,872. The validation return is carried by the short side on only 24 trades.  
- Validation? +1.245%/month looks better than the others, but 24 trades is not evidence; 14% of months reaching the goal on such a small sample is meaningless.  
- Worst fall bearable? 15.95% development drawdown is roughly four months of the goal; tolerable only if the edge were real, which the validation does not establish.  
- Really new? “ATR-volume shocks” and “institutional flow alignment” are vague stories. With so few validation trades, this looks like a lucky split rather than a discovered edge.

**T0003 (member A): market_direction(window=50)** — I do not believe it; member A is plainly wrong to think regime alignment fixes this.  
- Both sides? No. Development longs +20,42,559, shorts −40,84,682. Validation both sides negative.  
- Validation? No: −0.614%/month, 0% of months reach the goal.  
- Worst fall bearable? No. 105.26% development drawdown destroys the account.  
- Really new? Trend filtering is common, and here it simply routes capital into a short side that gets crushed in a long-flattered large-cap universe.

**T0004 (member B, mine): sector_spread(gap_pct=5,lookback=20)** — I do not believe it.  
- Both sides? No. Development longs +41,02,202, shorts −47,56,778. Validation longs −1,98,294; shorts +2,44,269 on only 54 trades.  
- Validation? +0.339%/month but 0% of months reach the goal.  
- Worst fall bearable? No. 44.7% is more than eleven months of the goal.  
- Really new? No. It is a small parameter change from T0001 (lookback 15→20, target 3R→2.5R). Rule 3 warns against preferring small changes over economic reasoning, and the code shows this variant does not work.

**T0005 (member B, mine): strong_dip(lookback=126,share=0.15)** — I do not believe it.  
- Both sides? No. Development longs +28,09,525, shorts −37,45,153. Validation longs −5,23,746.  
- Validation? No: −0.526%/month, 0% of months reach the goal, 37 trades.  
- Worst fall bearable? No. 79.97% is catastrophic, about twenty months of the goal.  
- Really new? Dip/momentum resumption is a known idea; lookback=126 and share=0.15 are parameter choices. The short side bleeds because the universe flatters longs.

**T0006 (member B, mine): market_direction(window=63)** — I do not believe it.  
- Both sides? No. Development longs +7,84,916, shorts −23,04,732. Validation both sides negative.  
- Validation? No: −0.794%/month, 0% of months reach the goal, 32 trades.  
- Worst fall bearable? No. 60.02% is about fifteen months of the goal.  
- Really new? No. It is a small change from T0003 (window 50→63, target 3R→2R) with the same failure mode: shorting into a long-biased large-cap sample.

My advice to the judge is to reject all six. No idea reaches the 4%/month goal in development, none holds up in validation, the short side consistently loses in development, and the worst falls are far too large relative to the target. This is paper trading only; no real-money advice or promise is implied.

PROMOTE: none