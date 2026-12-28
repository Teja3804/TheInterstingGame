**Attack on the weakest conclusion**  
The weakest conclusion belongs to **Member J**, who states: *"The exits go wrong mainly for stop reached and sold at a loss: stop reached trades keep falling after exit and the replacement underperforms, while sold at a loss trades tend to recover after exit."*  

The backtest data directly refutes the "keep falling" claim for stop‑reached trades: post‑exit drifts are **+0.24 at 1d, +0.19 at 3d, +0.08 at 5d** (all positive), turning negative only after 10d (−0.25) and 20d (−0.33). The replacement‑minus‑sold for stop exits is **−0.30 at 5d, +0.04 at 10d, −0.07 at 20d**—no persistent underperformance. Meanwhile, sold‑at‑loss drifts are indeed positive (+0.10 at 1d, +0.18 at 20d), but Member J’s proposed fix `loser_slack=0.2` (X014) **underperforms the current rule by −0.35%/month (t = −2.6)**, making the recommended remedy counterproductive. The conclusion asserts negative post‑exit persistence where data shows initial gains, and it suggests a rule that degrades overall performance—hence it is directionally wrong and the weakest of the round.

**What the results teach about WHY exits go wrong**  
The backtest data identifies three systematic failure modes for exits:

1. **Stop exits are the dominant disaster** – `stop reached` (616 trades) exit at **−9.15%** from entry, locking in deep losses. While the stock rebounds **+0.24%** in 1 day after exit, the replacement position underperforms (−0.30 at 5d, −0.07 at 20d), meaning you lose the recovery chance. The 3‑ATR stop is too tight for Indian futures’ volatility, getting whipsawed by noise.  
2. **Premature loss exits discard mild recoveries** – `sold at a loss` (3471 trades) exit at **−3.80** from entry, but the stock then rises **+0.18%** at 20 sessions. Cutting losses too early means missing subsequent gains, and with `cooldown=0` re‑entering the losing side too soon compounds the issue.  
3. **Winner exits are generally early but mostly harmless** – post‑exit drift is positive in nearly every bucket (e.g., **+0.55 at 20d** for sold‑at‑profit), and since 2024 it’s even more positive. Exiting winners early doesn’t significantly cost performance; the real pain comes from stops and loss exits, not winner timing.

**Proposed new rules** (following from the analysis)  
```json
{"rule": {"cooldown": 5}, "why": "Sold‑at‑loss trades exhibit +0.18% drift at 20 sessions, indicating the stock recovers after exit. A 5‑session cooldown before re‑opening the same side prevents re‑entering too early, allowing the natural recovery to play out and avoiding the premature re‑loss pattern seen when cooldown=0."}
```
```json
{"rule": {"keep_rank": 0.7}, "why": "Increasing keep_rank from 0.65 to 0.7 means longs close only when their rank falls further below, reducing premature exits on mildly fading momentum. Data shows rank faded trades have replacement‑minus‑sold drift of +0.35 at 5d and +0.44 at 20d, suggesting fading ranks still contain upside; a higher threshold keeps trades open longer to capture that upside before exiting."}
```