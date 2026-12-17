"""Desk review tests: pure logic on hand-built fills, a lab day with a fake desk, the judge's
rule-change checks, the export and the paper service applying (or refusing) a change."""

from __future__ import annotations

import dataclasses
import json
import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

from app.core.backtest import Execution
from app.core.paper import DayPoint, EngineParams, Fill
from app.lab.__main__ import cmd_export
from app.lab.config import LabConfig, load_lab_config
from app.lab.daily import parse_apply, parse_desk_note, record_judgement, run_day
from app.lab.desk import (
    KnobError,
    apply_knobs,
    auto_applicable,
    breakdown,
    compare,
    facts,
    rule_conflicts,
    summarise,
    validate_knobs,
)
from app.lab.evaluate import Universe
from app.lab.ledger import Ledger, LedgerError
from tests.test_lab import FakeMember, idea_json, synthetic_frame

BASE = EngineParams(
    start_capital=1_000_000.0,
    min_positions=5,
    max_positions=10,
    min_weight_pct=10.0,
    max_weight_pct=20.0,
    trim_above_pct=20.0,
    trim_to_pct=18.0,
    max_cash_pct=25.0,
    max_sector_pct=40.0,
    risk_per_position_pct=0.75,
    defensive_regimes=("Bearish",),
    defensive_drawdown_pct=6.0,
    drawdown_window_sessions=20,
    normal_invested_pct=90.0,
    filler_min_score=55.0,
    stop_atr_multiple=2.0,
    target_r_multiple=2.0,
    max_holding_sessions=21,
    slippage_bps=10.0,
    cost_bps_per_side=10.0,
)


@pytest.fixture(scope="module")
def lab() -> LabConfig:
    return load_lab_config()


@pytest.fixture()
def universe() -> Universe:
    frames = {f"S{i}.NS": synthetic_frame(i) for i in range(3)}
    return Universe("IN", frames, None, Execution(2.0, 2.0, 21, 8.0, 20.0), 0.5, 4, 70, 45)


def fill(
    side: str, symbol: str, pnl: float | None, reason: str, strategy: str = "macd_cross"
) -> Fill:
    return Fill("2026-01-02", symbol, side, 10, 100.0, 1000.0, 2.0, pnl, reason, strategy)


# ---------- pure desk logic ----------


def test_knobs_are_validated_against_config(lab: LabConfig) -> None:
    assert validate_knobs({"filler_mode": "off", "max_holding_sessions": 12}, lab.desk) == {
        "filler_mode": "off",
        "max_holding_sessions": 12,
    }
    for bad, message in [
        ({"leverage": 3}, "unknown knob"),
        ({"filler_mode": "sometimes"}, "one of"),
        ({"max_holding_sessions": 12.5}, "whole number"),
        ({"stop_atr_multiple": 9}, "outside"),
        ({"stop_atr_multiple": True}, "number"),
        ({}, "non-empty"),
    ]:
        with pytest.raises(KnobError, match=message):
            validate_knobs(bad, lab.desk)
    with pytest.raises(KnobError, match="cannot exceed"):
        apply_knobs(BASE, {"min_positions": 9, "max_positions": 4})


def test_rule_conflicts_follow_your_limits(lab: LabConfig) -> None:
    assert rule_conflicts(BASE, lab.desk) == []
    more_cash = apply_knobs(BASE, {"max_cash_pct": 40})
    assert any("max_cash_pct" in c for c in rule_conflicts(more_cash, lab.desk))
    assert any(
        "no fill-ins" in c
        for c in rule_conflicts(apply_knobs(BASE, {"filler_mode": "off"}), lab.desk)
    )
    assert rule_conflicts(apply_knobs(BASE, {"stop_atr_multiple": 3}), lab.desk) == []


def test_breakdown_splits_fill_ins_signals_exits_and_stocks() -> None:
    fills = [
        fill(
            "buy",
            "A",
            None,
            "fill-in to meet the cash and holdings rules (score 60)",
            "score_model",
        ),
        fill("buy", "B", None, "macd_cross entry signal"),
        fill("sell", "A", -500.0, "stop"),
        fill("sell", "B", 300.0, "target (gap)"),
        fill("buy", "B", None, "macd_cross entry signal"),
        fill("sell", "B", -50.0, "trim above 20%"),
        fill("sell", "B", 120.0, "time limit"),
    ]
    b = breakdown(fills)
    assert b["by_entry"]["fill-in"] == {"sells": 1, "pnl": -500, "winners": 0}
    assert b["by_entry"]["strategy signal"]["pnl"] == 370
    assert b["by_exit"]["stop"]["pnl"] == -500 and b["by_exit"]["target"]["pnl"] == 300
    assert b["by_exit"]["trim"]["sells"] == 1
    assert b["by_strategy"]["score_model"]["pnl"] == -500
    assert b["worst_stocks"][0] == {"symbol": "A", "pnl": -500}


