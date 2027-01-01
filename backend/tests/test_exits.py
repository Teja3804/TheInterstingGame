"""The exit department: rules, what happens after an exit, replacements, the page, the debate."""

from __future__ import annotations

import datetime as dt
import json
import random
import time
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from sqlalchemy.orm import Session

from app.core.exit_review import (
    Trade,
    judge,
    mean_and_t,
    replacements,
    rivals,
    study,
    timing,
    trades_from,
)
from app.core.exits import ExitRule, leaving, offers_from, resting
from app.core.futures import LONG, SHORT, Fill, Play, Position, Signal
from app.core.futures_contracts import Contracts
from app.core.futures_contracts import build as build_contracts
from app.core.futures_strategies import Panels
from app.council.clients import Reply
from app.lab import exit_lab
from app.services import nse_model
from app.services.exit_review import Followed, exit_plan, follow, verdict
from tests.test_futures import FuturesService, account, make_feed, panels, plan
from tests.test_lab import FakeMember

__all__ = ["account", "panels", "plan"]  # fixtures

RULE = {"p": ExitRule(keep_rank=0.65)}


def held(side: str, mark: float = 100.0, best: float = 0.0) -> dict[str, Position]:
    sign = 1 if side == LONG else -1
    p = Position("A", side, 1, 10, "", 100, 100 - 10 * sign, None, 0, "p", "", 20, mark=mark)
    p.best = best
    return {"A": p}


def rule(**k: Any) -> dict[str, ExitRule]:
    return {"p": ExitRule(**{"keep_rank": 0.65, **k})}


# -- when to leave ----------------------------------------------------------------------------


def test_a_faded_rank_closes_both_sides() -> None:
    assert leaving(held(LONG), [{"A": 0.7}], RULE) == {}
    assert leaving(held(LONG), [{"A": 0.6}], RULE) == {"A": "no longer ranked well"}
    assert leaving(held(SHORT), [{"A": 0.3}], RULE) == {}
    assert leaving(held(SHORT), [{"A": 0.4}], RULE) == {"A": "no longer ranked well"}
    assert leaving(held(LONG), [{}], RULE) == {"A": "left the ranking"}
    assert leaving(held(LONG), [{}], {"other": ExitRule()}) == {}


def test_waiting_for_confirmation_and_for_a_missing_rank() -> None:
    twice = rule(confirm=2)
    assert leaving(held(LONG), [{"A": 0.6}, {"A": 0.9}], twice) == {}
    assert leaving(held(LONG), [{"A": 0.6}], twice) == {}  # only one evening known
    assert leaving(held(LONG), [{"A": 0.6}, {"A": 0.5}], twice) != {}
    assert leaving(held(LONG), [{}, {"A": 0.9}], rule(unranked=2)) == {}
    assert leaving(held(LONG), [{}, {}], rule(unranked=2)) == {"A": "left the ranking"}


def test_winners_and_losers_can_have_their_own_limit() -> None:
    longer = rule(winner_slack=0.2, winner_from=1)
    assert leaving(held(LONG), [{"A": 0.5}], longer, {"A": 115.0}) == {}
    assert leaving(held(LONG), [{"A": 0.5}], longer, {"A": 105.0}) != {}
    assert leaving(held(SHORT), [{"A": 0.32}], rule(loser_slack=-0.1), {"A": 103.0}) != {}


def test_a_trailing_exit_uses_the_best_close() -> None:
    assert leaving(held(LONG, 112, best=125), [{"A": 0.9}], rule(trail=1)) != {}
    assert leaving(held(LONG, 118, best=125), [{"A": 0.9}], rule(trail=1)) == {}


