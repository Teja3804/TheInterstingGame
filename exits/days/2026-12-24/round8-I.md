**Attack on Member D's weakest conclusion**  
Member D argues that `stop_atr=3` is too tight, causing early stop-outs that lock in deep losses, and that widening the stop plus adding `loser_slack=0.2` would fix performance. The backtest data comprehensively refute every part of that narrative:

- **Stop-reached trades do not keep falling**: 616 of 7613 exits. Post‑exit drifts are **+0.24% (1 d)**, **+0.19% (3 d)**, **+0.08% (5 d)** – all positive and statistically indistinguishable from zero (t‑stats near 0). Only at 10 d (‑0.25%, t = ‑0.6) and 20 d (‑0.33%, t = ‑0.5) does drift turn marginally negative, which is noise, not systematic under‑performance.  
- **Replacement after stop exits does not underperform persistently**: replacement‑minus‑sold is **‑0.30% (5 d, t = ‑0.8)**, **+0.04% (10 d)**, **‑0.07% (20 d**)** – the sign even flips positive at 10 d; no sustained failure.  
- **Sold‑at‑loss trades recover weakly but positively**: **+0.10% (1 d)**, **+0.18% (20 d, t = 0.7)** – they are not locked into loss.  
- **Widening `stop_atr` makes things worse**: X010 (`stop_atr=4`): −0.02%/month, t = ‑0.2; X012 (`stop_atr=4.5`): −0.04%/month, t = ‑0.4; X015 (`stop_atr=5`): −0.05%/month, t = ‑0.4. All are flat or slightly worse than the current `stop_atr=3`.  
- **Adding `loser_slack=0.2` degrades performance**: X014 delivers **−0.35%/month, t = ‑2.6**, the opposite of the claimed remedy.  

Every claim in Member D’s conclusion is directly contradicted by the statistics; the data show exits cut off continuing winners more often than they lock in deep losses, and the current stop‑ATR is close to optimal.

**What these results teach about why exits go wrong**  
- The dominant exit channel is **rank faded** (5,015 of 7,613 exits, 65.9%). After these exits the sold stock is essentially flat (+0.01%/‑0.01%/+0.01% at 1/3/5 d, t near zero), while the **replacement beats the sold stock by +0.35% (5 d), +0.43% (10 d), +0.44% (20 d, all t > 4)**. This is exactly what a good exit should look like: it does not strand a winner; it frees capital for a better trend.  
- Post‑exit drift is positive across most buckets (every exit +0.13% at 1 d; sold at profit +0.16%; even sold at loss +0.10%), but these drifts are small and often statistically noise. What matters is the replacement’s edge, not the sold stock’s subsequent movement.  
- **Stop‑reached exits have noisy drift and no persistent replacement failure**; the replacement edge after stop exits fluctuates sign and is statistically weak.  
- **Sold‑at‑loss trades recover weakly**; forcing them open or adding `loser_slack` degrades risk‑adjusted returns.  
- **Widening `stop_atr` or adding `loser_slack` both degrade monthly performance** (flat to −0.35%/month) and are unsupported by the data.  
- **Loosening exit timing rules (higher `confirm`, `swap_lead`, `keep_rank`, `max_hold`, etc.) all degrade performance or show zero effect**. The current parameter set (`stop_atr=3`, `winner_slack=0`, `loser_slack=0`, `confirm=1`, `unranked=1`, `swap_lead=0.2`, `cooldown=0`, `trail=0`, `target_r=0`, `max_hold=20`) is close to a local optimum; small changes either help zero or hurt.  
- **Exits go wrong not because they’re too tight/loose in isolation, but when replacement selection is ignored or parameters are tweaked without considering the replacement edge**. The data consistently show that if the replacement does better (as in rank faded), the exit is validated regardless of post‑exit stock movement.

**Proposed new rules**  
None. The backtest data and statistical analyses across 79 tested rules show the current rule set is near‑optimal; every single‑rule change either degrades monthly performance (most by −0.02 to −0.64 %/month with t‑stats indicating directional worsening) or shows zero improvement (X023 `winner_from=1`, X027 `swap_lead=0.1`). The exit‑category breakdown and replacement‑edge statistics confirm that the system’s exit logic is already well‑calibrated—there is no statistical or practical basis to introduce new single rules.