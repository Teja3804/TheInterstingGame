"""The nightly ranking job's work: keep NSE's tables, score new sessions, test the account's rules
and write one small file (`futures-model.json`) that the account and the site read."""

from __future__ import annotations

import datetime as dt
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.config import FuturesConfig
from app.core import ranker
from app.core.exit_review import study
from app.core.futures import Costs, Params
from app.core.futures_backtest import monthly_profit, run, summary
from app.core.futures_strategies import Panels
from app.core.nse_panels import INDEXES, RENAMED, Nse, build
from app.core.ranker_words import rule_words, stands_out
from app.providers.nse import NseDay
from app.services.exit_review import exit_plan

logger = logging.getLogger(__name__)

TABLES = ("fut", "opt", "dlv", "part")
FEED = "futures-model.json"
KEEP_DAYS = 15  # sessions of prices and ranks in the feed
TOP = 12  # candidates a side: twice the places, so sector limits still leave enough
SHAKEN = 8  # repeats with slightly changed scores: how much of a result is luck
RANDOM_RUNS = 5
USUAL_CONTRACT = 680_000.0  # typical contract, INR, for companies that no longer have futures
USUAL_MARGIN = 22.0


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


def update_scores(state: Path, data: Nse) -> tuple[pd.DataFrame, dict[str, list[ranker.Rule]]]:
    """Scores of every session since 2012. A stored score is never changed: only sessions after
    the last stored one are scored, unless the model's version changed."""
    own, rules = ranker.stock_scores(data)
    path = state / f"scores_{ranker.VERSION}.parquet"
    old = pd.DataFrame()
    if path.exists():
        old = pd.read_parquet(path)
        old.index = pd.DatetimeIndex(pd.to_datetime(old.index))
    since = None
    if not old.empty:
        if old.index[-1] >= data.days[-1]:
            return old, rules
        since = (old.index[-1] + pd.Timedelta(days=1)).date()
    logger.info("scoring from %s", since or ranker.FIRST_YEAR)
    new = ranker.model_scores(data, own, since)
    scores = new if old.empty else pd.concat([old, new])
    for stale in state.glob("scores_*.parquet"):
        stale.unlink()
    scores.astype(np.float32).to_parquet(path, compression="zstd")
    return scores, rules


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
        total_loss_limit=cfg.risk.total_loss_limit,
        costs=Costs(**cfg.costs.model_dump()),
    )


def _dated(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    out.index = pd.Index([d.date() for d in pd.DatetimeIndex(frame.index)])
    return out


def backtest_panels(data: Nse) -> Panels:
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
        {},
    )


def run_tests(
    cfg: FuturesConfig, data: Nse, scores: pd.DataFrame, fut: pd.DataFrame
) -> dict[str, Any]:
    """The account's own rules and engine from 2012 on, on real futures prices (BACKTEST)."""
    entry = next(p for p in cfg.plays if p.family == "ranking")
    plan = exit_plan(entry)
    play = plan.play(entry)
    params = account_params(cfg)
    panels = backtest_panels(data)
    contract, margin = contract_sizes(cfg, data, fut)
    start = pd.Timestamp(scores.index[0]).date()
    rng = np.random.default_rng(0)
    exits = {play.key: plan.rule}

    def measure(values: pd.DataFrame) -> tuple[Any, Any]:
        signals = _dated(ranker.strengths(data, values, TOP))
        placed = _dated(ranker.ranks(values))
        return run(
            params, panels, [(play, signals)], contract, margin, start, ranks=placed, exits=exits
        )

    points, fills = measure(scores)
    all_fills = [fills]
    months = monthly_profit(points, cfg.capital)
    limit = cfg.lab.development_end.isoformat()
    spread = scores.std(axis=1)
    shaken, chance = [], []
    for _ in range(SHAKEN):
        noise = pd.DataFrame(rng.normal(0, 0.15, scores.shape), scores.index, scores.columns)
        p, f = measure(scores + noise.mul(spread, axis=0))
        shaken.append(summary(p, f, cfg.capital, cfg.target_per_month))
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

    averages = [float(s["avg_month_pct"] or 0) for s in shaken]
    early = [p for p in points if p.date <= limit]
    return {
        "from": points[0].date,
        "to": points[-1].date,
        "book": summary(points, fills, cfg.capital, cfg.target_per_month),
        "development": summary(
            early, [f for f in fills if f.date <= limit], cfg.capital, cfg.target_per_month
        ),
        "plays": {},
        "exits": study(all_fills, panels.close, cfg.exits.recent_from.isoformat()),
        "stocks": int(data.universe.iloc[-1].sum()),
        "ever": int(data.universe.any().sum()),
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


def contract_sizes(
    cfg: FuturesConfig, data: Nse, fut: pd.DataFrame
) -> tuple[dict[str, float], dict[str, float]]:
    """Today's contract value and margin rate, or the usual ones where there are none."""
    today = fut[(fut["d"] == fut["d"].max()) & (fut["lot"] > 0)].sort_values("exp")
    value = (today["lot"] * today["s"]).groupby(today["sym"]).last()
    values, margins = {}, {}
    for s in (str(c) for c in data.close.columns if c not in INDEXES):
        margins[s] = cfg.contracts.margin_pct.get(f"{s}.NS", USUAL_MARGIN)
        values[s] = float(value.get(s, USUAL_CONTRACT))
    return values, margins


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
    made_at: str,
) -> dict[str, Any]:
    known = {s.removesuffix(".NS") for s in cfg.contracts.margin_pct}
    signals = ranker.strengths(data, scores, TOP, sorted(known))
    placed = ranker.ranks(scores)
    days: dict[str, Any] = {}
    for stamp in scores.index[-KEEP_DAYS:]:
        day = pd.Timestamp(stamp).date().isoformat()
        today = fut[(fut["d"] == day) & fut["sym"].isin(known) & (fut["lot"] > 0)]
        quotes: dict[str, Any] = {}
        for symbol, rows in today.groupby("sym"):
            close, atr = data.close[symbol].get(stamp), data.atr[symbol].get(stamp)
            if close is None or atr is None or not np.isfinite(close) or not np.isfinite(atr):
                continue
            quotes[f"{symbol}.NS"] = {
                "atr_pct": _num(100 * atr / close),
                "factor": _num(data.factor[symbol].loc[stamp], 6),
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