def test_a_swap_needs_a_clearly_better_replacement() -> None:
    lead = rule(swap_lead=0.2)
    assert leaving(held(LONG), [{"A": 0.6}], lead, offers={LONG: [0.75]}) == {}
    assert leaving(held(LONG), [{"A": 0.6}], lead, offers={LONG: [0.75, 0.85]}) != {}
    assert leaving(held(LONG), [{"A": 0.6}], lead, offers={SHORT: [0.99]}) == {}
    # On the wrong half of the ranking it goes in any case.
    assert leaving(held(LONG), [{"A": 0.4}], lead, offers={}) != {}
    play = Play("p", "p", 2, None, 5)
    signals = [Signal("B", LONG, 1, play), Signal("C", SHORT, 1, play), Signal("A", LONG, 1, play)]
    offers = offers_from(signals, {"A": 0.9, "B": 0.95, "C": 0.1}, {"A"})
    assert offers == {LONG: [0.95], SHORT: [0.9]}


def test_a_loser_rests_before_it_is_opened_again() -> None:
    signal = Signal("A", LONG, 1, Play("p", "p", 2, None, 5))
    assert resting({("A", LONG): 3}, rule(cooldown=5), signal)
    assert not resting({("A", LONG): 5}, rule(cooldown=5), signal)
    assert not resting({("A", SHORT): 1}, rule(cooldown=5), signal)
    assert not resting({("A", LONG): 0}, RULE, signal)


# -- replacements: the owner's Reliance, SBI, Tata Motors example ---------------------------------


def trade(symbol: str, opened: str, closed: str | None, pnl: float | None, **k: Any) -> Trade:
    exit_price = None if closed is None else 100.0
    side = k.pop("side", LONG)
    return Trade(symbol, side, 10, 1, opened, 100, "", "p", closed, exit_price, pnl, **k)


def test_the_owners_comparison_rule() -> None:
    reliance = trade("RELIANCE", "2026-01-01", "2026-01-05", 500)
    sbi = trade("SBI", "2026-01-05", "2026-01-12", 200)
    tata = trade("TATA", "2026-01-12", None, None)
    trades = [reliance, sbi, tata]
    links = replacements(trades)
    assert links == {sbi.key: reliance.key, tata.key: sbi.key}
    # Reliance would have made more than SBI did: compare Tata with both.
    both = rivals(trades, links, lambda old, new: 900.0)
    assert both[sbi.key] == [reliance.key] and both[tata.key] == [sbi.key, reliance.key]
    # SBI did better: compare Tata with SBI alone.
    assert rivals(trades, links, lambda old, new: 100.0)[tata.key] == [sbi.key]


def test_a_place_goes_to_the_same_side_first_and_a_stop_is_replaced_later() -> None:
    trades = [
        trade("L", "2026-01-01", "2026-01-06", 1),
        trade("S", "2026-01-01", "2026-01-06", 1, side=SHORT),
        trade("STOPPED", "2026-01-01", "2026-01-06", -1, reason="stop"),
        trade("NEW_S", "2026-01-06", None, None, side=SHORT),
        trade("NEW_L", "2026-01-06", None, None),
        trade("EXTRA", "2026-01-06", None, None),
        trade("NEXT", "2026-01-07", None, None),
        trade("LATE", "2026-01-30", None, None),
    ]
    links = {k.split("|")[0]: v.split("|")[0] for k, v in replacements(trades).items()}
    assert links == {"NEW_S": "S", "NEW_L": "L", "NEXT": "STOPPED"}


# -- following and judging ------------------------------------------------------------------------


def fill(
    day: str, symbol: str, action: str, price: float, pnl: float | None = None
) -> dict[str, Any]:
    return vars(
        Fill(day, symbol, action, LONG, 1, 10, price, 0, pnl, "p", "time limit", "2026-01-27")
    )


def quote(close: float, end: str = "2026-01-27", **more: float) -> dict[str, Any]:
    contracts = {end: [close, close, close, close, 10]}
    contracts |= {k.replace("_", "-"): [v, v, v, v, 10] for k, v in more.items() if k[0] == "2"}
    return {"factor": more.get("factor", 1.0), "contracts": contracts}


