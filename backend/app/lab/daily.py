"""One day of the strategy lab: propose, backtest, review, report. Then the judge's verdict.

All results are BACKTEST (development period, the newest sessions held back) or PAPER
(simulated forward from the date an idea was frozen). Nothing here trades.
"""

from __future__ import annotations

import datetime as dt
import json
import random
import re
import statistics
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Protocol

from app.core.riskdesk import GateRules, entry_overlap, final_test, screen
from app.council.clients import Participant, Reply
from app.council.protocol import Rating, assign_labels, find_secrets
from app.lab import prompts
from app.lab.config import LabConfig
from app.lab.desk import KnobError, apply_knobs, auto_applicable, validate_knobs
from app.lab.desk import facts as desk_facts
from app.lab.evaluate import Universe, entry_weeks, evaluate, r_and_weeks, r_multiples
from app.lab.ledger import Ledger, LedgerError
from app.lab.specs import BASELINE, Idea, IdeaError, extract_proposals, parse_votes, validate

DAYS_DIR = "days"


class DeskReplayer(Protocol):
    base: Any

    def replay_variants(
        self,
        variants: Sequence[tuple[str, str, Mapping[str, Any]]],
        current_results: Sequence[Mapping[str, Any]] | None = None,
    ) -> list[dict[str, Any]]: ...


Desk = tuple[DeskReplayer, dict[str, Any]]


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
        dict(raw.get("execution") or {}),
    )


def gate_rules(config: LabConfig) -> GateRules:
    a = config.approval
    return GateRules(
        alpha=a.alpha,
        min_trades=a.min_trades,
        min_edge_vs_baseline_r=a.min_edge_vs_baseline_r,
        max_top3_profit_share=a.max_top3_profit_share,
        min_positive_years_share=a.min_positive_years_share,
        final_min_trades=a.final_test.min_trades,
        final_keep_fraction=a.final_test.keep_fraction,
    )


def run_gate(
    ledger: Ledger,
    new_ids: Sequence[str],
    universe: Universe,
    config: LabConfig,
    last: dt.date,
    baseline: Mapping[str, Any],
    baseline_validation: Mapping[str, Any],
) -> list[dict[str, Any]]:
    """The risk desk's approval gate over today's ideas and earlier ones waiting for more
    final-test data. Final-test numbers go to the ledger and the report, never to a prompt."""
    rules = gate_rules(config)
    dev_end = config.periods.development_end
    validation_end = config.periods.final_test_start - dt.timedelta(days=1)
    waiting = [t["id"] for t in ledger.by_status("waiting") if t["id"] not in new_ids]
    results: list[dict[str, Any]] = []
    for trial_id in [*new_ids, *waiting]:
        trial = ledger.get(trial_id)
        entry: dict[str, Any] = {"id": trial_id, "key": trial["key"]}
        if trial.get("recent") is not None:
            # Its newest-year results (which include the final test period) were shown before
            # the periods were fixed on 2026-12-17, so that period is not unseen for it.
            trial["final_seen"] = True
            entry.update(
                result="not eligible",
                reason="its final-period results were shown before the periods were fixed",
            )
            results.append(entry)
            continue
        idea = idea_from_trial(trial)
        if "validation" not in trial:
            validation = evaluate(idea, universe, after=dev_end, end=validation_end)
            trial["validation"] = validation
            trial["validation_edge_vs_baseline_r"] = _edge(validation, baseline_validation)
        combined = evaluate(idea, universe, end=validation_end)
        r_values, entry_groups = r_and_weeks(idea, universe, end=validation_end)
        verdict = screen(
            r_values,
            trial.get("edge_vs_baseline_r"),
            trial.get("validation_edge_vs_baseline_r"),
            combined.get("top3_profit_share"),
            combined.get("expectancy_by_year", {}),
            ledger.tests_counted,
            rules,
            groups=entry_groups,
        )
        entry.update(
            trades=verdict.trades,
            mean_r=verdict.mean_r,
            lower_bound_r=verdict.lower_bound_r,
            z=verdict.z,
            trials=verdict.trials,
            failed=verdict.failed(),
        )
        if not verdict.passed:
            if trial["status"] == "waiting":
                trial["status"] = "tested"  # the bar rose above it
            entry["result"] = "screened out"
            results.append(entry)
            continue
        if not trial.get("final_attempted"):
            ledger.final_attempts += 1
            trial["final_attempted"] = True
        final_r = r_multiples(idea, universe, after=validation_end)
        status, reason = final_test(final_r, float(verdict.mean_r or 0.0), rules)
        trial["final_test"] = {
            "status": status,
            "reason": reason,
            "trades": len(final_r),
            "mean_r": round(statistics.fmean(final_r), 4) if final_r else None,
            "as_of": last.isoformat(),
        }
        entry.update(result=status, final=trial["final_test"])
        if status == "waiting":
            trial["status"] = "waiting"
        elif status == "failed":
            trial["status"] = "rejected"
            trial["rejected_reason"] = reason
        else:
            weeks = entry_weeks(idea, universe)
            copy_of = None
            for other in ledger.by_status("paper"):
                overlap = entry_overlap(weeks, entry_weeks(idea_from_trial(other), universe))
                if overlap > config.approval.copies.max_entry_overlap:
                    copy_of = (other["id"], round(overlap, 2))
                    break
            if copy_of:
                trial["status"] = "copy"
                trial["copy_of"] = copy_of[0]
                entry.update(
                    result="copy", reason=f"entries overlap {copy_of[1]:.0%} with {copy_of[0]}"
                )
            else:
                ledger.approve(
                    trial_id, last.isoformat(), float(verdict.mean_r or 0.0), config.max_paper_ideas
                )
                entry["result"] = "approved"
        results.append(entry)
    return results


