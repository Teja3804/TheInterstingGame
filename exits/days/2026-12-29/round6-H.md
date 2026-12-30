**Attack on Member F’s weakest conclusion**

Member F claims exits “go wrong mainly because they are closed too early—either by stop-losses that are hit before the stock can recover, or by rank-/time-based rules that lock in losses before the post-exit rebound materialises” and that “extending the holding window and giving winners a defined profit-taking level addresses the root cause.” The numbers refute this at every point:

- **Stop-reached (616 trades):** These trades peaked at only **+1.62%**, closed at **−9.16%** (the worst point of the trade), and kept falling **−0.47% at 20d** (t −0.8). They were not stopped too early; they were stopped at the bottom of names that never recover. Widening the stop was tested in X049 (`stop_atr=3.5`, combined with `max_hold=21`) and produced a flat result (+0.01%/mo, t +0.1), confirming stop distance is not the lever.
- **Time-limit (168 trades):** Exits at **+5.45% profit**, not a loss. The replacement’s excess return over the sold stock is **−0.12% at 20d** — a trivial leak on 2% of exits.
- **Loss-limit/contract-end (1,597 trades):** Exits at **+1.39% profit**. The replacement’s excess return is **+0.19% at 20d** (i.e., the replacement *beats* the sold stock by 0.19%), so no leak exists here.
- **All four `max_hold=21` experiments (X047, X048, X049, X051) underperform** the current rule by −0.11 to −0.17%/mo (t −1.1 to −1.7). Extending the window degrades the core rank rotation without capturing meaningful rebound.

F’s “root cause” is invented; the data show the opposite.

---

**What these results teach about WHY exits go wrong**

1. **The rank-fade exit (66% of trades) works correctly.** It replaces fading names with better ones: replacement beats sold by **+0.41% at 20d** (t 3.0). This is the engine’s alpha source.
2. **Stops work correctly.** They cut broken trades that peak at +1.62% and collapse to −9.16%, continuing to fall (−0.47% at 20d). No “early stop” problem exists.
3. **Forced exits on winners have minimal leakage.**  
   - Time-limit: −0.12% excess on 168 trades.  
   - Contract-end: **+0.19% excess** (replacement better) on 1,597 trades.  
   The only measurable leak is “left the ranking” (222 trades, −0.08% excess at 20d), but it is small in count and magnitude.
4. **Every parameter change tested degrades performance.** The current rule (`keep_rank=0.65`, `confirm=1`, `unranked=1`, `max_hold=20`, `stop_atr=3`, `swap_lead=0.2`) balances rotation speed and winner retention near-optimally. Tests on `trail`, `target_r`, `loser_slack`, `winner_slack`, `cooldown`, `max_hold`, `stop_atr` all fail (106 rules tried).
5. **Since 2024 the current rule runs +2.32%/mo.** The best variant (X049: `stop_atr=3.5`, `max_hold=21`) shows +2.54%/mo but is statistically flat overall (t +0.1) and conflates two changes.

The exit logic is not “wrong”; it is mature. The remaining variance is noise, not structural error.

---

**Proposal**

No new rules. The results say nothing is left to gain. The current parameter set is robust; further tuning fits noise.