def test_summary_compare_and_auto_apply(lab: LabConfig) -> None:
    points = [
        DayPoint("d1", 0, 0, 1_000_000, 50.0, 3, "x", "Normal"),
        DayPoint("d2", 0, 0, 900_000, 80.0, 5, "x", "Normal"),
        DayPoint("d3", 0, 0, 1_100_000, 90.0, 6, "x", "Normal"),
    ]
    s = summarise(points, [fill("sell", "A", 10.0, "target")], 1_000_000)
    assert (
        s["return_pct"] == 10.0
        and s["max_drawdown_pct"] == 10.0
        and s["winning_sells_pct"] == 100.0
    )
    current = [{"return_pct": r, "max_drawdown_pct": 10.0} for r in (-20.0, 5.0, 10.0, 0.0)]
    better = [{"return_pct": r, "max_drawdown_pct": 8.0} for r in (-5.0, 6.0, 12.0, -1.0)]
    comp = compare(better, current)
    assert comp["windows_won"] == 3 and comp["avg_drawdown_pct"] == 8.0
    cur = {"knobs": {}, "conflicts": [], "vs_current": compare(current, current)}
    entry = {"knobs": {"stop_atr_multiple": 3}, "conflicts": [], "vs_current": comp}
    assert auto_applicable(entry, cur, lab.desk)
    assert not auto_applicable({**entry, "conflicts": ["breaks"]}, cur, lab.desk)
    worse_dd = {**entry, "vs_current": {**comp, "avg_drawdown_pct": 12.0}}
    assert not auto_applicable(worse_dd, cur, lab.desk)


def test_desk_note_and_apply_parsing() -> None:
    text = "DESK NOTE: Fill-ins lost money.\nStop paying for them.\n\nASSESSMENT: fine\nAPPLY: k2\nPROMOTE: none"
    assert parse_desk_note(text) == "Fill-ins lost money. Stop paying for them."
    assert parse_desk_note("**DESK NOTE:** Short.\n**ASSESSMENT:** x") == "Short."
    assert parse_apply(text, {"V0", "K2"}) == "K2"
    assert parse_apply("APPLY: none", {"V0"}) is None
    assert parse_desk_note("nothing here") is None


# ---------- a lab day with a fake desk ----------


def desk_record() -> dict[str, Any]:
    windows = [
        {"from": "2025-12-10", "to": "2026-12-15", "benchmark_return_pct": 0.6},
        {"from": "2024-12-09", "to": "2025-12-09", "benchmark_return_pct": 5.0},
    ]

    def entry(
        vid: str, name: str, knobs: dict[str, Any], rets: list[float], conflicts: list[str]
    ) -> dict[str, Any]:
        results = [{"return_pct": r, "max_drawdown_pct": 10.0, "costs": 1000} for r in rets]
        return {"id": vid, "name": name, "knobs": knobs, "conflicts": conflicts, "results": results}

    variants = [
        entry("V0", "current settings", {}, [-25.0, 18.0], []),
        entry("V1", "no fill-ins", {"filler_mode": "off"}, [60.0, 19.0], ["no fill-ins: ..."]),
    ]
    current = variants[0]["results"]
    for v in variants:
        v["vs_current"] = compare(v["results"], current)
        v["auto_applicable"] = False
    record = {
        "as_of": "2026-12-15",
        "windows": windows,
        "account": {
            "account": {"value": 5_000_000, "cash_pct": 100},
            "strategy": {"name": "MACD turn"},
            "holdings": [],
            "pending_orders": [{"filler": True}],
        },
        "breakdown": {
            "by_entry": {"fill-in": {"sells": 3, "pnl": -1000, "winners": 0}},
            "by_exit": {},
            "by_strategy": {},
            "worst_stocks": [],
            "best_stocks": [],
        },
        "variants": variants,
    }
    record["facts"] = facts(record)
    return record


