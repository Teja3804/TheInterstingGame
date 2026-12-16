DESK NOTE: MACD turn gets stopped out 19× for -₹3.5L vs only 3 targets for +₹1.1L; the 2× ATR stop is too tight for sideways markets (2022, 2024, 2025 all negative). Costs ₹78K/year worsen bleed. NTPC, MARUTI, SUNPHARMA repeat losers. Strategy only wins in strong bull (2023). Need wider stops or trend filter to avoid whipsaws.

```json
{"knobs": {"stop_atr_multiple": 2.5}, "why": "Wider stop reduces whipsaw exits in chop while keeping risk defined; 2.5× ATR not yet tested between current 2× and V3's 3×."}
```

```json
{
 "family": "sma_trend",
 "params": {
  "window": 50
 },
 "filters": {
  "regime": "not_bearish",
  "min_score": 50
 },
 "hypothesis": "50-day SMA captures medium-term institutional trend on large-caps; avoids MACD whipsaws in chop while staying in multi-week moves."
}
```

```json
{
 "family": "breakout",
 "params": {
  "enter": 50,
  "leave": 15
 },
 "filters": {
  "regime": "bullish_only",
  "min_score": 60
 },
 "hypothesis": "50-day breakout in bull regime with quality filter targets sustained momentum; 15-day exit locks gains before mean reversion."
}
```