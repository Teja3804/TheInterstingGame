"""Strategy lab tests on SYNTHETIC price series (generated here, labelled synthetic). No network."""

from __future__ import annotations

import datetime as dt
import json
import math
import random
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from app.core.backtest import Execution
from app.core.riskdesk import trial_z
from app.council.clients import Reply
from app.lab.config import LabConfig, load_lab_config
from app.lab.daily import record_judgement, retest_on_new_history, run_day, verify_day
from app.lab.evaluate import Universe, evaluate
from app.lab.ledger import Ledger, LedgerError
from app.lab.specs import (
    BASELINE,
    Idea,
    IdeaError,
    extract_proposals,
    parse_votes,
    signals,
    validate,
)


@pytest.fixture(scope="module")
def lab() -> LabConfig:
    """The real config with periods moved inside the synthetic history (2022-01 to 2024-04)."""
    real = load_lab_config()
    periods = real.periods.model_copy(
        update={"development_end": dt.date(2023, 6, 30), "final_test_start": dt.date(2023, 12, 1)}
    )
    return real.model_copy(update={"periods": periods})


def synthetic_frame(seed: int, sessions: int = 600) -> pd.DataFrame:
    """SYNTHETIC: trending random walk with cycles, so every family produces trades."""
    rng = np.random.default_rng(seed)
    days = [d.date() for d in pd.bdate_range("2022-01-03", periods=sessions)]
    steps = rng.normal(0.0004, 0.015, sessions) + 0.01 * np.sin(np.arange(sessions) / 9)
    close = 100 * np.exp(np.cumsum(steps))
    frame = pd.DataFrame(index=pd.Index(days, dtype=object))
    frame["close"] = close
    frame["open"] = np.r_[close[0], close[:-1]]
    frame["high"] = np.maximum(frame["open"], frame["close"]) * 1.01
    frame["low"] = np.minimum(frame["open"], frame["close"]) * 0.99
    frame["atr"] = frame["close"] * 0.02
    frame["score"] = 50 + 40 * np.sin(np.arange(sessions) / 15)
    frame["rejected"] = False
    return frame


@pytest.fixture()
def universe() -> Universe:
    frames = {f"S{i}.NS": synthetic_frame(i) for i in range(4)}
    index = next(iter(frames.values())).index
    labels = ["Bullish" if (i // 60) % 2 == 0 else "Bearish" for i in range(len(index))]
    return Universe(
        market="IN",
        frames=frames,
        regime=pd.Series(labels, index=index),
        execution=Execution(2.0, 2.0, 21, 8.0, 20.0),
        risk_pct=0.5,
        slots=4,
        buy=70,
        exit_below=45,
    )


# ---------- validation and parsing ----------


def test_valid_idea_and_canonical_key(lab: LabConfig) -> None:
    a = validate(
        {
            "family": "breakout",
            "params": {"leave": 20, "enter": 55},
            "filters": {"regime": "not_bearish"},
        },
        lab,
    )
    b = validate(
        {"family": "breakout", "params": {"enter": 55.0, "leave": 20.0}, "regime": "not_bearish"},
        lab,
    )
    assert a.key == b.key == "breakout(enter=55,leave=20)|regime=not_bearish|min_score=-"
    assert (
        validate({"family": "macd_cross", "params": {}, "filters": {"min_score": 0}}, lab).min_score
        is None
    )


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"family": "rm -rf", "params": {}}, "unknown family"),
        ({"family": "breakout", "params": {"enter": 500, "leave": 10}}, "outside"),
        ({"family": "breakout", "params": {"enter": 20.5, "leave": 10}}, "whole number"),
        ({"family": "breakout", "params": {"enter": 20}}, "missing"),
        (
            {"family": "breakout", "params": {"enter": 20, "leave": 10, "code": 1}},
            "unknown parameter",
        ),
        ({"family": "breakout", "params": {"enter": True, "leave": 10}}, "number"),
        ({"family": "score_model", "params": {"buy": 60, "exit_below": 60}}, "lower than buy"),
        ({"family": "macd_cross", "params": {}, "filters": {"regime": "moon"}}, "regime"),
        ({"family": "macd_cross", "params": {}, "filters": {"min_score": 95}}, "outside"),
        ("not an object", "object"),
    ],
)
def test_invalid_ideas_are_rejected(lab: LabConfig, raw: Any, message: str) -> None:
    with pytest.raises(IdeaError, match=message):
        validate(raw, lab)


