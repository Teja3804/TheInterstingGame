**Attack on Member I’s weakest conclusion**  
Member I claims that “exits misfire primarily by closing winners just before the model’s replacement captures the upside” and that “single‑tweak gains are marginal (max +0.07 %/month, t ≤ 1.2).”  

The data directly refute this:

* **Winner‑exit drift** – trades that were “sold at a profit” (4 147 trades) show a post‑exit drift of **+0.54 % after 20 sessions** (t ≈ 3.3). The replacement outperforms the sold stock by exactly **+0.54 % at 20 d**, giving a total +1.08 % if the position were held instead of closed.  
* **Single‑tweak gains** – the most optimistic test (X049, `stop_atr=3.5`) yields **+0.01 %/month** (t = +0.1), far below the baseline +2.17 %/month and not a meaningful improvement. All other new‑rule tests are flat or negative (X047 –0.17, X048 –0.11, X051 –0.13).  

Thus the “winner‑closure” hypothesis is contradicted; the real leaks are the **non‑rank exits** (time‑limit, loss‑limit/contract‑end) that cut trades while the stock still has positive drift.

### What the results teach about WHY exits go wrong
1. **Non‑rank exits ignore post‑exit drift** – the “time‑limit” bucket (168 trades) exits with **+0.86 % drift at 20 d** but the replacement under‑performs by –0.12 % (net loss of ~+0.98 %). The “loss‑limit / contract‑end” bucket (1 597 trades) exits with **+0.84 % drift** and the replacement adds only **+0.19 %**, leaving ~+0.65 % of upside un‑captured.  
2. **Rank‑based exits work** – “rank faded” (5 018 trades) and “stop reached” (616 trades) show the replacement beating the sold stock by +0.41 % and +0.23 % respectively at 20 d, confirming that the core rotation is sound.  
3. **The problem is mechanical, not timing** – exits are triggered by rank thresholds, time limits, or loss caps, not by the actual profitability of the trade. When a trade still has positive expected drift, these rules close it prematurely, eroding the edge that the model builds through daily re‑ranking.

### Proposed new rules (max 2)

```json
{
  "rule": {
    "drift_threshold": -0.15
  },
  "why": "Only permit non‑rank exits (time‑limit, loss‑limit) when the historical expected post‑exit drift for that stock over the next 5 sessions is negative (≤ ‑0.15 %). This prevents closing winners that still have positive drift, directly addressing the main leak where exits cut profitable trades prematurely."
}
```

```json
{
  "rule": {
    "cooldown_after_loss": 5
  },
  "why": "Raise the cooldown period for trades that exit via a loss‑limit or contract‑end to 5 sessions before they can be re‑opened on the same side. This gives the stock more time to recover, reducing the un‑compensated +0.65 % drift observed in the loss‑limit bucket and improving overall return."
}
```