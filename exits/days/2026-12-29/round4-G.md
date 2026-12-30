**Attack on Member H**

Member H concludes that “the real leaks are mechanical non-rank exits that cut profitable trades.” The numbers do not support that diagnosis.

- **Loss limit or contract end** (1,597 trades) closes at an average **+1.39% profit**, not a loss. **Time limit** (168 trades) closes at **+5.45% profit**. These are not trades being cut at a loss; they are trades already in profit.
- The post-exit drift is positive (+0.84% at 20d for loss limit/contract end, t 2.5; +0.86% at 20d for time limit, t 1.2), but the replacement captures only **+0.19%** and **-0.12%** respectively. The gap is therefore a **replacement-quality problem**, not an exit-timing problem. On the tiny time-limit sample, holding would beat swapping by only 0.12%, and that bucket is just 2.2% of all exits. Contract end is forced by futures expiry, not a rule we can tune.
- H’s remedy—holding longer—has already been tested and failed: **X048** (`max_hold=21, target_r=1.5`) is **-0.11%/month, t -1.1**; **X051** (`max_hold=21, unranked=3`) is **-0.13%/month, t -1.3**; **X049** (`max_hold=21, stop_atr=3.5`) is **+0.01, t +0.1**. None beats the current rule.

So H misattributes the leak: the exit is not too early; the replacement after a mechanical exit is simply weaker.

---

**What the results teach about WHY exits go wrong**

- **Stops are not too early.** Stop-reached trades peaked at only +1.62%, closed at -9.16% (the worst point), and kept falling -0.47% at 20d. They were stopped at the bottom of broken names, not before a recovery.
- **Rank rotation works.** Rank-faded exits (5,018 trades) close at +1.22% profit; the replacement then beats the sold stock by +0.41% at 20d while the sold stock drifts roughly flat (+0.30%).
- **Winner exits are not a leak.** Sold-at-profit trades drift +0.54% at 20d and the replacement matches exactly +0.54%, so closing winners does not sacrifice uncaptured drift.
- **The only uncaptured drift is after mechanical non-rank exits**, and there the issue is what we buy next, not when we sell. Because 104 rules have been tried, the flat/negative results on `max_hold`, `stop_atr`, `cooldown`, `loser_slack`, and `swap_lead` show that exit timing cannot be tuned to capture this drift. Any remaining gain must come from reducing noisy exits or improving the swap decision, not from holding longer.

---

**New rules (untested; no backtest results claimed)**

```json
{"rule": {"confirm": 2}, "why": "Rank is noisy. The dominant exit bucket is rank faded (5,018 trades), yet the sold stock's post-exit drift is flat (-0.00% to +0.30%), so many of these exits look like one-day rank whipsaws rather than genuine trend breaks. Requiring two consecutive evenings out of favor before closing avoids selling on noise and cuts turnover into replacements that have not been shown to outperform on such marginal signals."}
```

```json
{"rule": {"trail": 1.0}, "why": "A fixed profit target was already tested and failed (X048 target_r=1.5, -0.11%/month, t -1.1) because it forces an exit regardless of trend. A trailing stop that triggers only after giving back 1.0 unit of risk from the best close is softer: it lets winners run until a genuine reversal instead of selling on a rank tick. Since winner exits are already compensated by the replacement (+0.54% drift vs +0.54% replacement at 20d), the risk of holding longer is mainly giving back open profit, not missing replacement drift; a trail limits that give-back without capping upside."}
```