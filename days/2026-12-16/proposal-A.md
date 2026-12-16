DESK NOTE: The paper account lost ₹4.0 lakh last year on 65 signal exits. Stops bled ₹3.5 lakh across 19 hits; targets paid only ₹1.1 lakh on 3 hits. Worst names were NTPC.NS (−₹63,224), MARUTI.NS (−₹62,518), SUNPHARMA.NS (−₹60,122), plus ₹78,190 in costs. Four-year replay: −8.0%, −3.4%, +10.7%, +0.9%, mostly behind Nifty. MACD turn is the least bad signal (+0.08R), while dip and scoring models lost −0.26R and −0.32R. No variant won most years. Cut position size, tighten the stop, or exit faster; the current 2× ATR stop is the main leak.

PART 2, CHANGES:
```json
{"knobs": {"stop_atr_multiple": 1.5}, "why": "Stops caused 19 losses of ₹3.5 lakh last year while only 3 targets paid ₹1.1 lakh; a 1.5× ATR stop should shrink the average losing exit in these large-cap Indian stocks."}
```

NEW STRATEGY IDEA 1:
These large caps often trend in bullish regimes, and a 50-session SMA is slow enough to avoid noise but fast enough for a one-week-to-one-month hold. It would be proved wrong if it underperforms in flat or bearish years, or if turnover and 20 bps round-trip costs erase the edge.
```json
{
 "family": "sma_trend",
 "params": {
  "window": 50
 },
 "filters": {
  "regime": "bullish_only",
  "min_score": 55
 },
 "hypothesis": "In a bullish Nifty regime, liquid Indian large caps tend to respect the 50-session SMA, so buying closes above it and selling on closes below captures intermediate trends."
}
```

NEW STRATEGY IDEA 2:
A shorter 30-session breakout fits the short holding window better than the 55-session version already tried, and requiring a high opportunity score filters for quality setups. It would be proved wrong if breakouts fail in low-volatility regimes or if the min_score threshold leaves too few trades.
```json
{
 "family": "breakout",
 "params": {
  "enter": 30,
  "leave": 15
 },
 "filters": {
  "regime": "not_bearish",
  "min_score": 70
 },
 "hypothesis": "A 30-session breakout confirmed by a high opportunity score identifies near-term momentum in liquid large caps before the broader trend exhausts."
}
```