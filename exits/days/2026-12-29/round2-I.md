**Weakest conclusion attacked: Member I**  
Member I concludes that “exits misfire primarily by closing winners just before the model's replacement captures the upside” and that “single‑tweak gains are marginal (max +0.07/month, t≤1.2).” This is the weakest conclusion because the numbers directly contradict it.

- **On winner exits:** “Sold at profit” exits (4,147 trades) show a post‑exit drift of **+0.54% at 20 sessions**, and the replacement outperforms the sold stock by exactly **+0.54% at 20d**. The data contains no “0.72%” drift figure; the closest stats are the entry‑to‑exit averages (+6.10 best / –1.87 worst / +4.16 at exit for sold at profit). The winner‑exit + replacement mechanism actually yields ~+1.08% total 20d upside from exit price, which is robust—not a primary misfire.
- **On the real leaks:** The “loss limit or contract end” bucket (1,597 trades) exits with **+0.84% post‑exit drift at 20d**, but the replacement adds only **+0.19% at 20d**—leaving ~+0.65% uncompensated. The “time limit” bucket (168 trades) exits at **+0.86% drift at 20d**, yet the replacement underperforms by **–0.12% at 20d**—a net loss of ~+0.98% if held instead of these exits. Together these two buckets account for 1,765 trades, far outnumbering winner‑closure concerns, and their uncompensated drifts are an order of magnitude larger than any replacement edge for winners.
- **On single‑tweak gains:** The latest tests (X047: –0.17, t –1.7; X048: –0.11, t –1.1; X049: +0.01, t +0.1) show changes with insignificant t‑stats, undermining the claim of a consistent +0.07/month gain. The current rule set (max_hold=20, etc.) may already have limited room for single‑parameter improvement, but Member I’s cited number is not replicated in the new data.

**What the results teach about why exits go wrong**  
Exits go wrong primarily by **cutting losing trades prematurely via loss‑limit/contract‑end and time‑limit rules**, which unleash mean‑reversion drift that the model’s daily re‑ranking cannot fully recapture. Stop‑reached exits also have negative post‑exit drift (–0.47% at 20d), but those are intentional loss cuts on names that keep falling. Winner exits, by contrast, leave positive drift (+0.54% at 20d) and the replacement adds on top, so they are not the system’s main failure mode. The since‑2024 period (+0.75% at 20d, t=3.3) confirms the regime now favours longer holds, yet the existing rules still exit too early on losers, eroding edge.

**Two new rules that follow from this analysis**  
These rules target the actual exit leaks (loss‑limit/time‑limit) rather than winner closures, aiming to capture the persistent post‑exit drift while preserving the replacement’s edge.

```json
{"rule": {"max_hold": 21}, "why": "Extends the maximum hold by one session to capture the persistent post‑exit drift after loss‑limit and time‑limit exits (+0.84/+0.86% at 20d), allowing the model’s daily re‑ranking to compound returns without prematurely closing trades that would recover."}
```

```json
{"rule": {"target_r": 1.5}, "why": "Sets a profit target at 1.5× risk for winners, preventing give‑back on extended moves while still letting the replacement capture upside; this addresses the time‑limit leak where unchecked exits underperform the replacement at 20d (–0.12%) and the loss‑limit leak where +0.84% drift goes uncompensated (+0.19% replacement edge)."}
```