def test_the_path_after_an_exit_survives_splits_and_a_new_contract() -> None:
    trades = trades_from(
        [fill("2026-01-01", "A", "open", 90), fill("2026-01-05", "A", "close", 100, 100)]
    )
    nxt = "2026-02-24"
    days = {
        "2026-01-02": {"quotes": {"A": quote(80)}},  # before the exit: not part of it
        "2026-01-05": {"quotes": {"A": quote(101, **{nxt: 202.0})}},
        "2026-01-06": {"quotes": {"A": quote(220, nxt)}},  # the old contract is gone: +8.9%
        "2026-01-07": {"quotes": {"A": quote(55, nxt, factor=0.25)}},  # 1:4 split, no change
    }
    after: dict[str, Any] = {}
    assert follow(after, trades, days, 60)
    path = after[trades[0].key]["path"]
    assert [p[0] for p in path] == ["2026-01-05", "2026-01-06", "2026-01-07"]
    assert [p[2] for p in path] == pytest.approx([101, 110, 110])
    assert not follow(after, trades, days, 60)  # nothing new: nothing changes


def test_the_verdict_waits_for_enough_exits() -> None:
    assert judge(4.0, 3, 10, 1.0) == "waiting" and judge(4.0, 10, 10, 1.0) == "too early"
    assert judge(-4.0, 12, 10, 1.0) == "right" and judge(0.5, 12, 10, 1.0) == "no difference"
    assert timing(5.0, 9.0, 3, 30) == "too few exits"
    assert timing(1.0, 2.5, 40, 30) == "too early" and timing(-1.0, -2.5, 40, 30) == "right"
    assert timing(0.2, 0.5, 40, 30) == "no pattern"
    mean, t = mean_and_t([1, 1, 3, 3, 2, 2], ["a", "a", "b", "b", "c", "c"])
    assert mean == 2 and t == pytest.approx(3.4641, abs=1e-3)  # three groups, not six numbers


DAYS = [dt.date(2026, 1, 1) + dt.timedelta(days=n) for n in range(80)]


def real(prices: dict[str, list[float]]) -> Contracts:
    """One far contract per stock at the given real prices."""
    end = pd.Timestamp("2026-06-30")
    rows = [
        {"sym": s, "exp": end, "d": pd.Timestamp(d), "i": 0, "n": 100, "oi": 1, "u": c, "lot": 10}
        | dict.fromkeys("ohlcs", c)
        | {"val": 100 * 10 * c / 1e5}
        for s, values in prices.items()
        for d, c in zip(DAYS, values, strict=True)
    ]
    flat = pd.DataFrame(1.0, pd.DatetimeIndex(DAYS), list(prices))
    return build_contracts(pd.DataFrame(rows), DAYS, list(prices), flat, 0.02 * flat, 0.02 * flat)


def studied(actual: dict[str, list[float]], scale: dict[str, float], stop: bool = False) -> Any:
    """40 trades in A, each replaced by one in B. The long series has its own scale per stock."""
    series = pd.DataFrame({s: [scale[s] * v for v in p] for s, p in actual.items()}, index=DAYS)
    runs = []
    for shift in range(40):
        a, b, c = (DAYS[shift + n].isoformat() for n in (0, 5, 6))
        old = [
            fill(a, "A", "open", actual["A"][shift]),
            fill(b, "A", "close", actual["A"][shift + 5], 5),
        ]
        if stop:
            old[1]["reason"] = "stop"
        new = fill(c if stop else b, "B", "open", actual["B"][shift + (6 if stop else 5)])
        runs.append([Fill(**{**f, "contract": "2026-06-30"}) for f in (*old, new)])
    return study(runs, series, series, real(actual), "2026-01-20")


