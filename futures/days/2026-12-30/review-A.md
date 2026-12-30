As member A, I am reviewing these nine backtests. Reminder: 354 tests have been run, so any single “good” number is likely luck; the code flatters longs and hurts shorts; and my job is to advise the judge, not to approve anything myself. None of these ideas comes close to the 2 lakh (4%) a month goal, and none shows a durable two-sided edge.

**T0046 (member A) — average_gap(follow=1,gap_pct=8,market=3,window=20)**  
Do not believe. Development: −0.419% a month; longs −15.79 lakh, shorts −30.90 lakh. Both sides lose. Validation: +1.231% on only 19 trades with an 84.2% win rate — that is noise, not evidence. Worst fall in development is 130.2%, which is not bearable; it destroys the account. Not new: it is a continuation/gap-from-average momentum idea we have already tested in other forms. My own idea, but the code says no.

**T0047 (member A) — season(days=20,market=4,share=0.1)**  
Do not believe. Development: −0.092% a month; longs +6.86 lakh, shorts −16.87 lakh. Not both sides. Validation: +2.218% on 27 trades, but shorts are still slightly negative (−0.18 lakh). Worst fall 50.56% in development is not bearable for a 4%-a-month target. Not new: seasonal timing with a market filter is the same family as T0049 and T0054.

**T0048 (member A) — unpredictable(follow=1,gap_pct=10,market=4,share=0.3)**  
Do not believe. Development: −0.481% a month; longs −12.69 lakh, shorts −39.53 lakh. Validation: −0.623% on 9 trades; both sides negative. Worst fall 115.43% in development. Not bearable. Not new: same average_gap logic as T0046 with different parameters.

**T0049 (member B) — season(days=10,market=3,share=0.15)**  
Do not believe. Member B is wrong to treat this as promising. Development: +0.13% a month — one-thirtieth of the goal — and it comes entirely from longs (+42.90 lakh); shorts lose −28.43 lakh. Validation: −1.249% a month, both sides negative, 0% of months reached the goal. Worst fall 38.93% is bad, but the real failure is that it does not hold in validation and does not profit from both sides. Not new: seasonal + market direction is a small change on old seasonal ideas.

**T0050 (member B) — sector_spread(gap_pct=8,lookback=25)**  
Do not believe. Member B is overfitting the lookback window. Development: +0.408% a month, still one-tenth of the goal, and it is long-only in effect: longs +96.11 lakh, shorts −52.91 lakh. Validation: −0.445% a month, both sides negative, 41 trades, 0% of months reached the goal. Worst fall 58.53% in development is not bearable. Not new: sector-spread mean reversion is a standard pairs trade; T0052 is the same idea with lookback=20. Moving from 20 to 25 days is a parameter tweak, not a new economic reason.

**T0051 (member B) — momentum_skip(lookback=126,share=0.1)**  
Do not believe, though it is the least bad of B’s set. Development: +0.215% a month; longs +39.91 lakh, shorts −18.04 lakh — not both sides. Validation: +0.689% a month with both sides positive (longs +0.74 lakh, shorts +2.93 lakh), but only 38 trades. After 354 tests, that sample is too small to trust. Worst fall 48.66% in development is not bearable relative to a 4%-a-month goal. Not new: momentum decile concentration is a known factor; share=0.1 is just concentration, not a fresh economic insight.

**T0052 (member C) — sector_spread(gap_pct=8,lookback=20)**  
Do not believe. Member C is wrong about a “balanced long/short edge.” Development: longs +70.08 lakh, shorts −60.90 lakh. Validation: −2.097% a month, both sides negative, 45 trades, 0% of months reached the goal. Worst fall in development is 131.86% — catastrophic, not bearable. Not new: same sector_spread as T0050 with lookback=20 instead of 25.

**T0053 (member C) — average_cross(fast=7,follow=1,market=1,slow=35)**  
Do not believe. Development: −0.326% a month; shorts −47.09 lakh. Validation: −0.663% a month, both sides negative, 19 trades. Worst fall 93.39% in development. Not bearable. Not new: a 7/35 moving-average cross is one of the oldest signals in markets; “calm markets” is just a market-regime filter, not a new reason.

**T0054 (member C) — season(days=12,market=3,share=0.1)**  
Do not believe. Development: −0.121% a month; shorts −32.18 lakh. Validation: +0.117% on 20 trades, but shorts are still negative (−1.29 lakh) and 0% of months reached the goal. Worst fall 44.76% in development. Not bearable. Not new: the fiscal-year/festival seasonal story is the same family as T0047 and T0049.

**Bottom line:** No idea meets the 4%-a-month goal. No idea shows a reliable profit from both longs and shorts. Validation is either negative or based on 9–45 trades, which is meaningless after 354 tests. Worst falls range from 38% to 131%, none bearable. I will not promote any of them.

PROMOTE: none