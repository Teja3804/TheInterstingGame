"""The rankings of the two PAPER accounts that also read company results and block deals: the plain
one and the world-aware one, each with app.core.events on top, in their own small files.

They are made after the rankings they stand on, and again when those change. If NSE's website does
not answer, there is no new file and the two accounts wait; the others are never held back."""

from __future__ import annotations

import calendar
import datetime as dt
import json
import logging
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import pandas as pd

from app.config import FuturesConfig, FuturesEventsConfig
from app.core import events, ranker
from app.core.futures_contracts import Contracts
from app.core.nse_panels import INDEXES, RENAMED, Nse
from app.services import nse_model, world_model

logger = logging.getLogger(__name__)

EVENTS_FEED = "futures-events.json"
WORLD_EVENTS_FEED = "futures-world-events.json"
VERSION = "2026-12-29.1"  # change when the rules or their timing change
TIME_LIMIT = 45 * 60  # seconds for the downloads; the first one is the whole history
MONTHS = "events-months.json"  # which months are complete
EMPTY = {
    "meetings": {"sym": "object", "d": "datetime64[ns]", "known": "datetime64[ns]"},
    "filings": {"sym": "object", "at": "datetime64[ns]"},
    "blocks": {"sym": "object", "d": "datetime64[ns]", "net": "float64"},
}
WHEN = {"meetings": "d", "filings": "at", "blocks": "d"}


class Source(Protocol):
    def meetings(self, first: dt.date, last: dt.date) -> pd.DataFrame: ...
    def filings(self, first: dt.date, last: dt.date) -> pd.DataFrame: ...
    def blocks(self, first: dt.date, last: dt.date) -> pd.DataFrame: ...


def made_by(cfg: FuturesConfig, world: bool) -> str:
    assert cfg.events is not None
    base = world_model.made_by(cfg) if world else nse_model.picked_by(cfg)
    rules = cfg.events.model_dump(mode="json", exclude={"enabled"})
    return json.dumps([base, VERSION, rules])


# -- data ----------------------------------------------------------------------------------------


def read(state: Path, name: str) -> pd.DataFrame:
    path = state / f"events-{name}.parquet"
    if not path.exists():
        return pd.DataFrame({k: pd.Series(dtype=t) for k, t in EMPTY[name].items()})
    out: pd.DataFrame = pd.read_parquet(path)
    return out


def _month(year: int, month: int) -> tuple[dt.date, dt.date]:
    return dt.date(year, month, 1), dt.date(year, month, calendar.monthrange(year, month)[1])


