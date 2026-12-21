DESK NOTE: The paper account returned -0.5% in the latest year versus Nifty -1.2%, but averaged only +3.4% over four years with worst yearly falls of 14%, 11%, 13%, 11%. Three of four years underperformed Nifty, and the strategy holds 90% cash, indicating severe capital drag. No tested parameter change beat the current rules in most years. The high cash ratio and inconsistent yearly returns signal the strategy is not deploying capital efficiently enough to capture upside in bullish regimes.

```json
{"knobs": {"max_cash_pct": 40, "normal_invested_pct": 60}, "why": "reduces cash drag from 90% to force capital deployment, aiming for consistent yearly outperformance over Nifty in most periods"}
```

```json
{
 "family": "volatility_squeeze",
 "params": {
  "window": 20,
  "lookback": 120,
  "squeeze_pct": 0.1
 },
 "filters": {
  "regime": "not_bearish"
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 20
 },
 "hypothesis": "Indian stocks often compress volatility before earnings or F&O expiry, leading to sharp mean-reverting moves suitable for 1-4 week holds."
}
```

```json
{
 "family": "nr_breakout",
 "params": {
  "n": 5,
  "trend_window": 30
 },
 "filters": {
  "regime": "bullish_only"
 },
 "execution": {
  "stop_atr_multiple": 1.5,
  "target_r_multiple": 2.5,
  "max_holding_sessions": 15
 },
 "hypothesis": "Narrow-range days followed by closes above prior high capture institutional accumulation in large-cap Indian stocks, yielding 1-3 week trends."
}
```

```json
{
 "family": "relative_strength",
 "params": {
  "lookback": 63,
  "enter_above": 5,
  "exit_below": -2
 },
 "filters": {
  "regime": "bullish_only"
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 10
 },
 "hypothesis": "With Nifty 50 in bullish regime, capturing stocks that outperform by >5pp over 63 sessions filters quality momentum in large-cap Indian equities for short-term swing trades."
}
```