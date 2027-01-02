"""Daily strategy lab for the Indian watchlist.

    python -m app.lab daily  --state DIR            free models propose, code backtests, review
    python -m app.lab verify --state DIR --day D    re-run that day's backtests (for the judge)
    python -m app.lab judge  --state DIR --day D --file VERDICT.json
    python -m app.lab status --state DIR
    python -m app.lab export --state DIR --out DIR   files the paper account reads (lab-*.json)
    python -m app.lab due    --state DIR             "yes" when the newest candle has no lab day
    python -m app.lab retest --state DIR             earlier ideas tested again on the data
                                                     stored now, then the approval gate (no model)
    python -m app.lab sweep  --state DIR             code-generated ideas from every family through
                                                     the same backtests and gate (no model)
    python -m app.lab refine --state DIR             variations (exits, market filter, settings)
                                                     of the 8 best ideas so far (no model)

    python -m app.lab exits  --state DIR --nse DIR   the models argue about our exits (exit_lab)
    python -m app.lab exits-judge --state DIR --day D --file VERDICT.json

While config/futures.yaml is enabled, daily/verify/judge/status/export/due work on the long/short
futures plan (app.lab.futures_lab) with its own ledger in DIR/futures; the rest are off.

DIR is a checkout of the `research` branch. Results are BACKTEST or PAPER; nothing trades.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

from app.api.deps import get_futures, get_research
from app.config import FuturesConfig
from app.council.clients import OpenRouterAccount, OpenRouterParticipant, load_api_key
from app.council.config import OpenRouterSettings, load_council_config
from app.council.protocol import plan_free_seats
from app.db import get_session_factory, init_db
from app.lab import exit_lab, futures_lab
from app.lab.config import load_lab_config
from app.lab.daily import (
    DAYS_DIR,
    gate_section,
    record_judgement,
    retest_on_new_history,
    run_day,
    run_gate,
    verify_day,
)
from app.lab.data import load_desk, load_universe
from app.lab.evaluate import evaluate
from app.lab.ledger import Ledger, LedgerError
from app.lab.specs import BASELINE
from app.services.calendars import utc_now
from app.services.futures import panels_from
from app.services.world_page import DEBATE_FILE

README = """# Strategy lab results (research branch)

Written by the daily GitHub job `strategy-lab.yml` and judged by a Claude scheduled task.
Research only: **BACKTEST** results use the development period (the newest sessions are held
back), **PAPER** results are simulated forward from the date an idea was frozen. Nothing is
advice and nothing is traded. See docs/STRATEGY_LAB.md on the main branch.

