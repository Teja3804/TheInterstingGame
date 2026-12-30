**Attack on Member D’s weakest conclusion**

Member D claims the Time Limit bucket “only” costs 0.12 % because “the sold stock beat the replacement by only 0.12”. This misreads the tables.  
- Time Limit post-exit drift: **+0.86 % at 20d** (t=1.2).  
- Time Limit replacement minus sold: **−0.12 % at 20d**.  

If we **hold**, we capture **+0.86 %**. If we **swap**, we capture **−0.12 %** relative to the sold price. The true opportunity cost of the forced exit is **0.98 % per trade**, not 0.12 %.  

D makes the same error on Loss Limit/Contract End: “the +0.84 drift is not uncaptured; the replacement did better [+0.19]”. The replacement captures only 0.19 of the 0.84 drift; **0.65 % per trade is left on the table**. D’s conclusion that “non-rank exits do not leak” is an arithmetic mistake.

---

**What the results teach about WHY exits go wrong**

Exits go wrong on **mechanical forced exits (Contract End, Time Limit) applied to winning trades**.  
- These trades exit at **+1.39 % / +5.45 %** profit after giving back **~4 % from their peak** (Max Fav +5.36 / +9.57).  
- They drift **+0.84 % / +0.86 %** after we leave.  
- Replacements are inferior (edge **+0.19 % / −0.12 %**), creating a **structural leak of ~0.65–0.98 % per trade**.  

The core engine works: **Rank Faded (66 % of exits)** replaces fading names with better ones (+0.41 % at 20d). **Stops (8 %)** cut broken trades that keep falling (−0.47 % at 20d).  
Extending `max_hold` (X047, X048, X049, X051) fails because it degrades the Rank Faded engine without fixing the forced-exit swap quality. The fix is not “hold longer”; it is **avoid forced exits on well-ranked winners** and **lock in the giveback before the mechanical rule hits**.

---

**Proposed new rules**

```json
{"rule": {"trail": 0.5}, "why": "Winners give back ~4% from peak before Contract End/Time Limit (Max Fav - Exit). A trail of 0.5 Risk (~1.5 ATR) converts those forced exits into voluntary trail exits at higher prices. Voluntary exits (Rank Faded, Sold at Profit) show neutral replacement edge; trail exits should behave similarly while capturing the giveback."}
```

```json
{"rule": {"keep_rank": 0.7}, "why": "Stricter rank threshold (0.65 -> 0.70) forces marginal winners out via Rank Faded *before* they survive to mechanical Time Limit/Contract End. Rank Faded exits have strong replacement edge (+0.41% at 20d); mechanical exits have negative edge (-0.12% to +0.19%). This directly attacks the 0.65-0.98% leak per forced-exit trade."}
```