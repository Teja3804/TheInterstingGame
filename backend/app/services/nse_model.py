"""The nightly ranking job's work: keep NSE's tables, score new sessions, test the account's rules
and write one small file (`futures-model.json`) that the account and the site read."""

from __future__ import annotations

import datetime as dt
import json
import logging
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.config import FuturesConfig
from app.core import ranker
from app.core.exit_review import study
from app.core.exits import ExitRule
from app.core.futures import Costs, DayPoint, Fill, Params, Play
from app.core.futures_backtest import monthly_profit, run, summary
from app.core.futures_contracts import ROOM_DAYS, Contracts
from app.core.futures_contracts import build as build_contracts
from app.core.futures_strategies import Panels
from app.core.nse_panels import INDEXES, RENAMED, Nse, build
from app.core.ranker_words import rule_words, stands_out
from app.providers.nse import NseDay
from app.services import margins
from app.services.exit_review import exit_plan

logger = logging.getLogger(__name__)

TABLES = ("fut", "opt", "dlv", "part")
FEED = "futures-model.json"
KEEP_DAYS = 15  # sessions of prices and ranks in the feed
TOP = 12  # candidates a side, for at most 8 places. 16 made no difference (BACKTEST)
TESTS = "2027-01-01.1"  # raise it when the engine or the tests change, so the feed is made again
SHAKEN = 8  # repeats with slightly changed scores: how much of a result is luck
RANDOM_RUNS = 5
REDRAWN = 4000


# -- tables ---------------------------------------------------------------------------------------


def read_table(state: Path, name: str) -> pd.DataFrame:
    files = sorted(state.glob(f"{name}_*.parquet"))
    if not files:
        raise FileNotFoundError(f"no {name} files in {state}")
    out = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    if name == "fut":
        # NSE's file of 14 May 2012 has unreadable expiry dates; that month's are known.
        lost = out["exp"].isna()
        known = dict(enumerate(pd.to_datetime(["2012-05-31", "2012-06-28", "2012-07-26"])))
        out.loc[lost, "exp"] = out.loc[lost, "i"].map(known)
    return out


def stored_days(state: Path) -> list[dt.date]:
    files = sorted(state.glob("fut_*.parquet"))
    if not files:
        return []
    days = pd.read_parquet(files[-1], columns=["d"])["d"].unique()
    return sorted(dt.date.fromisoformat(str(d)) for d in days)


def add_day(state: Path, day: dt.date, new: NseDay) -> None:
    frames = {"fut": new.futures, "opt": new.options, "dlv": new.delivery, "part": new.holders}
    futures_names = set(new.futures["sym"])
    frames["dlv"] = frames["dlv"][frames["dlv"]["sym"].isin(futures_names)]
    for name, frame in frames.items():
        path = state / f"{name}_{day.year}.parquet"
        if path.exists():
            old = pd.read_parquet(path)
            old = old[old["d"] != day.isoformat()]
            frame = pd.concat([old, frame.reindex(columns=old.columns)], ignore_index=True)
        frame.to_parquet(path, compression="zstd", index=False)


def save_vix(state: Path, vix: pd.Series) -> None:
    pd.DataFrame({"d": [str(d.date()) for d in vix.index], "vix": vix.to_numpy()}).to_parquet(
        state / "vix.parquet", index=False
    )


def load(state: Path) -> Nse:
    vix = pd.read_parquet(state / "vix.parquet")
    level = pd.Series(vix["vix"].to_numpy(float), pd.to_datetime(vix["d"]))
    tables = {name: read_table(state, name) for name in TABLES}
    return build(tables["fut"], tables["opt"], tables["dlv"], tables["part"], level)


# -- scores --------------------------------------------------------------------------------------


def update_scores(
    state: Path, data: Nse
) -> tuple[pd.DataFrame, dict[str, list[ranker.Rule]], pd.DataFrame]:
    """Scores of every session since 2012. A stored score is never changed: only sessions after
    the last stored one are scored, unless the model's version changed. Also returns each stock's
    rules and its own score."""
    own, rules = ranker.stock_scores(data)
    path = state / f"scores_{ranker.VERSION}.parquet"
    old = pd.DataFrame()
    if path.exists():
        old = pd.read_parquet(path)
        old.index = pd.DatetimeIndex(pd.to_datetime(old.index))
    since = None
    if not old.empty:
        if old.index[-1] >= data.days[-1]:
            return old, rules, own
        since = (old.index[-1] + pd.Timedelta(days=1)).date()
    logger.info("scoring from %s", since or ranker.FIRST_YEAR)
    new = ranker.model_scores(data, own, since)
    scores = new if old.empty else pd.concat([old, new])
    for stale in state.glob("scores_*.parquet"):
        stale.unlink()
    scores.astype(np.float32).to_parquet(path, compression="zstd")
    return scores, rules, own


