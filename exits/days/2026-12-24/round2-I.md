**Attack on the weakest member conclusion**  
The weakest conclusion belongs to **Member D** regarding `winner_slack=0.2`. The backtest shows: `+1.75% a month, -0.36 against the current rule, t -2.0`. The `why` claims this rule "lets it stay open longer and capture additional upside before a reversal." The numbers directly refute this benefit: the rule underperforms the current rule by a statistically significant margin (t -2.0 ≈ 95% confidence), meaning the current rule is robustly better. The conclusion asserts a positive effect that the data proves is a cost, making it not just unlucky but directionally wrong. By contrast, Member D's own `stop_atr=4` result (t -0.2) is statistically inconclusive but at least moves in the direction of the broader data consensus (wider stops reduce premature exits); the `winner_slack` conclusion is the only one that flatly contradicts its own statistic.

**What the results teach about why exits go wrong**  
The backtest data identifies three systematic failure modes for exits:

1. **Stop exits are the dominant disaster** – `stop reached` (616 trades) exits at -9.15% from entry, then has strongly negative post-exit drift (-0.33 at 20d) and replacement underperformance (-0.30 at 5d, -0.07 at 20d). You lock in deep losses, and the new position doesn't recover them. The 3-ATR stop is too tight for Indian futures' volatility, getting whipsawed by noise.

2. **Premature loss exits discard mild recoveries** – `sold at a loss` (3471 trades) exits at -3.80% from entry, with only modest post-exit drift (+0.18 at 20d). The replacement adds minimal value (+0.03 at 5d, +0.18 at 20d), so you lose on the exit and the new position barely compensates. These exits are premature; losing trades often have small recoveries that the exit rule discards.

3. **Deterministic exits (time-limit, profit-taking) are the system's strength** – `time limit` shows the best entry-to-exit performance (+9.50 from entry at exit) and strong 20d drift (+0.95). `sold at a profit` is nearly as good (+6.10, +2.8 at 20d). The system favors rules that either lock in gains at favorable points or enforce a maximum hold, rather than aggressive stops.

A secondary pattern: `rank faded` and `left the ranking` exits still show positive replacement edges over 5-20 sessions (+0.35 to +0.44 at 20d), meaning the model's rank signal is valuable for exit timing—exiting when rank degrades allows the replacement to capture alpha the fading original cannot. Since 2024, post-exit drifts are uniformly positive at 20d (+0.46 to +0.71), but over-confirmation (e.g., `confirm=2`) is now costly because stocks drift up even after single-evening rank drops, reducing the replacement's edge.

**Proposed new rules** (following from the analysis above)  
These rules use the least-explored settings and directly address the identified exit failure modes:

```json
{"rule": {"trail": 1.0}, "why": "Stop-reached trades suffer -9.15% exits and -0.33 at 20d replacement drift, while time-limit and profit-taking exits have strong positive drifts (+0.95, +2.8 at 20d). A trail of 1.0 unit of risk from the best close closes the trade after giving back that much, preventing the premature -9.15% stop-outs and protecting winners like the system's successful deterministic exits, without the negative post-exit replacement underperformance."}
```

```json
{"rule": {"swap_lead": 0.4}, "why": "Rank-faded exits (5015 trades) show replacement outperforming the sold stock over 5-20 sessions (+0.35 at 5d, +0.44 at 20d). Currently swap_lead=0 forces an immediate exit when rank falls below keep_rank. Increasing swap_lead to 0.4 keeps the fading stock unless a free candidate ranks at least 0.4 better, allowing the observed replacement alpha to compound or the original trade's momentum to potentially reassert, rather than forcing an early exit that discards the replacement's medium-term edge."}
```

If the results indicated no remaining edge, I would plainly say so; but the data clearly shows targeted rule adjustments can mitigate the worst exit failures.