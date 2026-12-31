The exits mainly fail because they close trades too early – either by hitting a tight stop (stop‑reached) or by confirming a loss on a single unfavourable day – which cuts into the upside and creates large negative returns.

```json
{
  "rule": {
    "keep_rank": 0.75
  },
  "why": "A higher rank threshold delays closing until the stock’s rank has truly deteriorated, reducing premature exits caused by minor ranking noise."
}
```

```json
{
  "rule": {
    "confirm": 2
  },
  "why": "Requiring two consecutive unfavourable evenings before closing adds a buffer, preventing exits that are triggered by a single short‑term adverse move."
}
```