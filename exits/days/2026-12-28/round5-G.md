The weakest conclusion is **Member C's** claim that "exits go wrong mainly when stop orders are hit too early."

The data shows that "stop reached" exits are not premature; they are catastrophic. The average exit is **-9.14%**, and the stock continues to decline after the exit (**-0.31% at 10d, -0.50% at 20d**). Furthermore, the replacement stock underperforms the sold stock immediately after a stop is hit (**-0.28% at 5d**). This indicates that a stop-loss is being triggered at the bottom of a momentum collapse, and the system is simultaneously picking a poor replacement. Widening the stop (as C suggests) would only increase the realized loss on these 616 trades without improving the replacement quality.

The real "leak" is not the timing of the stop, but the **quality of the exit signal** and the **inefficiency of the replacement process** during high-volatility/low-rank periods.

**What the results teach about why exits go wrong:**
1.  **Stops are "Trough-Hunters":** The stop-reached group exits at the absolute nadir of a move. The negative replacement-minus-sold spread (-0.28%) suggests that when a stock hits a stop, the "next best candidate" is often just as weak or is catching a falling knife.
2.  **Rank-Fading is the Engine:** The system's strength lies in "rank faded" exits (5017 trades), where the replacement significantly outperforms the sold stock (+0.43% at 10d, $t=4.1$). The system works best when it exits because the *relative strength* has decayed, not because a price level was breached.
3.  **The "Winner" Leak:** While the stop-loss is the biggest loser, "time limit" exits (168 trades) do leave money on the table (intra-trade best +9.72% vs exit +5.59%), but the replacement-minus-sold eventually turns negative (-0.18% at 20d), suggesting that holding too long after a rank fade is more dangerous than exiting early.

To address the "trough-hunting" stop and the tendency to exit winners too early during minor fluctuations, I propose testing slack and confirmation to ensure we aren't exiting on noise.

```json
{"rule": {"winner_slack": 0.2}, "why": "The time-limit and rank-faded exits show we often exit while the stock still has momentum. Adding a winner_slack allows a profitable trade to fluctuate slightly in rank without triggering an immediate exit, potentially capturing more of the +9.72% intra-trade upside seen in time-limit groups."}
```

```json
{"rule": {"confirm": 2}, "why": "Stop-reached exits are hitting at the bottom of moves. By requiring 'confirm=2' (two evenings in a row out of favor), we may avoid exiting on a single-day volatility spike that triggers a stop/rank-drop, ensuring we only exit when the rank decay is a sustained trend."}
```