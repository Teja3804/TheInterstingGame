"""Council runs on disk: start, collect answers, debate, transcript, verdict and scorecard.

A run lives in <runs_dir>/<run_id>/ (gitignored). run.json is the record; prompts and
answers are also written as Markdown so they can be read and audited.
"""

from __future__ import annotations

import json
import random
import re
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.config import REPO_ROOT
from app.council.clients import Participant, Reply
from app.council.config import CouncilConfig
from app.council.protocol import (
    PeerAnswer,
    Rating,
    assign_labels,
    blind_prompt,
    consensus_reached,
    debate_prompt,
    find_secrets,
    format_context,
    is_blocked_path,
    parse_consensus,
    update_scorecard,
)

CLAUDE = "claude"
PENDING = "pending"


class CouncilError(RuntimeError):
    """A problem the person running the council has to fix (bad input, missing answer)."""


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _slug(text: str) -> str:
    words = re.findall(r"[a-z0-9]+", text.lower())[:6]
    return "-".join(words) or "question"


def read_context(paths: Sequence[str], config: CouncilConfig) -> dict[str, str]:
    """Read context files after refusing private paths, secrets and oversized input."""
    blocks: dict[str, str] = {}
    for raw in paths:
        path = Path(raw).expanduser()
        resolved = path if path.is_absolute() else (Path.cwd() / path)
        try:
            shown = resolved.resolve().relative_to(REPO_ROOT).as_posix()
        except ValueError:
            shown = resolved.name
        if is_blocked_path(resolved.as_posix(), config.blocked_context_globs):
            raise CouncilError(f"{shown}: private or secret file, never sent to the council")
        if not resolved.is_file():
            raise CouncilError(f"{shown}: not a file")
        text = resolved.read_text(encoding="utf-8", errors="replace")
        found = find_secrets(text)
        if found:
            raise CouncilError(
                f"{shown}: looks like it contains a secret ({', '.join(found)}); not sent"
            )
        blocks[shown] = text
    total = sum(len(text) for text in blocks.values())
    if total > config.max_context_chars:
        raise CouncilError(
            f"context is {total} characters; the limit is {config.max_context_chars}"
        )
    return blocks


@dataclass
class Run:
    path: Path
    data: dict[str, Any]

    @property
    def run_id(self) -> str:
        return str(self.data["id"])

    @property
    def labels(self) -> dict[str, str]:
        return dict(self.data["labels"])

    @property
    def rounds(self) -> list[dict[str, Any]]:
        return list(self.data["rounds"])

    def save(self) -> None:
        (self.path / "run.json").write_text(json.dumps(self.data, indent=2), encoding="utf-8")


def load_run(config: CouncilConfig, run_id: str) -> Run:
    base = config.runs_path()
    if run_id == "latest":
        candidates = sorted(p for p in base.glob("*/run.json"))
        if not candidates:
            raise CouncilError("no council runs yet")
        path = candidates[-1].parent
    else:
        path = base / run_id
    record = path / "run.json"
    if not record.is_file():
        raise CouncilError(f"no run called {run_id}")
    return Run(path, json.loads(record.read_text(encoding="utf-8")))


def _ask_all(participants: Sequence[Participant], prompts: Mapping[str, str]) -> dict[str, Reply]:
    if not participants:
        return {}
    with ThreadPoolExecutor(max_workers=len(participants)) as pool:
        futures = {p.name: pool.submit(p.ask, prompts[p.name]) for p in participants}
        return {name: future.result() for name, future in futures.items()}


def _record(reply: Reply) -> dict[str, Any]:
    return {
        "text": reply.text,
        "error": reply.error,
        "seconds": round(reply.seconds, 1),
        "consensus": parse_consensus(reply.text) if reply.text else None,
        "at": _now(),
    }


def _write_round_files(
    run: Run, number: int, prompts: Mapping[str, str], answers: Mapping[str, dict[str, Any]]
) -> None:
    folder = run.path / f"round-{number}"
    folder.mkdir(exist_ok=True)
    for name, prompt in prompts.items():
        label = run.labels[name]
        target = "claude" if name == CLAUDE else label
        (folder / f"prompt-{target}.md").write_text(prompt, encoding="utf-8")
    for name, answer in answers.items():
        if answer.get("text"):
            (folder / f"answer-{run.labels[name]}.md").write_text(answer["text"], encoding="utf-8")


