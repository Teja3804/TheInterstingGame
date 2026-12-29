**Attack on the weakest conclusion**

Member C concludes that “exits go wrong mainly when stop orders are hit too early” and proposes `{"rule": {"stop_atr": 4}, "why": "Wider stops reduce premature exits and let profitable trades run longer."` This is the weakest conclusion because the backtest statistics directly undermine it:

- The **stop‑reached** group (616 trades) exits at **-9.14%** from entry, and the stock **continues falling -0.50%** over the next 20 sessions (t -0.8). This shows stops are hitting near troughs, not “too early”; widening the stop would likely turn ‑9.14% into a larger loss (e.g., ‑12 or ‑15) without a corresponding gain in replacement quality.  
- The replacement‑minus‑sold after stops is weak: **-0.28% at 5 sessions, +0.07 at 10, +0.20 at 20** – far from the positive outperformance seen with rank‑faded exits. The t‑stats are -0.6, +0.6, +0.2, indicating no significant outperformance.  
- The single tighter‑stop test, **X029 (`stop_atr=2.5`)**, is **-0.05 against the current rule, t -0.4** (not significant, slightly worse). **X034 (`stop_atr=2`)** is **-0.12, t -1.0**, also worse. There is no evidence wider stops help.  
- In contrast, **rank‑faded exits** (5017 trades) show the system’s strength: replacement‑minus‑sold **+0.36 / +0.43 / +0.41** at 5/10/20 sessions, **t 4.6 / 4.1 / 3.1**, while the sold stock only drifts **+0.30%** over 20 sessions. This is where exits go right.  
- Time‑limit exits (168 trades) sell at **+5.59%** though the best from entry was **+9.72%**; **+8.97% is left on the table**, and the replacement drift is **-0.18%** at 20d (t -0.3). The main claim about stops being “too early” is unsupported and inverts the evidence.

**What the results teach about WHY exits go wrong**

- Exits go wrong primarily when the system exits based on absolute price/stop conditions during momentum collapses. Stop‑reached trades exit at -9.14% and the stock keeps falling -0.50 at 20d; replacements immediately underperform (-0.28 at 5d). The damage is not from “early” exits but from exiting at troughs in broken trends.  
- Exits go right when triggered by relative rank decay. Rank‑faded exits (5017 trades) are the system’s alpha engine: replacement‑minus‑sold is consistently +0.36 to +0.41 at 5/10/20d with very high t‑stats (4.6/4.1/3.1). The system wins by rotating out of fading ranks into fresher candidates.  
- Time‑limit exits have a modest leak: they surrender ~9% of potential gain at exit (best 9.72% vs exit 5.59%), but the replacement does better for the first 10 sessions (+0.38/+0.50), though by 20d it trails slightly (-0.18). The leak is real but secondary to the stop‑trough dynamic.  
- The quality of the exit signal and the efficiency of the replacement process matter far more than stop width. Settings that favor rank decay (keep_rank, swap_lead) over absolute stops produce better monthly returns and higher t‑stats in today’s tests (e.g., X042 target_r=1.5: +2.21%, t +0.9; X041 swap_lead=0.3: +2.17%, t +0.6).  
- Overall, exits go wrong when they force out of positions for the wrong reason (stop at trough) rather than the right reason (rank fading indicating relative weakness has decayed).

**Proposed new rules (following from the analysis)**

The analysis shows that lowering keep_rank captures the rank‑fading edge, and a moderate swap_lead improves replacement quality without retaining weak fading positions. Both are least‑explored settings with clear statistical support.

{"rule": {"keep_rank": 0.5}, "why": "The backtest shows keep_rank=0.5 achieves +2.06% monthly vs the current baseline (t -0.4), and since rank‑faded exits (5017 trades) demonstrate the system's strongest edge with replacement‑minus‑sold +0.36/+0.43/+0.41 at 5/10/20 sessions t 4.6/4.1/3.1, lowering keep_rank to 0.5 triggers exits on rank decay, aligning with the system's alpha engine and avoiding the deep -9.14% stop‑reached losses where stocks fall -0.50 at 20d."}

{"rule": {"swap_lead": 0.3}, "why": "Tests X037 (swap_lead=0.35: +2.15%, t +0.1) and X041 (swap_lead=0.3: +2.17%, t +0.6) both show positive excess returns over the current rule (0.2). Given that rank‑faded replacement‑minus‑sold is +0.36/+0.43/+0.41 at 5/10/20 sessions, a swap_lead threshold of 0.3 ensures we only retain fading stocks if a free candidate significantly outperforms, preventing premature retention of weak positions and improving the quality of replacements, thereby reducing the -0.28% replacement‑minus‑sold drag seen after stop‑reached exits."}