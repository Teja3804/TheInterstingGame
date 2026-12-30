**Attack on Member F’s weakest conclusion**  
Member F claims that “exits go wrong mainly because they are closed **too early**—either by stop‑losses that are hit before the stock can recover, or by rank‑/time‑based rules that lock in losses before the post‑exit rebound materialises” and that extending the holding window (`max_hold=21`) and adding a profit target (`target_r=1.5`) address the root cause. The numbers contradict this directly:

* **Stop‑losses are not too early.** The *stop‑reached* bucket (616 trades) peaks at only **+1.62 %**, closes at **−9.16 %** (the worst point of the trade) and continues falling **−0.47 % at 20 d** (t=−0.8). These are structurally broken trades that never recover; a tighter stop would merely exit them earlier at smaller losses, increasing the stop‑reached count without improving quality.
* **The proposed fixes were tested and failed.**  
  – X048 (`max_hold=21, target_r=1.5`): **−0.11 %/month** vs. current (t=−1.1).  
  – X049 (`max_hold=21, stop_atr=3.5`): **+0.01 %/month** (t=+0.1).  
  Neither beats the current rule, so “extending the holding window and giving winners a defined profit‑taking level” does not capture the post‑exit drift.
* **The real leaks are mechanical non‑rank exits that cut profitable trades.**  
  – *Loss limit or contract end* (1,597 trades): exit at **+1.39 %** after a −3.52 % drawdown; stock drifts **+0.84 % at 20 d** (t=2.5) but replacement adds only **+0.19 %**.  
  – *Time limit* (168 trades): exit at **+5.45 %**; stock drifts **+0.86 % at 20 d** (t=1.2) while replacement **underperforms by −0.12 %**.  
  – *Left the ranking* (222 trades): exit at **+0.59 %**; stock drifts **+1.32 % at 20 d** (t=1.5) and replacement **−0.08 %**.  

In each case the exit rule (not a stop) cuts a trade that still has positive drift, and the replacement fails to compensate—especially for *time limit* and *left the ranking* where the replacement actually loses ground. The core rank‑rotation (*rank faded*: replacement **+0.41 % at 20 d**) and stop‑loss (*stop reached*: stock keeps falling) are working; the problem is the **non‑rank exits that are too trigger‑happy on winning trades**.

---

**What the results teach about WHY exits go wrong**  
1. **Two distinct non‑rank leaks drive underperformance:**  
   * *Risk‑limit / contract‑end exits* (1,597 trades) close at a local extreme that mean‑reverts **+0.84 % over 20 sessions**; replacements recoup only **+0.19 %**.  
   * *Time‑limit exits* (168 trades) close winners at **+5.45 %** that go on to drift **+0.86 %** while the replacement **loses −0.12 %**.  
2. **Rank‑based exits are not the issue.** The dominant *rank faded* bucket (5,018 trades) shows the replacement beating the sold stock by **+0.41 % at 20 d**. The *stop reached* bucket confirms stops are hit on names that keep falling.  
3. **Single‑parameter tweaks (max_hold, target_r, stop_atr, swap_lead, unranked) have been tested and are flat or negative.** The edge lies in making non‑rank exits more selective—keeping trades that are in profit and still have model support, while letting the rank engine rotate the rest.

---

**Proposed new rules** (using the least‑explored settings: `confirm`, `winner_slack`, `winner_from`)

```json
{
  "rule": {
    "confirm": 2
  },
  "why": "The 'left the ranking' bucket (222 trades) shows a +1.32% post-exit drift at 20d while the replacement loses -0.08%. With confirm=1 a single evening out of favour forces an exit; requiring two consecutive evenings filters noise and keeps trades that temporarily dip in rank but still have positive drift."
}
```

```json
{
  "rule": {
    "winner_slack": 0.2,
    "winner_from": 1
  },
  "why": "Both 'loss limit or contract end' (exit +1.39%, drift +0.84%) and 'time limit' (exit +5.45%, drift +0.86%) close profitable trades that continue to rise. Allowing a trade that has gained 1R (winner_from=1) to rank 0.2 worse before closing (winner_slack=0.2) lets winners stay in the portfolio longer, capturing more of the post-exit drift while the rank-faded replacement edge (+0.41% at 20d) remains intact."
}
```