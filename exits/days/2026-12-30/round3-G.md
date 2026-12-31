**Weakest conclusion I attack: Member J’s “the 3 ATR stop is inside the noise envelope, so widen it.”**

The evidence J cites does not support that:

- The **+0.50% next-day snap-back (t 5.8)** is for **“loss limit or contract end” (1,597 trades)**, not **“stop reached” (618 trades)**. Contract end is a scheduled exit, not a stop being shaken out. Mixing them cannot prove the stop is too tight.
- Pure **stop reached** post-exit drift is **+0.28 (t 1.3), +0.31 (t 1.1), +0.18 (t 0.5)** at 1/3/5 days, then **−0.19 (t −0.5), −0.23 (t −0.4), −0.37 (t −0.6)** at 10/15/20 days. That is a weak early bounce that fades into adverse drift, not a sustained rebound.
- The replacement is not reliably better after stop-reached exits: **−0.13 (t −0.4)** at 5d, **+0.29 (t 1.2)** at 10d, **+0.15 (t 0.4)** at 20d.
- The direct wider-stop test, **X057 `stop_atr=3.5`**, gave **+2.03% a month, −0.00 vs current, t −0.0**, with **worst fall 29% vs 26%**. It did not improve return and worsened drawdown.
- “Exit at the worst tick” is definitional for a stop: stop-reached trades show **best +1.58 / worst −9.20 / exit −9.20**. A wider stop would allow a deeper adverse excursion, not avoid the low.
- J also mislabels X056: it is not a pure stop tightening; it pairs **`stop_atr=2.5` with `target_r=2`** and only gave **+0.02% (t 0.2)**. That is noise, not proof either way.

**What this teaches about why exits go wrong**

The exit desk is mainly a **relative-rotation engine**, and the main exit is working. **Rank faded** is 5,021 trades and the replacement beats the sold stock by **+0.37 / +0.45 / +0.40% at 5/10/20 sessions (t 4.8 / 4.4 / 3.0)**. Slowing those exits is the wrong direction.

**Stop reached** is a weak group, but not because the stop is too tight. Those trades never worked much (**best +1.58%**) and then lost heavily (**−9.20%**). The post-exit drift does not show a durable rebound. The problem is entry/position risk, not exit timing; widening the stop just adds drawdown.

The **“loss limit or contract end”** snap-back is real but mixed and not pure stop evidence. The **left-ranking** and **time-limit** groups have positive post-exit drift, but they are small and the replacement edge fades. Since 2024, post-exit drift is positive, but the replacement still beats the sold stock by **+0.32 / +0.35 / +0.29% at 5/10/20 (t 3.0 / 2.6 / 1.8)**, so rotation still adds value.

The least-explored settings are `confirm` and `unranked`. I would **not** propose `confirm=2`, because it would delay the working rank-faded exits. A small targeted test remains for `unranked`, because the left-ranking group is rare and its replacement edge fades to about zero by 20 sessions.

```json
{"rule": {"unranked": 2}, "why": "Left-ranking exits are only 222 trades and the sold stock drifts positive afterward (+1.01 at 10d, t 1.7; +1.34 at 20d, t 1.6), while the replacement edge fades to +0.02 at 20d (t 0.0). Requiring two unranked evenings is a small, targeted test of whether those rare exits are slightly early; it is not a strong edge and should be judged as a backtest, not a promise."}
```