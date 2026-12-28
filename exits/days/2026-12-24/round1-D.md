The exits mainly fail when the stop‑ATR rule fires too early, closing winners before they can run and forcing loss‑making positions to exit at a loss; this happens because a stop distance of three average daily ranges is too tight for the volatile Indian futures, causing premature exits that hurt performance.

```json
{
  "rule": {
    "stop_atr": 4
  },
  "why": "A wider stop distance lets trades survive normal price swings and reduces premature closures that generate large losses."
}
```

```json
{
  "rule": {
    "winner_slack": 0.2
  },
  "why": "Allowing a profitable trade to rank slightly worse before closing lets it stay open longer and capture additional upside before a reversal."
}
```