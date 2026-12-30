**Attack on Member F’s weakest conclusion**

F’s weakest claim is the “winner-exit drift” arithmetic: sold-at-profit trades drift **+0.54% at 20d**, and F says the replacement also outperforms by exactly **+0.54%**, giving **+1.08% if held instead of closed**. That is not in the table. The table gives replacement-minus-sold for **every swap** (+0.34 at 20d) and for categories, but **not** for the sold-at-profit bucket. Even if the replacement matched +0.54, holding instead of swapping would be **equal**, not +1.08; F double-counts the same drift.

F’s “non-rank exits leak” claim is also misread:

- **Loss limit or contract end**: replacement minus sold is **+0.19 at 20d**, so the replacement **beat** the sold stock by 0.19. The +0.84 post-exit drift is not “uncaptured”; the replacement did better.
- **Time limit**: replacement minus sold is **−0.12 at 20d**, so the sold stock beat the replacement by only 0.12, not ~0.98. It is also only **168 trades**, t 1.2.

**What the results teach about why exits go wrong**

The exit engine is not mainly “too early.”

- **Rank faded** is the dominant working bucket: 5,018 trades, replacement beats the sold stock by **+0.36 / +0.43 / +0.41%** at 5/10/20 sessions.
- **Stop reached** is also working: 616 trades peaked at only **+1.62%**, closed at **−9.16%**, and kept falling **−0.47% at 20d**; the replacement beat them by **+0.23% at 20d**. These are broken trades, not premature exits.
- **Every exit** shows **+0.39% at 20d** post-exit, while every swap shows replacement-minus-sold **+0.34% at 20d**. There is no broad leak from closing too early.
- Longer holds and profit targets are not supported: **X048 −0.11**, **X049 +0.01**, **X047 −0.17**, **X051 −0.13**.

So the problem is not “hold longer.” It is trades that peak small and then collapse, plus avoiding unnecessary delay of rank rotation. The least-explored lever that follows from that is a trailing exit from the best close, not a blanket longer hold.

```json
{"rule": {"trail": 1.0}, "why": "Stop-reached trades peak at only +1.62% and close at -9.16%, the worst point; a trailing exit from best close is the least-explored way to cut those reversals without delaying rank exits."}
```

```json
{"rule": {"winner_from": 1.0, "winner_slack": -0.1}, "why": "Winner exits show +0.54% post-exit drift at 20d, but the table does not show a bucket-specific replacement differential; a small negative winner slack after 1R tests whether fading winners should give back less, without a blanket longer hold."}
```