DESK NOTE: The paper account returns 0% annually across four years while Nifty gained +10% to +18% in three of them. The baseline scoring model loses money in 2022 (-14.5%), 2024 (-0.1%), and 2025 (-7.7%), only profiting in 2023 (+30.4%). All 11 tested strategies underperform the baseline by -0.03R to -0.12R. Variant testing shows no rule change wins in most years; even target 3R (V4) wins only 1 of 4 windows. The core problem: trend-following and dip-buying rules fail in choppy or down years, and the 4-slot limit concentrates risk in few names that frequently underperform. The system captures none of the index upside.

```json
{"knobs": {"normal_invested_pct": 80, "max_cash_pct": 20}, "why": "Forces capital deployment in bullish regimes instead of holding 90% cash, capturing more index beta while capping drawdown risk."}
```

```json
{
 "family": "relative_strength",
 "params": {
  "lookback": 63,
  "enter_above": 5,
  "exit_below": 0
 },
 "filters": {
  "regime": "bullish_only",
  "min_score": 50
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 20
 },
 "hypothesis": "Stocks beating Nifty by 5% over a quarter in a bull market tend to persist; exit when edge vanishes."
}
```

```json
{
 "family": "volatility_squeeze",
 "params": {
  "window": 20,
  "lookback": 126,
  "squeeze_pct": 0.15
 },
 "filters": {
  "regime": "not_bearish",
  "min_score": 45
 },
 "execution": {
  "stop_atr_multiple": 2.5,
  "target_r_multiple": 2.5,
  "max_holding_sessions": 15
 },
 "hypothesis": "Low-volatility compressions in large-caps often precede directional moves; bullish regime filters false breakouts."
}
```

```json
{
 "family": "momentum_rank",
 "params": {
  "lookback": 63,
  "enter_rank": 0.75,
  "exit_rank": 0.4
 },
 "filters": {
  "regime": "bullish_only",
  "min_score": 55
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 21
 },
 "hypothesis": "Top-quartile momentum among Nifty leaders in bull markets captures rotational leadership; exit on rank decay."
}
```