**Attack on Member D’s weakest conclusion**

Member D argues that “exits go wrong mainly because they are closed too early – especially stop‑losses – and that a longer holding window (`max_hold=21`) together with a profit target (`target_r=1.5`) fixes the root cause.”  

The numbers directly refute this:

* **Stop‑reached bucket (616 trades)** – the trade’s peak was only **+1.62 %**, it was closed at **‑9.16 %** (the worst point) and kept falling **‑0.47 % at 20 d**. These are structurally broken positions that never recover; a tighter stop would only exit them earlier at smaller losses, increasing the count of stop‑reached trades without improving the quality of exits.  

* **`max_hold=21` tests** – the four longer‑hold experiments (X048, X049, X047, X051) all under‑performed the current rule (‑0.11 %/month, ‑0.17 %/month, ‑0.13 %/month, ‑0.13 %/month; t = ‑1.1, ‑1.7, ‑1.3, ‑1.3). None shows a meaningful gain, so extending the maximum hold does **not** capture the post‑exit rebound.  

* **Time‑limit bucket (168 trades)** – exits at **+5.45 %** on average, but the replacement under‑performs the sold stock by **‑0.12** at 20 d (net loss ≈ +0.98 %). The tiny sample (168) cannot be rescued by a single extra session of `max_hold`.  

* **Loss‑limit / contract‑end bucket (1 597 trades)** – exits with **+1.39 %** profit after a ‑3.52 % drawdown; the replacement adds only **+0.19 %** at 20 d, leaving ≈ +0.65 % of upside uncaptured. The problem is the mechanical exit, not an overly tight stop.  

* **Rank‑faded bucket (5 018 trades)** – the replacement outperforms the sold stock by **+0.36 % (5 d)**, **+0.43 % (10 d)**, **+0.41 % (20 d)**, showing that rank‑based exits work well and that the post‑exit drift is real but not captured when the trade is closed early by non‑rank rules.  

* **Winner‑exit drift** – trades “sold at a profit” (4 147 trades) show **+0.54 %** drift at 20 d; the replacement matches this exactly, indicating that winners are not being closed prematurely; the loss comes from cutting them before the drift materialises (time‑limit, loss‑limit).  

**What the results teach about WHY exits go wrong**

1. **Non‑rank exits ignore post‑exit drift** – time‑limit and loss‑limit/contract‑end cuts happen while the stock still has positive expected drift, so the exit itself destroys value.  
2. **Rank‑based exits are sound** – “rank faded” trades are closed with a healthy profit and the replacement continues to add value; the leak is the mechanical, rank‑agnostic rules.  
3. **Stop‑losses are not the main culprit** – the stop‑reached bucket shows the worst‑performing trades were already doomed; widening the stop (`stop_atr=3.5`) was flat, confirming distance is not the lever.  
4. **Longer holding windows do not fix the problem** – all `max_hold=21` variants under‑perform, indicating that simply staying longer does not recover the lost upside.  

**Proposed new rules**

```json
{
  "rule": {
    "keep_rank": 0.75,
    "why": "Raise the rank‑fade threshold so a trade is only closed when its rank has deteriorated substantially (longs below 0.75, shorts above 0.25). This reduces premature closures of still‑profitable positions that are still in the top‑rank pool."
  },
  "why": "Higher keep_rank lets winning trades stay open longer, capturing the positive post‑exit drift observed in the rank‑faded and winner‑exit buckets, while still protecting against genuine rank decay."
}
```

```json
{
  "rule": {
    "confirm": 2,
    "why": "Require two consecutive unfavourable evenings before a trade is closed, regardless of rank or profit/loss status. This curtails early exits of winning trades that show positive 20‑day drift (time‑limit, loss‑limit buckets) and aligns the exit logic with the observed post‑exit value."
  },
  "why": "A stricter confirm threshold prevents the current pattern where a single bad session forces an exit, thereby preserving the upside that the model’s replacement later captures."
}
```