Proposal 1:  
Reason: Indian large‑cap stocks tend to revert to mean over 10‑20 day windows after weekly extremes, as institutional portfolio rebalancing and flow corrections create temporary imbalances that reverse; this effect is naturally symmetric for longs and shorts.  
Would prove wrong if: Mean reversion is consistently outweighed by persistent momentum, or if short‑side execution incurs disproportionate slippage/borrowing costs that erase the edge after charges.  

```json
{
 "family": "reversal",
 "params": {
  "lookback": 12,
  "share": 0.1
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Indian large-cap stocks exhibit mean reversion over 10-20 day windows after extreme weekly returns, as institutional flows correct overshoots, and shorting winners while buying losers captures this symmetry."
}
```

Proposal 2:  
Reason: A MACD histogram sign change often coincides with momentum inflection points in liquid Indian futures; trading only that session captures the reversal while inherently limiting exposure and naturally balancing long versus short depending on the sign shift direction.  
Would prove wrong if: MACD sign changes whipsaw frequently without sustained price movement, or if the signal is too lagged, resulting in many small losses that erode the edge after transaction costs.  

```json
{
 "family": "macd_turn",
 "params": {},
 "exits": {
  "stop_atr": 2,
  "target_r": 2,
  "max_hold": 5
 },
 "hypothesis": "A MACD histogram sign change signals a momentum inflection point in liquid Indian futures, and trading only that session captures the reversal while naturally balancing long and short exposures depending on the sign shift direction."
}
```

Proposal 3:  
Reason: Aligning trade direction with the Nifty 63‑session trend filter while selecting the strongest large‑cap stocks in a bull market or the weakest in a bear market provides a dual edge—market timing plus stock selection—with inherently balanced long/short positioning that limits unidirectional risk.  
Would prove wrong if: The 63‑session trend filter is whipsawed by frequent Nifty reversals, or if stock selection adds no incremental alpha beyond the market move, making the strategy a high‑turnover beta play.  

```json
{
 "family": "market_direction",
 "params": {
  "window": 63
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Following the Nifty 63-session average direction while selecting the strongest stocks in a bull market or weakest in a bear market provides a balanced edge that profits from both market direction and stock selection, with inherently balanced long/short exposure."
}
```