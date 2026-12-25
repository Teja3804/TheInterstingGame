"""NSE's files, the conditions built from them, and the nightly ranking, on synthetic data."""

from __future__ import annotations

import datetime as dt
import random
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app import nse as job
from app.core import ranker
from app.core.nse_panels import INDEXES, Nse, build, chain
from app.core.ranker_words import MARKET, WORDS, phrase, rule_words, stands_out
from app.providers import nse
from app.services import nse_model

STOCKS = 24


def tables(days: pd.DatetimeIndex) -> dict[str, pd.DataFrame]:
    """Futures of STOCKS companies and the Nifty; S0 drifts up, S1 down, S2 splits 1:5."""
    rng = random.Random(5)
    fut, opt, dlv, part = [], [], [], []
    names = ["NIFTY", *(f"S{i}" for i in range(STOCKS))]
    price = dict.fromkeys(names, 1000.0)
    lot = dict.fromkeys(names, 500)
    ends = pd.date_range(days[0], days[-1] + pd.Timedelta(days=120), freq="ME")
    for n, d in enumerate(days):
        live = [e for e in ends if e >= d][:3]
        for s in names:
            drift = {"S0": 0.004, "S1": -0.004}.get(s, 0.0)
            before = price[s]
            if s == "S2" and n == 300:
                before, lot[s] = before / 5, lot[s] * 5
            o = before * (1 + rng.gauss(0, 0.004))
            c = before * (1 + drift + rng.gauss(0, 0.012))
            price[s] = c
            for i, e in enumerate(live):
                up = 1 + 0.004 * i
                h, low = max(o, c) * 1.003 * up, min(o, c) * 0.997 * up
                traded = rng.randint(500, 900)
                value = traded * lot[s] * (h + low + c * up) / 3 / 1e5
                row = (s, e, o * up, h, low, c * up, c * up, traded, value, 1e6, lot[s], c, i, d)
                fut.append(row)
            opt.append({"sym": s, "d": d, "oexp": live[0], "ac_s": c * 0.02, "ap_s": c * 0.02})
            dlv.append((s, 1e5, rng.uniform(20, 60), d))
        for who in ("FII", "Client", "Pro"):
            part.append((who, str(rng.randint(10, 99)), str(rng.randint(10, 99)), d))
    columns = ["sym", "exp", "o", "h", "l", "c", "s", "n", "val", "oi", "lot", "u", "i", "d"]
    options = pd.DataFrame(opt)
    for name in ("oi", "n", "val"):
        options[name + "_c"], options[name + "_p"] = 100.0, 90.0
    for name in ("ac", "ap", "oc", "op", "mc", "mp"):
        options[name + "_k"] = 1000.0
    options["oc_s"] = options["op_s"] = 5.0
    out = {
        "fut": pd.DataFrame(fut, columns=columns),
        "opt": options,
        "dlv": pd.DataFrame(dlv, columns=["sym", "vol", "dlv", "d"]),
        "part": pd.DataFrame(
            part, columns=["Client Type", "Future Index Long", "Future Index Short", "d"]
        ),
    }
    for frame in out.values():
        frame["d"] = pd.to_datetime(frame["d"]).dt.date.astype(str)
    return out


def make(raw: dict[str, pd.DataFrame], until: str = "9999") -> Nse:
    cut = {k: v[v["d"] <= until] for k, v in raw.items()}
    days = pd.DatetimeIndex(pd.to_datetime(sorted(cut["fut"]["d"].unique())))
    vix = pd.Series(15 + 5 * np.sin(np.arange(len(days)) / 30), days)
    return build(cut["fut"], cut["opt"], cut["dlv"], cut["part"], vix)


@pytest.fixture(scope="module")
def raw() -> dict[str, pd.DataFrame]:
    return tables(pd.bdate_range("2022-01-03", "2025-06-30"))


@pytest.fixture(scope="module")
def data(raw: dict[str, pd.DataFrame]) -> Nse:
    return make(raw)


def test_a_split_is_not_a_fall_and_a_crash_is(raw: dict[str, pd.DataFrame], data: Nse) -> None:
    moves = data.close["S2"].pct_change().dropna()
    assert moves.abs().max() < 0.15
    assert data.factor["S2"].min() == pytest.approx(0.2)
    crash = raw["fut"][raw["fut"]["sym"] == "S3"].copy()
    crash["d"], late = pd.to_datetime(crash["d"]), crash["d"] >= "2024-01-02"
    crash.loc[late, ["o", "h", "l", "c", "s", "val"]] *= 0.4  # same contract size: a real fall
    g = chain(crash)
    assert (g["factor"] == 1).all()
    assert (g["px"] / g["px0"] - 1).min() < -0.5


def test_conditions_and_scores_never_use_later_data(
    raw: dict[str, pd.DataFrame], data: Nse
) -> None:
    cut = data.days[-45]
    early = make(raw, str(cut.date()))
    for name, frame in data.stock.items():
        pd.testing.assert_frame_equal(
            frame.loc[:cut], early.stock[name], check_freq=False, obj=name, atol=1e-9
        )
    for name, series in data.market.items():
        pd.testing.assert_series_equal(
            series.loc[:cut], early.market[name], check_freq=False, obj=name, atol=1e-9
        )
    own, _ = ranker.stock_scores(data, 2023)
    own_early, _ = ranker.stock_scores(early, 2023)
    pd.testing.assert_frame_equal(own.loc[:cut], own_early, check_freq=False, atol=1e-5)
    full = ranker.model_scores(data, own)
    part = ranker.model_scores(early, own_early)
    pd.testing.assert_frame_equal(full.loc[:cut], part, check_freq=False, atol=1e-5)


