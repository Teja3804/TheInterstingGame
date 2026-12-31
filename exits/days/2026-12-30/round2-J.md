**Attack on weakest conclusion**  
Member G proposes `stop_atr: 2.5` (tighter than the current 3.0) arguing the stop‑reached group is a “weak spot.” The same data shows that stop‑reached trades exit **at the worst tick of the trade** (worst = exit = –9.20 %) and the stock **rebounds +0.28 % the very next session (t=1.3)**. A tighter stop would trigger *more* of these noise shake‑outs, not fewer. Member I compounds the error by claiming `keep_rank: 0.75` “delays closing”; in fact a higher `keep_rank` exits longs *sooner* (rank < 0.75 vs 0.65), the opposite of the stated intent.

**What the results teach about WHY exits go wrong**  
1. **Hard stops are placed inside the noise envelope.** The 3 ATR stop catches the maximum adverse excursion (–9.20 %) and is immediately followed by a statistically significant snap‑back (+0.50 % next day for the broader “loss limit” group, t=5.8). The exit is *wrong* because the risk unit (3 ATR) is too small for the realized volatility.  
2. **Rank‑faded exits are *right* relative to the replacement universe.** The sold stock drifts flat/negative (–0.02 % to +0.31 %) while the replacement earns +0.37–0.45 % over 5–10 sessions (t=3–4.8). The desk rotates from weaker to stronger candidates; absolute post‑exit drift is irrelevant.  
3. **Profit/Time-limit exits leave absolute gains on the table (best +9.48 % vs exit +5.40 % for time limit) but every tested extension failed because the replacement edge decays.** The exit is “early” in absolute terms but optimal in relative terms.

**New rules** (both untested, directly address the two distinct exit errors above)

```json
{"rule": {"stop_atr": 4.0}, "why": "Stop-reached exits occur at the trade's worst tick (-9.20%) with an immediate +0.28% rebound (t=1.3); 3 ATR is inside the noise. X057 (3.5 ATR) was neutral (t=0.0); 4.0 ATR is the next untested step to move the stop outside the shake-out zone while keeping the trend-validating property (post-exit drift turns negative at 10/20d)."}
```

```json
{"rule": {"trail": 1.0}, "why": "Time-limit and profit exits give back 4.1% and 1.9% from their intra-trade peaks (best +9.48/+6.14 vs exit +5.40/+4.20). The replacement edge over 20 sessions is only +0.34%. A 1.0 R trail (≈3-4%) locks in the bulk of the give-back on winners without delaying rotation long enough for the replacement edge to reverse."}
```