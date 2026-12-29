**Weakest conclusion: Member C’s “stops are cutting too early” claim.**

C says stop-reached trades are closed too early because the replacement only gains “+0.28%” over 5 sessions. That misreads the table: the **replacement-minus-sold** spread after stops is **-0.28% at 5 sessions**, not +0.28%. More importantly, the sold stock does **not** rebound after a stop: it drifts **+0.26 / +0.24 / +0.12** at 1/3/5 sessions, then **-0.31 / -0.39 / -0.50** at 10/15/20 sessions. A stop that exits at **-9.14%** into a continuing decline is not “too early”; it is cutting a losing trend. The tighter-stop tests agree: X029 `stop_atr=2.5` is **-0.05 vs current, t -0.4**, and X034 `stop_atr=2` is **-0.12, t -1.0**. C’s time-limit argument is also weak: that group is only **168 trades**, and replacement-minus-sold is **+0.38 / +0.50** at 5/10 sessions before turning **-0.18** at 20. It is not the main leak.

**What the results teach about why exits go wrong:**  
Rank exits are doing their job: rank-faded is **5017 trades** with replacement-minus-sold **+0.36 / +0.43 / +0.41** at 5/10/20 sessions, t **4.6 / 4.1 / 3.1**, while the sold stock only drifts **+0.30%** over 20 sessions. Stop exits are concentrated damage, but not because they are premature: the stock keeps falling after the stop and replacements after stops are weak at 5 sessions (**-0.28%**). The non-rank forced exits are small and mixed. The simple stop/slack tweaks tested today are all slightly negative, so there is no broad “exit too early” fix. The only actionable hints are: the 20-session time cap may be cutting some winners, and immediate re-entry after a stop may be poor.

```json
{"rule": {"max_hold": 21}, "why": "Time-limit exits are the only forced group where the sold stock beats the replacement at 20 sessions (+0.75 vs -0.18), so the 20-session cap may be cutting winners before the swap adds value. max_hold is barely explored; extending by one session is a small test of that, not a claim of a large gain."}
```

```json
{"rule": {"cooldown": 5}, "why": "Stop-reached exits close at -9.14% and the sold stock keeps falling (-0.50% at 20 sessions), while replacements after stops are -0.28% at 5 sessions. A short cooldown after a loss directly tests whether immediate re-entry on that side is the leak; it is exploratory, not backtest-supported yet."}
```