def start_run(
    config: CouncilConfig,
    question: str,
    context: Mapping[str, str],
    external: Sequence[Participant],
    include_claude: bool,
    seat_notes: Sequence[str] = (),
    rng: random.Random | None = None,
) -> Run:
    if not question.strip():
        raise CouncilError("the question is empty")
    secrets = find_secrets(question)
    if secrets:
        raise CouncilError(f"the question looks like it contains a secret ({', '.join(secrets)})")
    names = [p.name for p in external] + ([CLAUDE] if include_claude else [])
    if len(names) < 2:
        raise CouncilError("a council needs at least two members; check keys, sign-in and config")
    created = _now()
    run_id = f"{created[:16].replace(':', '').replace('-', '')}-{_slug(question)}"
    path = config.runs_path() / run_id
    path.mkdir(parents=True, exist_ok=False)
    labels = (
        assign_labels(names, rng or random.Random()) if config.anonymize else {n: n for n in names}
    )
    context_text = format_context(context)
    (path / "context.md").write_text(context_text, encoding="utf-8")
    run = Run(
        path,
        {
            "id": run_id,
            "created_at": created,
            "question": question.strip(),
            "context_files": list(context),
            "labels": labels,
            "seat_notes": list(seat_notes),
            "rounds": [],
            "verdict": None,
        },
    )
    prompt = blind_prompt(question, context_text)
    prompts = dict.fromkeys(names, prompt)
    replies = _ask_all(external, prompts)
    answers: dict[str, dict[str, Any]] = {name: _record(reply) for name, reply in replies.items()}
    if include_claude:
        answers[CLAUDE] = {
            "text": None,
            "error": PENDING,
            "seconds": 0,
            "consensus": None,
            "at": None,
        }
    run.data["rounds"].append(
        {"number": 1, "kind": "blind", "started_at": created, "answers": answers}
    )
    _write_round_files(run, 1, prompts, answers)
    run.save()
    return run


def submit_answer(run: Run, participant: str, text: str) -> None:
    if participant not in run.labels:
        raise CouncilError(f"{participant} is not a member of this council")
    if not text.strip():
        raise CouncilError("the answer is empty")
    current = run.data["rounds"][-1]
    answer = current["answers"].get(participant)
    if answer is None or answer.get("error") != PENDING:
        raise CouncilError(f"no answer from {participant} is pending in round {current['number']}")
    current["answers"][participant] = _record(Reply(text.strip(), None, 0.0))
    _write_round_files(run, current["number"], {}, {participant: current["answers"][participant]})
    run.save()


def pending_members(run: Run) -> list[str]:
    current = run.data["rounds"][-1]
    return [name for name, answer in current["answers"].items() if answer.get("error") == PENDING]


def round_consensus(run: Run, number: int | None = None) -> bool:
    chosen = run.data["rounds"][-1] if number is None else run.data["rounds"][number - 1]
    if chosen["kind"] == "blind":
        return False
    if any(a.get("error") == PENDING for a in chosen["answers"].values()):
        return False
    answered = [a for a in chosen["answers"].values() if a.get("text")]
    return len(answered) >= 2 and consensus_reached(a["consensus"] for a in answered)


def run_debate_round(
    config: CouncilConfig,
    run: Run,
    external: Sequence[Participant],
    allow_missing: bool = False,
) -> dict[str, Any]:
    debates_done = len(run.data["rounds"]) - 1
    if debates_done >= config.max_debate_rounds:
        raise CouncilError(
            f"already ran {debates_done} debate round(s); the limit is {config.max_debate_rounds}"
        )
    waiting = pending_members(run)
    if waiting and not allow_missing:
        raise CouncilError(
            f"still waiting for: {', '.join(waiting)} (submit, or pass --allow-missing)"
        )
    if round_consensus(run):
        raise CouncilError("the members already reached consensus; go to the verdict")
    previous = run.data["rounds"][-1]["answers"]
    number = len(run.data["rounds"]) + 1
    context_text = (run.path / "context.md").read_text(encoding="utf-8")
    labels = run.labels
    members = [name for name in labels if name in previous]
    prompts: dict[str, str] = {}
    for name in members:
        peers = [
            PeerAnswer(labels[other], previous[other]["text"])
            for other in sorted(members, key=lambda n: labels[n])
            if other != name and previous[other].get("text")
        ]
        prompts[name] = debate_prompt(
            run.data["question"],
            context_text,
            labels[name],
            previous[name].get("text"),
            peers,
            number,
        )
    active = [p for p in external if p.name in prompts]
    replies = _ask_all(active, prompts)
    answers: dict[str, dict[str, Any]] = {name: _record(reply) for name, reply in replies.items()}
    if CLAUDE in prompts:
        answers[CLAUDE] = {
            "text": None,
            "error": PENDING,
            "seconds": 0,
            "consensus": None,
            "at": None,
        }
    new_round = {"number": number, "kind": "debate", "started_at": _now(), "answers": answers}
    run.data["rounds"].append(new_round)
    _write_round_files(run, number, prompts, answers)
    run.save()
    return new_round


def retry_failed(
    run: Run, external: Sequence[Participant], also_labels: Sequence[str] = ()
) -> list[str]:
    """Ask members whose answer failed this round again, with the same saved prompt.

    `also_labels` re-asks members the judge found unusable (for example cut off mid-answer).
    """
    current = run.data["rounds"][-1]
    folder = run.path / f"round-{current['number']}"
    forced = {name for name, label in run.labels.items() if label in also_labels}
    failed = {
        name
        for name, answer in current["answers"].items()
        if answer.get("error") != PENDING and (not answer.get("text") or name in forced)
    }
    targets = [p for p in external if p.name in failed]
    if not targets:
        raise CouncilError("no failed answers to retry in this round")
    prompts = {
        p.name: (folder / f"prompt-{run.labels[p.name]}.md").read_text(encoding="utf-8")
        for p in targets
    }
    replies = _ask_all(targets, prompts)
    for name, reply in replies.items():
        current["answers"][name] = _record(reply)
    _write_round_files(run, current["number"], {}, {n: current["answers"][n] for n in replies})
    run.save()
    return [name for name, reply in replies.items() if reply.text]


