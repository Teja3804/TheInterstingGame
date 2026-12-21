**Idea 1 — sector_spread**  
Reason: Large Indian stocks in the same sector share macro drivers (FII sector rotation, index weight changes, commodity or rate sensitivity), so a stock lagging its peers is more likely to mean-revert relative to them than in absolute price. Pairing a laggard long with a leader short keeps sector exposure near zero, which should protect the short leg when the broader market rallies.  
Prove it wrong: If sector momentum persists for weeks without mean reversion, the laggard keeps lagging and the leader keeps leading, so the spread widens past the stop.

```json
{
 "family": "sector_spread",
 "params": {
  "lookback": 20,
  "gap_pct": 5
 },
 "exits": {
  "stop_atr": 2.0,
  "target_r": 2.5,
  "max_hold": 10
 },
 "hypothesis": "Within the same sector, large-cap stocks share macro drivers, so a laggard-vs-leader spread should mean-revert while keeping net sector exposure near zero."
}
```

**Idea 2 — strong_dip**  
Reason: Strong stocks that dip within a medium-term uptrend tend to resume higher, while weak stocks that bounce tend to fail at resistance and resume lower; trading both legs in the direction of the intermediate trend avoids shorting into momentum, which is the main source of short losses in this universe.  
Prove it wrong: If strong stocks break down on the dip or weak stocks break out on the bounce, both legs lose at the same time.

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
  "max_hold": 15
 },
 "hypothesis": "Strong stocks that dip and weak stocks that bounce tend to resume their intermediate trend, so both legs trade with momentum rather than shorting into it."
}
```

**Idea 3 — market_direction**  
Reason: Taking only longs when Nifty is above its medium-term average and only shorts when below keeps directional exposure aligned with the broad market, reducing short losses in bull markets and long drawdowns in bear markets.  
Prove it wrong: If Nifty repeatedly crosses its average in a choppy regime or large caps decouple from the index, the filter misses trends or takes the wrong side.

```json
{
 "family": "market_direction",
 "params": {
  "window": 63
 },
 "exits": {
  "stop_atr": 2.0,
  "target_r": 2,
  "max_hold": 10
 },
 "hypothesis": "Aligning long/short selection with Nifty's medium-term trend avoids shorting into a bull market and buying into a bear market."
}
```