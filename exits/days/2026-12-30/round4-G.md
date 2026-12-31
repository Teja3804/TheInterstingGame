**Weakest conclusion I attack: Member B’s claim that positive post-exit drift for “sold at a loss” “directly refutes large negative returns.”**

It does not. The sold-at-loss bucket (3,477 trades) exits at **−3.84% average**, with worst excursion **−5.32%**. Its post-exit drift is only **+0.11% (t 1.8) at 1d to +0.20% (t 0.8) at 20d**. That says the stock did not rebound much after we left; it does not say the realized loss was small, nor that the exit was well timed. The relevant test is replacement edge, and B does not show it for that bucket. The overall swap edge is positive — **+0.29% (t 4.0) at 5d, +0.39% (t 4.9) at 10d, +0.34% (t 3.3) at 20d** — but that is a different statement from “large negative returns are refuted.”

**What these results teach about why exits go wrong**

- The main failure is **not** a too-tight stop. Stop-reached exits are only **618 of 7,626 (8.1%)**, exit at **−9.20%**, and then drift further against the position: **−0.19% at 10d, −0.37% at 20d**. X057 (`stop_atr=3.5`) gave **+2.03%/month, −0.00 vs current, t −0.0**, with worst fall **29% vs 26%**. Wider stops did not help.
- The dominant rank-faded engine is working: **5,021 exits**, sold stock roughly flat/negative, replacement better by **+0.37% (t 4.8) at 5d, +0.45% (t 4.4) at 10d, +0.40% (t 3.0) at 20d**. So `confirm=1` is not shown to be harmful.
- The weak bucket is **left the ranking** (222 trades): the sold stock keeps rising **+0.31% / +1.01% / +1.34% at 5/10/20d**, while the replacement edge fades to **+0.37% (t 1.3), +0.20% (t 0.4), +0.02% (t 0.0)**. That is the one place where closing after one unranked evening looks potentially premature.
- The **+0.50% next-day snap-back (t 5.8)** is in **loss limit or contract end**, not stop reached. Contract end is scheduled; it cannot be used to prove the stop is too tight.
- Since 2024, post-exit drift is positive **+0.70% (t 3.0) at 20d**, but replacement edge is still positive **+0.29% (t 1.8)**. Rotation still works, but the margin is smaller.

**Proposed new rules**

```json
{"rule": {"unranked": 2}, "why": "Left-ranking exits are the weak bucket: sold stock rises +0.31/+1.01/+1.34 at 5/10/20d and replacement edge fades to +0.02 (t 0.0) at 20d. Requiring two consecutive unranked evenings is a targeted test of whether one missing rank is noise; it leaves the working rank-faded engine alone."}
```

```json
{"rule": {"confirm": 2}, "why": "Least-explored setting and a direct test of whether one-evening rank dips are noise. The rank-faded evidence argues against delaying exits, so this is a low-priority test: if it lowers return, reject it."}
```