class FakeDesk:
    base = BASE

    def __init__(self) -> None:
        self.calls: list[Sequence[tuple[str, str, Mapping[str, Any]]]] = []

    def replay_variants(
        self,
        variants: Sequence[tuple[str, str, Mapping[str, Any]]],
        current_results: Sequence[Mapping[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        self.calls.append(variants)
        assert current_results is not None
        out = []
        for vid, name, knobs in variants:
            results = [
                {"return_pct": r["return_pct"] + 5, "max_drawdown_pct": 9.0, "costs": 900}
                for r in current_results
            ]
            out.append(
                {
                    "id": vid,
                    "name": name,
                    "knobs": dict(knobs),
                    "conflicts": [],
                    "results": results,
                    "vs_current": compare(results, current_results),
                }
            )
        return out


def test_lab_day_with_desk_then_judge_applies_and_exports(
    tmp_path: Path, lab: LabConfig, universe: Universe
) -> None:
    a = FakeMember(
        "openrouter/a:free",
        [
            "DESK NOTE: Fill-ins are bleeding money.\n\n"
            + idea_json("sma_trend", {"window": 30})
            + '```json\n{"knobs": {"stop_atr_multiple": 3}, "why": "fewer stop-outs"}\n```',
            "DESK NOTE: Apply the wider stop.\n\nAPPLY: K1\nPROMOTE: none",
        ],
    )
    b = FakeMember(
        "openrouter/b:free",
        [
            '```json\n{"knobs": {"leverage": 5}}\n```'
            + '```json\n{"knobs": {"filler_mode": "off"}}\n```',
            "APPLY: V1\nPROMOTE: none",
        ],
    )
    desk = FakeDesk()
    record = run_day(
        tmp_path,
        "2026-12-15",
        lab,
        universe,
        [a, b],
        [],
        rng=random.Random(2),
        desk=(desk, desk_record()),
    )

    ids = [v["id"] for v in record["desk"]["variants"]]
    assert ids == ["V0", "V1", "K1"]  # B's second change duplicated V1, its first was invalid
    reasons = " ".join(r["reason"] for r in record["rejected_proposals"])
    assert "unknown knob" in reasons and "already in today's table" in reasons
    k1 = record["desk"]["variants"][2]
    assert k1["auto_applicable"] and k1["knobs"] == {"stop_atr_multiple": 3}
    assert "DESK REVIEW" in a.prompts[0] and "DESK NOTE" in a.prompts[0]
    assert "K1" in a.prompts[1] and "APPLY:" in a.prompts[1]
    label_a = json.loads((tmp_path / "days/2026-12-15/labels.json").read_text())[
        "openrouter/a:free"
    ]
    assert record["desk_notes"][label_a] == "Apply the wider stop."
    assert set(record["apply_votes"].values()) == {"K1", "V1"}
    report = (tmp_path / "days/2026-12-15/report.md").read_text()
    assert (
        "Desk review of the paper account" in report and "| K1 |" in report and "breaks:" in report
    )
    assert record["new_ideas"][0]["validation"] is not None

    with pytest.raises(LedgerError, match="needs a 'message'"):
        record_judgement(tmp_path, "2026-12-15", {"verdict": "x"}, 8)
    with pytest.raises(LedgerError, match="cannot be applied"):
        record_judgement(tmp_path, "2026-12-15", {"verdict": "x", "message": "m", "apply": "V1"}, 8)
    with pytest.raises(LedgerError, match="no variant"):
        record_judgement(
            tmp_path, "2026-12-15", {"verdict": "x", "message": "m", "recommend": "V9"}, 8
        )
    ledger = record_judgement(
        tmp_path,
        "2026-12-15",
        {
            "verdict": "Wider stop applied.",
            "message": "Your fill-ins lose money. I applied K1.",
            "apply": "K1",
            "recommend": "V1",
        },
        8,
    )
    assert ledger.rules["applied"]["knobs"] == {"stop_atr_multiple": 3}
    assert ledger.message["recommend"]["id"] == "V1"
    report = (tmp_path / "days/2026-12-15/report.md").read_text()
    assert "Your fill-ins lose money" in report and "needs your OK: V1" in report

    out = tmp_path / "export"
    assert cmd_export(tmp_path, out, "me/repo") == 0
    rules = json.loads((out / "lab-rules.json").read_text())
    desk_file = json.loads((out / "lab-desk.json").read_text())
    assert rules["applied"]["variant"] == "K1"
    assert desk_file["message"]["text"].startswith("Your fill-ins")
    assert desk_file["report_url"].endswith("days/2026-12-15/report.md")
    assert json.loads((out / "lab-ideas.json").read_text()) == {"ideas": []}

    # Reverting clears the applied change on a later day's verdict.
    Ledger.load(tmp_path)


# ---------- the paper service reading the lab's files ----------


def test_paper_service_applies_only_changes_inside_your_rules(tmp_path: Path) -> None:
    from app.api.deps import get_research
    from app.config import get_settings
    from app.services.paper import PaperService

    settings = get_settings()
    rules_file = tmp_path / "lab-rules.json"
    desk_file = tmp_path / "lab-desk.json"
    strategy = settings.paper.strategy.model_copy(
        update={
            "lab_rules_file": str(rules_file),
            "lab_desk_file": str(desk_file),
            "lab_ideas_file": str(tmp_path / "none.json"),
        }
    )
    paper_cfg = settings.paper.model_copy(update={"strategy": strategy})
    service = PaperService(settings.model_copy(update={"paper": paper_cfg}), get_research())
    base = service._base_params()

    assert service.lab_summary()["status"] == "unavailable"
    rules_file.write_text(
        json.dumps({"applied": {"variant": "K1", "knobs": {"stop_atr_multiple": 3}}})
    )
    desk_file.write_text(
        json.dumps({"latest_day": "2026-12-15", "message": {"text": "hard truth"}, "facts": ["f"]})
    )
    assert service.params() == dataclasses.replace(base, stop_atr_multiple=3)
    summary = service.lab_summary()
    assert (
        summary["message"]["text"] == "hard truth"
        and summary["applied_rule_change"]["variant"] == "K1"
    )

    rules_file.write_text(
        json.dumps({"applied": {"variant": "V1", "knobs": {"filler_mode": "off"}}})
    )
    assert service.params() == base  # breaks your cash and holdings rules: ignored
    assert service.lab_summary()["rule_change_ignored"] is True
    rules_file.write_text(json.dumps({"applied": {"variant": "X", "knobs": {"leverage": 2}}}))
    assert service.params() == base