def test_extract_proposals_from_fenced_json() -> None:
    text = (
        'Idea one\n```json\n{"family": "macd_cross", "params": {}}\n```\n'
        "bad\n```json\n{not json}\n```\n"
        '```\n[{"family": "sma_trend", "params": {"window": 30}}]\n```\n'
        '```json\n{"ideas": [{"family": "x"}]}\n```'
    )
    found = extract_proposals(text)
    assert [f["family"] for f in found] == ["macd_cross", "sma_trend", "x"]


def test_votes_use_last_line_known_ids_and_limit() -> None:
    text = "PROMOTE: T0001\n...\n**PROMOTE:** T0002, T0003, T0009, T0004"
    assert parse_votes(text, {"T0002", "T0003", "T0004"}, 2) == ["T0002", "T0003"]
    assert parse_votes("PROMOTE: none", {"T0001"}, 2) == []
    assert parse_votes("no vote line", {"T0001"}, 2) == []


# ---------- signals and evaluation ----------


def test_filters_restrict_entries(universe: Universe) -> None:
    frame = universe.frames["S0.NS"].copy()
    frame.loc[frame.index[:200], "rejected"] = True
    plain, _ = signals(Idea("sma_trend", {"window": 10.0}), frame, universe.regime, 70, 45)
    bullish, _ = signals(
        Idea("sma_trend", {"window": 10.0}, "bullish_only"), frame, universe.regime, 70, 45
    )
    scored, _ = signals(
        Idea("sma_trend", {"window": 10.0}, "any", 60.0), frame, universe.regime, 70, 45
    )
    assert not plain.iloc[:200].any() and plain.sum() > 0
    assert bullish.sum() < plain.sum()
    assert (universe.regime.reindex(frame.index)[bullish] == "Bullish").all()
    assert (frame["score"][scored] >= 60).all()


def test_dev_end_holds_back_newest_sessions(universe: Universe) -> None:
    index = universe.frames["S0.NS"].index
    assert universe.dev_end(100) == index[-101]
    assert universe.dev_end(0) == index[-1]
    with pytest.raises(ValueError):
        universe.dev_end(10_000)


def test_development_results_never_use_held_back_sessions(universe: Universe) -> None:
    end = universe.dev_end(150)
    dev = evaluate(Idea("sma_trend", {"window": 10.0}), universe, end=end)
    assert dev["trades"] > 0
    assert all(int(year) <= end.year for year in dev["expectancy_by_year"])
    full = evaluate(Idea("sma_trend", {"window": 10.0}), universe)
    assert full["trades"] > dev["trades"]


def test_paper_results_only_count_signals_after_freeze(universe: Universe) -> None:
    freeze = universe.dev_end(150)
    paper = evaluate(BASELINE, universe, after=freeze)
    every = evaluate(BASELINE, universe)
    assert 0 < paper["trades"] < every["trades"]


def test_top3_share_and_limits_are_reported(universe: Universe) -> None:
    result = evaluate(Idea("macd_cross", {}), universe)
    assert result["with_limits"]["slots"] == 4
    assert result["symbols_traded"] == 4
    share = result["top3_profit_share"]
    assert share is None or 0 < share <= 1


# ---------- a full lab day with fake members ----------


class FakeMember:
    def __init__(self, name: str, answers: list[str | None]) -> None:
        self.name = name
        self.answers = answers
        self.prompts: list[str] = []

    def ask(self, prompt: str) -> Reply:
        self.prompts.append(prompt)
        text = self.answers[min(len(self.prompts), len(self.answers)) - 1]
        return Reply(text, None if text else "busy", 0.1)


