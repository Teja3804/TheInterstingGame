# Strategy lab (India): daily search, honest approval, several strategies in PAPER

> While `config/futures.yaml` is enabled the lab works on the long/short futures plan instead:
> see [FUTURES_PLAN.md](FUTURES_PLAN.md). This page describes the share plan.

Every weekday after the Indian close the system searches for short-term rules for the 20
Indian watchlist stocks, tests every idea on real price history, and the **risk desk's
approval gate** decides, by fixed rules in code, whether an idea may trade in the PAPER
account. Nothing places real trades; nothing here is advice. Results are **BACKTEST** (past
data) or **PAPER** (simulated forward).

## The daily cycle

| When (weekdays) | Who | What |
|---|---|---|
| First publishing run after a new Indian candle (about 16:00 to 16:30 IST) | `publish-site.yml` calls `strategy-lab.yml` | `python -m app.lab daily`: desk review, proposals, backtests, review, approval gate; saved to the `research` branch |
| Every publishing run | `publish-site.yml` | `python -m app.lab export`: approved strategies, any rule change and the judge's message go to the paper account |
| 13:47 UTC (19:17 IST, 7:47 Chicago) | Claude scheduled task "Strategy lab judge (India)" | Re-runs the backtests, rates the members, writes the verdict, sends the daily phone message |

