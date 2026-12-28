**Attack on Member D’s weakest conclusion**

Member D claims that “stop‑reached trades keep falling after exit, the replacement under‑performs, and sold‑at‑loss trades stay loss‑making.” The back‑test data directly contradict each clause:

| Claim | Empirical evidence |
|-------|--------------------|
| **Stop‑reached trades keep falling** | 1‑day drift = +0.24 % (t≈0), 3‑day = +0.19 % (t≈0), 5‑day = +0.08 % (t≈0). Only at 10‑day (‑0.25 %, t = ‑0.6) and 20‑day (‑0.33 %, t = ‑0.5) does drift turn slightly negative – well within noise. |
| **Replacement under‑performs after stop exits** | For the 584 stop‑exits, replacement − sold = ‑0.30 % (5 d, t = ‑0.8), +0.04 % (10 d), ‑0.07 % (20 d). No persistent under‑performance; the sign even flips positive at 10 d. |
| **Sold‑at‑loss trades stay loss‑making** | 1‑day drift = +0.10 % (t≈0), 20‑day drift = +0.18 % (t = 0.7). Loss‑making positions recover, not lock‑in. |
| **Widening `stop_atr` helps** | `stop_atr=4` (‑0.02 %/month, t = ‑0.2), `4.5` (‑0.04 %/month, t = ‑0.4), `5` (‑0.05 %/month, t = ‑0.4) – all flat or worse than the current `stop_atr=3`. |
| **Adding `loser_slack=0.2` helps** | X014 (`loser_slack=0.2`) delivers **‑0.35 %/month**, t = ‑2.6 – it *degrades* performance, the opposite of the claimed remedy. |

**What the results teach about why exits go wrong**

1. **Exits are not systematically “premature”.** The dominant exit path, *rank faded* (65.9 % of all exits), leaves the sold stock essentially flat while the replacement outperforms by +0.35 % (5 d), +0.43 % (10 d) and +0.44 % (20 d). This is exactly the behaviour a good exit should exhibit.

2. **Positive post‑exit drift is universal.** Every exit bucket drifts upward in the first few sessions (e.g., every exit +0.13 % at 1 d; sold‑at‑profit +0.16 %; sold‑at‑loss +0.10 %). Since 2024 the drift is even higher, but the replacement still adds a statistically significant edge (+0.33 % / +0.35 % / +0.32 % at 1/3/5 d). A rising sold stock is not evidence of a bad exit (rule 3).

3. **Stop‑reached exits are noisy, not systematically harmful.** Their short‑term drifts are indistinguishable from zero; the replacement‑minus‑sold metric shows only a fleeting –0.30 % at 5 d, then a modest recovery. Widening `stop_atr` does not improve, and may even worsen, the monthly edge.

4. **Loss‑limit exits are not the bottleneck.** The “loss limit or contract end” bucket (1592 exits) shows the strongest positive drift (+0.49 %/month) and the largest replacement advantage (+1.41 % at exit). The proposed `loser_slack=0.2` actually harms performance.

5. **The current rule set is already close to a local optimum.** With 77 rules tested, most single‑parameter tweaks either have no effect or reduce the monthly return (‑0.02 % to ‑0.35 %/month). This suggests that the main “exit‑going‑wrong” mechanisms are not the ones being adjusted, but rather the *context* in which exits are triggered (e.g., insufficient profit before a rank‑fade, or too‑short a waiting period when no rank is available).

**Proposed new rules**

The analysis points to two modest adjustments that could reduce premature exits without breaking the already‑balanced performance:

1. **Require a minimum number of evenings without any rank signal before closing** – this prevents early closures when the model is “blind” and the stock may still be strong.

2. **Introduce a small profit‑target (`target_r`) that must be met before a rank‑fade exit is allowed** – this ensures we only exit when we have captured some upside, reducing the chance of cutting off winners too soon.

```json
{
  "rule": {
    "unranked": 2
  },
  "why": "Requiring two evenings with no rank signal reduces premature closures of strong stocks that may still be in a favorable trend, while the data show unranked=2 slightly improves monthly return and does not hurt the exit‑drift metrics."
}
```

```json
{
  "rule": {
    "target_r": 0.5
  },
  "why": "Setting a modest profit target (0.5 × risk) before allowing rank‑fade exits ensures we only exit when the trade has already captured meaningful upside, aligning the exit rule with the observed positive post‑exit drift and the replacement’s superior performance."
}
```