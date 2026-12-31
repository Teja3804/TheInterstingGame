**Attack on Member G’s weakest conclusion**  
Member G concludes: *“The exit desk is mainly a relative-rotation engine, and the main exit is working.”* While the rank-faded engine (66% of exits) does work — replacement beats sold stock by **+0.37% (5d, t=4.8), +0.45% (10d, t=4.4)** — this conclusion treats the other 34% of exits as noise. They are not.

- **Contract end / loss limit (21% of exits, 1,597 trades):** The model’s edge *persists* at exit: **+0.50% next-day snap-back (t=5.8)**. Yet the replacement edge is modest (+0.14–0.31%, t≤1.2). The exit is forced by expiry, not by signal decay. The rotation engine has no strong alternative here.
- **Stop reached (8%, 618 trades):** These trades never worked (best +1.58%, worst −9.20%). The stop correctly cuts them, but the replacement edge at 5d is **−0.13% (t=−0.4)** — the engine has no better candidate. The stop is a backstop for entry failure, not an exit-timing tool.
- **Time limit (2%, 168 trades):** Forced exit at +5.40% while best was +9.48%. Structural constraint leaves money on the table.
- **Left the ranking (3%, 222 trades):** Signal lost. Replacement edge **+0.37% (5d, t=1.3) fading to +0.02% (20d, t=0.0)**. Immediate exit (unranked=1) swaps into a weak alternative.

**What the results teach about WHY exits go wrong**  
Exits go wrong when the **model’s relative signal is overridden by a hard constraint** (contract expiry, max hold, stop) or **disappears entirely** (unranked). In those cases the rotation engine either has no edge (stop reached, contract end) or the edge is weak and transient (left ranking). The rank-faded exit works because it is *purely signal-driven* and the replacement is strongly selected. The current `confirm=1` and `unranked=1` are maximally aggressive on signal loss; they may be too trigger-happy for the non-rank-faded buckets where the replacement edge is thin.

**New rules to test** (least explored settings: `confirm`, `unranked`)

```json
{"rule": {"confirm": 2}, "why": "Rank-faded exits (66% of trades) show strong replacement edge at 5d (t=4.8) and 10d (t=4.4). Requiring 2 consecutive unfavorable evenings instead of 1 filters residual single-day noise without materially slowing the rotation — the 10d edge persists. If noise causes premature rank-faded exits, confirm=2 should reduce turnover and improve timing; if not, the cost is one extra day on a fading position."}
```

```json
{"rule": {"unranked": 3}, "why": "Left-the-ranking exits (3% of trades) show a weak, fading replacement edge (+0.37% at 5d t=1.3 → +0.02% at 20d t=0.0). Current unranked=1 forces exit after one night without a rank, likely on temporary data gaps. Waiting 3 evenings allows the stock to re-enter the ranking; if it does, we avoid a low-edge swap. If not, we exit with the same weak replacement — but with less churn."}
```