def test_the_ranking_finds_a_real_pattern(data: Nse) -> None:
    own, rules = ranker.stock_scores(data, 2023)
    placed = ranker.ranks(ranker.model_scores(data, own)).iloc[-120:]
    assert placed["S0"].mean() > 0.8 and placed["S1"].mean() < 0.2
    assert rules["S0"][0].effect > 0 > rules["S1"][0].effect
    signals = ranker.strengths(data, ranker.model_scores(data, own), 3)
    assert (signals["S0"].iloc[-120:] >= 0).all() and not set(INDEXES) & set(signals)
    assert (signals.ne(0).sum(axis=1) <= 6).all()
    only = ranker.strengths(data, ranker.model_scores(data, own), 3, ["S4", "S5"])
    assert set(only.columns) == {"S4", "S5"}


def test_every_condition_has_plain_words(data: Nse) -> None:
    assert set(data.stock) == set(WORDS)
    assert set(data.market) == set(MARKET)
    assert phrase("*vix-") == "when India VIX is low" and phrase("*Mar") == "in Mar"
    rule = ranker.Rule("dist5-", "*mvol+", 5, -0.2, 90, -2.0)
    assert rule_words(rule).startswith("Short for 5 days: far below its 5-day average and in jumpy")
    text = stands_out({"ret5": -0.5, "ret10": -0.49, "iv": 0.45, "liq": 0.5, "dlv": float("nan")})
    assert text == "one of the week's biggest fallers, options expect big swings"


def test_a_new_day_is_added_once(tmp_path: Path, raw: dict[str, pd.DataFrame]) -> None:
    last = raw["fut"]["d"].max()
    old = {k: v[v["d"] < last] for k, v in raw.items()}
    for name, frame in old.items():
        frame.to_parquet(tmp_path / f"{name}_2025.parquet", index=False)
    day = dt.date.fromisoformat(last)
    new = nse.NseDay(*(raw[k][raw[k]["d"] == last] for k in ("fut", "opt", "dlv", "part")))
    for _ in range(2):
        nse_model.add_day(tmp_path, day, new)
    assert nse_model.stored_days(tmp_path)[-1] == day
    assert len(nse_model.read_table(tmp_path, "fut")) == len(raw["fut"])


def test_both_layouts_of_the_contract_file() -> None:
    old = pd.DataFrame(
        {
            "INSTRUMENT": ["FUTSTK", "FUTSTK", "OPTSTK", "OPTSTK"],
            "SYMBOL": "ABC",
            "EXPIRY_DT": ["29-Jan-2015", "26-Feb-2015", "29-Jan-2015", "29-Jan-2015"],
            "STRIKE_PR": [0, 0, 100, 100],
            "OPTION_TYP": ["XX", "XX", "CE", "PE"],
            **{k: [100.0, 101.0, 3.0, 2.0] for k in ("OPEN", "HIGH", "LOW", "CLOSE", "SETTLE_PR")},
            "CONTRACTS": 10,
            "VAL_INLAKH": 5.0,
            "OPEN_INT": 1000,
        }
    )
    table = nse.parse_contracts(old)
    day = dt.date(2015, 1, 1)
    futures = nse.futures_table(table, day)
    assert list(futures["i"]) == [0, 1] and list(futures["c"]) == [100.0, 101.0]
    options = nse.options_table(table, futures, day).iloc[0]
    assert (options["ac_s"], options["ap_s"], options["oi_c"]) == (3.0, 2.0, 1000)
    assert "fo01JAN2015bhav" in nse.contract_path(day)
    assert "BhavCopy_NSE_FO_0_0_0_20261221" in nse.contract_path(dt.date(2026, 12, 21))


def test_a_ranking_is_due_only_after_the_evening_files(tmp_path: Path) -> None:
    feed = tmp_path / "feed.json"
    noon, night = (dt.datetime(2026, 12, 21, h, tzinfo=dt.UTC) for h in (11, 14))
    cfg = job.get_settings().futures
    assert cfg is not None
    ours = {"version": ranker.VERSION, "picked_by": nse_model.picked_by(cfg)}
    nse_model.write_feed(feed, {**ours, "day": "2026-12-18"})
    assert not job.due(feed, noon) and job.due(feed, night)
    nse_model.write_feed(feed, {**ours, "day": "2026-12-21"})
    assert not job.due(feed, night)
    nse_model.write_feed(feed, {"version": "old", "day": "2026-12-21"})
    assert job.due(feed, night)  # a new model version ranks again


def test_a_download_cut_off_half_way_is_tried_again(monkeypatch: pytest.MonkeyPatch) -> None:
    import http.client

    from app.providers import nse as reader

    class Reply:
        def __init__(self, whole: bool) -> None:
            self.whole = whole

        def __enter__(self) -> Reply:
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def read(self) -> bytes:
            if not self.whole:
                raise http.client.IncompleteRead(b"half", 4)
            return b"whole"

    replies = [Reply(False), Reply(True)]
    monkeypatch.setattr(reader.time, "sleep", lambda _: None)
    monkeypatch.setattr(reader.urllib.request, "urlopen", lambda *a, **k: replies.pop(0))
    assert reader._get("some/file") == b"whole"