def replace_failed_member(run: Run, old: str, new: Participant) -> bool:
    """Blind round only: give a failed member's seat (and letter) to a backup model.

    Safe because nobody has seen any blind answer yet. Returns True if the backup answered.
    """
    if len(run.data["rounds"]) != 1:
        raise CouncilError("members can only be replaced in the blind round")
    current = run.data["rounds"][0]
    answer = current["answers"].get(old)
    if answer is None or answer.get("text") or answer.get("error") == PENDING:
        raise CouncilError(f"{old} has not failed in the blind round")
    if new.name in run.labels:
        raise CouncilError(f"{new.name} is already a member")
    label = run.data["labels"].pop(old)
    prompt = (run.path / "round-1" / f"prompt-{label}.md").read_text(encoding="utf-8")
    reply = new.ask(prompt)
    run.data["labels"][new.name] = label
    del current["answers"][old]
    current["answers"][new.name] = _record(reply)
    run.data["seat_notes"].append(f"{old} failed ({answer.get('error')}); seat given to {new.name}")
    _write_round_files(run, 1, {}, {new.name: current["answers"][new.name]})
    run.save()
    return bool(reply.text)


def transcript(run: Run, reveal: bool = False) -> str:
    labels = run.labels
    by_label = sorted(labels.items(), key=lambda item: item[1])
    lines = [
        f"# Council {run.run_id}",
        "",
        "Every answer below is a model's OPINION, not data. Numbers stated by a member are",
        "unverified until checked against the project's own data or code.",
        "",
        "## Question",
        "",
        run.data["question"],
        "",
    ]
    if run.data["context_files"]:
        lines += ["Context files: " + ", ".join(run.data["context_files"]), ""]
    if reveal:
        lines += ["## Members", ""] + [f"- **{label}**: {name}" for name, label in by_label] + [""]
    else:
        lines += [
            f"Members: {', '.join(label for _, label in by_label)} "
            "(identities hidden until the verdict)",
            "",
        ]
    for rnd in run.data["rounds"]:
        lines += [f"## Round {rnd['number']} ({rnd['kind']})", ""]
        for name, label in by_label:
            answer = rnd["answers"].get(name)
            if answer is None:
                continue
            title = f"### Member {label}" + (f" ({name})" if reveal else "")
            if answer.get("text"):
                lines += [title, "", answer["text"], ""]
            else:
                lines += [title, "", f"_No answer: {answer.get('error')}_", ""]
        if rnd["kind"] == "debate":
            lines += [
                f"_Consensus this round: {'yes' if round_consensus(run, rnd['number']) else 'no'}_",
                "",
            ]
    if run.data.get("verdict"):
        lines += ["## Judge's verdict", "", run.data["verdict"]["text"], ""]
    return "\n".join(lines)


def record_verdict(
    config: CouncilConfig, run: Run, verdict: Mapping[str, Any]
) -> dict[str, dict[str, float]]:
    """Store the judge's verdict and add its per-member ratings to the scorecard."""
    text = str(verdict.get("verdict", "")).strip()
    if not text:
        raise CouncilError("the verdict text is empty")
    by_label = {label: name for name, label in run.labels.items()}
    ratings: dict[str, Rating] = {}
    for label, raw in dict(verdict.get("ratings", {})).items():
        if label not in by_label:
            raise CouncilError(f"no member labelled {label}")
        ratings[by_label[label]] = Rating(
            score=int(raw["score"]),
            fabrications=int(raw.get("fabrications", 0)),
            caught_errors=int(raw.get("caught_errors", 0)),
            note=str(raw.get("note", "")),
        )
    card_path = config.runs_path() / "scorecard.json"
    card: dict[str, dict[str, float]] = (
        json.loads(card_path.read_text(encoding="utf-8")) if card_path.is_file() else {}
    )
    if run.data.get("verdict"):
        raise CouncilError("this run already has a verdict")
    card = update_scorecard(card, ratings)
    card_path.write_text(json.dumps(card, indent=2), encoding="utf-8")
    run.data["verdict"] = {
        "text": text,
        "at": _now(),
        "ratings": {name: vars(rating) for name, rating in ratings.items()},
    }
    run.save()
    (run.path / "transcript.md").write_text(transcript(run, reveal=True), encoding="utf-8")
    return card


ParticipantFactory = Callable[[str], Participant | None]


def rebuild_external(run: Run, factory: ParticipantFactory) -> list[Participant]:
    """Recreate the non-Claude members of a stored run."""
    members: list[Participant] = []
    for name in run.labels:
        if name == CLAUDE:
            continue
        participant = factory(name)
        if participant is not None:
            members.append(participant)
    return members
