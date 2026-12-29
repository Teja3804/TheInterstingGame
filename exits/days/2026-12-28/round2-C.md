**Why Member F’s “exits are not wrong” conclusion is the weakest**

Member F argues that the damage from exits is limited to stop‑losses (‑9.14 % at exit) and time‑limit sales (average +5.59 % on winners) and that the replacement’s subsequent performance (‑0.28 % after 5 sessions) shows the exit timing itself is not the leak. The numbers, however, tell a different story:

* **Stop‑reached trades** close at an average **‑9.14 %** from entry, yet the *replacement* stock that takes the same side only gains **+0.28 %** over the next 5 sessions (a **‑0.56 %** relative under‑performance). This gap shows the stop is cutting a losing position **too early**, locking in a loss that the market continues to drift against, and the replacement cannot recover the lost edge.

* **Time‑limit exits** sell winners at **+5.59 %** on average, but the best‑case upside that was left on the table is **+9.72 %** (the “best‑case” figure for all exits). The 20‑session drift after exit is only **+0.75 %**, while the replacement’s 20‑session drift is **‑0.18 %**, indicating that the trade was closed **well before its full profit potential** and the replacement adds no offset.

* **Rank‑faded exits** (the bulk of trades) have a modest **+1.21 %** at‑exit gain, but the replacement outperforms by **+0.36 %/+0.43 %/+0.41 %** over 5/10/20 sessions, proving that the exit itself is not the main source of under‑performance; the problem lies in the *type* of exit (stop or time‑limit) rather than the mere fact that a trade is closed.

Thus the weakest conclusion is the claim that “exits are not wrong” – the data clearly show that **premature stop exits** and **early time‑limit closures** are the primary sources of lost return, not the mere fact that stocks later collapse.

---

### New rules derived from this insight  

```json
{
  "rule": {
    "stop_atr": 2.0
  },
  "why": "A tighter ATR stop (2.0 instead of 3.5) reduces premature exits in the stop‑reached group, where the average at‑exit return is –9.14 % and the replacement under‑performs by –0.28 % over 5 sessions. Capturing losses earlier while still allowing the market to reverse improves the replacement‑minus‑sold gap and overall exit quality."
}
```

```json
{
  "rule": {
    "winner_slack": 0.2
  },
  "why": "Allowing profitable trades to stay a modest amount longer (winner_slack = 0.2) lets winners capture more of the +9.72 % best‑case upside versus the current +5.59 % average. This reduces the loss of potential gain seen in time‑limit exits and strengthens the replacement advantage."
}
```