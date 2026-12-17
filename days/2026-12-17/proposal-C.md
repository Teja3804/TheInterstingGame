DESK NOTE: The paper account is flat while the Nifty moved: +0.0%, +0.0%, +3.9%, +0.0% versus Nifty -1.5%, +5.1%, +18.0%, +10.3% across four replay years. It holds 90.05% cash and one position; current rules won 0/4 years and no variant beat them in most years. The only variant to win any year was target at 3R (+10.1% in one window, -0.8% in another). Change: stop running current settings; deploy the idle cash by raising normal_invested_pct and lowering max_cash_pct, or test target_r_multiple=3, instead of staying out of the market.

CHANGES:
```json
{
 "knobs": {"normal_invested_pct": 80, "max_cash_pct": 20},
 "why": "The account holds 90.05% cash and won 0/4 replay years; forcing more capital to work in bullish regimes targets the cash drag directly."
}
```

NEW IDEAS:

Relative strength suits these liquid large caps because institutional money tends to keep flowing into Nifty leaders during a bullish regime. It would be proven wrong if leadership reverses within days or the relative gap fails to predict forward returns.

```json
{
 "family": "relative_strength",
 "params": {
  "lookback": 63,
  "enter_above": 5,
  "exit_below": 0
 },
 "filters": {
  "regime": "bullish_only"
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 15
 },
 "hypothesis": "Stocks leading the Nifty over a quarter tend to keep leading for the next few weeks as institutional money concentrates in relative outperformers."
}
```

Volatility squeeze suits Indian large caps that consolidate in tight ranges before trending; buying a close above the upper Bollinger band after a squeeze captures the expansion. It would be proven wrong if breakouts fail immediately or volatility expands without direction.

```json
{
 "family": "volatility_squeeze",
 "params": {
  "window": 20,
  "lookback": 60,
  "squeeze_pct": 0.1
 },
 "filters": {
  "regime": "not_bearish"
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 15
 },
 "hypothesis": "A narrow Bollinger band followed by a close above the upper band signals volatility expansion that often trends for several sessions in liquid large caps."
}
```

RSI reversion suits large caps that oversell in short spikes during uptrends; a two-day RSI below 10 with price above the 200-session average captures a mean-reversion bounce. It would be proven wrong if downtrends persist or RSI stays oversold while price keeps falling.

```json
{
 "family": "rsi_reversion",
 "params": {
  "period": 2,
  "enter_below": 10,
  "exit_above": 60
 },
 "filters": {
  "regime": "bullish_only"
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 10
 },
 "hypothesis": "Two-day RSI below 10 marks an oversold spike in an uptrend; liquid Indian large caps often bounce back toward the mean within days."
}
```