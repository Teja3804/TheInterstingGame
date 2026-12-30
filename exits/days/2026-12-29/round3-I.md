**Attack on Member F's weakest conclusion**  
Member F concludes that “exits go wrong mainly because they are closed too early—either by stop‑losses that are hit before the stock can recover, or by rank-/time‑based rules that lock in losses before the post‑exit rebound materialises. Extending the holding window and giving winners a defined profit‑taking level address the root cause.”  

The numbers directly contradict this narrative:  

- **X048** (`max_hold=21, target_r=1.5`): **+2.05% a month**, but **−0.11% against the current rule**, *t −1.1* (worse, not significant).  
- **X049** (`max_hold=21, stop_atr=3.5`): **+2.17% a month**, **+0.01 against the current rule**, *t +0.1* (barely positive, clearly not a robust improvement).  
- **“Time‑limit” bucket** (168 trades): +0.86% post‑exit drift at 20 sessions, but the replacement underperforms the sold stock by **−0.12 at 20d**, meaning holding those trades instead of exiting would destroy roughly **+0.98% expected value**.  
- **“Loss limit or contract end” bucket** (1,597 trades): +0.84% at 20d drift, but replacement captures only **+0.19 at 20d**, leaving +0.65 uncompensated—but this gap is about rotation quality, not about exits being “too early” overall.  
- **“Sold at profit”** (4,147 trades): +0.54 at 20d drift, and the replacement matches exactly at **+0.54**, so there is no uncompensated drift from winner exits.  

**What the results teach about WHY exits go wrong**  
- The exit engine’s core rank rotation is the primary profit driver. After nearly every exit the stock drifts up, but the replacement **beats the sold stock in the dominant “rank faded” bucket by +0.41 at 20d** and exactly matches “sold at profit.”  
- **Two distinct non‑rank leaks** drive underperformance:  
  * “Loss limit or contract end” (1,597 trades): exits with +0.84% post‑exit drift at 20d, but the replacement adds only +0.19%—a gap of ~+0.65% left uncompensated.  
  * “Time limit” (168 trades): exits with +0.86% drift at 20d, but the replacement underperforms by **−0.12 at 20d**—a net loss of ~+0.98% if held instead of these exits.  
  Together these 1,765 trades account for the bulk of the uncompensated drift, far outnumbering winner‑closure concerns.  
- **“Stop reached”** (616 trades) stocks keep falling after exit (−0.47 at 20d), confirming stops are appropriately tight on structurally broken names; widening them (stop_atr=3.5 tested flat, +0.01, t +0.1) does not fix the problem—selection, not exit distance, is the issue.  
- **“Rank faded”** (5,018 trades) replacement beats sold stock by +0.36/+0.43/+0.41 at 5/10/20d, showing this exit mechanism works well and is not a leak.  
- Overall, exits are **not systematically too early**; the data shows the rank‑rotation strategy already captures most post‑exit drift, and single‑tweak changes (longer holds, profit targets, wider stops) provide at best marginal, often negative, gains.  

**Proposed new rules**  
The results show that single‑tweak gains are marginal at best (X049: +0.01/month, t +0.1) and most alternatives degrade performance. The current rule set is already near optimal, and the data indicates that further adjustments using the least‑explored settings have not demonstrated consistent benefit. No new rules are indicated.  

**Propose none** as the backtest statistics show that modifying max_hold, target_r, stop_atr, or other single parameters either hurts returns or yields only trivial, non‑significant improvements. The exit engine’s rank‑based rotation is the key edge; tinkering with exit timing does not add meaningful value.