def stored_scores(state: Path) -> pd.DataFrame:
    """The plain ranking's scores as last made, without scoring anything again."""
    out = pd.read_parquet(state / f"scores_{ranker.VERSION}.parquet").astype(float)
    out.index = pd.DatetimeIndex(pd.to_datetime(out.index))
    return out


# -- past results --------------------------------------------------------------------------------


def account_params(cfg: FuturesConfig) -> Params:
    return Params(
        capital=cfg.capital,
        margin_cap=cfg.margin_cap,
        notional_cap=cfg.notional_cap,
        max_positions=cfg.max_positions,
        max_per_side=cfg.max_per_side,
        max_per_sector=cfg.max_per_sector,
        month_loss_limit=cfg.risk.month_loss_limit,
        total_loss_limit=cfg.risk.total_loss_limit or math.inf,
        costs=Costs(**cfg.costs.model_dump()),
        margin_share=cfg.margin_share,
    )


def pick(
    cfg: FuturesConfig,
    data: Nse,
    scores: pd.DataFrame,
    contracts: Contracts,
    tradable: Sequence[str] | None = None,
    tilt: float | None = None,
    cost_weight: float | None = None,
) -> pd.DataFrame:
    """The evening's candidates by the live rules, or by the given ones."""
    own = next(p for p in cfg.plays if p.family == "ranking").params
    tilt = own["swing_tilt"] if tilt is None else tilt
    weight = own["cost_weight"] if cost_weight is None else cost_weight
    costs = contracts.usual_costs(cfg.notional_cap / cfg.max_positions) * weight if weight else None
    return ranker.strengths(data, scores, TOP, tradable, costs, tilt)


def picked_by(cfg: FuturesConfig) -> str:
    """The rules behind the evening's candidates and tests, limits included. A feed made by other
    rules is out of date, even when its day is the latest."""
    own = next(p for p in cfg.plays if p.family == "ranking").params
    parts = [ranker.VERSION, TESTS, ROOM_DAYS, TOP, own["swing_tilt"], own["cost_weight"]]
    limits = [cfg.margin_cap, cfg.notional_cap, cfg.max_positions, cfg.max_per_side]
    return json.dumps([*parts, *limits, cfg.margin_share, cfg.max_per_sector])


