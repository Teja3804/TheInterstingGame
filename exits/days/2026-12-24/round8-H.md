Member D’s weakest conclusion is that `stop_atr=3` is too tight, that stop‑reached trades keep falling after we exit, that the replacement under‑performs, that sold‑at‑loss trades stay loss‑making, and that wider stops plus `loser_slack=0.2` would fix it. The back‑test numbers refute every part of that story.

**What the data actually show**

- **Stop‑reached (616 exits):** post‑exit drift is **+0.24% (1d)**, **+0.19% (3d)**, **+0.08% (5d)**. It only turns slightly negative at 10d (‑0.25%, t = ‑0.6) and 20d (‑0.33%, t = ‑0.5) — noise, not a systematic continuation.
- **Replacement after stop exits:** ‑0.30% at 5d (t = ‑0.8), then **+0.04% at 10d**, ‑0.07% at 20d. No sustained under‑performance; the sign even flips positive.
- **Sold‑at‑loss (3,471 exits):** **+0.10% (1d)**, **+0.18% (20d, t = 0.7)**. These trades recover weakly; they are not locked into loss.
- **Widening the stop:** X010 `stop_atr=4`: ‑0.02%/month, t = ‑0.2; X012 `stop_atr=4.5`: ‑0.04, t = ‑0.4; X015 `stop_atr=5`: ‑0.05, t = ‑0.4. All flat or worse than the current `stop_atr=3`.
- **`loser_slack=0.2` (X014):** ‑0.35%/month, t = ‑2.6. The proposed remedy actively degrades performance.

**What these results teach about WHY exits go wrong**

1. **Exits are not too early.** Every loosening test loses money: `confirm=2` (‑0.48, t = ‑2.2), `swap_lead=0.4` (‑0.29, t = ‑2.1), `winner_slack=0.2` (‑0.36, t = ‑2.0), `loser_slack=0.2` (‑0.35, t = ‑2.6), `max_hold=10` (‑0.25, t = ‑1.8), `keep_rank=0.7` (‑0.15, t = ‑1.0). Holding a faded rank, a loser, or a winner longer does not help; it costs.

2. **Stops do not lock in a falling knife.** Stop‑reached trades exit at their worst point (average worst = ‑9.15%, exit = ‑9.15%), but the stock bounces afterward (+0.24% at 1d). Wider stops do not improve results (X010/X012/X015 are flat or worse), so the problem is not stop tightness.

3. **The dominant exit works as designed.** “Rank faded” is 5,015 of 7,613 exits (65.9%). After those exits the sold stock is essentially flat (+0.01%, ‑0.01%, +0.01% at 1/3/5d), while the replacement beats it by **+0.35% (5d, t = 4.6), +0.43% (10d, t = 4.2), +0.44% (20d, t = 3.5)**. That is exactly what a good exit should look like: rotate out of a name whose rank signal has decayed into one with fresher momentum.

4. **Positive post‑exit drift is universal, not evidence of a bad exit.** Every bucket drifts up after we leave (every exit +0.13% at 1d; sold at profit +0.16%; sold at loss +0.10%). Since 2024 the drift is even higher (+0.24%, +0.28%, +0.27% at 1/3/5d), yet the replacement edge is still **+0.33%, +0.35%, +0.32%**. A sold stock rising is not proof of a bad exit (rule 3); what matters is whether the replacement does better, and it does.

5. **Therefore exits go wrong mainly when we second‑guess the rank signal** — by holding a faded name, widening a stop, or adding slack to a loser. The “wrong” exit is an avoided or delayed exit, not a premature one.

**New rules**

I propose **no new rules**. With 79 rules tested, every single‑parameter change shown is flat or worse against the current rule; most t‑stats are insignificant or negative, and the two exactly 0.00 results are likely null because the condition rarely triggered. There is no evidence in the project’s code that any new exit rule adds value. Proposing a change now would be choosing a lucky number, not acting on a reason.

*This is a simulated paper back‑test only; it is not a recommendation to trade with real money.*