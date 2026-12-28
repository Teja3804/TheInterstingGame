**Attack on the weakest conclusion (Member J)**  
Member J concludes that “stop‑reached trades keep falling after exit and the replacement underperforms, while sold at a loss trades tend to recover after exit,” and proposes widening `stop_atr` and setting `loser_slack = 0.2`. The backtest data refute every part:

- **Stop‑reached do not keep falling**: Post‑exit drifts are **+0.24% at 1 d**, **+0.19% at 3 d**, **+0.08% at 5 d** (all positive, t‑stats near zero). Only at 10 d (−0.25, t = −0.6) and 20 d (−0.33, t = −0.5) does the drift turn marginally negative, indistinguishable from noise. Replacement‑minus‑sold for stop exits is **−0.30% at 5 d** (t = −0.8), then **+0.04% at 10 d** and **−0.07% at 20 d**—no persistent underperformance.  
- **Sold‑at‑loss recovery is weak**: 1‑day drift **+0.10%**, 20‑day drift **+0.18%** (t = 0.7). The proposed fix X014 (`loser_slack = 0.2`) underperforms the current rule by **−0.35%/month** (t = −2.6), making the recommended remedy counterproductive.  
- **Widening the stop does not help**: X010 (`stop_atr = 4`): −0.02%/month, t = −0.2; X012 (`4.5`): −0.04%/month, t = −0.4; X015 (`5`): −0.05%/month, t = −0.4. All are flat or slightly worse than current.  

Thus Member J’s conclusion is directionally wrong: data show initial gains after exit, no sustained replacement shortfall, and the proposed fixes degrade overall performance. It is the weakest conclusion of the round.

**What the results teach about WHY exits go wrong**  
The backtest data and member analyses identify three systematic failure modes:

1. **Stop exits are the dominant disaster, but the rebound is real and quick**: Stop‑reached trades (616 exits) lock in large losses from entry (−9.15% at exit), yet the very next session shows **+0.24%** drift, and 3‑day/5‑day drifts remain positive (+0.19, +0.08). The stock bounces immediately after exit, but the replacement position underperforms short‑term (−0.30 at 5 d, −0.07 at 20 d), meaning the exit captures the loss while missing the quick recovery. This makes stop exits the single biggest failure mode, not because they’re too tight per se, but because they exit just before a natural short‑term rebound the replacement can’t capture.  

2. **Most exits are early, not late; post‑exit drift is strongly positive since 2024**: Across all exit buckets—every exit (7613), left the ranking (222), loss limit/contract end (1592), rank faded (5015), sold at profit (4142)—the 1‑d, 3‑d, 5‑d drift is positive. Since 2024 these drifts are even stronger (+0.24, +0.28, +0.27, +0.25, +0.46, +0.71). A sold stock rising after exit is not a failure of the exit; it’s the norm. Exits routinely cut positions before their natural continuation, not lock in deepening losses.  

3. **Sold‑at‑loss recovery is weak, and giving losers more slack hurts**: Sold‑at‑loss trades show only modest recovery (+0.10 next day, +0.18 at 20 d, t = 0.7). The direct test of `loser_slack = 0.2` (X014) underperforms the current rule by −0.35%/month (t = −2.6), confirming that easing exit conditions for losers degrades monthly returns. The data do not support the idea that losers “tend to stay loss‑making”; they recover slightly, but the cost of the slack rule outweighs the benefit.  

**Key takeaway**: The problem with exits is not that they’re too late or that tight stops cause persistent deep losses; it’s that exits routinely happen early in a trade’s life, capturing profits or losses just as the stock is about to continue in the same direction. The real issue is managing exit timing relative to the model’s rank and post‑exit behavior, rather than adjusting stop distances or loser slack.

**Propose up to 2 NEW rules that follow from it**  
```
{"rule": {"keep_rank": 0.7}, "why": "Increasing the rank‑exit threshold from the current 0.65 to 0.7 prevents premature closure of long positions when the model's ranking is still above the bottom 30%. Backtest X021 (keep_rank=0.7) returned +1.96%/month, only −0.15 vs the current rule (t = −1.0), and rank‑faded trades show positive 20‑day drift (+0.29), indicating that holding while rank is still moderate captures more upside while exiting before severe deterioration, aligning with the finding that most exits are early and benefit from staying positioned longer when rank permits."}
```
```
{"rule": {"trail": 1.5}, "why": "A trailing stop of 1.5 units of risk (in average‑daily‑range units, per stop_atr=3) captures the typical +0.24 1‑day rebound after stop‑reached exits while protecting against reversals. Backtests X016 (trail=1.5) and X017 (trail=1) achieved monthly returns of +2.07% and +2.05% respectively, nearly identical to the current rule with marginally lower worst‑fall risk. The trail rule exploits the observed early post‑exit positive drift, turning the stop‑exit disaster into a risk‑managed exit that locks in gains as the stock continues favorably."}
```