def _edge(result: Mapping[str, Any], baseline: Mapping[str, Any]) -> float | None:
    """The idea's average R minus the current model's; when the current model made no trades
    in that period, the comparison is with zero."""
    a, b = result.get("expectancy_r"), baseline.get("expectancy_r")
    if a is None:
        return None
    return round(float(a) - float(b if b is not None else 0.0), 3)


_NOTE = re.compile(
    r"DESK NOTE\W*[:\-]\s*(.+?)(?:\n\s*\n|\n\s*(?:#+\s|\*\*?[A-Z][A-Z ]+\*?\*?:|[A-Z][A-Z ]{3,}:)|$)",
    re.DOTALL,
)
_APPLY = re.compile(r"^\W*APPLY\W*[:\-]\s*\**\s*([A-Za-z0-9]+)", re.IGNORECASE | re.MULTILINE)


def parse_desk_note(text: str) -> str | None:
    found = _NOTE.findall(text)
    if not found:
        return None
    note = " ".join(found[-1].split()).strip("* ")
    return note[:900] or None


def parse_apply(text: str, valid: set[str]) -> str | None:
    found = _APPLY.findall(text)
    if not found:
        return None
    choice = found[-1].strip().upper()
    return choice if choice in valid else None


def _regime_now(universe: Universe) -> str:
    if universe.regime is None or universe.regime.dropna().empty:
        return "unavailable"
    return str(universe.regime.dropna().iloc[-1])


RETEST_STATUSES = ("tested", "waiting")


def retest_on_new_history(
    ledger: Ledger,
    universe: Universe,
    config: LabConfig,
    baseline: Mapping[str, Any],
    baseline_validation: Mapping[str, Any],
) -> list[str]:
    """Earlier ideas tested on less data (a shorter history or fewer stocks) are tested again,
    once, on the data stored now. Each re-test counts toward the approval bar
    (Ledger.tests_counted): a second look is a second chance to pass by luck.
    Ideas whose final-period results were already seen, rejected ideas and copies are left
    alone. Returns the ids tested again (they go through the gate today)."""
    data_from = universe.first_date().isoformat()
    data = universe.signature()
    dev_end = config.periods.development_end
    validation_end = config.periods.final_test_start - dt.timedelta(days=1)
    retested: list[str] = []
    for trial in ledger.trials:
        if trial.get("data") == data or trial["status"] not in RETEST_STATUSES:
            continue
        if trial.get("recent") is not None:
            continue  # not eligible for the gate anyway (final period seen)
        idea = idea_from_trial(trial)
        trial.setdefault("earlier_history", []).append(
            {
                "data_from": trial.get("data_from"),
                "data": trial.get("data"),
                "dev_trades": trial["dev"].get("trades"),
                "dev_expectancy_r": trial["dev"].get("expectancy_r"),
                "validation_expectancy_r": (trial.get("validation") or {}).get("expectancy_r"),
            }
        )
        dev = evaluate(idea, universe, end=dev_end)
        expectancy = dev.get("expectancy_r")
        trial["dev"] = dev
        trial["edge_vs_baseline_r"] = (
            round(expectancy - (baseline.get("expectancy_r") or 0.0), 3)
            if expectancy is not None
            else None
        )
        validation = evaluate(idea, universe, after=dev_end, end=validation_end)
        trial["validation"] = validation
        trial["validation_edge_vs_baseline_r"] = _edge(validation, baseline_validation)
        trial["data_from"] = data_from
        trial["data"] = data
        retested.append(trial["id"])
    return retested


