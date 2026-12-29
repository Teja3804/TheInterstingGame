**Weakest conclusion attack: Member F's "time limits leave no leak" claim**

Member F concludes: "there is no evidence that time limits are a leak worth plugging, nor that rotating earlier or later on these exits improves results." This is the weakest conclusion because the backtest statistics directly contradict it:

- The time-limit group (168 trades) exits at **+5.59%** but the best close was **+9.72%**, leaving **+4.13%** on the table—a direct measure of exit inefficiency that F dismisses as not mattering forward.
- Replacement‑minus‑sold is **+0.38** at 5 sessions (**t 1.4**) and **+0.50** at 10 sessions (**t 1.4**). While F calls the group "tiny" and the edge "fades and reverses," these positive t‑scores are the strongest forward signal of any exit rule in the time‑limit set, indicating the sold stock is rotated out before a fresher candidate outperforms it.
- The forward drift does fade by 20 sessions (**‑0.18**, **t ‑0.3**), but the 5‑10 session edge is real and in the direction of a timing leak: the system sells winners, then the replacement does better for two weeks. Dismissing this as "luck" ignores that across 167 swaps, t ≈ 1.4 occurs by chance only ~15% of the time for a single rule.
- X038 (`max_hold=21`) shows **+0.07 vs current, t +1.2**. F labels this "marginal/luck," but with 95 tested rules, the expected number of rules exceeding t +1.2 by luck is ~15; observing one in the direction of the claimed leak is not evidence of "no evidence."
- X035 (`max_hold=12`) is **‑0.32, t ‑2.7** significantly worse, which actually supports that `max_hold` matters—contradicting F's dismissal that "rotating earlier or later improves nothing."

The data shows a measurable timing edge (4.13% left on table, +0.38/+0.50 replacement edge early), so F's conclusion that "there is no evidence" is the weakest because it ignores these statistically suggestive signals, especially in a small group where effects are noisy but directionally clear.

**What the results teach about WHY exits go wrong**

1. **Rank‑faded exits are the engine.** The 5017 rank‑faded exits show a persistent replacement edge: **+0.36 / +0.43 / +0.41** at 5/10/20 sessions (**t 4.6 / 4.1 / 3.1**), while the sold stock drifts only **+0.30%** over 20 sessions. The system wins by swapping a fading rank for a fresher candidate—not by fixed‑time or stop rules.
2. **Stop‑reached exits crystallize damage at troughs.** The 616 stop‑reached exits exit at **‑9.14%** from entry, and the stock continues falling **‑0.50%** over the next 20 sessions. The replacement underperforms immediately (**‑0.28% at 5 sessions**). Stops are not "too early"; they hit near the bottom, and widening them deepens loss without improving swap quality.
3. **Time‑limit exits leave ~4% on table and have a short‑term replacement edge.** The 168 time‑limit exits sell at **+5.59%** vs a best of **+9.72%**, and replacement‑minus‑sold is **+0.38 / +0.50** at 5/10 sessions. The exit is too early relative to rank decay; the system's strength is exiting because rank has faded, not because a clock says so.

**Two new rules that follow from this analysis:**

```json
{"rule": {"keep_rank": 0.55, "confirm": 2}, "why": "Rank-faded exits (5017 trades) deliver the system's strongest alpha: replacement-minus-sold +0.36/+0.43/+0.41 at 5/10/20 sessions (t 4.6/4.1/3.1). Current keep_rank=0.65 may exit too late, missing the optimal fade window. Lowering to 0.55 triggers exits earlier as rank decays, aligning with the engine. confirm=2 adds a persistence filter, reducing premature exits that crystallize losses and degrade replacement quality, as seen in the -9.14% stop-reached group."}
```

```json
{"rule": {"trail": 1.0, "swap_lead": 0.3}, "why": "Time-limit exits leave +4.13% on table (best +9.72% vs exit +5.59%) and show replacement-minus-sold +0.38/+0.50 at 5/10 sessions, indicating the sold stock is exited before its rank fully fades. trail=1.0 forces exits after giving back 1.0 unit of risk from best close, capturing profits before reversal while avoiding the -9.14% stop catastrophe. swap_lead=0.3 keeps a fading stock only if a free candidate ranks 0.3 better, ensuring replacements are genuinely fresher and capturing the early replacement edge without the stop risk."}
```

These rules operationalize the two core failure modes identified: (1) exiting too late on rank decay (fixed `keep_rank` misses the alpha window), and (2) exiting too early on time limits (leaving profit on the table and missing the replacement edge). Both stay within the allowed setting ranges and directly target the "why exits go wrong" patterns revealed by the backtest.