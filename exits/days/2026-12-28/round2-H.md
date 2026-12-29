**Weakest conclusion to attack: Member B’s `keep_rank=0.6` is backwards.**  
B says the positive replacement-minus-sold spread means we should *tolerate* more rank decline. But the rank-faded group is the one place the exit is clearly working: replacement minus sold is **+0.36 / +0.43 / +0.41 at 5/10/20 sessions, t 4.6 / 4.1 / 3.1**. The sold stock itself only drifts **+0.30% over 20 sessions** after a rank-faded exit. Lowering `keep_rank` to 0.6 makes a long close only below 0.6 and a short only above 0.4 — i.e. it delays the exit that is already adding value. That is the wrong sign.

Member A’s wider-stop argument is also weak: stop-reached stocks keep falling after exit (**-0.50% at 20 sessions**), and replacements after stops are weak at 5 sessions (**-0.28%**). A wider stop would hold a falling stock longer, not fix a trough exit.

**What the results teach about why exits go wrong:**  
The main leak is not “we sell winners too soon” or “stops are too tight.” Rank exits are doing their job; stop exits are cutting a continuing decline. The weak exits are the non-rank forced exits — **loss-limit/contract-end, time-limit, and left-ranking** — where the sold stock drifts up and the replacement advantage is small or fades. But those groups are small. The right test is the swap spread, not whether the sold stock later rises. Today’s tests also say the simple stop/loser/winner-slack tweaks are not the answer: X029, X030, and X031 are all slightly negative, and my prior `winner_slack=-0.2` failed (**-0.21, t -1.5, worst fall 26% vs 24%**). I withdraw that direction.

```json
{"rule": {"keep_rank": 0.7}, "why": "Rank-faded exits are the bulk and the replacement beats the sold stock by +0.36/+0.43/+0.41 at 5/10/20 (t 4.6/4.1/3.1); raising keep_rank from 0.65 to 0.7 exits sooner on rank deterioration instead of tolerating it. This is the opposite of Member B's 0.6 and follows the sign of the swap spread."}
```

```json
{"rule": {"unranked": 2}, "why": "Left-ranking exits are small (222) but the sold stock drifts +1.07% at 20 sessions while the replacement advantage fades to +0.02%; requiring two evenings without rank avoids a one-evening ranking gap forcing an exit with no replacement edge."}
```