def run_day(
    state: Path,
    day: str,
    config: LabConfig,
    universe: Universe,
    members: Sequence[Participant],
    backups: Sequence[Participant] = (),
    seat_notes: Sequence[str] = (),
    rng: random.Random | None = None,
    desk: Desk | None = None,
) -> dict[str, Any]:
    """`desk`: the paper-account desk review (context to replay rule changes + its record)."""
    folder = state / DAYS_DIR / day
    if (folder / "day.json").exists():
        raise LedgerError(f"the lab already ran for {day}")
    ledger = Ledger.load(state)
    dev_end = config.periods.development_end
    validation_end = config.periods.final_test_start - dt.timedelta(days=1)
    last = universe.last_date()
    baseline = evaluate(BASELINE, universe, end=dev_end)
    baseline_validation = evaluate(BASELINE, universe, after=dev_end, end=validation_end)
    desk_record = desk[1] if desk else None
    retested = retest_on_new_history(ledger, universe, config, baseline, baseline_validation)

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
        f"delayed end-of-day Yahoo Finance candles; development period up to {dev_end.isoformat()}, "
        f"validation period up to {validation_end.isoformat()}. Everything after that, up to "
        f"{last.isoformat()}, is the final test period: you never see it; the risk desk's approval "
        f"gate uses it once per candidate."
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
        prompts.desk_digest(desk_record),
        prompts.knob_menu(config.desk.knobs),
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
    knob_proposals: list[tuple[str, str, dict[str, Any]]] = []
    for name in sorted(replies, key=lambda n: labels[n]):
        reply = replies[name]
        if not reply.text:
            continue
        accepted = 0
        for raw in extract_proposals(reply.text):
            if isinstance(raw, dict) and "knobs" in raw:
                if desk is None:
                    continue
                if any(lab == labels[name] for lab, _, _ in knob_proposals):
                    rejected.append({"label": labels[name], "reason": "more than one rule change"})
                    continue
                try:
                    knobs = validate_knobs(raw["knobs"], config.desk)
                    apply_knobs(desk[0].base, knobs)
                except KnobError as exc:
                    rejected.append({"label": labels[name], "reason": f"rule change: {exc}"})
                    continue
                why = str(raw.get("why", ""))[:200]
                knob_proposals.append((labels[name], why, knobs))
                continue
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
            validation = evaluate(idea, universe, after=dev_end, end=validation_end)
            trial = ledger.add_trial(
                idea.key,
                idea.as_dict(),
                name,
                day,
                dev_end.isoformat(),
                dev,
                baseline["expectancy_r"],
            )
            trial["validation"] = validation
            trial["validation_edge_vs_baseline_r"] = _edge(validation, baseline_validation)
            trial["data_from"] = universe.first_date().isoformat()
            trial["data"] = universe.signature()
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
                    "validation": validation,
                    "validation_edge_vs_baseline_r": trial["validation_edge_vs_baseline_r"],
                    "key": idea.key,
                }
            )

    # Replay the members' rule changes over every desk window.
    if desk is not None and desk_record is not None and knob_proposals:
        existing = [json.dumps(v["knobs"], sort_keys=True) for v in desk_record["variants"]]
        fresh: list[tuple[str, str, dict[str, Any]]] = []
        for label, why, knobs in knob_proposals:
            fingerprint = json.dumps(knobs, sort_keys=True)
            if fingerprint in existing:
                rejected.append({"label": label, "reason": "rule change already in today's table"})
                continue
            existing.append(fingerprint)
            fresh.append(
                (f"K{len(fresh) + 1}", f"member {label}: {why or 'no reason given'}", knobs)
            )
        current = desk_record["variants"][0]
        for entry in desk[0].replay_variants(fresh, current["results"]):
            entry["auto_applicable"] = auto_applicable(entry, current, config.desk)
            desk_record["variants"].append(entry)
        desk_record["facts"] = desk_facts(desk_record)

    # Round 2: review and vote (only members who proposed something usable today or before).
    valid_ids = {i["id"] for i in new_ideas}
    reviewers = [m for m in seated if replies.get(m.name) and replies[m.name].text]
    reviews: dict[str, Reply] = {}
    votes: dict[str, list[str]] = {}
    apply_votes: dict[str, str] = {}
    variant_ids = {v["id"] for v in desk_record["variants"]} if desk_record else set()
    if (new_ideas or desk_record) and reviewers:
        review_prompts = {
            m.name: prompts.review_prompt(
                config,
                labels[m.name],
                baseline,
                new_ideas,
                paper,
                ledger.tests_counted,
                prompts.desk_digest(desk_record),
            )
            for m in reviewers
        }
        reviews = _ask(reviewers, review_prompts)
        for name, reply in reviews.items():
            if reply.text:
                votes[labels[name]] = parse_votes(
                    reply.text, valid_ids, config.max_votes_per_member
                )
                choice = parse_apply(reply.text, variant_ids)
                if choice:
                    apply_votes[labels[name]] = choice
    gate = run_gate(
        ledger,
        [i["id"] for i in new_ideas] + retested,
        universe,
        config,
        last,
        baseline,
        baseline_validation,
    )

    desk_notes: dict[str, str] = {}
    for name in sorted(replies, key=lambda n: labels[n]):
        review = reviews.get(name)
        note = parse_desk_note(review.text) if review and review.text else None
        first = replies[name]
        note = note or (parse_desk_note(first.text) if first.text else None)
        if note:
            desk_notes[labels[name]] = note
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
        "data_first_candle": universe.first_date().isoformat(),
        "data": universe.signature(),
        "retested": retested,
        "dev_end": dev_end.isoformat(),
        "validation_end": validation_end.isoformat(),
        "final_test_start": config.periods.final_test_start.isoformat(),
        "regime_now": _regime_now(universe),
        "baseline_dev": baseline,
        "baseline_validation": baseline_validation,
        "gate": gate,
        "desk": desk_record,
        "desk_notes": desk_notes,
        "apply_votes": apply_votes,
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
        "tests_counted": ledger.tests_counted,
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


