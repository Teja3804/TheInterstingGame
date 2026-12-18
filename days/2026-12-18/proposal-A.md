DESK NOTE: The paper account and BACKTEST show edge erosion across four one-year windows: +0.0%, +0.0%, +3.9%, +0.0% vs Nifty, with only the bull-market year beating baseline. BACKTEST achieves 0.063R expectancy, -11.18% drawdown, 43.5% win rate, and top-3 stocks deliver 59.4% of profit. Paper account sits at 89.97% cash with one holding, no growth. Every window except one gave zero or negative edge vs baseline. Rules lack an edge; problem is low win rate, concentration, and cash hoarding suppressing compounding. Change needed on position sizing and capital allocation, not more parameter tweaking.

```json
{"knobs": {"max_positions": 3, "min_positions": 1}, "why": "addresses concentration risk from top-3 stock dominance and paper account cash hoarding by allowing up to 3 positions while guaranteeing at least one active trade"}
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
  "regime": "not_bearish"
 },
 "execution": {
  "stop_atr_multiple": 2.5,
  "target_r_multiple": 2,
  "max_holding_sessions": 15
 },
 "hypothesis": "Indian large-cap stocks exhibit strong sector-level momentum (e.g., banking rallies, IT cycles), so rotating into the strongest sector by 63-session return captures cross-stock trends with built-in diversification, reducing single-stock idiosyncratic risk."
}
```

```json
{
 "family": "turn_of_month",
 "params": {
  "days_before": 3
 },
 "filters": {
  "regime": "bullish_only"
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 5
 },
 "hypothesis": "Indian stocks often experience month-end buying pressure from index rebalancing and institutional flows, and entering on the first session within 3 days of month-end while the Nifty regime is bullish can capture short-term continuation with defined, limited holding periods."
}
```

```json
{
 "family": "nr_breakout",
 "params": {
  "n": 5,
  "trend_window": 50
 },
 "filters": {
  "regime": "not_bearish"
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 21
 },
 "hypothesis": "After consecutive narrow-range sessions, breakouts in Indian large-caps tend to initiate sustained moves as volatility expansion following consolidation is common, and capturing the close above yesterday's high with a trend filter filters false starts."
}
```