def idea_json(family: str, params: dict[str, Any], **filters: Any) -> str:
    return (
        "```json\n"
        + json.dumps({"family": family, "params": params, "filters": filters, "hypothesis": "h"})
        + "\n```"
    )


def test_full_lab_day_then_judge(tmp_path: Path, lab: LabConfig, universe: Universe) -> None:
    a = FakeMember(
        "openrouter/a:free",
        [
            idea_json("sma_trend", {"window": 30})
            + idea_json("breakout", {"enter": 40, "leave": 15}, regime="not_bearish"),
            "fine\nPROMOTE: T0001",
        ],
    )
    b = FakeMember(
        "openrouter/b:free",
        [
            idea_json("sma_trend", {"window": 30})
            + idea_json("breakout", {"enter": 999, "leave": 1}),
            "PROMOTE: T0001, T0002",
        ],
    )
    busy = FakeMember("openrouter/c:free", [None])
    backup = FakeMember(
        "openrouter/d:free", [idea_json("macd_cross", {}, min_score=55), "PROMOTE: none"]
    )
    record = run_day(
        tmp_path, "2026-12-15", lab, universe, [a, b, busy], [backup], rng=random.Random(1)
    )

    assert [i["id"] for i in record["new_ideas"]] == ["T0001", "T0002", "T0003"]
    reasons = " ".join(r["reason"] for r in record["rejected_proposals"])
    assert "already tried" in reasons and "outside" in reasons
    assert record["tally"] == {"T0001": 2, "T0002": 1}
    seats = json.loads(
        (tmp_path / "days" / "2026-12-15" / "seats.json").read_text(encoding="utf-8")
    )
    assert any("seat tried openrouter/d:free" in n for n in seats["notes"])
    assert record["seat_changes"] == 1
    assert "max_tokens" not in a.prompts[0] and "Allowed families" in a.prompts[0]
    assert "PROMOTE:" in a.prompts[1] and "T0003" in a.prompts[1]
    # Proposals carry no model names; the label map is kept separately.
    report = (tmp_path / "days" / "2026-12-15" / "report.md").read_text(encoding="utf-8")
    assert "openrouter/" not in report and "Awaiting the judge" in report

    with pytest.raises(LedgerError, match="already ran"):
        run_day(tmp_path, "2026-12-15", lab, universe, [a, b], [])

    assert verify_day(tmp_path, "2026-12-15", universe) == []

    labels = json.loads(
        (tmp_path / "days" / "2026-12-15" / "labels.json").read_text(encoding="utf-8")
    )
    with pytest.raises(LedgerError, match="risk desk's gate"):
        record_judgement(
            tmp_path, "2026-12-15", {"verdict": "x", "promote": ["T0001"]}, lab.max_paper_ideas
        )
    verdict = {
        "verdict": "Retire T0003.",
        "retire": ["T0003"],
        "ratings": {labels["openrouter/a:free"]: {"score": 4}},
        "bench": ["openrouter/b:free"],
    }
    ledger = record_judgement(tmp_path, "2026-12-15", verdict, lab.max_paper_ideas)
    assert ledger.get("T0003")["status"] == "retired"
    assert ledger.benched == ["openrouter/b:free"]
    assert ledger.scorecard["openrouter/a:free"]["average_score"] == 4
    report = (tmp_path / "days" / "2026-12-15" / "report.md").read_text(encoding="utf-8")
    assert "Retire T0003" in report and "openrouter/a:free" in report
    with pytest.raises(LedgerError, match="already judged"):
        record_judgement(tmp_path, "2026-12-15", verdict, lab.max_paper_ideas)
    # As if the risk desk's gate had approved T0001 at that close.
    ledger = Ledger.load(tmp_path)
    if ledger.get("T0001")["status"] != "paper":
        ledger.get("T0001")["status"] = "tested"
        ledger.approve("T0001", record["data_last_candle"], 0.1, lab.max_paper_ideas)
    ledger.save(tmp_path)

    # Next day: the paper idea is simulated forward from its freeze date.
    a2 = FakeMember(
        "openrouter/a:free",
        [idea_json("dip_in_uptrend", {"enter_below": 8, "exit_window": 5}), "PROMOTE: none"],
    )
    d2 = FakeMember("openrouter/d:free", [idea_json("sma_trend", {"window": 20}), "PROMOTE: none"])
    day2 = run_day(tmp_path, "2026-12-16", lab, universe, [a2, d2], [])
    assert [p["id"] for p in day2["paper"]] == ["T0001"]
    assert day2["paper"][0]["paper"]["trades"] == 0  # nothing after the last candle yet
    assert "T0001" in a2.prompts[0]


