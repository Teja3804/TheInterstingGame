"""One day of the strategy lab: propose, backtest, review, report. Then the judge's verdict.

All results are BACKTEST (development period, the newest sessions held back) or PAPER
(simulated forward from the date an idea was frozen). Nothing here trades.
"""

from __future__ import annotations

import datetime as dt
import json
import random
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from app.council.clients import Participant, Reply
from app.council.protocol import Rating, assign_labels, find_secrets
from app.lab import prompts
from app.lab.config import LabConfig
from app.lab.evaluate import Universe, evaluate
from app.lab.ledger import Ledger, LedgerError
from app.lab.specs import BASELINE, Idea, IdeaError, extract_proposals, parse_votes, validate

DAYS_DIR = "days"


def _ask(members: Sequence[Participant], prompts_by_name: Mapping[str, str]) -> dict[str, Reply]:
    if not members:
        return {}
    with ThreadPoolExecutor(max_workers=len(members)) as pool:
        futures = {m.name: pool.submit(m.ask, prompts_by_name[m.name]) for m in members}
        return {name: f.result() for name, f in futures.items()}


def idea_from_trial(trial: Mapping[str, Any]) -> Idea:
    raw = trial["idea"]
    return Idea(
        raw["family"],
        dict(raw["params"]),
        raw["regime"],
        raw["min_score"],
        raw.get("hypothesis", ""),
    )


def _regime_now(universe: Universe) -> str:
    if universe.regime is None or universe.regime.dropna().empty:
        return "unavailable"
    return str(universe.regime.dropna().iloc[-1])


def run_day(
    state: Path,
    day: str,
    config: LabConfig,
    universe: Universe,
    members: Sequence[Participant],
    backups: Sequence[Participant] = (),
    seat_notes: Sequence[str] = (),
    rng: random.Random | None = None,
) -> dict[str, Any]:
    folder = state / DAYS_DIR / day
    if (folder / "day.json").exists():
        raise LedgerError(f"the lab already ran for {day}")
    ledger = Ledger.load(state)
    dev_end = universe.dev_end(config.holdout_sessions)
    last = universe.last_date()
    baseline = evaluate(BASELINE, universe, end=dev_end)

    # Paper ideas: simulate forward from the date each was frozen.
    for trial in ledger.by_status("paper"):
        frozen = dt.date.fromisoformat(trial["frozen_at"])
        trial["paper"] = evaluate(idea_from_trial(trial), universe, after=frozen)
        trial["paper"]["as_of"] = last.isoformat()
    paper = ledger.by_status("paper")

    execution = universe.execution
    execution_note = (
        f"signals read at the close, filled at the next open; stop {execution.stop_atr_multiple:g}x ATR; "
        f"target {execution.target_r_multiple}R; at most {execution.max_holding_sessions} sessions; "
        f"costs {execution.cost_bps_per_side:g} bps + slippage {execution.slippage_bps:g} bps per side; "
        f"hard rejections (liquidity, volatility cap, history) always apply; "
        f"at most {universe.slots} positions at once in the limited view."
    )
    data_note = (
        f"delayed end-of-day Yahoo Finance candles; development period ends {dev_end.isoformat()} "
        f"(the newest {config.holdout_sessions} sessions up to {last.isoformat()} are held back)."
    )
    symbols = sorted(universe.frames)
    proposal = prompts.proposal_prompt(
        config,
        symbols,
        execution_note,
        data_note,
        baseline,
        ledger.trials,
        paper,
        _regime_now(universe),
    )
    if find_secrets(proposal):
        raise LedgerError("refusing to send a prompt that looks like it contains a secret")

    # Round 1: proposals. Busy seats go to backups (nobody has seen anything yet).
    seated = list(members)
    replies = _ask(seated, dict.fromkeys((m.name for m in seated), proposal))
    spare = [b for b in backups if b.name not in replies]
    notes = list(seat_notes)
    for name in [n for n, r in replies.items() if not r.text]:
        while spare:
            backup = spare.pop(0)
            reply = backup.ask(proposal)
            notes.append(f"{name} failed ({replies[name].error}); seat tried {backup.name}")
            if reply.text:
                seated = [backup if m.name == name else m for m in seated]
                replies.pop(name)
                replies[backup.name] = reply
                break
    labels = assign_labels([m.name for m in seated], rng or random.Random())

    # Validate, de-duplicate and backtest the proposals.
    known = ledger.keys()
    new_ideas: list[dict[str, Any]] = []
    rejected: list[dict[str, str]] = []
    for name in sorted(replies, key=lambda n: labels[n]):
        reply = replies[name]
        if not reply.text:
            continue
        accepted = 0
        for raw in extract_proposals(reply.text):
            if accepted >= config.ideas_per_member:
                rejected.append({"label": labels[name], "reason": "over the per-member limit"})
                break
            try:
                idea = validate(raw, config)
            except IdeaError as exc:
                rejected.append({"label": labels[name], "reason": str(exc)})
                ledger.invalid_proposals += 1
                continue
            if idea.key in known:
                rejected.append({"label": labels[name], "reason": f"already tried: {idea.key}"})
                continue
            dev = evaluate(idea, universe, end=dev_end)
            trial = ledger.add_trial(
                idea.key,
                idea.as_dict(),
                name,
                day,
                dev_end.isoformat(),
                dev,
                baseline["expectancy_r"],
            )
            known.add(idea.key)
            accepted += 1
            new_ideas.append(
                {
                    "id": trial["id"],
                    "label": labels[name],
                    "description": idea.describe(config),
                    "hypothesis": idea.hypothesis,
                    "dev": dev,
                    "edge_vs_baseline_r": trial["edge_vs_baseline_r"],
                    "key": idea.key,
                }
            )

    # Round 2: review and vote (only members who proposed something usable today or before).
    valid_ids = {i["id"] for i in new_ideas}
    reviewers = [m for m in seated if replies.get(m.name) and replies[m.name].text]
    reviews: dict[str, Reply] = {}
    votes: dict[str, list[str]] = {}
    if new_ideas and reviewers:
        review_prompts = {
            m.name: prompts.review_prompt(
                config, labels[m.name], baseline, new_ideas, paper, len(ledger.trials)
            )
            for m in reviewers
        }
        reviews = _ask(reviewers, review_prompts)
        for name, reply in reviews.items():
            if reply.text:
                votes[labels[name]] = parse_votes(
                    reply.text, valid_ids, config.max_votes_per_member
                )
    tally: dict[str, int] = {}
    for chosen in votes.values():
        for trial_id in chosen:
            tally[trial_id] = tally.get(trial_id, 0) + 1
    for trial_id, count in tally.items():
        ledger.get(trial_id)["votes"] = count

    record: dict[str, Any] = {
        "day": day,
        "market": universe.market,
        "data_last_candle": last.isoformat(),
        "dev_end": dev_end.isoformat(),
        "holdout_sessions": config.holdout_sessions,
        "regime_now": _regime_now(universe),
        "baseline_dev": baseline,
        "new_ideas": new_ideas,
        "rejected_proposals": rejected,
        "votes": votes,
        "tally": tally,
        "paper": [
            {"id": t["id"], "key": t["key"], "frozen_at": t["frozen_at"], "paper": t["paper"]}
            for t in paper
        ],
        "seat_changes": sum(1 for n in notes if "seat tried" in n),
        "members": sorted(labels.values()),
        "trials_total": len(ledger.trials),
        "status": "awaiting judge",
    }
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "day.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    (folder / "labels.json").write_text(json.dumps(labels, indent=1), encoding="utf-8")
    # Names of models live only in labels.json and seats.json, so the judge can read blind.
    (folder / "seats.json").write_text(json.dumps({"notes": notes}, indent=1), encoding="utf-8")
    for name, reply in replies.items():
        (folder / f"proposal-{labels[name]}.md").write_text(
            reply.text or f"(no answer: {reply.error})", encoding="utf-8"
        )
    for name, reply in reviews.items():
        (folder / f"review-{labels[name]}.md").write_text(
            reply.text or f"(no answer: {reply.error})", encoding="utf-8"
        )
    (folder / "report.md").write_text(render_report(record), encoding="utf-8")
    ledger.days.append(day)
    ledger.save(state)
    return record


