**Attack on the weakest conclusion**

Member C concludes that “exits go wrong mainly when stop orders are hit too early” and proposes `{"rule": {"stop_atr": 4}, "why": "Wider stops reduce premature exits and let profitable trades run longer."` This is the weakest conclusion because the backtest statistics directly undermine it:

- The **stop‑reached** group (616 trades) exits at **-9.14%** from entry, and the stock **continues falling -0.50%** over the next 20 sessions. This shows stops are hitting near troughs, not “too early”; widening the stop would likely turn ‑9.14% into a larger loss (e.g., ‑12 or ‑15) without a corresponding gain in replacement quality.
- The replacement‑minus‑sold after stops is weak: **-0.28% at 5 sessions, +0.07 at 10, +0.20 at 20** – far from the positive outperformance seen with rank‑faded exits.
- The single tighter‑stop test, **X029 (`stop_atr=2.5`)**, is **-0.05 against the current rule, t -0.4** (not significant, slightly worse). **X034 (`stop_atr=2`)** is **-0.12, t -1.0**, also worse.
- **Time‑limit exits** (168 trades) sell at **+0.75%** at 20 sessions, but the best‑case upside from entry was **+9.72%**; **+8.97% is left on the table**, and the replacement drift is **-0.18%** at 20d.
- In contrast, **rank‑faded exits** (5017 trades) show the system’s strength: replacement‑minus‑sold **+0.36 / +0.43 / +0.41** at 5/10/20 sessions, **t 4.6 / 4.1 / 3.1**, while the sold stock only drifts **+0.30%** over 20 sessions. This is where exits go right, not where stops are “too early.”

The data shows stops are not the main leak; they crystallize losses at troughs, and widening them deepens pain without fixing replacement quality. The real exit problem is interrupting rank‑based cycles too early or selling winners via time limits before full realization.

**What the results teach about WHY exits go wrong**

- Exits go wrong primarily when they force out of positions before rank naturally fades, or when time limits snap winners before full realization. Stop exits concentrate losses at troughs (‑9.14% exit, stock keeps ‑0.50%), and widening them only deepens losses; the replacement advantage post‑stop is weak/negative.
- The rank mechanism (keep_rank, swap_lead) is the decisive factor: rank‑faded exits (5017 trades) have the strongest replacement advantage (+0.36 to +0.41 at 20d, t 3.1), meaning the model’s ranking effectively identifies when to exit and replace. The sold stock only drifts +0.30 at 20d, so the edge comes from the replacement, not the exit itself.
- Time‑limit exits (168 trades) leave +8.97% on the table (best +9.72 vs exit +0.75) with slightly negative replacement drift (-0.18 at 20d), showing winners are closed too soon.
- Stop and loss exits are damaging but not “premature”—they cut losses at bad times, and the post‑exit drift is minimal or adverse. The key leak is mis‑tuned rank thresholds or forced exits before rank fades, and selling winners too early via time limits.

**Proposed new rules (following from the analysis)**

These rules follow from the finding that rank‑based exits excel and that stop/timing tweaks offer little edge. They are adjustments to existing settings, backed by the backtest results shown.

```json
{"rule": {"swap_lead": 0.35}, "why": "Keeps a fading Indian stock futures position unless a free candidate ranks at least 0.35 better, directly leveraging X037's +0.01 monthly edge and the rank-faded exit replacement advantage (+0.36 to +0.41 at 20 sessions, t 3.1). This aligns with the finding that rank-based exits do their job well, and delaying exit until a clearer superior candidate emerges captures that upside rather than forcing out early."}
```

```json
{"rule": {"max_hold": 21}, "why": "Extends the maximum hold sessions from the current 20 to 21, as tested in X038 which returned +2.21% a month and +0.07 against current (t +1.2), particularly boosting the since-2024 period (+2.38 vs +2.35). This counters the time-limit exit weakness (which left +8.97 on table, best +9.72) by allowing winners more runway to realize potential before forced closure, and supports the broader finding that hold duration matters more than stop width for monthly returns."}
```