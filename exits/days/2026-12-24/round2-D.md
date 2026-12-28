Member D claims that the stop‑ATR of 4 fires too early, closing winners before they can run and forcing loss‑making positions to exit at a loss. The back‑test data contradict this: stop‑reached trades have an average exit gain of +0.24 % (not a loss) and the overall average exit percent across all exits is +0.51 %, meaning most exits are near breakeven rather than cutting winners short. The worst 25 % drawdown occurs after many sessions, not immediately on stop activation, so the stop‑ATR is not the primary cause of premature exits.

```json
{
  "rule": {
    "stop_atr": 5
  },
  "why": "A wider stop distance (5 ATR) lets trades survive normal price swings, reducing premature stop‑ATR exits that cut winners short and force loss‑making positions to exit at a loss."
}
```

```json
{
  "rule": {
    "trail": 1.5
  },
  "why": "Requiring a trailing loss of 1.5 units of risk from the best close ensures the trade is only exited when the price has truly reversed, preventing early closures due to short‑term noise and allowing winning trades to run longer."
}
```