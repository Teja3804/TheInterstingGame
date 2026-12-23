**Idea 1: Seasonality with regime filter**  
Indian equity markets exhibit persistent calendar-driven flows (pre-Budget rally, monsoon sowing/harvest cycles, Diwali liquidity, quarterly earnings windows) that are structural, not statistical flukes. Restricting trades to compatible market regimes (calm/rising for longs, calm/falling for shorts) should suppress whipsaws when the seasonal signal fights the tape.  
*Falsified if:* validation returns are negative or the strategy only works in one market regime, indicating curve-fitting to specific historical years.

```json
{
 "family": "season",
 "params": {
  "days": 10,
  "share": 0.1,
  "market": 1
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Indian calendar effects (budget, monsoon, festivals, earnings) persist when traded only in calm markets that let seasonal flows dominate noise."
}
```

**Idea 2: Breakout trend-following**  
Classic breakout logic: a close beyond a 55-session high/low signals a shift in supply-demand balance that attracts trend followers and forces counter-trend covers, creating self-reinforcing momentum. The 55-session window (~quarter) matches institutional rebalancing horizons. Symmetric long/short rules treat both sides equally.  
*Falsified if:* validation shows large losses on the short side or frequent false breakouts (whipsaws) that stop-at-2.5ATR cannot contain, revealing that Indian futures ranges are too noisy for this window.

```json
{
 "family": "breakout",
 "params": {
  "window": 55
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 18
 },
 "hypothesis": "Quarterly-range breakouts capture institutional repositioning momentum; symmetric rules ensure shorts contribute equally in downtrends."
}
```

**Idea 3: Trend-following extensions (average_gap follow=1)**  
Stocks stretched ≥5% from their 20-session average in the direction of the prevailing trend tend to extend further as trend-followers pile in and late shorts cover. Using `market=0` (any regime) keeps the rule symmetric: long above average, short below average, letting the trend filter itself via the gap direction. This is the untested trend-following sibling of the mean-reversion `average_gap` tests (T0008, T0012).  
*Falsified if:* validation shows the strategy buys tops and sells bottoms (negative expectancy), proving that 20-session extensions in Indian futures are exhaustion signals, not continuation signals.

```json
{
 "family": "average_gap",
 "params": {
  "window": 20,
  "gap_pct": 5,
  "follow": 1,
  "market": 0
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Trend-following extensions (gap from 20-day average in trend direction) exploit institutional chasing and short-covering; symmetric long/short avoids the long-only bias of prior tests."
}
```