"""Risk desk approval gate: rising bar, final test, near copies, and a gate run on SYNTHETIC
series (generated here)."""

from __future__ import annotations

import datetime as dt
import math
import statistics

import numpy as np
import pandas as pd
import pytest

from app.core.backtest import Execution
from app.core.riskdesk import GateRules, entry_overlap, final_test, screen, trial_z
from app.lab.config import LabConfig, load_lab_config
from app.lab.daily import run_gate
from app.lab.evaluate import Universe, evaluate
from app.lab.ledger import Ledger
from app.lab.specs import BASELINE, validate

RULES = GateRules(0.05, 30, 0.0, 0.5, 0.5, 20, 0.5)


def test_bar_rises_with_ideas_tried() -> None:
    assert trial_z(0.05, 1) == pytest.approx(1.645, abs=1e-3)
    assert trial_z(0.05, 10) == pytest.approx(2.576, abs=1e-3)
    assert trial_z(0.05, 100) == pytest.approx(3.291, abs=1e-3)
    assert trial_z(0.05, 1000) > trial_z(0.05, 100)


def test_screen_same_trades_pass_early_and_fail_after_many_trials() -> None:
    rng = np.random.default_rng(0)
    r = list(rng.normal(0.25, 1.0, 120))
    years = {"2023": 0.2, "2024": 0.3}
    early = screen(r, 0.1, 0.1, 0.3, years, 2, RULES)
    late = screen(r, 0.1, 0.1, 0.3, years, 5000, RULES)
    assert early.passed and not late.passed
    assert late.z > early.z and late.failed()[0].startswith("edge bar")
    mean, sd = float(np.mean(r)), float(np.std(r, ddof=1))
    assert early.lower_bound_r == pytest.approx(mean - early.z * sd / math.sqrt(120), abs=1e-4)


def test_screen_other_checks() -> None:
    r = [1.0, 0.5] * 40
    ok = screen(r, 0.1, 0.1, 0.3, {"a": 1.0}, 1, RULES)
    assert ok.passed
    assert not screen(r, -0.01, 0.1, 0.3, {"a": 1.0}, 1, RULES).passed  # loses to the model
    assert not screen(r, 0.1, None, 0.3, {"a": 1.0}, 1, RULES).passed  # no validation result
    assert not screen(r, 0.1, 0.1, 0.6, {"a": 1.0}, 1, RULES).passed  # three stocks carry it
    assert not screen(r, 0.1, 0.1, 0.3, {"a": 1.0, "b": -1.0, "c": -1.0}, 1, RULES).passed
    assert not screen(r[:10], 0.1, 0.1, 0.3, {"a": 1.0}, 1, RULES).passed  # too few trades


def test_final_test_outcomes() -> None:
    assert final_test([0.5] * 5, 0.3, RULES)[0] == "waiting"
    assert final_test([-0.1] * 25, 0.3, RULES)[0] == "failed"
    status, reason = final_test([0.1] * 25, 0.3, RULES)
    assert status == "failed" and "below 50%" in reason  # collapsed to a third
    assert final_test([0.2] * 25, 0.3, RULES)[0] == "approved"


def test_entry_overlap() -> None:
    a = {"X": {"2024-01", "2024-02"}, "Y": {"2024-05"}}
    assert entry_overlap(a, a) == 1.0
    assert entry_overlap(a, {"X": {"2024-01"}}) == pytest.approx(1 / 3)
    assert entry_overlap({}, {}) == 0.0


def trending(seed: int, n: int = 700) -> pd.DataFrame:
    """SYNTHETIC: steady uptrend with gentle cycles, so a trend rule wins most trades."""
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    close = (
        100 * np.exp(0.002 * t) * (1 + 0.02 * np.sin(t / 4 + seed)) * (1 + rng.normal(0, 0.002, n))
    )
    idx = pd.Index([d.date() for d in pd.bdate_range("2022-01-03", periods=n)], dtype=object)
    frame = pd.DataFrame({"close": close}, index=idx)
    frame["open"] = frame["close"].shift(1).fillna(frame["close"])
    frame["high"] = frame[["open", "close"]].max(axis=1) * 1.002
    frame["low"] = frame[["open", "close"]].min(axis=1) * 0.998
    frame["atr"] = frame["close"] * 0.01
    frame["score"] = 50.0
    frame["rejected"] = False
    return frame


@pytest.fixture()
def setup() -> tuple[LabConfig, Universe]:
    real = load_lab_config()
    periods = real.periods.model_copy(
        update={"development_end": dt.date(2023, 6, 30), "final_test_start": dt.date(2024, 1, 2)}
    )
    approval = real.approval.model_copy(
        update={
            "min_trades": 30,
            "min_edge_vs_baseline_r": -10.0,
            "max_top3_profit_share": 1.0,
            "min_positive_years_share": 0.0,
        }
    )
    lab = real.model_copy(update={"periods": periods, "approval": approval})
    frames = {f"S{i}.NS": trending(i) for i in range(6)}
    universe = Universe("IN", frames, None, Execution(2.0, 2.0, 21, 0.0, 0.0), 0.5, 4, 70, 45)
    return lab, universe


