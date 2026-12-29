**Weakest conclusion: Member C.**

Member C argues that stops are hit too early and that time limits sell winners well before their full potential. The numbers show the opposite:

- **Stop-reached** trades exit at **‑9.14%** from entry while the best from entry was only **+1.58%**. After the stop, the stock keeps moving *against* the position (**‑0.50%** at 20 sessions). A continued adverse move means the stop avoided further damage; it did not lock in a loss that would have reversed. C reads the post-exit decline as evidence of premature exit when it is evidence of a stop that was timely or late.
- The only stop-width test shown, **X029 (`stop_atr=2.5`, tighter than the current 3.0)**, returned **‑0.05 vs current, t ‑0.4**. There is no evidence for Member A’s wider `stop_atr=4` either; holding a falling stock longer would likely deepen the ‑9.14% loss, and replacements after stops start weakly (**‑0.28%** at 5 sessions).
- **Time-limit** exits sell at **+5.59%**, but the post-exit drift is only **+0.75%** at 20 sessions and the replacement drifts **‑0.18%**. The intra-trade best of +9.72% did not translate into forward edge. C’s “left on the table” ignores that the sold stock barely continues after exit.

So C’s conclusion is the weakest because it inverts the stop evidence and proposes untested wider stops/longer holds despite a tested tighter stop failing and a tested faster winner exit (X031, t ‑1.5) already losing.

---

**What the results teach about WHY exits go wrong**

1. **Exits are not systematically too early.** Across all exits the sold stock drifts up **+0.35%** at 20 sessions (**+0.73%** since 2024). Rank-faded exits—the bulk, 5,017 trades—are followed by replacement outperformance of **+0.41%** at 20 sessions (t 3.1). Those exits are working.
2. **Stop losses crystallize the worst point with no offset.** Stop-reached trades exit at **‑9.14%** (best was +1.58%) into a continuing decline, and replacements after stops start weakly (**‑0.28%** at 5 sessions). This is a concentrated leak, but it is not a timing error: tighter stops (X029) did not help, and wider stops would likely deepen the loss.
3. **The real swap leak is “good exit, bad replacement.”** Time-limit, loss-limit/contract-end, and left-ranking exits all sell into positive post-exit drift (**+0.75%**, **+0.69%**, **+1.07%** at 20 sessions) while replacements add little or nothing (**‑0.18%**, **+0.08%**, **+0.02%** at 20 sessions). Since 2024 this is worse: post-exit drift **+0.73%** but replacement edge only **+0.29%** (t 1.9). We are closing positions that keep drifting up and replacing them with stocks that do not capture that drift.

---

**Proposals**

```json
{"rule": {"swap_lead": 0.35}, "why": "Rank-faded exits add value (replacement +0.41% at 20d, t 3.1), but time-limit (-0.18%), left-ranking (+0.02%) and loss-limit (+0.08%) exits show the replacement does not compensate for the sold stock's post-exit drift. Since 2024 the replacement edge is only +0.29% at 20d (t 1.9). Raising swap_lead from 0.2 to 0.35 means we only swap when a free candidate is meaningfully better, cutting low-quality swaps out of stocks that keep drifting up."}
```

```json
{"rule": {"cooldown": 5}, "why": "Stop-reached trades close at -9.14% (best from entry was only +1.58%) and the stock keeps moving against the position (-0.50% at 20d); replacements after stops start weakly (-0.28% at 5d). A 5-session cooldown before re-opening the same side on a stock closed at a loss prevents re-entry into a continuing adverse move. This targets the concentrated stop leak without widening the stop; X029 (stop_atr=2.5) already showed tighter stops do not help (-0.05 vs current, t -0.4)."}
```