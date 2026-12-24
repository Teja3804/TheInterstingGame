**Idea 1 – market_direction**  
Reason: Filtering stock selection by the prevailing Nifty trend (above/below its window average) should allow the strategy to go long only the strongest stocks when the market is bullish and short only the weakest when bearish, potentially reducing counter‑trend whipsaw and balancing returns across both sides.  
What would prove it wrong: If stock momentum is largely independent of the broad market direction, or if the filtered stocks exhibit mean‑reversion that conflicts with the trend filter, the strategy would lose edge in both regimes.

```json
{
 "family": "market_direction",
 "params": {
  "window": 126
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "When Nifty trends strongly, selecting stocks by momentum strength in the same direction captures sustained moves while filtering range‑bound noise."
}
```

**Idea 2 – strong_dip**  
Reason: Targeting temporary dips in fundamentally strong stocks captures mean reversion with limited downside, while shorting short‑lived bounces in weak stocks exploits continued decline, offering asymmetric risk‑reward on both long and short positions.  
What would prove it wrong: If dips in strong stocks signal a regime change and lead to further declines, and weak‑stock bounces are actually reversals to new lows, the strategy would lose money on both sides.

```json
{
 "family": "strong_dip",
 "params": {
  "lookback": 126,
  "share": 0.15
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "Temporary dips in strong stocks and short bounces in weak stocks create high‑probability mean‑reversion setups with defined risk on both sides."
}
```

**Idea 3 – unpredictable**  
Reason: Focusing on extreme deviations from recent averages in highly volatile stocks bets on mean reversion, which historically occurs more frequently than sustained continuation in Indian large‑cap futures, especially when volume confirmation is absent, providing probabilistic edge on both entries.  
What would prove it wrong: If gaps persist and expand into strong trends, the follow=1 variant would profit but follow=0 would suffer losses on both entries, negating the strategy’s edge.

```json
{
 "family": "unpredictable",
 "params": {
  "share": 0.2,
  "gap_pct": 5,
  "follow": 0,
  "market": 0
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 2.5,
  "max_hold": 10
 },
 "hypothesis": "Extreme deviations from short‑term averages in volatile stocks are more likely to revert than continue, offering probabilistic edge on both long and short entries."
}
```