- `ledger.json`: every idea ever tried, its results, paper ideas, member ratings, benched models
- `days/<date>/report.md`: that day's report and the judge's verdict
"""


Seats = tuple[
    OpenRouterAccount,
    list[OpenRouterParticipant],
    list[OpenRouterParticipant],
    list[str],
    int | None,
]


def _seat(router: OpenRouterSettings, key: str, ledger: Ledger, seats: int) -> Seats | None:
    """The day's free models and the backups for busy ones, within today's request allowance."""
    account = OpenRouterAccount(router, key)
    live = account.free_models()
    benched = list(router.benched) + ledger.benched
    plan = plan_free_seats(
        router.preferred_models,
        benched,
        live,
        seats,
        before := account.free_requests_remaining(),
        router.daily_reserve,
        rounds=2,
    )
    if len(plan.models) < 2:
        print(
            "Fewer than two free models available today: " + "; ".join(plan.notes), file=sys.stderr
        )
        return None
    members = [OpenRouterParticipant(m, router, key) for m in plan.models]
    spare = [
        m
        for m in router.preferred_models
        if m in live and m not in benched and m not in plan.models and m.endswith(":free")
    ]
    backups = [OpenRouterParticipant(m, router, key) for m in spare]
    return account, members, backups, list(plan.notes), before


def _futures_universe(cfg: FuturesConfig) -> tuple[futures_lab.Universe, dict[str, Any]]:
    """Price panels for the plan's stocks, and the current trial book's development result."""
    init_db()
    service = get_futures()
    assert service is not None
    feed = service.feed()
    if feed is None:
        raise SystemExit("the nightly ranking has not run yet: no contract sizes")
    with get_session_factory()() as db:
        research = get_research()
        market = research.add_research_symbols(db, research.build(db, utc_now())[cfg.market])
    uni = futures_lab.universe_from(cfg, panels_from(market), service.lots(), list(market.symbols))
    return uni, dict(feed["tests"]["development"])


def futures_command(cfg: FuturesConfig, args: argparse.Namespace, root: Path) -> int:
    """The same commands under the futures plan, with their own ledger in `futures/`."""
    state = root / futures_lab.FOLDER
    command = args.command
    if command == "export":
        count = futures_lab.export(state, args.out, args.repo)
        exit_lab.export(root / exit_lab.FOLDER, args.out, args.repo)
        talk = root / "world" / "debate.json"  # the models on other markets, for "WRT other"
        if talk.is_file():
            text = talk.read_text(encoding="utf-8")
            (args.out / DEBATE_FILE).write_text(text, encoding="utf-8")
        print(f"Exported {count} approved futures strategies.")
        return 0
    if command == "status":
        return cmd_status(state)
    if command == "judge":
        return cmd_judge(state, args.day, args.file)
    if command == "exits":
        return cmd_exits(cfg, root, args.nse, args.keep)
    if command == "exits-judge":
        verdict = json.loads(args.file.read_text(encoding="utf-8"))
        exit_lab.record_judgement(root / exit_lab.FOLDER, args.day, verdict)
        print(f"Exit verdict recorded for {args.day}.")
        return 0
    if command not in ("due", "daily", "verify"):
        print(f"{command} belongs to the share plan and is off while the futures plan is on.")
        return 0
    service = get_futures()
    if command == "due" and (service is None or service.feed() is None):
        print("no")  # the nightly ranking, which holds the contract sizes, has not run yet
        return 0
    uni, current = _futures_universe(cfg)
    if command == "verify":
        problems = futures_lab.verify_day(state, args.day, cfg, uni)
        print("Results moved:\n" + "\n".join(problems) if problems else "All results reproduce.")
        return 3 if problems else 0
    day = getattr(args, "day", None) or uni.last.isoformat()
    done = (state / DAYS_DIR / day / "day.json").exists()
    if command == "due":
        print("no" if done else "yes")
        return 0
    if done:
        print(f"The lab already ran for the {day} candle; nothing to do.")
        return 0
    lab, council = load_lab_config(), load_council_config()
    key = load_api_key(council.openrouter)
    if key is None:
        print(f"No OpenRouter key ({council.openrouter.api_key_env}); cannot run.", file=sys.stderr)
        return 1
    ledger = Ledger.load(state)
    if not ledger.days:  # models benched under the share plan stay benched
        ledger.benched = list(Ledger.load(root).benched)
        ledger.save(state)
    seated = _seat(council.openrouter, key, ledger, lab.seats)
    if seated is None:
        return 1
    account, members, backups, notes, before = seated
    print(f"Futures lab for the {day} candle with {len(members)} free models.")
    record = futures_lab.run_day(
        state,
        day,
        cfg,
        uni,
        current,
        members,
        backups,
        notes,
        lab.ideas_per_member,
        lab.max_votes_per_member,
    )
    used = sum(getattr(m, "requests", 0) for m in [*members, *backups])
    _record_usage(state, day, used, before, account.free_requests_remaining())
    print(
        f"{len(record['new_ideas'])} new idea(s) tested, "
        f"{sum(g['result'] == 'approved' for g in record['gate'])} approved; "
        f"{record['trials_total']} tried in total; {used} free requests used."
    )
    return 0


def cmd_exits(cfg: FuturesConfig, root: Path, nse: Path, keep: int) -> int:
    """The debate about exits, with every free request left today except `keep`."""
    state, service = root / exit_lab.FOLDER, get_futures()
    feed = service.feed() if service is not None else None
    if service is None or feed is None:
        print("The nightly ranking has not run yet; no exits to study.")
        return 0
    day = feed["day"]
    if day in exit_lab.load_ledger(state)["days"]:
        print(f"The exit debate already ran for the {day} candle; nothing to do.")
        return 0
    council = load_council_config()
    key = load_api_key(council.openrouter)
    if key is None:
        print(f"No OpenRouter key ({council.openrouter.api_key_env}); cannot run.", file=sys.stderr)
        return 1
    lab = cfg.exits.lab
    bench = exit_lab.load_bench(cfg, nse)
    study = feed["tests"].get("exits") or bench.study(exit_lab.exit_plan_now(cfg, state))
    router = council.openrouter.model_copy(update={"max_retries": 1})  # busy: asked next round
    account = OpenRouterAccount(router, key)
    skip = [
        *lab.skip_models,
        *router.benched,
        *Ledger.load(root / futures_lab.FOLDER).benched,
    ]
    names = exit_lab.seats(router.preferred_models, account.free_models(), skip, lab.seats)
    members = [OpenRouterParticipant(m, router, key) for m in names]
    spare = keep + lab.keep_requests

    def left() -> float:
        now = account.free_requests_remaining()  # busy answers do not always count
        used = sum(m.requests for m in members)
        return (50 - used if now is None else now) - spare

    if len(members) < 2 or left() < 4:
        print(f"Only {len(members)} free models or too few requests left; no exit debate today.")
        return 0
    print(f"Exit debate for the {day} candle with {len(members)} free models.", flush=True)
    init_db()
    with get_session_factory()() as db:
        verdict = service.payload(db, utc_now()).get("exit_verdict")
    record = exit_lab.run_day(state, day, cfg, bench.test, study, verdict, members, left)
    print(
        f"{len(record['tests'])} exit rules tested in {record['rounds']} rounds, "
        f"{record['requests']} free requests used; approved: {record['approved'] or 'none'}."
    )
    return 0


def cmd_daily(state: Path, day: str | None) -> int:
    lab, council = load_lab_config(), load_council_config()
    universe = load_universe(lab.market, wide=lab.use_research_symbols)
    day = day or universe.last_date().isoformat()
    if (state / DAYS_DIR / day / "day.json").exists():
        print(f"The lab already ran for the {day} candle; nothing to do.")
        return 0
    key = load_api_key(council.openrouter)
    if key is None:
        print(f"No OpenRouter key ({council.openrouter.api_key_env}); cannot run.", file=sys.stderr)
        return 1
    ledger = Ledger.load(state)
    seated = _seat(council.openrouter, key, ledger, lab.seats)
    if seated is None:
        return 1
    account, members, backups, notes, remaining_before = seated
    desk = None
    try:
        desk = load_desk(lab.desk)
        print("Desk review: " + " ".join(desk[1]["facts"][:1]))
    except Exception as exc:  # the idea search still runs; the report says the desk is unavailable
        print(f"Desk review unavailable: {type(exc).__name__}: {exc}", file=sys.stderr)
    print(f"Lab for the {day} candle with {len(members)} free models; this takes a few minutes.")
    record = run_day(state, day, lab, universe, members, backups, notes, desk=desk)
    used = sum(getattr(m, "requests", 0) for m in [*members, *backups])
    remaining_after = account.free_requests_remaining()
    _record_usage(state, day, used, remaining_before, remaining_after)
    print(f"Free OpenRouter requests: the lab used {used}; {remaining_after} left today.")
    print(
        f"{len(record['new_ideas'])} new idea(s) backtested, {len(record['rejected_proposals'])} "
        f"rejected, {len(record['paper'])} paper idea(s) updated; {record['trials_total']} tried in total."
    )
    return 0


def _record_usage(state: Path, day: str, used: int, before: int | None, after: int | None) -> None:
    """Adds the day's request count to its record and report."""
    folder = state / DAYS_DIR / day
    record_path = folder / "day.json"
    record = json.loads(record_path.read_text(encoding="utf-8"))
    record["requests"] = {"lab_used": used, "left_before": before, "left_after": after}
    record_path.write_text(json.dumps(record, indent=1), encoding="utf-8")
    report = folder / "report.md"
    text = report.read_text(encoding="utf-8")
    line = (
        f"Free OpenRouter requests: the lab used {used} today"
        + (f"; {after} of the day's allowance left afterwards" if after is not None else "")
        + ".\n\n## Judge's verdict"
    )
    report.write_text(text.replace("## Judge's verdict", line, 1), encoding="utf-8")


