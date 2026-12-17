DESK NOTE: The paper account is stagnant, returning 0.0% in three of the last four years. The current rules are failing to capture momentum or mean reversion effectively, evidenced by the fact that no tested change has won in most years. The current strategy is likely under-deployed or missing entry windows, as the paper account holds only 1 position with 90% cash. While V4 (target 3R) showed a single year of +10.1% return, it failed in 3 out of 4 years. We need to increase capital utilization to overcome the high transaction costs (20 bps total) and find an edge that isn't just parameter fiddling.

```json
{"knobs": {"normal_invested_pct": 80, "min_positions": 2}, "why": "The current 90% cash position is too defensive and prevents the strategy from generating meaningful returns against transaction costs."}
```

**New Strategy Idea 1: Volatility Squeeze**
Large-cap Indian stocks like RELIANCE or HDFCBANK often undergo periods of consolidation before explosive moves. This rule seeks to capture the expansion phase following a period of abnormally low volatility. It would be proven wrong if volatility expansions result in "fakeouts" that immediately reverse.

```json
{
 "family": "volatility_squeeze",
 "params": {
  "window": 20,
  "lookback": 100,
  "squeeze_pct": 0.1
 },
 "filters": {
  "regime": "bullish_only",
  "min_score": 50
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 21
 },
 "hypothesis": "Captures explosive breakouts following periods of low volatility contraction in liquid large-caps."
}
```

**New Strategy Idea 2: Momentum Rank**
In a bullish Nifty regime, capital tends to flow into the strongest performers. This strategy identifies the leaders in the 20-stock universe and rides the cross-sectional momentum. It would be proven wrong if momentum is mean-reverting in the Indian market context.

```json
{
 "family": "momentum_rank",
 "params": {
  "lookback": 40,
  "enter_rank": 0.8,
  "exit_rank": 0.3
 },
 "filters": {
  "regime": "bullish_only"
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 15
 },
 "hypothesis": "Rides the strength of top-tier performers during established bullish market regimes."
}
```

**New Strategy Idea 3: RSI Reversion**
Large-cap stocks often experience "oversold" dips during minor corrections within a long-term uptrend. This rule seeks to buy these temporary pullbacks. It would be proven wrong if "oversold" signals in these stocks actually precede deeper structural downtrends.

```json
{
 "family": "rsi_reversion",
 "params": {
  "period": 7,
  "enter_below": 25,
  "exit_above": 60
 },
 "filters": {
  "regime": "bullish_only"
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 10
 },
 "hypothesis": "Exploits short-term mean reversion of oversold RSI levels in stocks maintaining a long-term uptrend."
}
```