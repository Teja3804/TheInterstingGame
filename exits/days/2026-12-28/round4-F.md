**Weakest conclusion to attack: Member C.**

Member C argues that stops are hit too early and that time limits sell winners before their potential is realized. The numbers show the opposite.

- **Stops are not premature.** The stop-reached group (616 trades) exits at **‑9.14 %** from entry while the best from entry was only **+1.58 %**. After the exit the stock keeps falling: **‑0.31 %** at 10 sessions and **‑0.50 %** at 20 sessions. The replacement-minus-sold spread is **‑0.28 %** at 5 sessions (not +0.28 %), +0.16 % at 10, +0.07 % at 20. A stop that exits into a continuing decline is cutting a broken trend, not selling too early. Widening the stop would likely deepen the ‑9.14 % loss. The only stop-width tests shown are tighter stops: X029 `stop_atr=2.5` is **‑0.05 vs current, t ‑0.4** and X034 `stop_atr=2` is **‑0.12 vs current, t ‑1.0**. There is no evidence for a wider stop, and the tested tighter stops underperform.

- **Time limits do not leave much on the table.** The time-limit group is only 168 trades. It exits at **+5.59 %** though the intra-trade best was +9.72 %, but post-exit drift is only **+0.75 %** at 20 sessions and replacement-minus-sold turns negative at **‑0.18 %** at 20 sessions. The “left on the table” did not show up forward. The only longer-hold test, X038 `max_hold=21`, is **+0.07 vs current, t +1.2** — marginal and consistent with luck across 90 rules.

So C inverts the stop evidence and overstates the time-limit leak.

---

**What the results teach about WHY exits go wrong**

1. **Stop exits realize losses on persistent adverse moves.** The damage is not bad exit timing; the trade was already wrong and the stock keeps falling after the stop. The replacement does not immediately compensate (‑0.28 % at 5 sessions), so the swap does not recover quickly.
2. **Time-limit / max_hold exits close winners after the edge has faded.** The intra-trade peak (+9.72 %) does not persist: post-exit drift is small (+0.75 % at 20d) and the replacement underperforms later (‑0.18 % at 20d). Holding longer does not capture forward edge.
3. **Rank-faded exits are the good exits.** They account for 5,017 trades, exit when the signal weakens, and generate persistent replacement edge (+0.36 / +0.43 / +0.41 at 5/10/20 sessions, t 4.6 / 4.1 / 3.1) while the sold stock barely drifts (+0.30 % at 20d). Exits go wrong when they are driven by price or time rather than by the rank signal.
4. **Post-exit drift alone is not the test.** A sold stock rising after exit is not proof of a bad exit if the replacement does better. Profit sales drift +0.54 % at 20d, but the replacement edge is what matters.

These are untested, reasoned changes; with 90 rules already tried, any improvement could still be luck.

```json
{"rule": {"winner_from": 1.0, "winner_slack": 0.2}, "why": "Once a trade has earned one unit of risk, small rank deteriorations are likely noise. X031 showed that exiting winners sooner (winner_slack=-0.2) lost -0.21 vs current. Profit sales already drift +0.54% at 20 sessions after exit, so giving winners +0.2 rank slack after +1R avoids cutting them on rank wiggles while still exiting if rank collapses."}
```

```json
{"rule": {"cooldown": 10}, "why": "Stop-reached trades exit at -9.14% and keep falling (-0.50% at 20 sessions); replacements after stops start weakly (-0.28% at 5 sessions). Re-opening the same side immediately risks recycling capital into the same downtrend. A 10-session cooldown on the loss side lets the rank model re-evaluate before re-entry."}
```