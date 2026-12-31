**Weakest conclusion attack**  
Member I concludes: *"The exits mainly fail because they close trades too early – either by hitting a tight stop (stop‑reached) or by confirming a loss on a single unfavourable day – which cuts into the upside and creates large negative returns."*  

This is the weakest conclusion because the BACKTEST statistics directly contradict the claims of "mainly fail" and "large negative returns" across the full 2012‑2026 sample:  
- The dominant exit reason is **"rank faded"** (5,021 trades, 65.8% of 7,626 every‑exit trades). These exits show the replacement beating the sold stock by **+0.37% at 5 sessions, +0.45 at 10, +0.40 at 20** (t=4.8, 4.4, 3.0), proving they are well timed and not premature failures.  
- **"Sold at a loss"** (3,477 trades, 45.7%) exhibits post‑exit drift of **+0.11% at 1d through +0.20% at 20d** with positive t‑stats (1.8 to 0.8), directly refuting "large negative returns."  
- **"Sold at a profit"** (4,149 trades, 54.4%) shows **+0.13 at 1d to +0.54 at 20d**, also positive.  
- **"Stop reached"** is only 618 trades (8.1%). While these have negative post‑exit drift at 10d/20d (‑0.19, ‑0.37), they are not the majority; the "large negative returns" cited are largely the worst‑adverse‑excursion of held trades (‑9.20% from the held‑trade stats), not the exit process itself.  
- The "confirming a loss on a single unfavourable day" concern ignores that the current `confirm=1` setting is associated with the well‑timed "rank faded" group; there is no data showing single‑day confirmation drives early failures en masse.  

**Conclusion:** Exits do not mainly fail because they close too early. The system's rotation edge dominates, and the primary exit‑related issue is stop tightness in a minority of trades.

**What the results teach about WHY exits go wrong**  
- **Stop tightness is the main structural flaw:** The current `stop_atr=3` causes stop‑reached exits (618 trades) to shake out at adverse levels, with a +0.28% next‑day rebound (t=1.3) and the held‑trade worst of ‑9.20%. The "loss limit or contract end" group (1,597 trades) also snaps back +0.50% at 1d (t=5.8), confirming stops hit within noisy ranges rather than at structural lows. Widening the stop reduces shake‑outs without eliminating the protective role.  
- **Rank‑faded exits (the majority) are actually well timed:** The 5,021 "rank faded" exits rotate into stronger candidates, as shown by the replacement outperforming the sold stock by +0.37–0.40% at 5–20 sessions (t=4.8–3.0). Exits go wrong not because they close early, but because the rank threshold or stop distance may be too aggressive/sub‑optimal for the noise level.  
- **Small‑sample exit groups need caution:** "Left the ranking" (222 trades) and "time limit" (168 trades) show the stock rising after exit, but replacements do not beat the sold stock at 20 sessions, and samples are thin. These rules may exit too early relative to the model's rotation intent, but the data is insufficient for strong claims.  
- **Profit‑taking and loss‑selling exits capture remaining upside:** Both groups show modest positive post‑exit drift, meaning the rotation into new candidates generally keeps the edge, and holding longer typically fails because the replacement edge dominates (e.g., time‑limit best +9.48 vs exit +5.40; sold at profit best +6.14 vs exit +4.20).  

**New rules following from the analysis**  
The data shows the core problem is stop tightness and the potential to optimise rank‑based rotation. Two new rules are proposed to test:

```json
{"rule": {"stop_atr": 3.5}, "why": "Stop-reached exits (618 trades) exhibit negative post-exit drift and a +0.28% next-day rebound (t=1.3), while the current stop_atr=3 is too tight for the noise level; widening to 3.5 reduces shake-outs at adverse levels, as evidenced by the loss-limit or contract end group (1,597 trades) also snapping back +0.50% at 1d (t=5.8), indicating stops hit within normal volatility rather than at structural lows."}
```

```json
{"rule": {"keep_rank": 0.7, "swap_lead": 0.3}, "why": "Rank-faded exits (5,021 trades) already show the replacement beating the sold stock by +0.37–0.40% at 5–20 sessions (t=4.8–3.0), indicating these exits are well timed; increasing keep_rank from 0.65 to 0.70 exits longs sooner as rank deteriorates, preserving the rotation edge, and adding swap_lead=0.3 ensures a fading stock is only kept if a free candidate ranks at least this much better, cutting marginal swaps without slowing the profitable rotation."}
```