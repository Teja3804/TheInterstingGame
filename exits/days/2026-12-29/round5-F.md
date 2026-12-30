**Attack on Member H’s weakest conclusion**

Member H argues that “the real leaks are mechanical non‑rank exits that cut profitable trades.”  
The numbers directly refute this:

* **Loss‑limit / contract‑end** (1 597 trades) close at an average **+1.39 %** profit, not a loss. The post‑exit drift is **+0.84 %** at 20 d (t = 2.5).  
* **Time‑limit** (168 trades) close at **+5.45 %** profit, with a further **+0.86 %** drift at 20 d (t = 1.2).  

Both buckets are already in profit when they are exited; they are not “cut at a loss.” The replacement under‑performs the sold stock by only **‑0.19 %** (loss‑limit) and **‑0.12 %** (time‑limit) at 20 d, indicating a **replacement‑quality problem**, not an exit‑timing problem.  

The four `max_hold=21` experiments (X048, X049, X047, X051) all **under‑perform** the current rule (‑0.11 %/mo to ‑0.13 %/mo, t = ‑1.1 to ‑1.7). Extending the holding window does not capture the post‑exit rebound, so the “mechanical non‑rank” leak is not the root cause.

**What the results teach about WHY exits go wrong**

1. **Mechanical non‑rank exits (loss‑limit, time‑limit, rank‑fade, stop‑reached) close trades that are already in profit or are structurally broken.**  
   *Loss‑limit* and *time‑limit* exits are profitable but the replacement captures only a tiny fraction of the remaining upside.  
   *Rank‑faded* trades (5 018 of them) show the replacement beating the sold stock by **+0.36 % / +0.43 % / +0.41 %** over 5/10/20 sessions, proving the post‑exit move is lost.  
   *Stop‑reached* trades peak at only **+1.62 %**, close at **‑9.16 %**, and keep falling **‑0.47 %** at 20 d; they are broken positions, not early stops.

2. **Winner exits show no uncompensated drift.** “Sold at a profit” trades drift **+0.54 %** at 20 d, and the replacement matches that drift exactly, leaving no alpha.

3. **The core failure is the replacement algorithm’s inability to capture the subsequent move of many categories**, especially rank‑faded and stop‑reached trades. The exit rules themselves are not “too early”; they are correctly timed, but the subsequent replacement is weaker.

**Proposed new rules**

```json
{
  "rule": {
    "post_exit_hold": 4
  },
  "why": "Allows a trade that was closed by a mechanical exit (loss‑limit, time‑limit, rank‑fade, stop) to stay open for up to 4 extra sessions if its rank remains within a small margin of the keep_rank, giving the replacement a chance to capture the post‑exit rebound that is currently lost."
}
```

```json
{
  "rule": {
    "rank_fade_buffer": 0.03
  },
  "why": "Raises the effective keep_rank for trades that have been open >5 sessions and whose rank has fallen below keep_rank, preventing premature closure of rank‑faded positions that may still recover, thereby improving the replacement’s capture of post‑exit upside."
}
```