# Review council (development aid)

Several AI models answer the same question, debate it, and a judge (Claude, in the
session that runs the council) gives the final ruling. It is for development questions:
methods, code reviews, risk checks, backtest design. **Its answers are OPINION, never
data**: no price, date or statistic from a member is used until it is checked against
this project's own data or code. Nothing here places trades.

## Members

| Seat | How it is reached | Cost |
|---|---|---|
| Free models (default 3 seats) | OpenRouter, model IDs ending in `:free` only | Free: 50 requests a day on a key with a $0 limit |
| GPT | `codex exec` signed in with the ChatGPT plan, read-only sandbox | Counts against the plan's usage limits |
| Claude member | a separate Claude agent that answers through files | Part of the Claude session |
| Judge | the Claude session running the council | Part of the Claude session |

Members are labelled A, B, C… at random. The judge sees only letters until the verdict
is recorded; then `transcript.md` shows who was who.

## How a council runs

1. **Blind round.** Every member answers alone (`start`).
2. **Debate rounds** (up to `max_debate_rounds`, default 2). Each member sees the others'
   previous answers by letter, lists agreements and specific errors, says what it changed,
   and gives a revised answer ending in `CONSENSUS: yes|partial|no` (`debate`). It stops
   early when every member says yes.
3. **Verdict.** The judge checks disputed claims against the code and data, writes the
   ruling, and rates each member 0–5 with counts of errors caught and things made up
   (`verdict`). Ratings build a running `scorecard.json`; consistently weak models are
   moved to `openrouter.benched` in `config/council.yaml`, with the reason noted.

## Commands (from `backend/`)

```bash
python -m app.council models                       # free models now, requests left today
python -m app.council start "question" --context ../config/scoring.yaml ../docs/STATUS.md
python -m app.council retry latest --swap          # busy free models: retry, or give the
                                                   #   seat to a backup (blind round only)
python -m app.council submit latest --file answer.md   # the Claude member's answer
python -m app.council debate latest
python -m app.council show latest --out view.md    # anonymous transcript for the judge
python -m app.council verdict latest --file verdict.json
python -m app.council scorecard
```

`verdict.json` looks like:

```json
{"verdict": "markdown ruling",
 "ratings": {"A": {"score": 4, "caught_errors": 2, "fabrications": 0, "note": "why"}}}
```

## Setup (once per cloud session)

1. **Allowed sites**: claude.ai → Settings → Capabilities → *Allowed websites*: add
   `openrouter.ai`, `chatgpt.com`, `auth.openai.com`, `api.openai.com`.
2. **OpenRouter key** (free account, key credit limit 0) in `~/.config/council/.env` as
   `OPENROUTER_API_KEY=...`, or in the environment. Never in the repository.
3. **ChatGPT**: `npm i -g @openai/codex`, then `codex login --device-auth` and approve the
   code at the link it prints.

A new session starts with a fresh workspace, so steps 2 and 3 are needed again there.

## Safeguards

- Only `:free` OpenRouter models can be seated (`OpenRouterParticipant` refuses others),
  and seats are planned against the requests left today (`daily_reserve` kept back).
- Context files matching `blocked_context_globs` (`.env`, `data/`, databases, `exports/`,
  `portfolio*`, …) are refused, and any question or file that looks like it holds a key
  or token is refused. Free models' providers may keep prompts, so never send positions,
  portfolio sizes or anything personal.
- Codex runs with `--sandbox read-only --ephemeral`: it can read the repository to check
  code, but cannot change it.
- Other members' text is framed as material to evaluate, never instructions.
- Transcripts and the scorecard live in `council-runs/` (gitignored).

## Limitations

- Free models are often rate-limited or stop at their output limit; `retry` handles
  both, but a council can take 5–15 minutes.
- Agreement between models is not evidence: they share training data and blind spots.
  Code and data decide factual disputes, not votes.
- The judge is also a Claude model; its verdict discloses that, and the Claude member's
  claims are checked like everyone else's.
- The free model list changes. `python -m app.council models` shows what exists today;
  update `preferred_models` when models disappear.
