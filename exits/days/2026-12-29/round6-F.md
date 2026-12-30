**Attack on Member G’s weakest conclusion**  
Member G argues that “exits are closed too early — by stop‑losses or rank‑/time‑based rules — and that extending the holding window (max_hold=21) together with a profit target (target_r=1.5) fixes the root cause.” The back‑test data refute this:

* All four `max_hold=21` experiments (X047, X048, X049, X051) under‑perform the current rule by **‑0.11 % to ‑0.17 % per month** (t‑statistics ‑1.1 to ‑1.7), showing that a longer hold does **not** capture the post‑exit rebound.  
* The “stop‑reached” bucket (616 trades) peaked at **+1.62 %** but was closed at the **‑9.16 %** trough and drifted **‑0.47 %** after 20 d, proving these trades were not stopped too early; they were stopped at the bottom of names that never recovered.  
* The “time‑limit” bucket (168 trades) exits at **+5.45 %** profit yet the replacement under‑performs the sold stock by **‑0.12 %** at 20 d, meaning holding would have added roughly **+0.86 %** of upside — not a free lunch.  
* The “loss‑limit / contract‑end” bucket (1 597 trades) closes at **+1.39 %** profit, not a loss, and the replacement captures only **+0.19 %** of the remaining upside, indicating a **structural leak of ~0.6‑0.9 % per trade**, not an timing issue.  

Thus G’s claim that “closing too early” is the main problem is contradicted by the numbers; the real issue is the **quality of the replacement candidate** and the **mechanical forced exits of profitable trades**.

**Proposed new rules**

```json
{
  "rule": {
    "target_r": 1.0
  },
  "why": "Requiring a minimum profit of 1 unit of risk before exit prevents closing winning trades prematurely, allowing them to capture more of the post‑exit drift observed in the time‑limit and loss‑limit buckets."
}
```

```json
{
  "rule": {
    "trail": 0.5
  },
  "why": "Trailing the best close by 0.5 units of risk lets the trade stay open while it remains in profit, but forces closure if the price reverses enough to give back half a unit, reducing the structural leak of ~0.6‑0.9 % per trade seen in profitable exits."
}
```