def _fmt(value: Any, suffix: str = "") -> str:
    return "n/a" if value is None else f"{value}{suffix}"


def render_report(record: Mapping[str, Any]) -> str:
    base = record["baseline_dev"]
    lines = [
        f"# Strategy lab, {record['day']} (India)",
        "",
        "Research only. **BACKTEST** = development period up to "
        f"{record['dev_end']} (the newest {record['holdout_sessions']} sessions are held back). "
        "**PAPER** = simulated forward from the date an idea was frozen. Today's list of large "
        "companies flatters past results (survivorship bias). Nothing here is advice or a trade.",
        "",
        f"Latest candle: {record['data_last_candle']} · Nifty 50 regime: {record['regime_now']} · "
        f"ideas tried in total: {record['trials_total']} · members: {', '.join(record['members'])}",
        "",
        "## Current scoring model (BACKTEST, development period)",
        "",
        f"{base['trades']} trades · expectancy {_fmt(base['expectancy_r'], 'R')} · profit factor "
        f"{_fmt(base['profit_factor'])} · win rate {_fmt(base['win_rate'])} · by year "
        f"{base['expectancy_by_year']}",
        "",
        "## Today's ideas (BACKTEST, development period)",
        "",
    ]
    if record["new_ideas"]:
        lines += [
            "| Id | By | Idea | Trades | Expectancy | vs current | PF | Top-3 share | Votes |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|",
        ]
        for idea in record["new_ideas"]:
            dev = idea["dev"]
            lines.append(
                f"| {idea['id']} | {idea['label']} | `{idea['key']}` | {dev['trades']} | "
                f"{_fmt(dev['expectancy_r'], 'R')} | {_fmt(idea['edge_vs_baseline_r'], 'R')} | "
                f"{_fmt(dev['profit_factor'])} | {_fmt(dev['top3_profit_share'])} | "
                f"{record['tally'].get(idea['id'], 0)} |"
            )
        lines.append("")
        for idea in record["new_ideas"]:
            lines.append(
                f"- **{idea['id']}**: {idea['description']} Hypothesis: {idea['hypothesis'] or 'n/a'}"
            )
        lines.append("")
    else:
        lines += ["No valid new ideas today.", ""]
    if record["rejected_proposals"]:
        lines += [
            "Rejected proposals: "
            + "; ".join(f"{r['label']}: {r['reason']}" for r in record["rejected_proposals"]),
            "",
        ]
    lines += ["## Paper-tracked ideas (PAPER, forward from the freeze date)", ""]
    if record["paper"]:
        for p in record["paper"]:
            result = p["paper"] or {}
            lines.append(
                f"- **{p['id']}** `{p['key']}` frozen {p['frozen_at']}: {result.get('trades', 0)} closed "
                f"trades, expectancy {_fmt(result.get('expectancy_r'), 'R')}; open now: "
                f"{', '.join(result.get('open_trades', [])) or 'none'}; entry signal on the latest "
                f"candle: {', '.join(result.get('signals_on_last_candle', [])) or 'none'}"
            )
        lines.append("")
    else:
        lines += ["None yet.", ""]
    if record["seat_changes"]:
        lines += [
            f"{record['seat_changes']} busy seat(s) were tried with a backup model (names in seats.json).",
            "",
        ]
    lines += ["## Judge's verdict", "", "_Awaiting the judge._", ""]
    return "\n".join(lines)


