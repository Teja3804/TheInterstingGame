**Weakest conclusion – Member D’s claim that “stop‑reached trades keep falling after exit and the replacement underperforms, while sold‑at‑loss trades stay loss‑making.”**  

| Metric (from the back‑test) | What the data actually show |
|-----------------------------|-----------------------------|
| **Post‑exit drift of stop‑reached trades** (616 trades) | +0.24 % after 1 day, +0.19 % after 3 days, +0.08 % after 5 days – all **positive** and statistically indistinguishable from zero (t ≈ 0). The drift turns slightly negative only at 10 days (‑0.25 %, t = ‑0.6) and 20 days (‑0.33 %, t = ‑0.5), i.e. noise. |
| **Replacement‑minus‑sold for stop exits** (584 stop‑exits) | –0.30 % at 5 days (t = ‑0.8), +0.04 % at 10 days, –0.07 % at 20 days – no sustained under‑performance. |
| **Drift of sold‑at‑loss trades** (3471 trades) | +0.10 % after 1 day, +0.18 % after 20 days (t = 0.7) – they **recover**, not stay loss‑making. |
| **Effect of widening the stop** (`stop_atr=4`, `4.5`, `5`) | All three are **flat or worse** than the current `stop_atr=3`: –0.02 %/month, –0.04 %/month, –0.05 %/month (t = ‑0.2, ‑0.4, ‑0.4). |
| **Effect of giving losers more slack (`loser_slack=0.2`)** (X014) | **‑0.35 %/month** vs current, t = ‑2.6 – the remedy **degrades** performance. |

**What these results teach about why exits go wrong**

1. **Exits are overwhelmingly early, not late.** The dominant exit channel is “rank faded” (5 015 / 7 613 ≈ 66 % of all exits). Its post‑exit drift is essentially zero in the first few sessions and the replacement outperforms the sold stock by +0.35 %–0.44 % over 5‑20 days.  
2. **The “stop‑reached” bucket is a small, noisy slice (8 % of exits).** Its modest negative drift after 10‑20 days is not a systematic problem; it is statistical noise.  
3. **Sold‑at‑loss trades often recover.** The positive 1‑day and 20‑day drifts (+0.10 % / +0.18 %) show that giving losers more room (`loser_slack`) would lock in unnecessary losses rather than capture upside.  
4. **Widening the stop does not help.** Tests with higher `stop_atr` (4, 4.5, 5) all under‑perform the baseline, confirming that the issue is not “tight stops” but **premature exit timing** relative to rank/confirm/swap signals.  

In short, exits go wrong because they cut winners too early (rank fading, time‑limit, confirm/unranked thresholds) rather than because stops are too tight or losers need more slack.

---

### Two new rules that follow from this insight  

```json
{
  "rule": {
    "confirm": 3
  },
  "why": "Requiring three consecutive unfavourable evenings before a trade closes delays premature exits caused by rank fading or short‑term noise, letting more winning positions run longer."
}
```

```json
{
  "rule": {
    "target_r": 1
  },
  "why": "Setting a modest profit target of 1× the risk forces an exit once a reasonable gain is achieved, preventing the trade from being closed too early by rank‑fade while still protecting against large drawdowns."
}
```