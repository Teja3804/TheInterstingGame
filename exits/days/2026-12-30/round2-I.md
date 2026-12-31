**Weakest conclusion:**  
Member I claims that “exits mainly fail because they close trades too early – either by hitting a tight stop or by confirming a loss on a single unfavourable day.” The data contradict this. Only the 618 “stop‑reached” trades (8 % of all exits) show a large negative post‑exit drift (‑9.20 % vs a best excursion of +1.58 %). In contrast, the 168 “time‑limit” exits (+5.40 % vs best +9.48 %), the 4149 “profit” exits (+4.20 % vs best +6.14 %), and the 5 021 “rank‑faded” exits (replacement beats the sold stock by +0.37 % to +0.45 % over 5–20 sessions) all have positive post‑exit returns. Thus exits are not uniformly premature; many are well‑timed and the early‑close problem is confined to a narrow set of rules.

**Why exits go wrong:**  
- **Tight stop (stop_atr ≈ 3 ATR)** forces exits at the worst moment, creating large adverse excursions (‑9.20 % post‑exit) and leaving the replacement to capture the rebound.  
- **Single‑day loss confirmation (confirm = 1)** lets noise trigger closures, cutting into upside that later materialises (e.g., time‑limit and profit exits that would have added +5–6 % if held longer).  
- **Low rank threshold (keep_rank ≈ 0.65)** lets a stock drift to a rank where its expected edge is already eroding, causing premature rotation into weaker replacements.

**Proposed new rules**

```json
{
  "rule": {
    "stop_atr": 3.5,
    "why": "A wider stop (3.5 ATR) reduces premature shake‑outs; stop‑reached trades currently lose 9.20 % on average while the best excursion is only +1.58 %, showing the stop is too tight."
  },
  "why": "Increasing stop_atr lets the position survive normal volatility, improving the loss/winner trade‑off without sacrificing the rotation edge."
}
```

```json
{
  "rule": {
    "confirm": 2,
    "why": "Requiring two consecutive unfavourable evenings adds a buffer, preventing exits triggered by a single noisy day; many exits (time‑limit, profit, rank‑faded) are already well‑timed and do not need such tight confirmation."
  },
  "why": "A higher confirm threshold filters out single‑day adverse moves, reducing premature closures that cut into the upside captured by the replacement."
}
```