def test_promotion_limits(tmp_path: Path) -> None:
    ledger = Ledger()
    for n in range(3):
        ledger.add_trial(f"k{n}", {}, "m", "d", "e", {"expectancy_r": 0.1}, 0.05)
    ledger.approve("T0001", "2026-01-01", 0.2, 1)
    assert ledger.get("T0001")["stage"] == "probation" and ledger.get("T0001")["priority"] == 0.2
    with pytest.raises(LedgerError, match="already 1 approved"):
        ledger.approve("T0002", "2026-01-01", 0.2, 1)
    with pytest.raises(LedgerError, match="only tested or waiting"):
        ledger.approve("T0001", "2026-01-01", 0.2, 5)
    with pytest.raises(LedgerError, match="already tried"):
        ledger.add_trial("k0", {}, "m", "d", "e", {}, None)
    assert math.isclose(ledger.get("T0002")["edge_vs_baseline_r"], 0.05)
    ledger.save(tmp_path)
    assert Ledger.load(tmp_path).get("T0001")["status"] == "paper"


def test_judge_rejects_unknown_labels(tmp_path: Path, lab: LabConfig, universe: Universe) -> None:
    a = FakeMember("openrouter/a:free", [idea_json("macd_cross", {}), "PROMOTE: none"])
    b = FakeMember("openrouter/b:free", ["no ideas today", "PROMOTE: none"])
    run_day(tmp_path, "2026-12-15", lab, universe, [a, b], [])
    with pytest.raises(LedgerError, match="no member labelled"):
        record_judgement(
            tmp_path, "2026-12-15", {"verdict": "x", "ratings": {"Z": {"score": 3}}}, 8
        )
    assert dt.date.fromisoformat("2026-12-15")


def test_numbers_written_as_text_are_accepted(lab: LabConfig) -> None:
    idea = validate(
        {
            "family": "momentum_rank",
            "params": {"lookback": "63", "enter_rank": "0.8", "exit_rank": 0.5},
            "execution": {"max_holding_sessions": "15"},
        },
        lab,
    )
    assert idea.params["lookback"] == 63 and idea.execution == {"max_holding_sessions": 15.0}
    with pytest.raises(IdeaError, match="one of"):
        validate(
            {
                "family": "momentum_rank",
                "params": {"lookback": "64", "enter_rank": 0.8, "exit_rank": 0.5},
            },
            lab,
        )
    with pytest.raises(IdeaError, match="number"):
        validate(
            {
                "family": "momentum_rank",
                "params": {"lookback": "long", "enter_rank": 0.8, "exit_rank": 0.5},
            },
            lab,
        )


