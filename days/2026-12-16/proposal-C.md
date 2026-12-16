DESK NOTE: The paper account lost -8.0% in the latest year vs Nifty -0.9%, underperforming in 3 of 4 recent windows. Stops triggered 19 times costing -₹3.5 lakh, signal exits 43 times -₹1.5 lakh, while targets hit only 3 times yielding ₹1.1 lakh. Worst stocks NTPC, MARUTI, SUNPHARMA lost over ₹60k each. Costs/slippage ₹78,190 erased edge. No parameter change beat current rules across years; returns were negative and risk controls need tightening.

```json
{"knobs": {"stop_atr_multiple": 2, "defensive_drawdown_pct": 5}, "why": "tighter stops and earlier drawdown cutoff limit large yearly losses across windows"}
```

**Idea 1:** A breakout with moderate lookback (30-day enter, 15-day leave) combined with a not_bearish regime filter and minimum score threshold aims to capture sustained moves in India's large-cap stocks while avoiding counter-trend failures during Nifty downturns. The wider leave window (15 vs typical 10-20) allows trends to develop, and the score filter ensures only reasonably rated stocks enter the limited 4-position view. This would prove wrong if backtest results show persistent whipsaws, negative edge across years, or excessive false breaks below the leave threshold.  
```json
{
 "family": "breakout",
 "params": {
  "enter": 30,
  "leave": 15
 },
 "filters": {
  "regime": "not_bearish",
  "min_score": 45
 },
 "hypothesis": "a moderate-length breakout with regime and score filter captures sustained moves in large-cap Indian stocks while avoiding counter-trend failures"
}
```

**Idea 2:** A dip-in-uptrend entry at 15% below recent high, with a 12-session exit SMA, restricted to bullish Nifty regimes and min_score 55, targets pullback entries in liquid Indian stocks when the macro trend is supportive. The longer exit window (12 vs 5-10) rides developing trends, and the score filter filters low-quality dips. This would prove wrong if results show frequent stop-outs, underperformance in bullish years, or score filter adding no value beyond raw price action.  
```json
{
 "family": "dip_in_uptrend",
 "params": {
  "enter_below": 15,
  "exit_window": 12
 },
 "filters": {
  "regime": "bullish_only",
  "min_score": 55
 },
 "hypothesis": "pullback entries with a wider exit SMA and bullish-regime filter offer low-risk participation in trending Indian large-caps"
}
```