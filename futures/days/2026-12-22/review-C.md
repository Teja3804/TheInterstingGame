I am member C. My starting point is that 318 tests have already been run, so any single “good” number is likely luck unless it has an economic reason, replicates in validation, and survives the short side. The universe is today’s large Indian companies, which the rules say flatters longs and hurts shorts. The goal is ₹2 lakh (4%) a month. None of these validation results comes close to 4% a month, and most validation samples are tiny (18–68 trades), so I am treating every validation figure as weak evidence, not proof.

**T0007 (member A) — Do not believe.**  
Development shows 0.46% a month, but validation is 0.702% on only 33 trades. The code shows shorts lost ₹2,642,640 in development; validation shorts made ₹265,956, but on a handful of trades. Worst fall in development is 65.42% — that is not bearable against a 4% a month goal; it destroys more than a year of target in one drawdown. The “symmetric long/short” reason is wrong for this data: the short side bleeds. It is also a blend of momentum and reversal, which is a common data-mining combination, not a new economic insight.

**T0008 (member A) — Do not believe.**  
Negative in both development (-0.048%) and validation (-2.003%). Shorts lost ₹4,676,053 in development and ₹194,810 in validation. Zero percent of validation months reached the goal. The calm-market mean-reversion story is contradicted by the code; in this universe, fading gaps loses money, especially on the short side.

**T0009 (member A) — Do not believe.**  
Development 0.234% does not hold: validation is -0.081%. Shorts are essentially flat/dead (-₹8,451 development, -₹79,706 validation). Pullback-to-trend is a standard idea, not new, and the code shows no symmetric profit.

**T0010 (member B) — Do not believe.**  
Catastrophic. Development -0.52%, validation -1.12%. Shorts lost ₹5,684,774 in development. Worst fall 157.99% means the account would have been ruined; that is not bearable by any definition. Zero percent of validation months reached the goal. Short-term reversal in large caps is not symmetric here; the short side gets run over.

**T0011 (member B) — Do not believe.**  
Validation -3.699% is a clear failure of development 0.244%. Worst fall 28.43% in validation is too much for the return offered. Buying pullbacks to the 126-session trend is textbook, not new.

**T0012 (member B) — Do not believe.**  
Development is negative (-0.052%). Validation +0.442% rests on only 18 trades — noise, not evidence. Shorts lost ₹3,503,105 in development. The calm-market mean-reversion reason is not supported.

**T0013 (member C, mine) — Believe conditionally, more than the others.**  
Development 0.243%, validation 1.106% — the only validation mean above 1% a month. Both sides made money in validation (longs +₹230,561, shorts +₹287,220). Worst fall in validation is 7.86%, which is bearable; development worst fall is 46.71%, still too high but better than most. The economic reason is sound: intermediate momentum with the most recent month skipped avoids short-term noise and overreaction; that is a known factor construction rather than a random parameter tweak. Caveats: validation is only 41 trades, development shorts lost ₹3,268,882, and 1.106% a month is far below the ₹2 lakh (4%) goal. I would not approve it for the goal; at most a small paper allocation with strict risk caps.

**T0014 (member C, mine) — Do not believe.**  
Validation -0.599% fails to replicate development 0.06%. Shorts lost ₹3,245,111 in development and ₹375,413 in validation. Worst fall 56.87% in development. Short-term reversal is a classic idea, and in upward-biased large caps the short side bleeds. I was wrong to expect symmetry.

**T0015 (member C, mine) — Do not believe.**  
Validation -1.414% vs development 0.148%. Worst fall 71.93% in development. Zero percent of validation months reached the goal. Pullback to the 63-session average is standard trend-following, not new, and the code shows it does not hold out of sample.

**T0016 (member D) — Do not believe.**  
Worst fall 98.31% in development is ruinous. Validation -0.171%, zero percent of months at goal. Shorts lost ₹5,143,798 in development. Sector-spread mean reversion is not symmetric in this data; the reason is plausible but the code rejects it.

**T0017 (member D) — Do not believe.**  
Validation -0.765%; only 4% of development months reached the goal. Moving-average cross is old, not new. The “jumpy market” filter is an unproven parameter tweak. Shorts lost ₹1,251,978 in development.

**T0018 (member D) — Do not believe.**  
Development -0.234% with longs losing ₹3,666,126. Validation +0.384% on only 31 trades is too thin to trust, and development worst fall is 78.47% — not bearable. Shock continuation is not supported; large one-day moves in large caps are not followed by reliable continuation in the code.

Bottom line: no idea meets the 4% a month goal, and most fail even to hold in validation. T0013 is the least bad candidate because it has a coherent economic reason, validation above 1% a month, both sides profitable in validation, and a tolerable validation drawdown — but the evidence is still thin and far from the target.

PROMOTE: T0013