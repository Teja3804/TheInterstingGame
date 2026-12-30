**Attack on Member F’s weakest conclusion**  
Member F claims that “exits go wrong mainly because they are closed **too early**—either by stop‑losses hit before recovery, or by rank-/time‑based rules that lock in losses before the post‑exit rebound” and that `max_hold=21` plus `target_r=1.5` fixes the root cause. The numbers contradict this at every turn:

* **Stop‑losses are not early.** The *stop‑reached* bucket (616 trades) peaks at only **+1.62 %**, closes at **−9.16 %** (the worst point of the trade) and keeps falling **−0.47 % at 20 d** (t=−0.8). These are structurally broken trades; a wider stop (`stop_atr=3.5`, X049) was flat (+0.01, t=+0.1), proving stop distance is not the lever.
* **The proposed “fixes” were tested and failed.**  
  – X048 (`max_hold=21, target_r=1.5`): **−0.11 %/mo** vs. current (t=−1.1).  
  – X049 (`max_hold=21, stop_atr=3.5`): **+0.01 %/mo** (t=+0.1).  
  – X047 (`max_hold=21, cooldown=5`): **−0.17 %/mo** (t=−1.7).  
  – X051 (`max_hold=21, unranked=3`): **−0.13 %/mo** (t=−1.3).  
  Extending the holding window does not capture the post‑exit drift; it degrades the core rank rotation.
* **Winner exits show no uncompensated drift.** “Sold at a profit” (4,147 trades) drifts **+0.54 % at 20 d**, but the replacement matches it **exactly (+0.54 %)**. There is no alpha left on the table from closing winners.
* **The real leaks are mechanical, non‑rank exits that cut profitable trades.**  
  – *Loss limit or contract end* (1,597 trades): exit at **+1.39 %** after a −3.52 % drawdown; stock drifts **+0.84 % at 20 d** (t=2.5) but replacement adds only **+0.19 %** → **~0.65 % leak per trade**.  
  – *Time limit* (168 trades): exit at **+5.45 %** (peak +9.57 %); drift **+0.86 % at 20 d** (t=1.2) while replacement **underperforms by −0.12 %** → **~0.98 % leak per trade**.  
  These are forced exits (contract roll, hard max_hold) that ignore the model’s signal. Blanket `max_hold` extension fails because it also keeps the broken *stop‑reached* and *rank‑faded* trades longer.

**What the results teach about WHY exits go wrong**  
1. **Rank rotation is the alpha engine.** *Rank faded* (5,018 trades, 66% of exits) works: replacement beats the sold stock by **+0.36 / +0.43 / +0.41 % at 5/10/20 d**.  
2. **Stop losses correctly exit broken trades.** *Stop reached* trades never recover; they are a selection problem, not an exit-timing problem.  
3. **Winner exits are neutral.** Post-exit drift is fully captured by the replacement; no “early exit” loss there.  
4. **Mechanical exits (contract end, time limit) are the only material leaks.** They force out winning positions with strong post-exit drift that the replacement fails to replicate.  
5. **Since 2024, drift has strengthened** (+0.75 % at 20 d for all exits, t=3.3), suggesting a regime where trends persist longer—yet `max_hold=21` still fails, meaning the solution is not “hold everything longer” but “hold the *right* trades longer.”

**New rules to test**  
The two least-explored levers that directly address the mechanical-exit leaks without degrading the working rank rotation are **trail** (to let big winners run until they genuinely reverse) and **confirm** (to avoid whipsaw exits on noise while the trend persists, especially in the post-2024 regime). Both are untested in isolation.

```json
{"rule": {"trail": 1.5}, "why": "Time-limit exits peak at +9.57% but close at +5.45% (giving back ~4%). Contract-end exits peak at +5.36% but close at +1.39%. A trail of 1.5 risk units (≈4.5 ATR) would have exited these winners near their peak, capturing the ~0.8–0.9% post-exit drift that the replacement misses. Since winner exits (sold at profit) show replacement matching drift, trail only affects the mechanical-exit buckets where the leak lives. Trail=0 is current; 1.5 is a moderate start."}
```

```json
{"rule": {"confirm": 3}, "why": "Rank-faded exits (5,018 trades) work well, but the post-2024 regime shows stronger drift (+0.75% at 20d vs +0.39% full sample). Requiring 3 consecutive evenings out of favor before closing a rank-faded trade reduces whipsaw on noise, lets trends breathe in the new regime, and cuts turnover. Confirm=1 is current; 2–5 are untested. Confirm=3 balances noise filtering with rotation speed."}
```