Reason: Very short-term reversal exploits overreaction to idiosyncratic news in large-cap Indian stocks, where prices tend to snap back after a few sessions of one-sided moves.  
What would prove it wrong: If fading the top and bottom deciles over 1–20 session lookbacks loses money on both sides after costs, there is no mean-reversion edge in this universe.

```json
{
 "family": "reversal",
 "params": {
  "lookback": 5,
  "share": 0.1
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 10
 },
 "hypothesis": "Large-cap stocks overreact to weekly news and partially revert as liquidity normalizes, so fading extreme 5-session movers should profit on both sides."
}
```

Reason: In a falling Nifty regime, stocks already far below their short-term average tend to keep drifting lower as trend-following stops and weak-hand selling overwhelm value buyers.  
What would prove it wrong: If gaps below the 20-session average in falling markets are bought into and reverse quickly, hitting stops before targets, the continuation premise fails.

```json
{
 "family": "average_gap",
 "params": {
  "window": 20,
  "gap_pct": 8,
  "follow": 1,
  "market": 4
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "When Nifty is falling, large caps extended below their average continue lower, so shorting the most oversold names rides the downtrend."
}
```

Reason: A MACD histogram sign change marks a shift in short-term momentum, and entering in the new direction at the close captures the early leg before the broader trend becomes obvious.  
What would prove it wrong: If histogram turns are mostly whipsaws that trigger stops without reaching targets, the indicator has no tradable edge in large-cap futures.

```json
{
 "family": "macd_turn",
 "params": {},
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "MACD histogram sign changes capture early momentum shifts, so trading the turn direction should catch swing legs in both directions."
}
```