**Where exits go wrong:**  
The clearest mistake is **stop losses hitting at the worst moment**. The 618 “stop reached” trades exit at −9.20 % (the maximum adverse excursion of the trade) and the stock rebounds +0.28 % the next session (t=1.3). The broader “loss limit or contract end” group (1,597 trades) also shows a strong next-day snap-back of +0.50 % (t=5.8). This indicates the 3 ATR stop is too tight for the noise level, shaking positions out at the low.  

Conversely, **rank-faded exits (66 % of trades) work well**: the replacement beats the sold stock by +0.37–0.45 % over 5–10 sessions (t=3–4.8). The current keep_rank=0.65 lets a long drift to rank 0.65 before exiting; a slightly stricter threshold would rotate earlier into the better-ranked replacement without adding the drag that confirm=2/3 introduced.

```json
{"rule": {"stop_atr": 3.5}, "why": "Wider stop reduces shake-outs at the worst tick; stop-reached exits show immediate +0.28% rebound (t=1.3) and loss-limit exits +0.50% next day (t=5.8), so 3 ATR is too tight."}
```

```json
{"rule": {"keep_rank": 0.7}, "why": "Rank-faded exits (5,021 trades) already show replacement beats sold by +0.37-0.45% (t=3-4.8); exiting longs at rank<0.7 instead of 0.65 rotates sooner into the stronger candidate without the turnover penalty of confirm>1."}
```