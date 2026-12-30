**Attack on Member D's weakest conclusion**  
Member D claims: “Time Limit bucket 'only' costs 0.12% because 'the sold stock beat the replacement by only 0.12’.”  
The backtest data directly refutes this:  
- Time Limit post-exit drift: **+0.86% at 20d** (t=1.2). This is the expected gain if the trade is held rather than forced out.  
- Time Limit replacement minus sold: **−0.12% at 20d**. This is the additional loss from swapping into a replacement instead of keeping the original.  
- The true opportunity cost of the forced exit is therefore **+0.86% − (−0.12%) = +0.98% per trade**, not 0.12%. Member D ignores the post-exit drift and only compares replacement performance relative to the exit price, understating the leak by roughly 8×. With only 168 trades in this bucket, the effect is small in volume but large per-trade.

**What the results teach about WHY exits go wrong**  
- **Rank faded (5,018 trades, ~66% of exits) is the dominant working mechanism**: replacements beat the sold stock by **+0.36/+0.43/+0.41%** at 5/10/20 sessions, proving the exit correctly fades and replaces.  
- **Mechanical forced exits on winning trades are the main leaks**:  
  - *Time Limit* (168 trades) closes at **+5.45% profit** but leaves **+0.86% drift** on the table; replacements capture only −0.12% relative, losing ~**0.98% per trade**.  
  - *Loss Limit / Contract End* (1,597 trades) closes at **+1.39% profit** but leaves **+0.84% drift**; replacements capture only +0.19%, losing ~**0.65% per trade**.  
- **Stop reached (616 trades) cuts broken trades that keep falling (−0.47% at 20d)**, working as intended; these were not stopped too early but at the bottom of non-recovering names.  
- **Extending `max_hold` to 21 (X047–X051) universally underperforms the current rule (−0.11 to −0.17%/mo, t=−1.1 to −1.7)**, confirming longer holds don’t capture the post-exit rebound and instead degrade the core rank-rotation strategy.  
- **The core engine works**: rank faded replaces fading names effectively; stops cut broken trades. The primary value-destroying path is premature forced exits on winners via time/contract limits, not early stop-losses or insufficient holding periods.

**Proposed new rules** (fenced JSON, following from the insight that mechanical forced exits on winners leak value and rank faded is the sound exit path):  
```json
{"rule": {"confirm": 3}, "why": "Requires three consecutive evenings of unfavorable rank before a trade closes, reducing premature forced exits on winning stocks that would otherwise incur the ~0.98% opportunity cost from time-limited exits. This leverages the least-explored 'confirm' setting to protect alpha from mechanical over-exit, aligning with the finding that rank faded is the dominant working exit mechanism."}
```  
```json
{"rule": {"unranked": 3}, "why": "Sets a floor of three consecutive evenings without any rank before a trade closes, preventing forced exits when the model cannot rank any stocks. This avoids the time-limit and loss-limit buckets being triggered in unranked market conditions, where exiting and replacing would capture inferior candidates and lose the post-exit drift, preserving the edge from the core rank-rotation engine."}
```