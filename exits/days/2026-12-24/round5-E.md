**Attack: Member D’s “stops are too tight” conclusion is the weakest.**

The direct tests do not support widening the stop:

- `stop_atr=4` (X010): **−0.02%/month vs current, t −0.2**
- `stop_atr=4.5` (X012): **−0.04, t −0.4**
- `stop_atr=5` (X015): **−0.05, t −0.4**

All are flat-to-worse, not better. The stop-reached bucket is also not a “dominant” problem: **616 of 7613 exits = 8.1%**. Its post-exit drift is **+0.24% at 1d, +0.19% at 3d, +0.08% at 5d**, and only turns negative at 10d/20d (**−0.25, t −0.6; −0.33, t −0.5**), which is noise. Replacement-minus-sold after a stop is **−0.30% at 5d (t −0.8), +0.04% at 10d, −0.07% at 20d** — no persistent replacement failure. So “stops are too tight” is not supported by either the direct tests or the post-exit data.

**What the results teach about why exits go wrong**

The main exit channel is **rank faded: 5015 of 7613 exits, 65.9%**. That channel looks healthy: post-exit drift is near zero short-term (**+0.01, −0.01, +0.01 at 1/3/5d**) and the replacement beats the sold stock by **+0.35% at 5d, +0.43% at 10d, +0.44% at 20d**. So the dominant exit is not obviously firing too early.

The real lesson is that **loosening exits does not pay**, even though sold stocks often rise afterward. Every direct loosening test is negative:

- `winner_slack=0.2`: **−0.36, t −2.0**
- `loser_slack=0.2`: **−0.35, t −2.6**
- `confirm=2`: **−0.48, t −2.2**
- `swap_lead=0.4`: **−0.29, t −2.1**
- `cooldown=2`: **−0.19, t −2.3**
- `cooldown=5`: **−0.32, t −3.1**
- `max_hold=10`: **−0.25, t −1.8**

Positive post-exit drift is therefore not proof of a bad exit: the replacement also does better on average (**+0.28/+0.35/+0.32 at 5/10/20d**). Stop exits lock in deep losses (**−9.15% at exit**), but they are rare and widening the stop does not improve the system. The current rank-fade/stop structure is already the best tested; the remaining changes are flat or worse, and 77 rules have been tried.

**No new rule is justified.** The results say there is no robust gain left in these exit settings; proposing another tweak would be fitting noise.