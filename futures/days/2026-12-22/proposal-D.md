**Idea 1**  
Reason: Sector-relative mean reversion exploits the tendency of overperforming stocks to give back gains and underperformers to catch up, providing natural symmetry for both long and short sides.  
What would prove it wrong: If sector momentum structural breaks prevent mean reversion, leading to sustained leadership that crushes short positions.  

```json
{
 "family": "sector_spread",
 "params": {
  "lookback": 15,
  "gap_pct": 7
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "Stocks that lag or lead their sector by at least 7 points over 15 sessions will revert toward the sector mean, generating profit on both sides."
}
```

**Idea 2**  
Reason: Trend crosses filtered by market regime (e.g., calm vs jumpy) improve signal quality, and following the cross (follow=1) captures directional shifts while filtering noise, balancing longs and shorts.  
What would prove it wrong: If crosses generate frequent whipsaws in volatile regimes, causing repeated stop-outs on both sides without sustained trends.  

```json
{
 "family": "average_cross",
 "params": {
  "fast": 10,
  "slow": 30,
  "follow": 1,
  "market": 2
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "When the 10-session average crosses the 30-session average after at least 10 sessions on the other side, and the market is jumpy (2), the directional follow will produce profitable entries for both longs and shorts."
}
```

**Idea 3**  
Reason: Following one-day shock moves with ATR-scaled stops exploits momentum continuation, and since shocks often extend before reversing, the strategy provides asymmetric payoff that benefits both long and short entries.  
What would prove it wrong: If most shock days are mean-reverting rather than trending, causing the strategy to ride reversals and hit stops symmetrically on both sides.  

```json
{
 "family": "shock_follow",
 "params": {
  "atrs": 2.5
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "A one-day move of 2.5× ATR on twice-usual volume will be followed by continuation in the same direction, allowing symmetric profit from both long and short entries with tight ATR stops."
}
```