def cmd_verify(state: Path, day: str) -> int:
    lab = load_lab_config()
    problems = verify_day(state, day, load_universe(lab.market, wide=lab.use_research_symbols))
    if problems:
        print("Results moved on re-run:\n" + "\n".join(f"  {p}" for p in problems))
        return 3
    print(f"All {day} backtests reproduce on the current data.")
    return 0


def cmd_judge(state: Path, day: str, file: Path) -> int:
    lab = load_lab_config()
    verdict = json.loads(file.read_text(encoding="utf-8"))
    ledger = record_judgement(state, day, verdict, lab.max_paper_ideas)
    print(
        f"Verdict recorded for {day}. Paper ideas now: {[t['id'] for t in ledger.by_status('paper')]}"
    )
    return 0


def cmd_export(state: Path, out: Path, repo: str) -> int:
    """Writes what the paper account uses: promoted ideas, applied rule change, latest message."""
    ledger = Ledger.load(state)
    out.mkdir(parents=True, exist_ok=True)
    ideas = [
        {
            "id": t["id"],
            "key": t["key"],
            "idea": t["idea"],
            "frozen_at": t["frozen_at"],
            "approved_on": t.get("approved_on") or t["frozen_at"],
            "stage": t.get("stage", "probation"),
            "priority": t.get("priority"),
        }
        for t in ledger.by_status("paper")
    ]
    (out / "lab-ideas.json").write_text(json.dumps({"ideas": ideas}, indent=1), encoding="utf-8")
    (out / "lab-rules.json").write_text(
        json.dumps({"applied": ledger.rules.get("applied")}, indent=1), encoding="utf-8"
    )
    latest = ledger.days[-1] if ledger.days else None
    facts: list[str] = []
    if latest:
        day_file = state / DAYS_DIR / latest / "day.json"
        if day_file.is_file():
            facts = (json.loads(day_file.read_text(encoding="utf-8")).get("desk") or {}).get(
                "facts", []
            )
    desk = {
        "latest_day": latest,
        "message": ledger.message or None,
        "facts": facts,
        "ideas_tried": ledger.tests_counted,
        "paper_ideas": [i["id"] for i in ideas],
        "report_url": f"https://github.com/{repo}/blob/research/days/{latest}/report.md"
        if repo and latest
        else None,
    }
    (out / "lab-desk.json").write_text(json.dumps(desk, indent=1), encoding="utf-8")
    print(
        f"Exported {len(ideas)} paper idea(s), rule change: {'yes' if ledger.rules.get('applied') else 'none'}."
    )
    return 0


