DESK NOTE: Latest year: -0.5% versus Nifty -1.2%. Four-year replay: -0.5%, +6.0%, +6.0%, +2.2%; worst falls 14%, 11%, 13%, 11%. No rule-compliant knob change beat current settings in most years; the only variants winning more years (no fill-ins, min-score fill-ins) break cash and position limits. Stop at 3x ATR, target at 3R, 10-session cap, and 4% drawdown all failed to win most years. Do not change on hope. Keep current settings until a new idea passes the gate, or accept flat-to-negative performance with double-digit drawdowns.

CHANGES:

Rule change for the paper account:
```json
{"knobs": {"stop_atr_multiple": 2.5}, "why": "wider than the fixed 2x ATR stop but tighter than the failed 3x test, to reduce whipsaws in volatile Indian stocks without giving back too much"}
```

New idea 1: Volatility squeezes often precede sharp moves in Indian large caps around earnings or policy events, fitting the one-week-to-one-month window. It would be proven wrong if the backtest shows negative expectancy or if stops are hit before targets in sideways markets.
```json
{
 "family": "volatility_squeeze",
 "params": {
  "window": 20,
  "lookback": 126,
  "squeeze_pct": 0.1
 },
 "filters": {
  "regime": "bullish_only"
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 15
 },
 "hypothesis": "Volatility contractions in Indian large caps tend to resolve into directional breakouts that fit a one-week-to-one-month hold."
}
```

New idea 2: Proximity to a 250-session high with price above the 50-session average signals relative strength that Indian momentum funds tend to chase. It would be proven wrong if entries near highs fail before the exit average or if the win rate cannot cover costs.
```json
{
 "family": "near_high",
 "params": {
  "within_pct": 2.0,
  "exit_window": 20
 },
 "filters": {
  "regime": "not_bearish"
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 15
 },
 "hypothesis": "Indian stocks within 2% of their 250-session high and above their 50-session average continue higher as momentum capital enters."
}
```

New idea 3: MACD histogram crossovers identify momentum acceleration and decay without parameter fitting, which suits trending Indian stocks. It would be proven wrong if whipsaws in range-bound markets produce more losses than gains.
```json
{
 "family": "macd_cross",
 "params": {},
 "filters": {
  "regime": "bullish_only"
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 21
 },
 "hypothesis": "MACD histogram crossovers capture medium-term momentum shifts in Indian large caps without curve-fitting parameters."
}
```