def test_the_study_measures_from_the_exit_price() -> None:
    rising = {"A": [100.0 + n for n in range(80)], "B": [100.0] * 80}
    out = studied(rising, {"A": 1, "B": 1})
    every, swap = out["after"][0], out["swaps"][0]
    known = [100 * 10 / (105 + s) for s in range(40)]
    assert every["moves"][3]["mean"] == pytest.approx(sum(known) / 40, abs=0.01)
    assert swap["moves"][1]["new"] == 0 and swap["moves"][1]["better"] == 0
    assert out["runs"] == 40 and out["exits"] == 1  # trades of one run, averages of all


def test_the_study_does_not_mix_real_prices_with_the_long_series() -> None:
    """A price that never moves gives zero, whatever scale the long series has."""
    flat = {"A": [800.0] * 80, "B": [25.0] * 80}
    out = studied(flat, {"A": 0.01, "B": 40.0})
    assert all(m["mean"] == 0 for g in out["after"] for m in g["moves"])
    assert all(m["old"] == m["new"] == 0 for g in out["swaps"] for m in g["moves"])


def test_stops_are_in_the_swap_study_and_unknown_days_are_not_losses() -> None:
    better = {"A": [100.0] * 80, "B": [100.0 + n for n in range(80)]}
    out = studied(better, {"A": 3, "B": 5}, stop=True)
    group = {g["group"]: g for g in out["swaps"]}["stop reached"]
    assert group["moves"][0]["better"] == 1
    # The last swaps have no price 60 days on: they must not count as swaps that did worse.
    series = pd.DataFrame(better, index=DAYS)
    late = [
        Fill(**{**f, "contract": "2026-06-30"})
        for n in range(34, 70)
        for f in (
            fill(DAYS[n].isoformat(), f"A{n}", "open", 100),
            fill(DAYS[n + 5].isoformat(), f"A{n}", "close", 100, 5),
            fill(DAYS[n + 5].isoformat(), f"B{n}", "open", better["B"][n + 5]),
        )
    ]
    names = {f"{x}{n}": better[x] for n in range(34, 70) for x in "AB"}
    wide = pd.concat({k: series[k[0]] for k in names}, axis=1)
    moves = study([late], wide, wide, real(names), "2026-01-20")["swaps"][0]["moves"]
    assert [m["better"] for m in moves] == [1, 1, 1]


def test_a_jumpy_stock_needs_a_bigger_move_and_a_better_replacement_counts() -> None:
    trades, after = [], {}
    for n in range(12):
        day = (dt.date(2026, 1, 5) + dt.timedelta(days=7 * n)).isoformat()
        t = trade(f"S{n}", "2026-01-01", day, 1)
        trades.append(t)
        path = [[day, 100, 100], *([f"{day}x{k}", 102 + n % 3, 102 + n % 3] for k in range(10))]
        after[t.key] = {"path": path, "swing_pct": 1.0 if n < 6 else 6.0}
    view = Followed(trades, after, {}, None)
    assert view.band(trades[0], 10, 1.0, 0.25) == 1.0
    assert view.band(trades[-1], 10, 1.0, 0.25) == pytest.approx(4.74, abs=0.01)
    seen = verdict(view, 10, 1.0, 5, 0.25)
    assert seen["state"] == "too early"
    assert (seen["too_early"], seen["no_difference"]) == (6, 6)
    covered = verdict(view, 10, 1.0, 5, 0.25, {t.key: 40.0 + n for n, t in enumerate(trades)})
    assert covered["state"] == "worth it" and covered["swaps_ahead"] == 546
    # One lucky replacement, or a few, or gains no better than luck excuse nothing.
    one = {trades[0].key: 1.0}
    luck = {t.key: 500.0 if n == 0 else -40.0 for n, t in enumerate(trades)}
    for thin in (one, {t.key: 50.0 + n for n, t in enumerate(trades[:4])}, luck):
        assert verdict(view, 10, 1.0, 5, 0.25, thin)["state"] == "too early"


# -- the account and its page ------------------------------------------------------------------