The lab starts from the publishing job's chain of runs (it restarts itself every 15 minutes
during sessions) because GitHub started the lab's own schedule hours late. `python -m app.lab
due` decides; it runs once per new candle. It can also be started by hand from the Actions tab.

## Inside one lab day

0. **Desk review of the paper account** (`app/lab/desk.py`): the paper rules replayed from a
   fresh ₹50 lakh account over four separate one-year windows (BACKTEST), with the current
   settings and the variants in `desk.variants`; last year's losses broken down by how
   positions were opened, by exit and by stock. Each member opens with a blunt **DESK NOTE**
   and may propose one rule change (knobs, as data) that the code replays; in the review
   round each names one variant to **APPLY** (or none).
1. **Paper update** of approved strategies (PAPER, forward from their approval date).
2. **Proposals.** Four free OpenRouter models (busy seats go to backups) each propose up to
   three ideas as data: a family below, numbers inside the ranges in
   `config/strategy_lab.yaml`, optional filters (Nifty regime, minimum score) and optional own
   exits (stop, target, holding limit). Nothing a model writes is executed; anything outside
   the menu is rejected and counted.
3. **Backtest** on the **development** period (to 9 Dec 2025) and the **validation** period
   (10 Dec 2025 to 15 Jun 2026), both shown to the members.
4. **Review.** Members judge each idea and vote. Votes are advice; they approve nothing.
5. **Approval gate** (`app/core/riskdesk.py`), run after the review so no model sees its inputs:
   - Development + validation: at least 100 closed trades; average R minus **z** standard
     errors above zero, where **z rises with every idea ever tried** (Bonferroni: z = inverse
     normal of 1 − 0.05 / ideas tried: 1.64 for one idea, 2.58 for 10, 3.29 for 100); beats the
     current model in both periods; the best three stocks make under half the profit; at least
     half the years positive.
   - Then the **final test period** (from 16 Jun 2026, growing with every session), which no
     model has seen: at least 20 closed trades, average above zero and at least half the
     earlier average. Too few trades: the idea **waits** and is checked again each day.
     Failed: rejected for good. The ledger refuses duplicates, so no idea is retried.
   - **Near copies**: an approved idea whose entries overlap an already approved one's by more
     than half (same stock, same week) is recorded as a copy and not added.
   - Ideas whose newest-year results were shown on 16 Dec 2026, before the periods were fixed,
     are not eligible: their final period is not unseen.
6. **Report** `days/<date>/report.md` on the `research` branch, model names kept apart for
   blind judging, with the day's free-request count.

The judge writes a **message** for you, may **apply** a desk rule change (only inside your
account limits, winning at least 3 of 4 years, no deeper average worst fall; enforced in
code), **recommend** one that needs your OK, **revert** one, **retire** an approved strategy,
rate members and bench models. **It cannot approve**: approvals come only from the gate.

## Families (all tested code)

- Original: SMA trend, RSI(2) dip in an uptrend, Donchian breakout, MACD turn, score threshold.
- Added 17 Dec 2026 (`app/core/families.py`, `app/core/features.py`): Bollinger mean
  reversion, RSI reversion with an exit level, volume-confirmed breakout, near the 250-session
  high, volatility squeeze, relative strength against the Nifty 50, cross-sectional momentum
  rank, sector rotation.
- From the review council of 17 Dec 2026: narrow-range (NR) breakout, high-volume capitulation
  reversal, within-sector laggard reversal, turn of the month, post-gap continuation. Left out:
  its Keltner pullback (overlaps the reversion families) and momentum with market breadth
  (needs index-constituent data we do not have).

## Several strategies in the paper account (`config/paper.yaml`, `strategy.mode: multi`)

- **Approved** at each close, with no look-ahead: lab strategies the gate approved, from their
  approval date on; built-in strategies whose trades closed in the last 365 days clear the same
  trial-adjusted bar (lab ideas plus the built-in ones count as tried).
- A stock is bought when **any** approved strategy gives an entry signal; if several do, the
  one with the higher priority (its average R at approval) buys. Near copies count as one.
- **That strategy's** stop, target, holding limit and size apply. A new strategy trades at the
  **minimum size** until 20 closed PAPER trades show a positive total, then at full size; if
  the total is not positive it is **suspended** (no new entries).
- Every trade records the strategy that bought it. The Paper page shows the approved
  strategies and profit and loss per strategy and in total (PAPER).
- Until something is approved there are no strategy entries, and fill-ins follow the risk
  desk's directive (blocked while the scoring model's edge is not proven), so cash can sit
  idle. That is intended: nothing trades on an unproven rule.

## Free requests (OpenRouter free tier: 50 a day)

One lab day uses about 15 (4 seats × 2 rounds, plus retries and backups for busy models;
measured on 17 Dec 2026). The paper page's AI review uses at most 2 per strategy or risk
change; a council from a chat uses about 10. More requests would not find an edge faster:
every extra idea raises the bar. A one-time 10 USD of OpenRouter credit would raise the free
limit to 1,000 a day; it is not needed now.

## Commands (from `backend/`)

```bash
python -m app.lab daily  --state ../research-state
python -m app.lab due    --state ../research-state
python -m app.lab verify --state ../research-state --day 2026-12-17
python -m app.lab judge  --state ../research-state --day 2026-12-17 --file verdict.json
python -m app.lab status --state ../research-state
python -m app.lab export --state ../research-state --out ../data   # what the paper account reads
python -m app.lab exits  --state ../research-state --nse ../nse-state   # debate about exits
python -m app.lab exits-judge --state ../research-state --day 2026-12-23 --file verdict.json
```

`verdict.json`:

```json
{"verdict": "markdown ruling",
 "message": "blunt note for the account owner (required when there is a desk review)",
 "apply": null, "recommend": null, "revert": false, "retire": [],
 "ratings": {"A": {"score": 4, "caught_errors": 1, "fabrications": 0, "note": "why"}},
 "bench": []}
```

## Setup

- GitHub secret `OPENROUTER_API_KEY` (Settings → Secrets and variables → Actions): the free
  OpenRouter key with a $0 credit limit.
- Workflows run their schedules only from the default branch (`main`).
- The Claude scheduled task lives in your Claude account (Scheduled tasks).

## Limits

- Overlapping trades make the standard error too small; the bar is a minimum, not proof.
- The final test grows with every session and stays unseen by the models, but it is short at
  first, so approvals may wait.
- Survivorship bias (today's large companies), no earnings dates, estimated costs.
- ChatGPT does not take part in the daily lab (its sign-in would have to be stored on GitHub).
- The `research` branch is public, like the repository (public prices only, no keys).
