**Attack on Member C**

Member C’s weakest conclusion is that stops are hit too early and that time limits sell winners before their potential is realized. The backtest numbers show the opposite.

- **Stops are not premature.** The stop-reached group (616 trades) exits at **‑9.14 %** from entry while the best from entry was only **+1.58 %**; the worst was also ‑9.14 %. After the exit the stock keeps falling: **‑0.31 %** at 10 sessions and **‑0.50 %** at 20 sessions. A stop that closes into a continuing decline is not selling too early; it is crystallising a broken trend at or near the trough. Widening the stop would likely deepen the ‑9.14 % loss. The only stop-width tests shown are tighter stops, and both underperform: X029 `stop_atr=2.5` is **‑0.05 vs current, t ‑0.4**, and X034 `stop_atr=2` is **‑0.12 vs current, t ‑1.0**. There is no evidence here for a wider stop.

- **Time limits do not leave a persistent edge on the table.** The time-limit group is only 168 trades. It exits at **+5.59 %** after a best of +9.72 %, but post-exit drift is just **+0.75 %** at 20 sessions (t +1.0), and replacement-minus-sold turns negative at **‑0.18 %** at 20 sessions (t ‑0.3). The “+8.97% left on the table” does not show up forward. The only longer-hold test, X038 `max_hold=21`, is **+0.07 vs current, t +1.2** — marginal and consistent with luck across 92 rules.

So C inverts the stop evidence and overstates the time-limit leak.

---

**What the results teach about WHY exits go wrong**

1. **Stops go wrong because they are the exit of last resort for broken trends, not because they exit too early.** They lock in ‑9.14 % into a further ‑0.50 % drift, and the replacement after a stop underperforms for the first week (**‑0.28 %** at 5 sessions). The damage is concentrated and the replacement does not immediately compensate.

2. **Time limits are a small, noisy leak.** Only 168 trades; the forward edge after a time-limit exit fades (replacement edge negative at 20 days). Holding longer is not convincingly better.

3. **Rank-faded exits are where the system makes money.** 5,017 trades show a persistent replacement edge: **+0.36 / +0.43 / +0.41** at 5/10/20 sessions (t **4.6 / 4.1 / 3.1**), while the sold stock only drifts **+0.30 %** over 20 sessions. Exits go right when the model’s rank decay triggers a swap into a better candidate.

4. **Non-rank exits lack replacement edge.** Left-the-ranking drifts **+1.07 %** after exit with a flat replacement-minus-sold (**+0.02** at 20 days, t 0.0). Stop exits have negative replacement edge at 5 days (**‑0.28 %**). Time-limit replacement edge turns negative by 20 days (**‑0.18 %**).

5. **Since 2024, post-exit drift is higher (+0.73 at 20 days, t 3.3), but the replacement edge persists (+0.29 at 20 days, t 1.9).** The edge remains in the swap, not in holding the same stock.

---

**Proposed new rules**

```json
{"rule": {"unranked": 3}, "why": "Trades that leave the ranking drift +1.07% over 20 sessions after exit while replacement-minus-sold is flat (+0.02 at 20d, t 0.0). Exiting after one unranked evening sells into continued upside and swaps into no edge; waiting three evenings lets the drift run before replacing."}
```

```json
{"rule": {"confirm": 2}, "why": "Rank-faded exits carry the only persistent replacement edge (+0.43% at 10 sessions, t 4.1). A single evening’s rank slip may be noise; requiring two consecutive evenings out of favour before closing would confirm the model’s signal has truly weakened and protect the swap edge from whipsaw exits."}
```