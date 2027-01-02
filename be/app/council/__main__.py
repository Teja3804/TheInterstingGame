"""Command line for the review council.

    python -m app.council models
    python -m app.council start "question" [--context FILE ...] [--no-claude] [--no-codex]
    python -m app.council submit RUN --file ANSWER.md            (the Claude member's answer)
    python -m app.council debate RUN [--allow-missing]
    python -m app.council retry RUN                              (busy members try again)
    python -m app.council show RUN [--reveal]
    python -m app.council verdict RUN --file VERDICT.json
    python -m app.council scorecard

RUN may be "latest". Answers are opinions, never data; nothing here places trades.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path

from app.council.clients import (
    CodexParticipant,
    OpenRouterAccount,
    OpenRouterParticipant,
    Participant,
    load_api_key,
)
from app.council.config import CouncilConfig, load_council_config
from app.council.protocol import plan_free_seats
from app.council.runs import (
    CLAUDE,
    CouncilError,
    Run,
    load_run,
    pending_members,
    read_context,
    rebuild_external,
    record_verdict,
    replace_failed_member,
    retry_failed,
    round_consensus,
    run_debate_round,
    start_run,
    submit_answer,
    transcript,
)

OPENROUTER_PREFIX = "openrouter/"
CODEX_PREFIX = "codex/"


def _factory(config: CouncilConfig, key: str | None) -> Callable[[str], Participant | None]:
    def build(name: str) -> Participant | None:
        if name.startswith(OPENROUTER_PREFIX):
            if key is None:
                return None
            return OpenRouterParticipant(
                name.removeprefix(OPENROUTER_PREFIX), config.openrouter, key
            )
        if name.startswith(CODEX_PREFIX):
            return CodexParticipant(config.codex)
        return None

    return build


def _print_round_summary(run: Run) -> None:
    current = run.rounds[-1]
    print(f"Run {run.run_id}, round {current['number']} ({current['kind']}):")
    for name, answer in sorted(current["answers"].items(), key=lambda item: run.labels[item[0]]):
        label = run.labels[name]
        if answer.get("text"):
            state = (
                f"answered in {answer['seconds']}s, consensus: {answer.get('consensus') or 'n/a'}"
            )
        else:
            state = str(answer.get("error"))
        print(f"  member {label}: {state}")
    waiting = pending_members(run)
    if CLAUDE in waiting:
        prompt = run.path / f"round-{current['number']}" / "prompt-claude.md"
        print(f"Claude member's prompt: {prompt}")
    if round_consensus(run):
        print("All answering members report consensus.")


def cmd_models(config: CouncilConfig) -> int:
    key = load_api_key(config.openrouter)
    if key is None:
        print(
            f"No OpenRouter key: set {config.openrouter.api_key_env} "
            f"or write it to {config.openrouter.key_file}"
        )
        return 1
    account = OpenRouterAccount(config.openrouter, key)
    free = account.free_models()
    remaining = account.free_requests_remaining()
    print(f"Free OpenRouter models offered now: {len(free)}")
    for model in free:
        mark = " (benched)" if model in config.openrouter.benched else ""
        mark += " (preferred)" if model in config.openrouter.preferred_models else ""
        print(f"  {model}{mark}")
    print(f"Free requests left today: {remaining if remaining is not None else 'unknown'}")
    return 0


def cmd_start(config: CouncilConfig, args: argparse.Namespace) -> int:
    context = read_context(args.context or [], config)
    external: list[Participant] = []
    notes: list[str] = []
    rounds = 1 + config.max_debate_rounds
    if config.openrouter.enabled and config.openrouter.seats > 0:
        key = load_api_key(config.openrouter)
        if key is None:
            notes.append("OpenRouter: no key found, free models skipped")
        else:
            account = OpenRouterAccount(config.openrouter, key)
            plan = plan_free_seats(
                config.openrouter.preferred_models,
                config.openrouter.benched,
                account.free_models(),
                args.seats if args.seats is not None else config.openrouter.seats,
                account.free_requests_remaining(),
                config.openrouter.daily_reserve,
                rounds,
            )
            notes += plan.notes
            external += [OpenRouterParticipant(m, config.openrouter, key) for m in plan.models]
    if config.codex.enabled and not args.no_codex:
        external.append(CodexParticipant(config.codex))
    include_claude = config.claude.enabled and not args.no_claude
    for note in notes:
        print(f"note: {note}")
    print(f"Asking {len(external)} model(s) for blind answers; this can take a few minutes...")
    run = start_run(config, args.question, context, external, include_claude, notes)
    _print_round_summary(run)
    return 0


def cmd_debate(config: CouncilConfig, args: argparse.Namespace) -> int:
    run = load_run(config, args.run)
    external = rebuild_external(run, _factory(config, load_api_key(config.openrouter)))
    print("Running a debate round; this can take a few minutes...")
    run_debate_round(config, run, external, allow_missing=args.allow_missing)
    _print_round_summary(run)
    return 0


def cmd_retry(config: CouncilConfig, args: argparse.Namespace) -> int:
    run = load_run(config, args.run)
    external = rebuild_external(run, _factory(config, load_api_key(config.openrouter)))
    print("Retrying members whose answer failed this round...")
    retry_failed(run, external, args.labels or [])
    if len(run.rounds) == 1 and args.swap:
        _swap_busy_free_models(config, run)
    _print_round_summary(run)
    return 0


def _swap_busy_free_models(config: CouncilConfig, run: Run) -> None:
    """Blind round: give seats of free models that still failed to backup free models."""
    key = load_api_key(config.openrouter)
    if key is None:
        return
    answers = run.rounds[0]["answers"]
    failed = [
        n for n, a in answers.items() if n.startswith(OPENROUTER_PREFIX) and not a.get("text")
    ]
    if not failed:
        return
    live = set(OpenRouterAccount(config.openrouter, key).free_models())
    backups = [
        m
        for m in config.openrouter.preferred_models
        if m in live
        and m not in config.openrouter.benched
        and OPENROUTER_PREFIX + m not in run.labels
    ]
    for old in failed:
        while backups:
            model = backups.pop(0)
            print(f"  seat of {old} -> trying {model}")
            if replace_failed_member(
                run, old, OpenRouterParticipant(model, config.openrouter, key)
            ):
                break
            old = OPENROUTER_PREFIX + model


def cmd_submit(config: CouncilConfig, args: argparse.Namespace) -> int:
    run = load_run(config, args.run)
    submit_answer(run, args.participant, Path(args.file).read_text(encoding="utf-8"))
    _print_round_summary(run)
    return 0


def cmd_show(config: CouncilConfig, args: argparse.Namespace) -> int:
    run = load_run(config, args.run)
    text = transcript(run, reveal=args.reveal)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"Wrote {args.out}")
    else:
        print(text)
    return 0


def cmd_verdict(config: CouncilConfig, args: argparse.Namespace) -> int:
    run = load_run(config, args.run)
    verdict = json.loads(Path(args.file).read_text(encoding="utf-8"))
    card = record_verdict(config, run, verdict)
    print(f"Verdict saved; full transcript with identities: {run.path / 'transcript.md'}")
    print(json.dumps(card, indent=2))
    return 0


def cmd_scorecard(config: CouncilConfig) -> int:
    path = config.runs_path() / "scorecard.json"
    print(path.read_text(encoding="utf-8") if path.is_file() else "No verdicts yet.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.council", description=__doc__.split("\n\n")[0]
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("models", help="free models offered now and requests left today")
    start = sub.add_parser("start", help="ask the question; blind round")
    start.add_argument("question")
    start.add_argument(
        "--context", nargs="*", help="files to give every member (private files are refused)"
    )
    start.add_argument("--no-claude", action="store_true")
    start.add_argument("--no-codex", action="store_true")
    start.add_argument("--seats", type=int, help="number of free models (default from config)")
    submit = sub.add_parser("submit", help="add an answer for a file-based member")
    submit.add_argument("run")
    submit.add_argument("--file", required=True)
    submit.add_argument("--participant", default=CLAUDE)
    debate = sub.add_parser("debate", help="next debate round")
    debate.add_argument("run")
    debate.add_argument("--allow-missing", action="store_true")
    retry = sub.add_parser("retry", help="ask members whose answer failed this round again")
    retry.add_argument("run")
    retry.add_argument("--labels", nargs="*", help="also re-ask these members (e.g. cut off)")
    retry.add_argument(
        "--swap", action="store_true", help="blind round: give busy free seats to backup models"
    )
    show = sub.add_parser("show", help="transcript (anonymous unless --reveal)")
    show.add_argument("run")
    show.add_argument("--reveal", action="store_true")
    show.add_argument("--out")
    verdict = sub.add_parser("verdict", help="record the judge's verdict and ratings")
    verdict.add_argument("run")
    verdict.add_argument("--file", required=True)
    sub.add_parser("scorecard", help="running ratings per model")
    args = parser.parse_args(argv)
    config = load_council_config()
    try:
        if args.command == "models":
            return cmd_models(config)
        if args.command == "start":
            return cmd_start(config, args)
        if args.command == "submit":
            return cmd_submit(config, args)
        if args.command == "debate":
            return cmd_debate(config, args)
        if args.command == "retry":
            return cmd_retry(config, args)
        if args.command == "show":
            return cmd_show(config, args)
        if args.command == "verdict":
            return cmd_verdict(config, args)
        return cmd_scorecard(config)
    except CouncilError as exc:
        print(f"council: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
