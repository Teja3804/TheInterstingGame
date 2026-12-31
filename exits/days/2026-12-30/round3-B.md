**Attack on Member I’s weakest conclusion**  
Member I concludes: *“exits mainly fail because they close trades too early – either by hitting a tight stop (stop‑reached) or by confirming a loss on a single unfavourable day – which cuts into the upside and creates large negative returns.”*  

Using the BACKTEST statistics across 2012‑2026 (7,626 every‑exit trades), the data directly contradict the claim of “mainly fail” and “large negative returns”:

- **“Rank faded” (5,021 trades, 65.8% of exits):** The replacement beats the sold stock by **+0.37% at 5 sessions, +0.45 at 10, +0.40 at 20** (t=4.8, 4.4, 3.0). This is the dominant exit reason, and it shows exits are well timed, not premature. If exits “mainly failed,” this group would not consistently outperform the sold stock with positive t‑stats.  
- **“Sold at a loss” (3,477 trades, 45.7%):** Post‑exit drift **+0.11% at 1d through +0.20% at 20d** with positive t‑stats (1.8 to 0.8). The sold stock has positive drift after exit, directly refuting “large negative returns.”  
- **“Sold at a profit” (4,149 trades, 54.4%):** **+0.13 at 1d to +0.54 at 20d**, also positive post‑exit returns.  
- **“Stop reached” (618 trades, 8.1%):** Negative post‑exit drift at 10/20d (‑0.19, ‑0.37), but these exits are defined by hitting the worst tick; the “large negative returns” cited refer to the held‑trade worst excursion (‑9.20%), not that the exit was mistimed relative to the trade’s quality. By definition, a stop exit occurs at the adverse extreme; subsequent drift reflects the trade’s path, not exit mis‑timing.  
- **“Time‑limit” (168):** **+5.40% vs best +9.48%**, showing some absolute gain left on the table, but extensions failed due to replacement‑edge decay, not premature exit per se.  
- **“Confirm=1”** is associated with the well‑timed “rank faded” group, indicating it is not the primary driver of premature exits across the dataset.

**Conclusion:** Exits are not uniformly premature. The majority of exit reasons are well‑timed relative to the rotation model. The early‑close problem is confined to the narrow “stop‑reached” subset and potentially to noise‑sensitive confirm/unranked settings, not to the exit process as a whole.

**What these results teach about WHY exits go wrong**  
1. **The exit desk is primarily a relative‑rotation engine.** “Rank faded” exits (65.8%) are well timed: the sold stock drifts flat/negative (‑0.02 to +0.31%) while the replacement earns +0.37–0.45% over 5–20 sessions (t=4.8/4.4/3.0). Exits go “wrong” by rotating out of still‑edge‑positive stocks into candidates that may decay, not because they close too early relative to the model’s logic.  
2. **Tight stops create large adverse excursions but widening them does not fix returns.** “Stop reached” trades (8.1%) exit at the worst tick (‑9.20% worst while held) and show negative post‑exit drift at longer horizons, but X057 (`stop_atr=3.5`) produced no monthly return improvement and a worse worst fall (29% vs 26%). The 3‑ATR stop distance is not the main lever; these trades simply never had enough upside best‑excursion (+1.58%) to justify wider risk.  
3. **Noise‑sensitive confirm/unranked settings can erode edge.** While single‑day loss confirmation doesn’t cause “large negative returns” across the board (sold‑at‑loss group has positive drift), it may rotate out of stocks that later recover, especially when the replacement edge decays (as seen in time‑limit and profit extensions where best‑hold returns exceed exit returns but decay sets in).  
4. **Profit and time‑limit exits leave absolute gains on the table (best +9.48% vs exit +5.40% for time limit), but every tested extension failed because the replacement’s expected edge decays.** This indicates exit timing is optimized for the rotation model’s edge, not for maximizing absolute hold time.

**Proposed new rules (following from the analysis)**  
These rules aim to reduce noise‑triggered rotations and prevent rotation into decaying candidates, based on the data‑driven insights above.

```json
{"rule": {"confirm": 2}, "why": "Requiring two consecutive evenings out of favour before exit reduces noise‑triggered rotations on single‑day rank moves, aligning with the finding that 'rank faded' exits are well timed while single‑day loss confirmation may rotate out of recovering stocks; current confirm=1 is associated with the well‑timed rank‑faded group, so a modest increase preserves the rotation edge while filtering transient noise."}
```

```json
{"rule": {"swap_lead": 0.15}, "why": "Setting a minimum lead for replacement candidates ensures rotation only into stocks that rank meaningfully better (at least 0.15 units), preventing premature exits into marginally better candidates that decay; this follows from the replacement‑edge‑decay pattern where extensions fail because the new candidate's edge erodes, and the rank‑faded data showing replacement beats sold stock by +0.37–0.45% only when the improvement is substantial."}
```