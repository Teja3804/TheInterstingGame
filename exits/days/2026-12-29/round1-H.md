**Where exits go wrong**  
The clearest mistake is the **“loss limit or contract end”** bucket (1,597 trades): these exit with a +1.39 % average profit but had a –3.52 % drawdown, and the stock then drifts up another +0.84 % over 20 sessions (t=2.5) while the replacement adds only +0.19 %. This means a risk limit (likely the initial stop) is cutting trades just before they recover.  
A second leak is **“time limit”** (168 trades): they exit at +5.45 % but the stock adds +0.86 % more in 20 sessions and the replacement actually underperforms at 20d (–0.12 %).  
Since 2024 the post-exit drift has widened across all categories (+0.75 % at 20d, t=3.3), confirming the current regime favours longer holds. Single-parameter tweaks have been exhausted (best +0.07 %/month, t≤1.2); a combination that both **extends the holding window** and **gives winners a defined profit-taking level** is the logical next step.

```json
{"rule": {"max_hold": 21, "target_r": 1.5}, "why": "Extends the maximum hold by one session to capture the persistent post-exit drift, while taking profits at 1.5× risk to prevent giving back gains on extended moves; both changes showed independent +0.07%/month improvements."}
```

```json
{"rule": {"max_hold": 21, "stop_atr": 3.5}, "why": "Pairs the longer hold with a modestly wider initial stop to reduce the premature 'loss limit' exits that show strong mean-reversion after exit, without the drawdown penalty seen at stop_atr=4."}
```