def test_earlier_ideas_are_tested_again_once_on_longer_history(
    tmp_path: Path, lab: LabConfig, universe: Universe
) -> None:
    # Day 1 runs on a shorter stored history (the first 120 sessions missing).
    short = Universe(
        **{
            **universe.__dict__,
            "frames": {s: f.iloc[120:] for s, f in universe.frames.items()},
        }
    )
    a = FakeMember("openrouter/a:free", [idea_json("sma_trend", {"window": 30}), "PROMOTE: none"])
    b = FakeMember(
        "openrouter/b:free", [idea_json("breakout", {"enter": 40, "leave": 15}), "PROMOTE: none"]
    )
    run_day(tmp_path, "2026-12-15", lab, short, [a, b], [], rng=random.Random(1))
    ledger = Ledger.load(tmp_path)
    before = {t["id"]: t["dev"]["trades"] for t in ledger.trials}
    assert {t["data_from"] for t in ledger.trials} == {short.first_date().isoformat()}

    dev_end = lab.periods.development_end
    validation_end = lab.periods.final_test_start - dt.timedelta(days=1)
    baseline = evaluate(BASELINE, universe, end=dev_end)
    baseline_v = evaluate(BASELINE, universe, after=dev_end, end=validation_end)
    again = retest_on_new_history(ledger, universe, lab, baseline, baseline_v)

    assert again == ["T0001", "T0002"]
    assert len(ledger.trials) == 2  # same ideas, no new trials ...
    assert ledger.tests_counted == 4  # ... but each re-test raises the bar
    for trial in ledger.trials:
        assert trial["data_from"] == universe.first_date().isoformat()
        assert trial["dev"]["trades"] > before[trial["id"]]  # more history, more trades
        assert trial["earlier_history"][0]["dev_trades"] == before[trial["id"]]
    # Once is enough: nothing to redo on the same history.
    assert retest_on_new_history(ledger, universe, lab, baseline, baseline_v) == []

    # The next lab day re-tests nothing and sends only its own new ideas to the gate.
    ledger.save(tmp_path)
    c = FakeMember("openrouter/c:free", [idea_json("sma_trend", {"window": 20}), "PROMOTE: none"])
    d = FakeMember("openrouter/d:free", [idea_json("sma_trend", {"window": 50}), "PROMOTE: none"])
    day2 = run_day(tmp_path, "2026-12-16", lab, universe, [c, d], [])
    assert day2["retested"] == []
    assert {g["id"] for g in day2["gate"]} <= {i["id"] for i in day2["new_ideas"]}