def cmd_due(state: Path) -> int:
    """Prints "yes" when the newest stored candle has no lab day yet, else "no"."""
    lab = load_lab_config()
    day = load_universe(lab.market).last_date().isoformat()
    print("no" if (state / DAYS_DIR / day / "day.json").exists() else "yes")
    return 0


RETESTS_DIR = "retests"


def cmd_retest(state: Path) -> int:
    """Earlier ideas tested on less data go through the gate again on the data stored now.
    Asks no model. Each re-test counts toward the approval bar."""
    lab = load_lab_config()
    universe = load_universe(lab.market, wide=lab.use_research_symbols)
    ledger = Ledger.load(state)
    dev_end = lab.periods.development_end
    validation_end = lab.periods.final_test_start - dt.timedelta(days=1)
    baseline = evaluate(BASELINE, universe, end=dev_end)
    baseline_validation = evaluate(BASELINE, universe, after=dev_end, end=validation_end)
    retested = retest_on_new_history(ledger, universe, lab, baseline, baseline_validation)
    if not retested:
        print("Every earlier idea was already tested on the history stored now; nothing to do.")
        return 0
    last = universe.last_date()
    gate = run_gate(ledger, retested, universe, lab, last, baseline, baseline_validation)
    stamp = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H%MZ")
    record = {
        "run_at": stamp,
        "data_first_candle": universe.first_date().isoformat(),
        "data": universe.signature(),
        "data_last_candle": last.isoformat(),
        "baseline_dev": baseline,
        "baseline_validation": baseline_validation,
        "retested": retested,
        "gate": gate,
        "trials_total": len(ledger.trials),
        "tests_counted": ledger.tests_counted,
    }
    folder = state / RETESTS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{stamp}.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    lines = [
        f"# Re-test on more data, {stamp}",
        "",
        f"Data {record['data']}, to {record['data_last_candle']}. "
        f"Current model on development: {baseline.get('trades')} trades, "
        f"{baseline.get('expectancy_r')}R average (BACKTEST).",
        "",
        *gate_section(record),
    ]
    (folder / f"{stamp}.md").write_text("\n".join(lines), encoding="utf-8")
    ledger.save(state)
    results: dict[str, int] = {}
    for entry in gate:
        results[entry["result"]] = results.get(entry["result"], 0) + 1
    print(
        f"Tested again: {len(retested)} idea(s) on data {record['data']}; gate: {results}; "
        f"{len(ledger.trials)} ideas tried, {ledger.tests_counted} tests counted for the bar."
    )
    return 0


SWEEPS_DIR = "sweeps"