def _dated(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    out.index = pd.Index([d.date() for d in pd.DatetimeIndex(frame.index)])
    return out


def backtest_panels(data: Nse, sectors: Mapping[str, str]) -> Panels:
    """A stock that leaves futures keeps its last price for a month, so open trades can close."""
    known = data.close.notna()
    close = data.close.ffill(limit=25)
    gone = close.notna() & ~known

    def prices(frame: pd.DataFrame) -> pd.DataFrame:
        return _dated(frame.where(~gone, close))

    nifty = data.close["NIFTY"].ffill()
    nifty.index = pd.Index([d.date() for d in data.days])
    return Panels(
        prices(data.open),
        prices(data.high),
        prices(data.low),
        _dated(close),
        _dated(data.value),
        _dated(data.atr.ffill(limit=25)),
        nifty,
        dict(sectors),
    )


def run_tests(
    cfg: FuturesConfig,
    data: Nse,
    scores: pd.DataFrame,
    contracts: Contracts,
    with_race: bool = True,
) -> dict[str, Any]:
    """The account's own rules and engine from 2012 on, on real futures prices (BACKTEST)."""
    entry = next(p for p in cfg.plays if p.family == "ranking")
    plan = exit_plan(entry, cfg.follow_exit_debate)
    play = plan.play(entry)
    params = account_params(cfg)
    panels = backtest_panels(data, cfg.contracts.sector_of())
    start = pd.Timestamp(scores.index[0]).date()
    rng = np.random.default_rng(0)
    exits = {play.key: plan.rule}

    def measure(values: pd.DataFrame) -> tuple[Any, Any]:
        signals = _dated(pick(cfg, data, values, contracts))
        placed = _dated(ranker.ranks(values))
        return run(
            params,
            panels,
            [(play, signals)],
            start=start,
            ranks=placed,
            exits=exits,
            contracts=contracts,
        )

    own_signals, own_ranks = (
        _dated(pick(cfg, data, scores, contracts)),
        _dated(ranker.ranks(scores)),
    )

    def replay(first: dt.date, last: dt.date) -> tuple[list[DayPoint], list[Fill]]:
        return run(
            params,
            panels,
            [(play, own_signals)],
            start=first,
            end=last,
            reset_loss_limits=False,
            ranks=own_ranks,
            exits=exits,
            contracts=contracts,
        )

    points, fills = measure(scores)
    all_fills = [fills]
    months = monthly_profit(points, cfg.capital)
    limit = cfg.lab.development_end.isoformat()
    spread = scores.std(axis=1)
    shaken, chance, repeats = [], [], []
    for _ in range(SHAKEN):
        noise = pd.DataFrame(rng.normal(0, 0.15, scores.shape), scores.index, scores.columns)
        p, f = measure(scores + noise.mul(spread, axis=0))
        shaken.append(summary(p, f, cfg.capital, cfg.target_per_month))
        repeats.append((p, f))
        all_fills.append(f)
    for _ in range(RANDOM_RUNS):
        noise = pd.DataFrame(rng.normal(0, 1, scores.shape), scores.index, scores.columns)
        # Random scores that change as slowly as real ones, so the costs are comparable.
        p, f = measure(noise.ewm(halflife=3).mean().where(scores.notna()))
        chance.append(summary(p, f, cfg.capital, cfg.target_per_month))
    index = data.close["NIFTY"].ffill()
    index.index = pd.PeriodIndex(data.days, freq="M")
    change = index.groupby(level=0).last().pct_change(fill_method=None) * 100
    change = change[[str(p) in months for p in change.index]].dropna()
    years: dict[str, float] = {}
    for month, profit in months.items():
        years[month[:4]] = years.get(month[:4], 0.0) + profit

    def pct(value: float) -> float:
        return round(100 * value / cfg.capital, 2)

    draw = np.random.default_rng(3)
    by_year = [[100 * v / cfg.capital for m, v in months.items() if m[:4] == y] for y in years]
    redrawn = [
        float(
            np.mean([v for y in draw.integers(0, len(by_year), len(by_year)) for v in by_year[y]])
        )
        for _ in range(REDRAWN)
    ]
    recent = cfg.exits.recent_from.isoformat()
    averages = [float(s["avg_month_pct"] or 0) for s in shaken]
    early = [p for p in points if p.date <= limit]
    return {
        "from": points[0].date,
        "to": points[-1].date,
        "book": summary(points, fills, cfg.capital, cfg.target_per_month),
        "development": summary(
            early, [f for f in fills if f.date <= limit], cfg.capital, cfg.target_per_month
        ),
        "recent": _since(points, fills, cfg, recent)
        | {
            "from": recent,
            "shaken_avg_pct": round(
                float(np.mean([_since(*x, cfg, recent)["avg_month_pct"] for x in repeats])), 2
            ),
        },
        "fresh": fresh_starts(cfg, replay, [p.date for p in points], recent),
        **({"race": race(cfg, data, scores, contracts, panels)} if with_race else {}),
        "plays": {},
        "exits": study(all_fills, panels.open, panels.close, contracts, recent),
        "stocks": int(data.universe.iloc[-1].sum()),
        "ever": int(data.universe.any().sum()),
        # Whole years drawn again at random: how much the average hangs on which years came.
        "redrawn": [round(float(v), 2) for v in np.percentile(redrawn, [2.5, 97.5])],
        "shaken": {
            "runs": len(averages),
            "avg_month_pct": round(float(np.mean(averages)), 2),
            "low": round(min(averages), 2),
            "high": round(max(averages), 2),
            "worst_fall_pct": round(float(np.mean([s["worst_fall_pct"] for s in shaken])), 1),
            "months_at_target": round(float(np.mean([s["months_at_target"] for s in shaken])), 3),
        },
        "compare": {
            "index_month_pct": round(float(change.mean()), 2),
            "random_month_pct": round(float(np.mean([s["avg_month_pct"] for s in chance])), 2),
            "random_best_pct": round(max(float(s["avg_month_pct"]) for s in chance), 2),
            "random_runs": len(chance),
        },
        "years": [
            {"year": y, "profit": round(p), "pct": round(100 * p / cfg.capital, 1)}
            for y, p in sorted(years.items())
        ],
        "months": [
            {"month": m, "profit": round(p), "pct": pct(p)} for m, p in list(months.items())[-24:]
        ],
        "label": "BACKTEST",
    }


def fresh_starts(
    cfg: FuturesConfig,
    replay: Callable[[dt.date, dt.date], tuple[list[DayPoint], list[Fill]]],
    days: Sequence[str],
    recent: str,
) -> dict[str, Any]:
    """How a new account does, whenever it starts: one opened at the start of every month and
    followed for a year with the account's own limits. In the long test old profits hide this."""
    firsts: dict[str, str] = {}
    for day in days:
        firsts.setdefault(day[:7], day)
    rows: list[tuple[str, float, float]] = []
    for first in firsts.values():
        end = dt.date.fromisoformat(first) + dt.timedelta(days=365)
        if end.isoformat() > days[-1]:
            break
        points, _ = replay(dt.date.fromisoformat(first), end)
        low = min(p.equity for p in points)
        year = points[-1].equity
        rows.append((first, 100 * (low / cfg.capital - 1), 100 * (year / cfg.capital - 1)))

    def of(some: Sequence[tuple[str, float, float]]) -> dict[str, Any]:
        if not some:
            return {"accounts": 0}
        years = [r[2] for r in some]
        return {
            "accounts": len(some),
            "lost": round(float(np.mean([y < 0 for y in years])), 3),
            "lowest_pct": round(min(r[1] for r in some), 1),
            "year_pct": round(float(np.mean(years)), 1),
            "worst_year_pct": round(min(years), 1),
        }

    return of(rows) | {"recent": of([r for r in rows if r[0] >= recent])}


def _since(
    points: Sequence[DayPoint], fills: Sequence[Fill], cfg: FuturesConfig, start: str
) -> dict[str, Any]:
    """The same test, counted from `start` only."""
    before = [p.equity for p in points if p.date < start]
    shift = cfg.capital - (before[-1] if before else cfg.capital)
    inside = [replace(p, equity=p.equity + shift) for p in points if p.date >= start]
    return summary(inside, [f for f in fills if f.date >= start], cfg.capital, cfg.target_per_month)


def race(
    cfg: FuturesConfig,
    data: Nse,
    scores: pd.DataFrame,
    contracts: Contracts,
    panels: Panels,
) -> dict[str, Any]:
    """The live rules against frozen ones and random picks, on sessions after the rules were
    fixed. Same scores, prices, sizes and costs for all."""
    start, entry = cfg.race.start, next(p for p in cfg.plays if p.family == "ranking")
    late = scores.loc[pd.Timestamp(start) :]
    if late.empty:
        return {"start": start.isoformat(), "sessions": 0, "runners": []}
    params = account_params(cfg)
    plan = exit_plan(entry, cfg.follow_exit_debate)
    rows: list[dict[str, Any]] = []

    def enter(key: str, name: str, signals: pd.DataFrame, values: pd.DataFrame, **own: Any) -> None:
        play, rule = own.get("play", plan.play(entry)), own.get("rule", plan.rule)
        points, fills = run(
            own.get("params", params),
            panels,
            [(play, _dated(signals))],
            start=start,
            ranks=_dated(ranker.ranks(values)),
            exits={play.key: rule},
            contracts=own.get("contracts", contracts),
        )
        total = points[-1].equity - cfg.capital
        body = summary(points, fills, cfg.capital, cfg.target_per_month)
        rows.append(
            {
                "key": key,
                "name": name,
                "profit": round(total),
                "pct": round(100 * total / cfg.capital, 2),
                "worst_fall_pct": body["worst_fall_pct"],
                "trades": body["trades"],
                "win_rate": body["win_rate"],
            }
        )

    enter("live", "Live rules", pick(cfg, data, late, contracts), late)
    for v in cfg.race.frozen:
        enter(
            v.key,
            v.name,
            pick(cfg, data, late, contracts, None, v.swing_tilt, v.cost_weight),
            late,
            params=replace(
                params,
                margin_cap=v.margin_cap,
                notional_cap=v.notional_cap,
                max_positions=v.max_positions,
                max_per_side=v.max_per_side,
                margin_share=v.margin_share,
            ),
            play=Play(entry.key, v.name, float(v.stop_atr), None, v.max_hold, entry.priority),
            rule=ExitRule(keep_rank=v.keep_rank, swap_lead=v.swap_lead),
            contracts=replace(contracts, room_days=v.room_days),
        )
    luck = []
    for i in range(RANDOM_RUNS):
        # Drawn from the first scored day on, so a past session keeps its random picks.
        rng = np.random.default_rng(100 + i)
        noise = pd.DataFrame(rng.normal(0, 1, scores.shape), scores.index, scores.columns)
        values = noise.ewm(halflife=3).mean().where(scores.notna()).loc[pd.Timestamp(start) :]
        enter("random", "Random stocks, same rules", pick(cfg, data, values, contracts), values)
        luck.append(rows.pop())
    average = {k: round(float(np.mean([x[k] for x in luck])), 2) for k in ("profit", "pct")}
    rows.append(
        luck[0] | average | {"win_rate": None, "name": f"Random stocks ({RANDOM_RUNS} tries)"}
    )
    return {
        "start": start.isoformat(),
        "sessions": len(late) - 1,
        "runners": rows,
        "label": "PAPER",
    }


def load_contracts(data: Nse, fut: pd.DataFrame, state: Path) -> Contracts:
    """Every real contract of the past, with its size, margin and trading cost."""
    names = [str(c) for c in data.close.columns if c not in INDEXES]
    table = fut.assign(d=pd.to_datetime(fut["d"]), exp=pd.to_datetime(fut["exp"]))
    return build_contracts(
        table,
        [d.date() for d in data.days],
        names,
        data.factor,
        data.atr / data.close,
        data.volatility,
        margins.rates(state, data.days, names, data.volatility),
    )


def futures_table(state: Path) -> pd.DataFrame:
    out = read_table(state, "fut")
    out["sym"] = out["sym"].replace(RENAMED)
    return out


# -- the feed --------------------------------------------------------------------------------------


def _num(value: Any, digits: int = 4) -> float | None:
    v = float(value)
    return round(v, digits) if np.isfinite(v) else None


def next_month(close: pd.DataFrame, day: pd.Timestamp, years: int = 8) -> dict[str, Any]:
    """How each stock did against the average stock in the calendar month after `day`."""
    month = day.month % 12 + 1
    monthly = close.copy()
    monthly.index = pd.PeriodIndex(pd.DatetimeIndex(close.index), freq="M")
    change = monthly.groupby(level=0).last().pct_change(fill_method=None).iloc[1:]
    if change.index[-1] == pd.Period(day, freq="M"):
        change = change.iloc[:-1]  # this month is not finished
    relative = change.sub(change.mean(axis=1), axis=0) * 100
    same = relative[[p.month == month for p in relative.index]]
    count = same.count()
    rows: list[dict[str, Any]] = [
        {
            "symbol": f"{s}.NS",
            "avg_pct": round(float(same[s].mean()), 1),
            "beat": int((same[s] > 0).sum()),
            "years": int(count[s]),
        }
        for s in same.columns
        if count[s] >= years
    ]
    rows.sort(key=lambda r: r["avg_pct"], reverse=True)
    return {"month": month, "best": rows[:8], "worst": rows[-8:][::-1] if len(rows) > 8 else []}


def make_feed(
    cfg: FuturesConfig,
    fut: pd.DataFrame,
    data: Nse,
    scores: pd.DataFrame,
    rules: dict[str, list[ranker.Rule]],
    tests: dict[str, Any],
    contracts: Contracts,
    tables: Mapping[str, pd.DataFrame],
    made_at: str,
) -> dict[str, Any]:
    known = {s.removesuffix(".NS") for s in cfg.contracts.margin_pct}
    if contracts.margin_known is not None:
        # Newer names the broker's list does not have yet: NSE's own margin is enough.
        grouped, late = cfg.contracts.sector_of(), contracts.margin_known[-KEEP_DAYS:].any(axis=0)
        known |= {s for j, s in enumerate(contracts.symbols) if late[j] and s in grouped}
    signals = pick(cfg, data, scores, contracts, sorted(known))
    placed = ranker.ranks(scores)
    days: dict[str, Any] = {}
    column = {name: j for j, name in enumerate(contracts.symbols)}

    def cost(i: int, symbol: str, expiry: Any, value: float) -> float | None:
        """Estimated cost of trading one contract, in hundredths of a percent."""
        j, end = column[symbol], pd.Timestamp(expiry).toordinal()
        k = contracts.pick(i, j, end)
        return None if k is None else round(contracts.slippage_bps(i, j, k, value), 1)

    for stamp in scores.index[-KEEP_DAYS:]:
        day = pd.Timestamp(stamp).date().isoformat()
        at = contracts.days.index(pd.Timestamp(stamp).date())
        today = fut[(fut["d"] == day) & fut["sym"].isin(known) & (fut["lot"] > 0)]
        quotes: dict[str, Any] = {}
        for symbol, rows in today.groupby("sym"):
            close, atr = data.close[symbol].get(stamp), data.atr[symbol].get(stamp)
            if close is None or atr is None or not np.isfinite(close) or not np.isfinite(atr):
                continue
            quotes[f"{symbol}.NS"] = {
                "atr_pct": _num(100 * atr / close),
                "factor": _num(data.factor[symbol].loc[stamp], 6),
                "margin_pct": _num(contracts.margin_pct[at, column[symbol]], 2)
                if contracts.margin_known is not None and contracts.margin_known[at, column[symbol]]
                else None,
                "spot": _num(rows["u"].iloc[0], 2),
                "contracts": {
                    pd.Timestamp(r.exp).date().isoformat(): [
                        # No trade that day: every price is the settlement price.
                        *(
                            [float(v) for v in (r.o, r.h, r.l, r.c)]
                            if r.n > 0 and r.o > 0
                            else [float(r.s)] * 4
                        ),
                        int(r.lot),
                        int(r.n > 0 and r.o > 0),
                        cost(at, symbol, r.exp, float(r.lot * (r.o if r.o > 0 else r.s))),
                    ]
                    for r in rows.itertuples()
                },
            }
        rank_row, signal_row = placed.loc[stamp].dropna(), signals.loc[stamp]
        days[day] = {
            "nifty": _num(data.close["NIFTY"].loc[stamp], 6),
            "quotes": quotes,
            "ranks": {f"{s}.NS": round(float(v), 4) for s, v in rank_row.items()},
            "signals": {
                f"{s}.NS": round(float(v), 6) for s, v in signal_row.items() if v and v == v
            },
        }
    stamp = scores.index[-1]
    row = placed.loc[stamp].dropna().sort_values(ascending=False)

    def why(symbol: str) -> str:
        now = {k: float(f[symbol].loc[stamp]) for k, f in data.stock.items() if symbol in f}
        return stands_out(now)

    def line(symbol: str) -> dict[str, Any]:
        first = rules.get(symbol) or []
        return {
            "symbol": f"{symbol}.NS",
            "place": int(row.index.get_loc(symbol)) + 1,
            "stands_out": why(symbol),
            "own": rule_words(first[0]) if first else None,
        }

    picked = signals.loc[stamp]
    swings, trend = data.market["mvol"].loc[stamp], data.market["mtrend"].loc[stamp]
    last = scores.index[-1].date().isoformat()
    return {
        "version": ranker.VERSION,
        "picked_by": picked_by(cfg),
        "day": last,
        "made_at_utc": made_at,
        "days": days,
        "reasons": {f"{s}.NS": why(str(s)) for s, v in picked.items() if v and v == v},
        "outlook": {
            "day": last,
            "stocks": len(row),
            "market": {
                "swings": "calm" if swings < -1 / 6 else "jumpy" if swings > 1 / 6 else "normal",
                "rising": bool(trend > 0),
            },
            "best": [line(str(s)) for s in picked[picked > 0].sort_values(ascending=False).index],
            "worst": [line(str(s)) for s in picked[picked < 0].sort_values().index],
            "season": next_month(data.close[[str(s) for s in row.index]], stamp),
        },
        "own_strategies": [
            {
                "symbol": f"{s}.NS",
                "rules": list(
                    {
                        rule_words(r): {
                            "words": rule_words(r),
                            "cases": r.cases,
                            "strength": abs(r.strength),
                        }
                        for r in reversed(rules[s])
                    }.values()
                )[::-1],
            }
            for s in sorted(str(x) for x in row.index)
            if rules.get(s)
        ],
        "tests": tests,
        "inputs": {
            "files": {n: str(max(t["d"]))[:10] for n, t in tables.items()},
            "ranked": len(row),
            "tradable": len(days[last]["quotes"]),
            "untraded": sorted(
                s
                for s, q in days[last]["quotes"].items()
                if not any(c[5] for c in q["contracts"].values())
            ),
            "margins_as_of": cfg.contracts.as_of.isoformat(),
        },
    }


def write_feed(path: Path, feed: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(feed, separators=(",", ":"), allow_nan=False), encoding="utf-8")


def read_feed(path: Path) -> dict[str, Any] | None:
    try:
        out: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return out if out.get("version") == ranker.VERSION else None