def test_the_page_follows_exits_and_compares_replacements(
    account: tuple[FuturesService, Path, Any], panels: Panels, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, path, db_engine = account
    with Session(db_engine) as db:
        for end in range(-14, 0):
            feed = (
                make_feed(panels, 1, end if end < -1 else None)
                if end == -14
                else feed_to(panels, end)
            )
            nse_model.write_feed(path, feed)
            now = dt.datetime.combine(dt.date.fromisoformat(feed["day"]), dt.time(14), dt.UTC)
            service.update(db, now)
        body = service.exits_payload(db, now)
        page = service.payload(db, now)
    assert body["exits"] and body["comparisons"]
    for e in body["exits"]:
        assert e["path"][0][0] == e["closed"] and e["sessions"] == len(e["path"]) - 1
        assert e["move_pct"] == pytest.approx(e["path"][-1][1], abs=0.01)
        sign = 1 if e["side"] == LONG else -1
        gain = sign * (e["price"] - e["exit_price"]) * e["shares"]
        assert e["kept_gain"] == pytest.approx(gain, abs=0.01 * e["shares"] + 1)
    sold = {e["symbol"] for e in body["exits"]}
    for c in body["comparisons"]:
        assert c["rivals"][0]["direct"] and {r["symbol"] for r in c["rivals"]} <= sold
        assert all(r["gain"] is not None for r in c["rivals"])
    assert body["verdict"]["exits"] == len(body["exits"])
    assert body["verdict"]["state"] == "too few exits"
    replaced = [o["exit_check"] for o in page["orders"] if o["action"] == "open"]
    assert all(r is not None for r in replaced)
    json.dumps(body, allow_nan=False)


def feed_to(panels: Panels, end: int) -> dict[str, Any]:
    return make_feed(panels, 15 + end, end if end < -1 else None)


def test_an_approved_exit_rule_reaches_the_account(
    account: tuple[FuturesService, Path, Any], tmp_path: Path, plan: Any
) -> None:
    service, path, _ = account
    assert service.exit_plan().rule.keep_rank == 0.65
    change = {"rule": {"keep_rank": 0.8, "confirm": 2.0, "stop_atr": 4.0, "target_r": 0.0}}
    path.parent.mkdir(parents=True, exist_ok=True)
    (path.parent / "futures-exits.json").write_text(json.dumps(change), encoding="utf-8")
    now = service.exit_plan()
    assert (now.rule.keep_rank, now.rule.confirm, now.stop_atr) == (0.8, 2, 4.0)
    assert now.target_r is None and service.book()[-1][0].stop_atr == 4.0
    assert service._exit_rules()["ranking"].keep_rank == 0.8
    assert exit_plan(plan.plays[0], approved=False).rule.keep_rank == 0.65


# -- the models' debate --------------------------------------------------------------------------


def answer(**settings: float) -> str:
    return "```json\n" + json.dumps({"rule": settings, "why": "a reason"}) + "\n```"


LAST = "TIMING: about right.\n**WRONG:** nothing clear.\nPREVENT: keep the rule."


def fake_test(best: float) -> Any:
    """A bench where only keep_rank 0.8 helps, by `best` percent a month."""

    def test(p: Any) -> dict[str, Any]:
        extra = best if p.rule.keep_rank == 0.8 else -0.2 if p.rule.keep_rank != 0.65 else 0.0
        rng = random.Random(1)
        months = {
            f"{y}-{m:02d}": rng.gauss(1, 3) + extra * (1 + 0.1 * (m % 2))
            for y in range(2012, 2027)
            for m in range(1, 13)
        }
        return {"months": months, "worst_fall_pct": 25.0, "trades": 100, "win_rate": 0.5}

    return test


def test_the_debate_runs_until_nothing_is_new_and_the_gate_decides(
    plan: Any, tmp_path: Path
) -> None:
    a = FakeMember("openrouter/a:free", [answer(keep_rank=0.8), "none", "none", "none", LAST])
    b = FakeMember(
        "openrouter/b:free",
        [
            answer(keep_rank=0.8) + answer(keep_rank=9) + answer(magic=1),
            "none",
            "none",
            "none",
            LAST,
        ],
    )
    busy = FakeMember("openrouter/c:free", [None, answer(keep_rank=0.5), "none", "none", LAST])
    gone = FakeMember("openrouter/d:free", [None])
    gone.ask = lambda _p: Reply(None, "HTTP 404: account xyz", 0.0)  # type: ignore[method-assign]
    record = exit_lab.run_day(
        tmp_path,
        "2026-12-24",
        plan,
        fake_test(1.0),
        {},
        None,
        [a, b, busy, gone],
        rng=random.Random(1),
    )
    assert [t["change"] for t in record["tests"]] == [{"keep_rank": 0.8}, {"keep_rank": 0.5}]
    assert record["rounds"] == 4 and len(record["rejected"]) == 3
    seats = (tmp_path / "days" / "2026-12-24" / "seats.json").read_text()
    assert "asked again" in seats and "left the debate" in seats and "xyz" not in seats
    assert len(record["members"]) == 3 and record["invited"] == 4
    assert [t["gate"]["result"] for t in record["tests"]] == ["approved", "rejected"]
    assert next(iter(record["conclusions"].values()))["wrong"] == "nothing clear."
    exit_lab.export(tmp_path, tmp_path / "out", "me/repo")
    saved = json.loads((tmp_path / "out" / "futures-exits.json").read_text())
    assert saved["rule"] == {"keep_rank": 0.8} and saved["debate"]["approved"] == "X001"
    # The judge can undo it, and the models read the lesson next time.
    verdict = {"message": "Not convincing.", "undo": True, "lesson": "One year made it all."}
    exit_lab.record_judgement(tmp_path, "2026-12-24", verdict)
    ledger = exit_lab.load_ledger(tmp_path)
    assert ledger["approved"] is None and "One year" in ledger["lessons"][0]


def test_a_lucky_rule_is_not_approved_and_requests_are_respected(plan: Any, tmp_path: Path) -> None:
    class Counted(FakeMember):
        requests = 0

        def ask(self, prompt: str) -> Any:
            self.requests += 1
            assert "unseen" not in prompt.replace("unseen months", "")
            return super().ask(prompt)

    members = [
        Counted(
            f"openrouter/{n}:free",
            [answer(keep_rank=0.7 + i / 100), answer(keep_rank=0.8)] + [LAST] * 5,
        )
        for i, n in enumerate("ab")
    ]
    noisy = fake_test(0.0)

    def left() -> float:
        return 5 - sum(m.requests for m in members)

    record = exit_lab.run_day(
        tmp_path, "2026-12-24", plan, noisy, {}, None, members, left, random.Random(1)
    )
    assert record["requests"] <= 5 and record["approved"] is None
    assert exit_lab.load_ledger(tmp_path)["approved"] is None
    with pytest.raises(ValueError, match="already ran"):
        exit_lab.run_day(tmp_path, "2026-12-24", plan, noisy, {}, None, members)


def test_every_free_model_gets_a_seat() -> None:
    live = ["~x/latest:free", "new/one:free", "b/known:free", "tiny/m:free", "paid/x"]
    got = exit_lab.seats(["a/gone:free", "b/known:free"], live, ["tiny/m:free"], 12)
    assert got == ["b/known:free", "new/one:free"]


def test_a_hanging_model_does_not_hold_up_the_others() -> None:
    slow, quick = FakeMember("openrouter/s:free", []), FakeMember("openrouter/q:free", ["hello"])
    slow.ask = lambda _p: time.sleep(5) or Reply("late", None, 5)  # type: ignore[method-assign]
    start = time.monotonic()
    out = exit_lab._ask([slow, quick], {slow.name: "", quick.name: ""}, 0.2)
    assert time.monotonic() - start < 2
    assert out[slow.name].text is None and out[quick.name].text == "hello"
    assert exit_lab._busy(out[slow.name].error)