def cmd_sweep(state: Path, refine: bool = False, top: int = 8) -> int:
    """Code-generated ideas (app.lab.sweep) through the same backtests, ledger and gate.
    `refine`: variations of the `top` ideas so far instead of the family grid."""
    from app.lab.sweep import best_candidates, gate_results, refine_ideas, run_sweep

    lab = load_lab_config()
    universe = load_universe(lab.market, wide=lab.use_research_symbols)
    ledger = Ledger.load(state)
    stamp = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H%MZ")
    ideas = None
    parents: list[str] = []
    if refine:
        chosen = best_candidates(ledger, gate_results(state), universe.signature(), top)
        parents = [t["id"] for t in chosen]
        ideas = list(refine_ideas(lab, chosen))
    record = run_sweep(ledger, lab, universe, stamp[:10], ideas=ideas)
    record["refined_from"] = parents
    if not record["tested"]:
        print("Every sweep idea is already in the ledger; nothing to do.")
        return 0
    folder = state / SWEEPS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{stamp}.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    baseline = record["baseline_dev"]
    lines = [
        f"# {'Refinement' if refine else 'Systematic sweep'}, {stamp}",
        "",
        *(
            [f"Variations of the best {len(parents)} ideas so far: {', '.join(parents)}.", ""]
            if refine
            else []
        ),
        f"Data {record['data']}, to {record['data_last_candle']}. {len(record['tested'])} ideas "
        f"generated by code (no model), {record['invalid_combinations']} combinations not "
        f"allowed. Current model on development: {baseline.get('trades')} trades, "
        f"{baseline.get('expectancy_r')}R average (BACKTEST).",
        "",
        *gate_section(record),
    ]
    (folder / f"{stamp}.md").write_text("\n".join(lines), encoding="utf-8")
    ledger.save(state)
    results: dict[str, int] = {}
    for entry in record["gate"]:
        results[entry["result"]] = results.get(entry["result"], 0) + 1
    print(
        f"Sweep: {len(record['tested'])} idea(s) on data {record['data']}; gate: {results}; "
        f"{len(ledger.trials)} ideas tried, {ledger.tests_counted} tests counted for the bar."
    )
    return 0


def cmd_status(state: Path) -> int:
    ledger = Ledger.load(state)
    print(
        f"Days run: {len(ledger.days)}; ideas tried: {len(ledger.trials)}; invalid proposals: {ledger.invalid_proposals}"
    )
    for status in ("paper", "tested", "retired"):
        print(f"{status}: {[t['id'] for t in ledger.by_status(status)]}")
    print(f"Benched models: {ledger.benched or 'none'}")
    for name, card in sorted(ledger.scorecard.items(), key=lambda x: -x[1].get("average_score", 0)):
        print(f"  {name}: average {card.get('average_score')} over {int(card['councils'])} day(s)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.lab", description="Daily strategy lab (India)."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name in (
        "daily",
        "verify",
        "judge",
        "status",
        "export",
        "due",
        "retest",
        "sweep",
        "refine",
        "exits",
        "exits-judge",
    ):
        cmd = sub.add_parser(name)
        cmd.add_argument(
            "--state", required=True, type=Path, help="checkout of the research branch"
        )
        if name in ("verify", "judge", "exits-judge"):
            cmd.add_argument("--day", required=True)
        if name == "exits":
            cmd.add_argument("--nse", required=True, type=Path, help="checkout of nse-data")
            cmd.add_argument("--keep", type=int, default=0, help="free requests to leave unused")
        if name == "daily":
            cmd.add_argument("--day", help="defaults to the latest candle date")
        if name in ("judge", "exits-judge"):
            cmd.add_argument("--file", required=True, type=Path)
        if name == "export":
            cmd.add_argument("--out", required=True, type=Path)
            cmd.add_argument("--repo", default="", help="owner/name, for the report link")
    args = parser.parse_args(argv)
    state: Path = args.state
    state.mkdir(parents=True, exist_ok=True)
    readme = state / "README.md"
    if not readme.exists():
        readme.write_text(README, encoding="utf-8")
    try:
        cfg = futures_lab.plan()
        if cfg is not None:
            return futures_command(cfg, args, state)
        if args.command == "daily":
            return cmd_daily(state, args.day)
        if args.command == "verify":
            return cmd_verify(state, args.day)
        if args.command == "judge":
            return cmd_judge(state, args.day, args.file)
        if args.command == "export":
            return cmd_export(state, args.out, args.repo)
        if args.command == "due":
            return cmd_due(state)
        if args.command == "retest":
            return cmd_retest(state)
        if args.command == "sweep":
            return cmd_sweep(state)
        if args.command == "refine":
            return cmd_sweep(state, refine=True)
        return cmd_status(state)
    except LedgerError as exc:
        print(f"lab: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