def desk_section(record: Mapping[str, Any]) -> list[str]:
    desk = record.get("desk")
    lines = ["## Desk review of the paper account", ""]
    if not desk:
        return lines + ["_Unavailable today._", ""]
    lines += ["**Judge's message:** _awaiting the judge._", ""]
    lines += [
        "Computed by the code (BACKTEST replays of the paper rules, one-year windows, newest first):",
        "",
    ]
    lines += [f"- {fact}" for fact in desk.get("facts", [])]
    lines += [
        "",
        "| Id | Change | "
        + " | ".join(f"{w['from'][:7]}→{w['to'][:7]}" for w in desk["windows"])
        + " | Won | Avg | Avg worst fall | Your rules |",
    ]
    lines += ["|---|---|" + "---:|" * len(desk["windows"]) + "---:|---:|---:|---|"]
    for v in desk["variants"]:
        cells = " | ".join(f"{r['return_pct']:+.1f}%" for r in v["results"])
        comp = v["vs_current"]
        rules = "breaks: " + "; ".join(v["conflicts"]) if v["conflicts"] else "inside"
        lines.append(
            f"| {v['id']} | {v['name']} | {cells} | {comp['windows_won']}/{comp['windows']} | "
            f"{comp['avg_return_pct']:+.1f}% | {comp['avg_drawdown_pct']:.1f}% | {rules} |"
        )
    lines.append("")
    lines.append(
        "Nifty 50 per window: "
        + ", ".join(f"{_fmt(w['benchmark_return_pct'], '%')}" for w in desk["windows"])
        + ". A change the judge may apply by itself must stay inside your rules, win most windows and not deepen the average worst fall; anything else needs your OK."
    )
    lines.append("")
    notes = record.get("desk_notes") or {}
    if notes:
        lines += ["Members' desk notes (OPINION):", ""]
        lines += [f"- **{label}:** {note}" for label, note in sorted(notes.items())]
        lines.append("")
    votes = record.get("apply_votes") or {}
    if votes:
        lines += [
            "Members would apply: " + ", ".join(f"{k} → {v}" for k, v in sorted(votes.items())),
            "",
        ]
    return lines