def record_judgement(state: Path, day: str, verdict: Mapping[str, Any], max_paper: int) -> Ledger:
    folder = state / DAYS_DIR / day
    record_path = folder / "day.json"
    if not record_path.is_file():
        raise LedgerError(f"no lab run for {day}")
    record = json.loads(record_path.read_text(encoding="utf-8"))
    if record.get("status") == "judged":
        raise LedgerError(f"{day} is already judged")
    text = str(verdict.get("verdict", "")).strip()
    if not text:
        raise LedgerError("the verdict text is empty")
    labels: dict[str, str] = json.loads((folder / "labels.json").read_text(encoding="utf-8"))
    by_label = {label: name for name, label in labels.items()}
    ledger = Ledger.load(state)
    for trial_id in verdict.get("retire", []):
        ledger.retire(str(trial_id), f"retired by the judge on {day}")
    for trial_id in verdict.get("promote", []):
        ledger.promote(str(trial_id), record["data_last_candle"], max_paper)
    ratings: dict[str, Rating] = {}
    for label, raw in dict(verdict.get("ratings", {})).items():
        if label not in by_label:
            raise LedgerError(f"no member labelled {label} on {day}")
        ratings[by_label[label]] = Rating(
            int(raw["score"]),
            int(raw.get("fabrications", 0)),
            int(raw.get("caught_errors", 0)),
            str(raw.get("note", "")),
        )
    ledger.rate(ratings)
    for model in verdict.get("bench", []):
        if model not in ledger.benched:
            ledger.benched.append(str(model))
    for model in verdict.get("unbench", []):
        if model in ledger.benched:
            ledger.benched.remove(str(model))
    record["status"] = "judged"
    record["verdict"] = dict(verdict)
    record_path.write_text(json.dumps(record, indent=1), encoding="utf-8")
    report = (folder / "report.md").read_text(encoding="utf-8")
    members = ", ".join(
        f"{label} = {name}" for name, label in sorted(labels.items(), key=lambda x: x[1])
    )
    actions = (
        f"Promoted to PAPER: {', '.join(verdict.get('promote', [])) or 'none'} · "
        f"Retired: {', '.join(verdict.get('retire', [])) or 'none'}"
    )
    report = report.replace(
        "_Awaiting the judge._", f"{text}\n\n{actions}\n\nMembers (revealed): {members}"
    )
    (folder / "report.md").write_text(report, encoding="utf-8")
    ledger.save(state)
    return ledger


def verify_day(state: Path, day: str, universe: Universe, tolerance_r: float = 0.02) -> list[str]:
    """Re-run the day's backtests on the current data; list any result that moved too much.

    Yahoo re-adjusts history for dividends, so tiny differences are expected.
    """
    record = json.loads((state / DAYS_DIR / day / "day.json").read_text(encoding="utf-8"))
    end = dt.date.fromisoformat(record["dev_end"])
    ledger = Ledger.load(state)
    problems: list[str] = []
    checks = [("baseline", BASELINE, record["baseline_dev"])] + [
        (i["id"], idea_from_trial(ledger.get(i["id"])), i["dev"]) for i in record["new_ideas"]
    ]
    for name, idea, stored in checks:
        fresh = evaluate(idea, universe, end=end)
        a, b = stored.get("expectancy_r"), fresh.get("expectancy_r")
        moved = (a is None) != (b is None) or (
            a is not None and b is not None and abs(a - b) > tolerance_r
        )
        if moved or abs(int(stored["trades"]) - int(fresh["trades"])) > max(
            2, int(stored["trades"]) // 50
        ):
            problems.append(
                f"{name}: stored {stored['trades']} trades / {a}R, now {fresh['trades']} / {b}R"
            )
    return problems
