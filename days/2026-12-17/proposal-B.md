DESK NOTE: The BACKTEST across 11 tried ideas shows negative edge vs baseline from -0.031R to -0.119R, with a 43.5% win rate and profit factor 1.118. All years except 2023 are negative: 2022 -0.145, 2025 -0.077. The paper replay shows flat 0.0% returns, likely because current filler modes don't restore the edge. What to change: adopt a regime-aware filter or tighter risk controls to avoid persistent down-year losses.

```json
{"knobs": {"risk_per_position_pct": 1.0, "max_positions": 5}, "why": "reduces drawdown by capping per-position risk and simultaneous holdings"}
```

```json
{
 "family": "momentum_rank",
 "params": {
  "lookback": 63,
  "enter_rank": 0.8,
  "exit_rank": 0.4
 },
 "filters": {
  "regime": "not_bearish"
 },
 "execution": {
  "stop_atr_multiple": 2.0,
  "target_r_multiple": 2.0,
  "max_holding_sessions": 20
 },
 "hypothesis": "These 20 large Indian stocks exhibit persistent medium-term momentum over 63 sessions, and the 50-SMA trend filter reduces whipsaws; if rank reversals outpace price confirmation within 15 sessions the idea is proven wrong."
}
```

```json
{
 "family": "relative_strength",
 "params": {
  "lookback": 40,
  "enter_above": 6,
  "exit_below": -2
 },
 "filters": {
  "regime": "not_bearish"
 },
 "execution": {
  "stop_atr_multiple": 2.5,
  "target_r_multiple": 2,
  "max_holding_sessions": 15
 },
 "hypothesis": "AXISBANK, ICICIBANK and RELIANCE consistently outperform the Nifty 50 by at least 6 percentage points over 40 sessions, and capturing that gap when it persists beyond 5 sessions yields positive expectancy; if the gap narrows prematurely without trend alignment, the idea fails."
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
  "stop_atr_multiple": 2.0,
  "target_r_multiple": 2.5,
  "max_holding_sessions": 12
 },
 "hypothesis": "Many of these stocks (e.g., TCS, RELIANCE) consolidate into narrow ranges before breakout, and the trend-window filter avoids false signals; if price breaks below the trend average within 5 sessions of the close-high close, the idea is proven wrong."
}
```