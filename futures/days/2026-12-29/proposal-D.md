As a member of the review council, I note that our current trial performance (2.124% monthly) is significantly below the 4% goal, and our shorts are underperforming. The data shows a heavy reliance on long profits, which is a common pitfall in backtests of Indian large caps. We need strategies that capture structural shifts or mean reversion in a way that doesn't just rely on the general market drift.

Here are three new proposals:

**Idea 1: Momentum with a "Skip" to avoid recent exhaustion.**
The `momentum_skip` strategy has shown some validation success (T0013). By removing the most recent 21 days, we aim to capture established trends while avoiding the "blow-off top" or "panic bottom" phase where entering a position is most dangerous. If the trend is purely driven by immediate, unsustainable news shocks, this will fail.

```json
{
 "family": "momentum_skip",
 "params": {
  "lookback": 126,
  "share": 0.15
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Captures established medium-term trends while avoiding entry during recent price exhaustion."
}
```

**Idea 2: Mean reversion in high-volatility environments.**
The `unpredictable` strategy (T0033) failed, but that was with `follow=0` (reversion) in a generic market. We should test if extreme moves in a "jumpy" market (market=2) actually signal a temporary exhaustion that leads to a quick snap-back. This would be proven wrong if extreme moves in large caps tend to be "breakouts" that lead to further trending rather than reversals.

```json
{
 "family": "unpredictable",
 "params": {
  "share": 0.15,
  "gap_pct": 8,
  "follow": 0,
  "market": 2
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 2,
  "max_hold": 8
 },
 "hypothesis": "Extreme price deviations in high-volatility markets often lead to short-term mean reversion."
}
```

**Idea 3: Trend following via MACD momentum shifts.**
Many of our failed tests involve complex parameters or lagging averages. `macd_turn` is a pure momentum signal that doesn't rely on lookback windows or sector comparisons, which might reduce the overfitting seen in our `sector_spread` or `strong_dip` attempts. It will be proven wrong if the MACD signal produces too many "whipsaws" (false starts) in a sideways market.

```json
{
 "family": "macd_turn",
 "params": {},
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "Trading the change in MACD histogram direction captures the onset of new momentum cycles."
}
```