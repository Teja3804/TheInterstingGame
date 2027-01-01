"""What an outside review found on 31 Dec 2026, each with the case that shows it."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.config import REPO_ROOT, load_settings
from app.core import futures as fut
from app.core import options as core
from app.core.exit_review import kind
from app.core.futures_contracts import BASE_BPS, Contracts, build, contract_lots
from app.db import Base
from app.models import FuturesAccount
from app.services import margins, option_history, together
from app.services.futures import FuturesService
from app.services.options import OptionsService

from .test_futures import P as PARAMS
from .test_futures import day, q
from .test_options import RULES

DAYS = [d.date() for d in pd.bdate_range("2017-07-03", periods=12)]


def test_a_split_reaches_an_order_that_waits_for_the_open() -> None:
    order = fut.Order("X", "open", "long", 2, 100.0, 30.0, None, 20, "s", "r")
    fut.split_order(order, 0.5)
    assert (order.lots, order.lot, order.risk) == (2, 200.0, 15.0)


def test_two_contracts_move_the_price_more_than_one() -> None:
    quote = q(100.0, slippage_bps=BASE_BPS + 10.0)
    assert fut._slippage(PARAMS, quote, 1) == pytest.approx((BASE_BPS + 10) / 1e4)
    assert fut._slippage(PARAMS, quote, 4) == pytest.approx((BASE_BPS + 20) / 1e4)
    flat = q(100.0)
    assert fut._slippage(PARAMS, flat, 4) == PARAMS.costs.slippage_bps / 1e4


def table(lots: list[float], prices: list[float]) -> pd.DataFrame:
    """A future whose file does not state its size, as before 2024."""
    at = pd.DatetimeIndex(DAYS)
    frame = pd.DataFrame({"d": at, "sym": "X", "exp": pd.Timestamp("2017-07-27"), "i": 0})
    for name in "ohlcs":
        frame[name] = prices
    frame["n"], frame["lot"] = 50, np.nan
    frame["val"] = 50 * np.array(lots) * np.array(prices) / 1e5
    return frame


def test_contract_sizes_follow_a_split_at_once() -> None:
    lots, prices = [1200.0] * 6 + [1800.0] * 6, [600.0] * 6 + [400.0] * 6
    fut_table = table(lots, prices)
    at = pd.DatetimeIndex(DAYS)
    factor = pd.DataFrame({"X": [1.0] * 6 + [2 / 3] + [1.0] * 5}, at)
    assert contract_lots(fut_table).tolist()[6] == 1200  # the old answer: a day or two behind
    assert contract_lots(fut_table, factor).tolist() == lots


def test_real_margins_are_used_from_the_evening_they_were_published(tmp_path: Path) -> None:
    rows = [("X", 100.0, 14.2, "2020-06-03"), ("X", 100.0, 30.0, "2020-06-10")]
    rows += [("M&amp;M", 100.0, 10.6, "2019-06-05")]
    margins.add(tmp_path, pd.DataFrame(rows, columns=["sym", "p", "scan", "d"]))
    days = pd.bdate_range("2019-06-03", "2020-08-28")
    swing = pd.DataFrame(0.02, days, ["X", "M&M"])
    found = margins.rates(tmp_path, days, ["X", "M&M"], swing)
    assert np.isnan(found.at[pd.Timestamp("2020-06-02"), "X"])
    assert found.at[pd.Timestamp("2020-06-09"), "X"] == pytest.approx(17.7)
    assert found.at[pd.Timestamp("2020-06-10"), "X"] == pytest.approx(33.5)
    assert np.isnan(found.at[pd.Timestamp("2020-08-27"), "X"])  # too old to trust
    assert found.at[pd.Timestamp("2019-06-06"), "M&M"] == pytest.approx(10.6 + 5 * 2**0.5)

    at = pd.DatetimeIndex(DAYS)
    one = pd.DataFrame({"X": [1.0] * 12}, at)
    known = pd.DataFrame({"X": [np.nan] * 6 + [44.0] * 6}, at)
    made: Contracts = build(
        table([100.0] * 12, [50.0] * 12), DAYS, ["X"], one, one, one * 0.02, known
    )
    assert made.margin_pct[8, 0] == 44.0 and made.margin_pct[2, 0] == pytest.approx(23.0)
    assert (
        made.margin_known is not None
        and made.margin_known[:, 0].tolist() == [False] * 6 + [True] * 6
    )


def test_exits_are_named_by_what_caused_them() -> None:
    assert kind("risk limit") == "monthly loss limit"
    assert kind(fut.EXPIRING) == kind(fut.ENDED) == "contract about to end"
    assert kind(fut.GONE) == "left futures trading"


def test_the_past_option_test_runs_on_the_accounts_own_engine(tmp_path: Path) -> None:
    days = [d.date() for d in pd.bdate_range("2024-01-01", periods=30)]
    end = dt.date(2024, 2, 29)
    at = pd.DatetimeIndex(days)
    n = len(days)
    one = pd.DataFrame({"X": 1.0}, at)
    frame = pd.DataFrame({"d": at, "sym": "X", "exp": pd.Timestamp(end), "i": 0, "lot": 700})
    for name in "ohlcs":
        frame[name] = 1000.0
    frame["n"], frame["val"] = 500, 3500.0
    contracts = build(frame, days, ["X"], one, one * 0.02, one * 0.02)
    from app.core import option_math as om

    rows = [
        (d.isoformat(), "X", end.isoformat(), k, call, p, p, 400)
        for d in days
        for k in (980.0, 1000.0, 1020.0)
        for call in (True, False)
        if (p := om.value(1000.0, k, (end - d).days / 365, 0.3, call))
    ]
    columns = ["d", "sym", "exp", "k", "call", "o", "c", "n"]
    pd.DataFrame(rows, columns=columns).to_parquet(tmp_path / "strikes_2024.parquet")
    ranks = pd.DataFrame({"X": [0.99] * 15 + [0.5] * (n - 15)}, at)
    made = option_history.replay(
        RULES, contracts, option_history.PastPrices(contracts, tmp_path), ranks
    )
    assert [(f.action, f.kind, f.strike) for f in made.fills] == [
        ("open", "put", 1000.0),
        ("close", "put", 1000.0),
    ]
    assert made.fills[1].reason == core.FADED and (made.fills[1].pnl or 0) > 0  # only time passed
    result = option_history.measure(made, RULES.capital, "2024-02")
    assert result["avg_month"] * 2 == pytest.approx(made.points[-1].equity - RULES.capital)
    # A strike left far behind is still priced, never below what it is worth at once.
    prices = option_history.PastPrices(contracts, tmp_path)
    prices.move_to(3)
    far = prices.bar("X", end, 1250.0, "put")
    assert far is not None and far.close > 240


def test_all_accounts_together_count_a_stock_once() -> None:
    settings = load_settings(REPO_ROOT / "config")
    trader = FuturesService(settings, research=None)  # type: ignore[arg-type]
    seller = OptionsService(settings, trader, "plain")
    long = fut.Position(
        "X.NS", "long", 1, 100.0, "2026-12-31", 1000.0, 900.0, None, 2e4, "s", "r", 20, mark=1000.0
    )
    put = core.Position(
        "X.NS", "put", 1000.0, "2027-01-25", 1, 100.0, "2026-12-31", 30.0, 30.0, 0.3, 2e4, 20.0, 1000.0,
        0.3, 1000.0, 500.0, "r", rate_pct=20.0,
    )  # fmt: skip
    one, two = fut.new_state(trader.params), core.State(cash=2e6)
    one.positions["X.NS"], two.positions["X.NS"] = long, put
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        empty = together.page({"plain": trader}, {"plain": seller}, db, dt.datetime(2026, 12, 31))
        assert empty["as_of"] is None and empty["stocks"] == []
        for key, state in ((trader.cfg.account_key, one), (seller.key, two)):
            db.add(
                FuturesAccount(
                    key=key,
                    opened_session=day(0),
                    last_session=dt.date(2026, 12, 31),
                    state_json=json.dumps(state.to_json()),
                    history_json="{}",
                    updated_at=dt.datetime(2026, 12, 31),
                )  # fmt: skip
            )
        db.commit()
        body = together.page({"plain": trader}, {"plain": seller}, db, dt.datetime(2026, 12, 31))
    assert (body["trades"], body["different"], body["margin"]) == (2, 1, 40000)
    line = body["stocks"][0]
    assert (line["futures"], line["options"], line["gains_if"], line["worst_if"]) == (
        1, 1, "rises", "falls",
    )  # fmt: skip
    assert line["worst"] < -10000 - 7000  # the future loses 10,000; the put nearly as much
    assert body["all_wrong"] == body["market_down"] < 0 < body["market_up"]