def gate_section(record: Mapping[str, Any]) -> list[str]:
    gate = record.get("gate") or []
    lines = ["## Risk desk approval gate", ""]
    retested = record.get("retested") or []
    if retested:
        lines += [
            f"Tested again on the data stored now ({record.get('data')}): "
            f"{len(retested)} earlier idea(s). Each re-test counts toward the approval bar "
            f"({record.get('tests_counted')} tests counted: ideas tried plus re-tests).",
            "",
        ]
    if not gate:
        return lines + ["No idea reached the gate today.", ""]
    first = next((g for g in gate if g.get("z") is not None), None)
    if first:
        lines += [
            f"Ideas tried so far: {first['trials']}. Edge bar: development + validation average R "
            f"minus {first['z']:.2f} standard errors must be above zero (the multiplier rises with "
            "every idea tried). Final-test results below were never shown to the models.",
            "",
        ]
    for g in gate:
        text = f"- **{g['id']}** `{g['key']}`: **{g['result']}**"
        if g.get("trades") is not None:
            text += f" ({g['trades']} trades, average {_fmt(g.get('mean_r'), 'R')}, lower bound {_fmt(g.get('lower_bound_r'), 'R')})"
        if g.get("failed"):
            text += ". Failed: " + "; ".join(g["failed"])
        if g.get("final"):
            text += f". Final test: {g['final']['reason']}"
        if g.get("reason"):
            text += f". {g['reason']}"
        lines.append(text + ".")
    lines.append("")
    return lines


def render_report(record: Mapping[str, Any]) -> str:
    base = record["baseline_dev"]
    lines = [
        f"# Strategy lab, {record['day']} (India)",
        "",
        "Research only. **BACKTEST** = development period up to "
        f"{record['dev_end']}; validation up to {record.get('validation_end', 'n/a')}; the final test "
        f"period from {record.get('final_test_start', 'n/a')} is never shown to the models. "
        "**PAPER** = simulated forward from the date an idea was frozen. Today's list of large "
        "companies flatters past results (survivorship bias). Nothing here is advice or a trade.",
        "",
        f"Latest candle: {record['data_last_candle']} · Nifty 50 regime: {record['regime_now']} · "
        f"ideas tried in total: {record['trials_total']} · members: {', '.join(record['members'])}",
        "",
        *desk_section(record),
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
            "| Id | By | Idea | Trades | Expectancy | vs current | PF | Top-3 share | Validation | vs current (validation) | Votes |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for idea in record["new_ideas"]:
            dev = idea["dev"]
            lines.append(
                f"| {idea['id']} | {idea['label']} | `{idea['key']}` | {dev['trades']} | "
                f"{_fmt(dev['expectancy_r'], 'R')} | {_fmt(idea['edge_vs_baseline_r'], 'R')} | "
                f"{_fmt(dev['profit_factor'])} | {_fmt(dev['top3_profit_share'])} | "
                f"{_fmt((idea.get('validation') or {}).get('expectancy_r'), 'R')} ({(idea.get('validation') or {}).get('trades', 0)}) | "
                f"{_fmt(idea.get('validation_edge_vs_baseline_r'), 'R')} | "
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
    lines += gate_section(record)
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
    if verdict.get("promote"):
        raise LedgerError(
            "approvals are made by the risk desk's gate, not the judge; use 'retire' to stop one"
        )
    desk = record.get("desk") or {}
    variants = {v["id"]: v for v in desk.get("variants", [])}
    for field_name in ("apply", "recommend"):
        chosen = verdict.get(field_name)
        if chosen and chosen not in variants:
            raise LedgerError(f"{field_name}: no variant {chosen} on {day}")
    applied_text = "none"
    if verdict.get("revert"):
        previous = ledger.rules.get("applied")
        ledger.rules["applied"] = None
        ledger.rules.setdefault("history", []).append(
            {"day": day, "action": "reverted", "previous": previous}
        )
        applied_text = "previous change reverted"
    chosen = verdict.get("apply")
    if chosen:
        entry = variants[chosen]
        if not entry.get("auto_applicable"):
            raise LedgerError(
                f"{chosen} cannot be applied by the judge: it must stay inside your rules, win at least "
                "the configured number of windows and not deepen the average worst fall"
            )
        applied = {
            "day": day,
            "variant": chosen,
            "name": entry["name"],
            "knobs": entry["knobs"],
            "results": entry["results"],
            "vs_current": entry["vs_current"],
        }
        ledger.rules["applied"] = applied
        ledger.rules.setdefault("history", []).append({"action": "applied", **applied})
        applied_text = f"{chosen} ({entry['name']})"
    message = str(verdict.get("message", "")).strip()
    if desk and not message:
        raise LedgerError(
            "the verdict needs a 'message' for the account owner when there is a desk review"
        )
    recommend = verdict.get("recommend")
    if message:
        ledger.message = {
            "day": day,
            "text": message,
            "recommend": variants[recommend] if recommend else None,
            "applied": ledger.rules.get("applied"),
        }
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
    if message:
        extra = f"Rule change applied to the paper account: {applied_text}."
        if recommend:
            extra += f" Recommended, needs your OK: {recommend} ({variants[recommend]['name']})."
        report = report.replace("_awaiting the judge._", f"{message}\n\n{extra}")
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