def test_retest_command_writes_a_record_and_counts_the_retests(
    tmp_path: Path, lab: LabConfig, universe: Universe, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.lab import __main__ as cli

    short = Universe(
        **{**universe.__dict__, "frames": {s: f.iloc[120:] for s, f in universe.frames.items()}}
    )
    a = FakeMember("openrouter/a:free", [idea_json("sma_trend", {"window": 30}), "PROMOTE: none"])
    b = FakeMember("openrouter/b:free", [idea_json("macd_cross", {}), "PROMOTE: none"])
    run_day(tmp_path, "2026-12-15", lab, short, [a, b], [], rng=random.Random(1))

    monkeypatch.setattr(cli.futures_lab, "plan", lambda: None)  # the share plan's command
    monkeypatch.setattr(cli, "load_lab_config", lambda: lab)
    monkeypatch.setattr(cli, "load_universe", lambda market, wide=False: universe)
    assert cli.main(["retest", "--state", str(tmp_path)]) == 0
    records = sorted((tmp_path / "retests").glob("*.json"))
    assert len(records) == 1
    record = json.loads(records[0].read_text(encoding="utf-8"))
    assert record["retested"] == ["T0001", "T0002"] and record["trials_total"] == 2
    assert record["tests_counted"] == 4  # two ideas, each looked at twice
    assert {g["id"] for g in record["gate"]} == {"T0001", "T0002"}
    assert all(g["z"] == round(trial_z(lab.approval.alpha, 4), 3) for g in record["gate"])
    assert "Tested again on the data stored now" in records[0].with_suffix(".md").read_text(
        encoding="utf-8"
    )
    assert Ledger.load(tmp_path).get("T0001")["data_from"] == universe.first_date().isoformat()
    # A second run finds nothing to do.
    assert cli.main(["retest", "--state", str(tmp_path)]) == 0
    assert len(list((tmp_path / "retests").glob("*.json"))) == 1


def test_more_stocks_with_the_same_history_triggers_a_retest(
    tmp_path: Path, lab: LabConfig, universe: Universe
) -> None:
    # Same start date, fewer stocks first (as before the research list was added).
    first_two = dict(list(universe.frames.items())[:2])
    narrow = Universe(**{**universe.__dict__, "frames": first_two})
    assert narrow.first_date() == universe.first_date()
    a = FakeMember("openrouter/a:free", [idea_json("sma_trend", {"window": 30}), "PROMOTE: none"])
    b = FakeMember("openrouter/b:free", [idea_json("macd_cross", {}), "PROMOTE: none"])
    run_day(tmp_path, "2026-12-15", lab, narrow, [a, b], [], rng=random.Random(1))
    ledger = Ledger.load(tmp_path)
    assert ledger.trials[0]["data"] == f"from {universe.first_date().isoformat()}, 2 stocks"

    dev_end = lab.periods.development_end
    validation_end = lab.periods.final_test_start - dt.timedelta(days=1)
    baseline = evaluate(BASELINE, universe, end=dev_end)
    baseline_v = evaluate(BASELINE, universe, after=dev_end, end=validation_end)
    assert retest_on_new_history(ledger, universe, lab, baseline, baseline_v) == ["T0001", "T0002"]
    assert ledger.trials[0]["data"] == universe.signature()
    assert ledger.trials[0]["earlier_history"][0]["data"].endswith("2 stocks")


def test_sweep_ideas_are_valid_and_cover_every_family(lab: LabConfig) -> None:
    from app.lab.specs import validate as check
    from app.lab.sweep import sweep_ideas

    raws = list(sweep_ideas(lab))
    assert {r["family"] for r in raws} == set(lab.families)
    keys = [check(r, lab).key for r in raws]
    assert len(keys) == len(set(keys))  # no idea twice
    assert {r["filters"]["regime"] for r in raws} == {"any", "not_bearish"}


def test_sweep_counts_every_idea_and_runs_the_gate(
    tmp_path: Path, lab: LabConfig, universe: Universe
) -> None:
    from app.lab.sweep import PROPOSER, run_sweep

    ledger = Ledger.load(tmp_path)
    record = run_sweep(ledger, lab, universe, "2026-12-19", limit=4)
    assert len(record["tested"]) == 4 and record["tests_counted"] == 4
    assert {g["id"] for g in record["gate"]} == set(record["tested"])
    assert all(
        t["proposed_by"] == PROPOSER and t["data"] == universe.signature() for t in ledger.trials
    )
    again = run_sweep(ledger, lab, universe, "2026-12-19", limit=4)
    assert not set(again["tested"]) & set(record["tested"])  # never the same idea twice
    assert ledger.tests_counted == 8


def test_refine_varies_the_best_grouped_results_only(
    tmp_path: Path, lab: LabConfig, universe: Universe
) -> None:
    from app.lab.specs import validate as check
    from app.lab.sweep import GROUPED, best_candidates, gate_results, refine_ideas, run_sweep

    ledger = Ledger.load(tmp_path)
    record = run_sweep(ledger, lab, universe, "2026-12-19", limit=4)
    first, second, third, _ = record["tested"]
    grouped = f"edge bar for 4 tests counted: mean R - 2.7 x standard error ({GROUPED}) above 0"
    record["gate"] = [
        {"id": first, "lower_bound_r": -0.05, "failed": [grouped]},
        {"id": second, "lower_bound_r": -0.01, "failed": [grouped]},
        {"id": third, "lower_bound_r": 0.5, "failed": ["edge bar: plain error (older gate)"]},
    ]
    (tmp_path / "sweeps").mkdir()
    (tmp_path / "sweeps" / "s1.json").write_text(json.dumps(record), encoding="utf-8")
    best = best_candidates(ledger, gate_results(tmp_path), universe.signature(), top=5)
    # Best first; the older ungrouped result is not comparable and is left out.
    assert [t["id"] for t in best] == [second, first]
    raws = list(refine_ideas(lab, best))
    assert raws and {r["hypothesis"] for r in raws} == {
        f"refinement of {second}",
        f"refinement of {first}",
    }
    keys = {check(r, lab).key for r in raws}  # every variation is a valid idea
    assert keys - ledger.keys()  # and most are new
    assert any(r["execution"].get("max_holding_sessions") == 30 for r in raws)
