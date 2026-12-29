**Attack on Member J**

Member J’s weakest conclusion is that time-limit exits hide a meaningful rotation leak — that we might be rotating “too late or too early” and should adjust `max_hold`. The numbers do not support this.

- The time-limit group is tiny: **168 trades** (167 swaps).  
- It exits at **+5.59%** after a best of **+9.72%**, but the stock’s post-exit drift is only **+0.75%** at 20 sessions (**t +1.0**). The “+4.13% left on the table” does not show up forward.  
- The replacement edge after time-limit exits fades and reverses: **+0.38%** at 5 sessions (**t 1.4**), **+0.50%** at 10 sessions (**t 1.4**), then **‑0.18%** at 20 sessions (**t ‑0.3**).  
- The hold-length tests cut the wrong way or are marginal: **X035 (`max_hold=12`)** is **‑0.32 vs current, t ‑2.7** (significantly worse), while **X038 (`max_hold=21`)** is **+0.07 vs current, t +1.2**. Across 95 tested rules, t +1.2 is consistent with luck.

So there is no evidence that time limits are a leak worth plugging, nor that rotating earlier or later on these exits improves results.

---

**What the results teach about WHY exits go wrong**

1. **Rank-faded exits are the engine.** The 5017 rank-faded exits show a persistent replacement edge: **+0.36 / +0.43 / +0.41** at 5/10/20 sessions (**t 4.6 / 4.1 / 3.1**), while the sold stock drifts only **+0.30%** over 20 sessions. The system wins by swapping a fading rank for a fresher candidate.  
2. **Stop / loss exits crystallize damage at troughs, not because they are too early.** Stop-reached trades exit at **‑9.14%** from entry (also the worst from entry) and the stock keeps falling (**‑0.50%** at 20 sessions). Replacement after stops is weak (**‑0.28%** at 5 sessions). Tighter stops tested (X029 `stop_atr=2.5`, X034 `stop_atr=2`) underperform (**‑0.05 / ‑0.12**, t **‑0.4 / ‑1.0**). The problem is breakdown regimes, not stop distance.  
3. **Time-limit exits are a small, statistically weak tail.** With only 168 trades, an insignificant post-exit drift, and a replacement edge that turns negative by 20 sessions, they are not the main source of exit error. Shortening hold significantly hurts (X035); lengthening is marginal (X038).  
4. **Profit exits leave some table, but the replacement also captures drift.** Sold at profit exits at **+4.17%** vs best **+6.11%**, yet post-exit drift is **+0.54%** at 20 sessions and replacement-minus-sold is positive across all swaps. Exit timing is secondary to rank-based rotation.

---

**Proposed new rules**

These settings are untested or only tested in the opposite direction, so they are exploratory, not promises.

```json
{"rule": {"loser_slack": 0.1}, "why": "The only loser_slack test (X030, -0.1 / sooner) was slightly worse (-0.05 vs current, t -0.4). Stop-reached and loss exits realize losses near troughs and the stock often keeps falling. Giving a losing trade a small amount of extra rank room before closing is the unexplored opposite direction; it may reduce premature loss realization without changing stop distance."}
```

```json
{"rule": {"trail": 1.0}, "why": "Profit exits leave roughly +1.9% between exit and best-from-entry (+4.17% vs +6.11%), and the sold stock drifts +0.54% over the next 20 sessions. A trailing stop that closes only after giving back 1 unit of risk from the best close lets a winner run on price rather than exiting purely on rank fade or time. trail is completely untested so far."}
```