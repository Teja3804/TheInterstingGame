**Weakest conclusion I would attack: Member F’s “stop-loss orders are hit too early, especially on losing positions.”**

The stop-reached bucket says the opposite. Those 616 trades peaked at only **+1.62%** and closed at **−9.16%**; after exit the stock did **+0.23 / +0.09 / +0.02 / −0.38 / −0.41 / −0.47%** at 1/3/5/10/15/20 sessions. The replacement beat the sold stock by **+0.16% at 10d and +0.23% at 20d**. So stopped names did not recover; they kept falling, and the swap was better. A tighter stop or a trail is not supported by that bucket. F’s `trail=1` rationale — “reduces premature stop-loss exits” — is especially weak: trailing exits usually cut winners earlier, and the rank-faded bucket already shows the replacement earning **+0.36/+0.43/+0.41%** at 5/10/20d.

**What the results teach about why exits go wrong**

The problem is not that stops are too tight. The problem is **mechanical non-rank exits cutting trades that still have positive drift while the replacement does not compensate**:

- “left the ranking” (222): **+1.32% at 20d**, replacement **−0.08%**.
- “loss limit or contract end” (1,597): **+0.84% at 20d**, replacement **+0.19%**.
- “time limit” (168): **+0.86% at 20d**, replacement **−0.12%**.

By contrast, the dominant “rank faded” bucket is working: replacement beats the sold stock by **+0.41% at 20d**. And “stop reached” is also working: the stock keeps falling after exit. So the exit engine’s core rank rotation is doing its job; the leak is in the small non-rank exits. Today’s tests reinforce that simply holding longer is not the fix: `max_hold=21` combinations were **−0.17%**, **−0.11%**, and **+0.01% (t +0.1)** versus current. That is not evidence for a longer hold.

**Proposed new rules**

```json
{"rule": {"unranked": 2}, "why": "Left-the-ranking exits are followed by +1.32% at 20d while the replacement is -0.08%; requiring two consecutive unranked evenings should avoid closing on a one-evening rank gap."}
```

```json
{"rule": {"swap_lead": 0.0}, "why": "Rank-faded swaps are the one bucket where the replacement clearly wins (+0.36/+0.43/+0.41% at 5/10/20d); removing the 0.2 lead requirement lets the model rotate sooner instead of holding fading names."}
```