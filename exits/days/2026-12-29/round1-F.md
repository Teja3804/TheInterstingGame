The exits mainly fail because stop‑loss orders are hit too early, especially on losing positions, and because many trades are closed by rank‑ or time‑based rules before they can recover, which locks in unnecessary losses.

```json
{
  "rule": {
    "winner_slack": 0.2,
    "why": "letting profitable trades stay a bit worse before closing lets the replacement capture more upside"
  }
}
```

```json
{
  "rule": {
    "trail": 1,
    "why": "a trailing stop gradually locks in profit and reduces premature stop‑loss exits"
  }
}
```