def refresh(
    state: Path, source: Source, cfg: FuturesEventsConfig, names: set[str], today: dt.date
) -> None:
    """Add the months not stored yet. The last month, this one and the next (meetings already
    announced) are always read again. A download cut short goes on where it stopped."""
    path = state / MONTHS
    done: dict[str, list[str]] = json.loads(path.read_text()) if path.exists() else {}
    began = time.monotonic()
    this = today.year * 12 + today.month - 1
    first = cfg.history_from.year * 12 + cfg.history_from.month - 1
    try:
        for name in EMPTY:
            known = set(done.get(name, []))
            fresh: list[pd.DataFrame] = []
            read_months: list[pd.Period] = []
            try:
                for m in range(first, this + (2 if name == "meetings" else 1)):
                    start, end = _month(m // 12, m % 12 + 1)
                    key = f"{start:%Y-%m}"
                    if key in known and m < this - 1:
                        continue
                    if time.monotonic() - began > TIME_LIMIT:
                        raise TimeoutError(f"the download of {name} is not complete yet")
                    found = getattr(source, name)(
                        start, end if name == "meetings" else min(end, today)
                    )
                    found["sym"] = found["sym"].replace(
                        {old: new for old, new in RENAMED.items() if new in names}
                    )
                    fresh.append(found[found["sym"].isin(names)])
                    read_months.append(pd.Period(key, freq="M"))
                    known.add(key)
            finally:
                if fresh:
                    old = read(state, name)
                    keep = old[~old[WHEN[name]].dt.to_period("M").isin(read_months)]
                    parts = [x.astype(EMPTY[name]) for x in (keep, *fresh) if len(x)]
                    table = pd.concat(parts, ignore_index=True) if parts else old
                    table.to_parquet(
                        state / f"events-{name}.parquet", compression="zstd", index=False
                    )
                    done[name] = sorted(known)
                    logger.info("%s: read %d months, %d rows", name, len(fresh), len(table))
    finally:
        path.write_text(json.dumps(done), encoding="utf-8")


# -- the rankings --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Marked:
    scores: pd.DataFrame
    found: events.Events
    results: pd.DataFrame
    block: pd.DataFrame


def mark(cfg: FuturesEventsConfig, state: Path, data: Nse, scores: pd.DataFrame) -> Marked:
    close = data.close.ffill(limit=25)
    found = events.find(
        close,
        data.atr / data.close,
        scores.notna(),
        read(state, "meetings"),
        read(state, "filings"),
        read(state, "blocks"),
    )
    results, block = events.push(
        found, scores, cfg.results_sessions, cfg.block_sessions, cfg.block_crore
    )
    tilted = events.tilt(
        scores,
        found,
        cfg.results_weight,
        cfg.block_weight,
        cfg.results_sessions,
        cfg.block_sessions,
        cfg.block_crore,
    )
    return Marked(tilted, found, results, block)


def section(
    cfg: FuturesEventsConfig, state: Path, marked: Marked, before: pd.DataFrame, today: dt.date
) -> dict[str, Any]:
    """Which stocks are marked tonight, why, what it does to their rank, and results to come."""
    day = marked.scores.index[-1]
    index = list(marked.found.age.index)
    at = index.index(day)
    old, new = ranker.ranks(before).loc[day], ranker.ranks(marked.scores).loc[day]
    table = marked.found.results.sort_values("session")
    rows: Any = table[table["session"] <= at].itertuples()
    last: dict[str, Any] = {str(r.sym): r for r in rows}
    by_day: tuple[Any, Any] = (marked.results.loc[day], marked.block.loc[day])
    stocks: list[dict[str, Any]] = []
    for s in [str(c) for c in marked.scores.columns if np.isfinite(new[c]) and c not in INDEXES]:
        by_results, by_block = float(by_day[0][s]), float(by_day[1][s])
        if not by_results and not by_block:
            continue
        row = last.get(s)
        sales = marked.found.sold[s].iloc[max(0, at - cfg.block_sessions + 1) : at + 1]
        sales = sales[sales > cfg.block_crore]
        stocks.append(
            {
                "symbol": f"{s}.NS",
                "push": round(cfg.results_weight * by_results + cfg.block_weight * by_block, 3),
                "rank": round(float(new[s]), 4),
                "rank_without": round(float(old[s]), 4),
                "results": {
                    "date": row.d.date().isoformat(),
                    "reacted": index[int(row.session)].date().isoformat(),
                    "moved_pct": round(float(row.move), 1),
                    "sessions_left": int(cfg.results_sessions - (at - int(row.session))),
                }
                if by_results and row is not None
                else None,
                "block": {
                    "date": sales.index[-1].date().isoformat(),
                    "sold_crore": round(float(sales.sum())),
                }
                if by_block and len(sales)
                else None,
            }
        )
    stocks.sort(key=lambda x: -abs(x["push"]))
    meetings = read(state, "meetings")
    ahead = meetings[
        (meetings["d"] > pd.Timestamp(day))
        & (meetings["d"] <= pd.Timestamp(today) + pd.Timedelta(days=45))
        & meetings["sym"].isin(set(new.dropna().index))
    ].sort_values(["d", "sym"])
    dates: Any = ahead.itertuples()
    return {
        "stocks": stocks,
        "upcoming": [{"symbol": f"{r.sym}.NS", "date": r.d.date().isoformat()} for r in dates],
        "rules": cfg.model_dump(
            mode="json", exclude={"enabled", "account_key", "world_account_key"}
        ),
    }


def lead_with_events(reasons: Mapping[str, str], found: Mapping[str, Any]) -> dict[str, str]:
    """Say first what happened at the company, when it counts for the stock."""
    marks = {x["symbol"]: x for x in found["stocks"]}
    out = {}
    for symbol, text in reasons.items():
        x = marks.get(symbol) or {}
        parts = []
        if x.get("results"):
            day = dt.date.fromisoformat(x["results"]["reacted"])
            parts.append(
                f"moved {x['results']['moved_pct']:+.1f}% on its results ({day.day} {day:%b})"
            )
        if x.get("block"):
            day = dt.date.fromisoformat(x["block"]["date"])
            parts.append(f"funds sold a block ({day.day} {day:%b})")
        out[symbol] = ", ".join([*parts, text]) if text else ", ".join(parts)
    return out


def make(
    cfg: FuturesConfig,
    state: Path,
    data: Nse,
    base: pd.DataFrame,
    rules: dict[str, list[ranker.Rule]],
    fut: pd.DataFrame,
    contracts: Contracts,
    path: Path,
    under: Mapping[str, Any],
    world: bool,
    now: dt.datetime,
) -> dict[str, Any]:
    """The whole feed of one of the two accounts. `base` and `under`: the scores and the feed it
    stands on. The past test is made once per session."""
    assert cfg.events is not None
    account = cfg.events_account(world)
    marked = mark(cfg.events, state, data, base)
    before = nse_model.read_feed(path)
    today = data.days[-1].date().isoformat()
    if before and before["day"] == today and before.get("picked_by") == made_by(cfg, world):
        tests = before["tests"]
    else:
        tests = nse_model.run_tests(account, data, marked.scores, contracts, with_race=False)
    tables = {n: nse_model.read_table(state, n) for n in ("opt", "dlv", "part")}
    tables |= {"fut": fut, "vix": pd.read_parquet(state / "vix.parquet")}
    stamp = now.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    feed = nse_model.make_feed(
        account, fut, data, marked.scores, rules, tests, contracts, tables, stamp
    )
    found = section(cfg.events, state, marked, base, now.date())
    reasons = feed["reasons"]
    if world:
        reasons = world_model.lead_with_world(reasons, under["world"]["effects"])
    out = feed | {
        "picked_by": made_by(cfg, world),
        "reasons": lead_with_events(reasons, found),
        "events": found,
    }
    if world:
        out["world"] = {k: under["world"][k] for k in ("final", "opens", "waiting")}
    return out