def add(ledger: Ledger, lab: LabConfig, universe: Universe, raw: dict) -> str:
    idea = validate(raw, lab)
    dev = evaluate(idea, universe, end=lab.periods.development_end)
    base = evaluate(BASELINE, universe, end=lab.periods.development_end)
    return str(
        ledger.add_trial(idea.key, idea.as_dict(), "m", "d", "e", dev, base["expectancy_r"])["id"]
    )


def test_gate_approves_flags_copies_and_rejects(setup: tuple[LabConfig, Universe]) -> None:
    lab, universe = setup
    ledger = Ledger()
    first = add(ledger, lab, universe, {"family": "sma_trend", "params": {"window": 10}})
    copy = add(ledger, lab, universe, {"family": "sma_trend", "params": {"window": 11}})
    loser = add(
        ledger,
        lab,
        universe,
        {
            "family": "sma_trend",
            "params": {"window": 10},
            "execution": {"target_r_multiple": 4, "stop_atr_multiple": 1},
        },
    )
    last = universe.last_date()
    base = evaluate(BASELINE, universe, end=lab.periods.development_end)
    base_val = evaluate(
        BASELINE, universe, after=lab.periods.development_end, end=lab.periods.final_test_start
    )
    results = {
        g["id"]: g
        for g in run_gate(ledger, [first, copy, loser], universe, lab, last, base, base_val)
    }

    assert results[first]["result"] == "approved", results[first]
    assert ledger.get(first)["status"] == "paper" and ledger.get(first)["stage"] == "probation"
    assert results[copy]["result"] == "copy" and ledger.get(copy)["copy_of"] == first
    assert ledger.final_attempts >= 2  # each candidate that reached the final test counts once
    assert results[first]["z"] == pytest.approx(trial_z(lab.approval.alpha, 3), abs=1e-3)
    assert "final" in results[first] and results[first]["final"]["trades"] >= 20


def test_gate_waits_for_more_unseen_data_and_skips_seen_ideas(
    setup: tuple[LabConfig, Universe],
) -> None:
    lab, universe = setup
    strict = lab.model_copy(
        update={
            "approval": lab.approval.model_copy(
                update={
                    "final_test": lab.approval.final_test.model_copy(update={"min_trades": 10_000})
                }
            )
        }
    )
    ledger = Ledger()
    tid = add(ledger, strict, universe, {"family": "sma_trend", "params": {"window": 10}})
    seen = add(ledger, strict, universe, {"family": "sma_trend", "params": {"window": 30}})
    ledger.get(seen)["recent"] = {"trades": 5}  # shown before the periods were fixed
    base = evaluate(BASELINE, universe, end=strict.periods.development_end)
    results = {
        g["id"]: g
        for g in run_gate(ledger, [tid, seen], universe, strict, universe.last_date(), base, base)
    }
    assert results[tid]["result"] == "waiting" and ledger.get(tid)["status"] == "waiting"
    assert results[seen]["result"] == "not eligible" and ledger.get(seen)["final_seen"]
    # The next day the waiting idea is checked again without being proposed again.
    again = run_gate(ledger, [], universe, strict, universe.last_date(), base, base)
    assert [g["id"] for g in again] == [tid]


def test_grouped_error_counts_trades_entered_together_as_one() -> None:
    from app.core.riskdesk import clustered_standard_error

    # 50 weeks; in each, 20 trades with the same result (one market move hitting all stocks).
    weekly = [1.0 if i % 2 else -0.8 for i in range(50)]
    values = [v for v in weekly for _ in range(20)]
    groups = [f"w{i}" for i in range(50) for _ in range(20)]
    plain = statistics.stdev(values) / math.sqrt(len(values))
    grouped = clustered_standard_error(values, groups)
    assert grouped is not None
    # About sqrt(20) times larger: 1,000 trades carry the information of about 50.
    assert 4.0 < grouped / plain < 5.0
    # Independent groups of one: the same as the plain error (up to the small-sample factor).
    singles = clustered_standard_error(values, [str(i) for i in range(len(values))])
    assert singles == pytest.approx(plain, rel=0.01)
    assert clustered_standard_error([1.0, 2.0], ["a", "a"]) is None  # one group only


def test_screen_uses_the_larger_error_when_trades_are_grouped() -> None:
    rules = GateRules(0.05, 10, 0.0, 0.5, 0.5, 20, 0.5)
    weekly = [0.5 if i % 2 else -0.4 for i in range(60)]  # +0.05R a trade on average
    values = [v for v in weekly for _ in range(25)]
    groups = [f"w{i}" for i in range(60) for _ in range(25)]
    years = {"2020": 0.2, "2021": 0.1}
    plain = screen(values, 0.1, 0.1, 0.2, years, 10, rules)
    grouped = screen(values, 0.1, 0.1, 0.2, years, 10, rules, groups=groups)
    assert plain.lower_bound_r is not None and grouped.lower_bound_r is not None
    assert grouped.lower_bound_r < plain.lower_bound_r
    assert plain.passed and not grouped.passed  # 1,500 trades, but only 60 weekly bets
    assert any("grouped by entry week" in text for text, _ in grouped.checks)
