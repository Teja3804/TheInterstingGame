DESK NOTE: The paper account holds 89.97% cash with only 1 position while the Nifty 50 gained 6-18% in three of the last four years. The "current rules" replay (V0) returned 0% in those same three years because no strategy is deployed (strategy: None) and the cash/position knobs prevent capital deployment. The baseline scoring model shows positive expectancy (0.063R) but the 4-slot limit caps returns at 11.73% with -11.18% drawdown. The account is structurally underinvested: max_cash_pct is too high and min_positions too low, so even when signals exist they are ignored. Fix the allocation knobs first; strategy selection is a separate gate.

CHANGES:
```json
{"knobs": {"max_cash_pct": 25, "min_positions": 2}, "why": "Force capital deployment and minimum diversification; current 90% cash and 1 position guarantee underperformance in bull markets"}
```

```json
{
 "family": "sector_rotation",
 "params": {
  "lookback": 63,
  "top_share": 0.3,
  "exit_share": 0.5
 },
 "filters": {
  "regime": "bullish_only"
 },
 "execution": {
  "stop_atr_multiple": 2.5,
  "target_r_multiple": 2,
  "max_holding_sessions": 15
 },
 "hypothesis": "Nifty 50 constituents span banking, IT, consumer, energy, auto, pharma, cement; in bull regimes sector leadership rotates and this captures the strongest sector's momentum while the regime filter avoids bear-market whipsaws"
}
```

```json
{
 "family": "bollinger_reversion",
 "params": {
  "window": 20,
  "num_std": 2.0
 },
 "filters": {
  "regime": "bullish_only",
  "min_score": 50
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 10
 },
 "hypothesis": "Large-cap Indian stocks in uptrends (close > SMA200) frequently revert to the mean after overshoot; entering at lower band and exiting at middle band exploits this with tight risk control, unlike the failed volatility_squeeze which required a squeeze precondition"
}
```

```json
{
 "family": "near_high",
 "params": {
  "within_pct": 3.0,
  "exit_window": 20
 },
 "filters": {
  "regime": "not_bearish",
  "min_score": 55
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2.5,
  "max_holding_sessions": 15
 },
 "hypothesis": "Stocks within 3% of 250-session highs and above 50-session average show persistent momentum in Indian large caps; the 20-session exit trail captures trend continuation while the regime filter avoids breakdowns"
}
```