# Daily strategy lab (India)

Every weekday after the Indian close, free AI models look for better short-term rules for
the 20 Indian watchlist stocks, the project's own code tests every idea on real price
history, the models review the results, and a Claude scheduled task judges. It is research:
results are **BACKTEST** (past data) or **PAPER** (simulated forward). Nothing places trades
and nothing here is advice.

## The daily cycle

| When (weekdays) | Who | What |
|---|---|---|
| 12:23 UTC (17:53 IST) | GitHub Actions, `strategy-lab.yml` | Restores the price database from `market-data`, runs `python -m app.lab daily`, saves to the `research` branch |
| 13:47 UTC (7:47 Chicago) | Claude scheduled task | Reads the day blind, re-runs the backtests (`verify`), records the verdict (`judge`), pushes it to `research` |

What happens inside `daily`:

0. **Desk review of the paper account.** The code replays the paper account's own rules
   (`app/core/paper.py`) from a fresh ₹50 lakh account over the last four separate one-year
   windows (BACKTEST), with the current settings and with each variant in `desk.variants`
   (no fill-ins, fill-ins only at the minimum score, wider stop, longer target, shorter
   holding, earlier defensive mode). It breaks last year's losses down by how positions were
   opened (fill-in or strategy signal), by exit (stop, target, time limit…) and by stock,
   and writes plain facts. Each member must open with a blunt **DESK NOTE** for you and may
   propose one rule change ("knobs" from `desk.knobs`, as data); the code replays it over
   every window. In the review round each member names one variant to **APPLY** (or none).
1. **Paper update.** Every promoted idea is simulated forward from the date it was frozen
   (PAPER). The report lists its closed trades, open trades and any entry signal on the
   latest candle.
2. **Proposals.** Three free OpenRouter models (busy seats go to backups) each propose up to
   two new ideas. An idea is a family from `config/strategy_lab.yaml` (SMA trend, dip in an
   uptrend, breakout, MACD turn, score threshold) with numbers inside the allowed ranges,
   plus optional filters (Nifty 50 regime, minimum opportunity score). Models never supply
   code; anything else is rejected and counted.
3. **Backtest.** Each new idea runs through the same simulator as the screens (next-open
   fills, ATR stop, 2R target, 21-session limit, Indian costs, hard rejections) on the
   **development period**: everything except the newest `holdout_sessions` (250, about 12
   months). Ideas already tried are refused, so every idea is one trial in the ledger.
4. **Review.** The members see every idea with its results by letter, judge whether the
   edge is more than luck, and vote `PROMOTE:` at most two ideas (or none).
5. **Report.** `days/<date>/report.md` on the `research` branch, with model names kept in
   `labels.json` and `seats.json` so the judge can read blind.

The judge writes a **message** for you (shown at the top of the Paper page), may **apply**
one rule change to the paper account, may **recommend** one that needs your OK, or
**revert** an applied change. The code only lets the judge apply a change that stays inside
your account limits (`desk.your_rules`: 5 to 10 holdings, 10% to 20% weights, cash at most
25%; fill-in changes count as breaking them), beats the current settings in at least 3 of the
4 years and does not deepen the average worst fall. The paper service checks it again before
using it, and it affects sessions from the next run on (history is never re-run).

Ideas the judge promotes to PAPER tracking also **join the paper account's weekly strategy
choice**, under the same rule as the built-in strategies (best average net R over the last
365 days, at least 30 closed trades, a 0.05R margin to switch).

The judge then promotes ideas to PAPER tracking (at most `max_paper_ideas`, 8), retires
ideas whose paper results disappoint, rates each member 0–5, and benches models that keep
doing badly. Guidance for promotion (OPINION, from the council verdict of 2026-12-15): at
least 100 closed trades, at least 0.05R better than the current model, the best three
stocks making under half the profit, and results that hold across years.

## Why paper tracking decides

Trying ideas every day on the same history guarantees that some will look good by luck. So:
the newest 12 months are never used by the lab, every idea ever tried is counted in
`ledger.json`, and an idea earns trust only from PAPER results after it was frozen. Even
those are simulated fills on delayed end-of-day data, not real trades.

## Commands (from `backend/`)

```bash
python -m app.lab daily  --state ../research-state
python -m app.lab verify --state ../research-state --day 2026-12-15
python -m app.lab judge  --state ../research-state --day 2026-12-15 --file verdict.json
python -m app.lab status --state ../research-state
python -m app.lab export --state ../research-state --out ../data   # what the paper account reads
```

Each idea is also backtested on the held-back recent year (shown next to the development
result); the judge's guidance is to promote only ideas that beat the current model on both.

`verdict.json`:

```json
{"verdict": "markdown ruling",
 "message": "blunt note for the account owner (required when there is a desk review)",
 "apply": "V6", "recommend": "V2", "revert": false,
 "promote": ["T0003"], "retire": [],
 "ratings": {"A": {"score": 4, "caught_errors": 1, "fabrications": 0, "note": "why"}},
 "bench": []}
```

## Setup

- GitHub secret `OPENROUTER_API_KEY` (repository Settings → Secrets and variables →
  Actions): the free OpenRouter key with a $0 credit limit.
- The workflow and its schedule only run from the default branch (`main`).
- The Claude scheduled task lives in your Claude account (Scheduled tasks).

## Limits

- Free requests: one lab day uses about 6 to 12 of OpenRouter's 50 free requests a day
  (busy models and retries count). Interactive councils share the same allowance.
- GitHub's scheduler can start runs late or skip them. The judge reports a missing day.
- The `research` branch is public, like the repository. It holds research on public prices
  only: no positions, no keys.
- ChatGPT does not take part in the daily lab (its sign-in would have to be stored on
  GitHub); it joins councils run from a chat.
- Survivorship bias, no earnings dates and estimated costs apply to every result.
