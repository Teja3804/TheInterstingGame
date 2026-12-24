The exits are generally closing trades too early – profitable positions are sold before they have realised enough upside (negative “sold at a profit” contributions) and losing positions are often exited before a rebound can occur (negative “rank faded” and “sold at a loss” contributions). This premature timing makes the average trade result slightly negative and leaves the replacement’s later move to look relatively better.

```json
{
  "rule": {
    "winner_slack": 0.3
  },
  "why": "Give profitable trades extra slack to stay open longer, capturing more upside before closure."
}
```

```json
{
  "rule": {
    "confirm": 2
  },
  "why": "Require two consecutive unfavourable evenings before closing, reducing premature exits of otherwise sound trades."
}
```