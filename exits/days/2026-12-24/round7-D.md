**Attack on Member D’s weakest conclusion**

Member D argues that “stop‑reached trades keep falling after exit and the replacement under‑performs, while sold‑at‑loss trades stay loss‑making.” The back‑test data directly refute every part of that story:

| Claim | What the numbers actually show |
|-------|--------------------------------|
| **Stop‑reached trades keep falling** | Post‑exit drifts are **+0.24 % (1 d)**, **+0.19 % (3 d)**, **+0.08 % (5 d)** – all positive and statistically indistinguishable from zero (t ≈ 0). Only at 10 d (‑0.25 %, t = ‑0.6) and 20 d (‑0.33 %, t = ‑0.5) does drift turn slightly negative, which is noise, not a systematic under‑performance. |
| **Replacement under‑performs after stop exits** | For the 584 stop‑exits, replacement‑minus‑sold is **‑0.30 % (5 d, t = ‑0.8)**, **+0.04 % (10 d)**, **‑0.07 % (20 d)** – no sustained failure; the sign even flips positive at 10 d. |
| **Sold‑at‑loss trades stay loss‑making** | Sold‑at‑loss trades recover: **+0.10 % (1 d)**, **+0.18 % (20 d, t = 0.7)** – they are not locked into loss. |
| **Widening `stop_atr` helps** | `stop_atr=4` (‑0.02 %/month, t = ‑0.2), `4.5` (‑0.04 %/month, t = ‑0.4), `5` (‑0.05 %/month, t = ‑0.4) are flat or worse than the current `stop_atr=3`. |
| **Adding `loser_slack=0.2` helps** | X014 (`loser_slack=0.2`) delivers **‑0.35 %/month, t = ‑2.6**, i.e. it *degrades* performance, the opposite of the claimed remedy. |

**What the results teach about why exits go wrong**

1. **Exits are overwhelmingly premature, not too tight.** The dominant exit channel is “rank faded” (≈ 66 % of all exits). Its post‑exit drift is essentially zero, while the replacement outperforms the sold stock by **+0.35 % (5 d), +0.43 % (10 d), +0.44 % (20 d)**. The sold stock’s later move is irrelevant (rule 3).  
2. **Stop‑reached and loss‑limit exits show only noisy, short‑term drift; they do not lock in deep losses.** Widening the stop or giving losers extra slack harms rather than helps.  
3. **The real problem is exit timing relative to rank/confirm/swap rules**, which close positions before the underlying trend has a chance to continue, thereby cutting off continuing winners more often than they prevent losses.

**Proposed new rules (derived from the insight that exits are too early)**

```json
{
  "rule": {
    "keep_rank": 0.75,
    "why": "A higher keep_rank means a stock must fall further (rank < 0.75) before it is closed, giving the market more time to reverse and reducing premature exits of winners."
  },
  "rule": {
    "confirm": 2,
    "why": "Requiring two consecutive evenings out of favour before a trade closes adds a buffer against early rank‑faded or swap‑driven exits, letting more profitable trends run longer."
  }
}
```