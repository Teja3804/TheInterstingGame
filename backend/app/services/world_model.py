"""The ranking of the second PAPER account ("WRT other"): the nightly ranking plus what other
markets say (app.core.world). Written to its own small file, `futures-world.json`.

It is made twice. In the evening with what is known then, so the page has something to show. In
the morning again, once America has closed: those are the orders that count. A session's score is
replaced only until the next open; after that it is never changed."""

from __future__ import annotations

import datetime as dt
import json
import logging
import math
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.config import FuturesConfig, FuturesWorldConfig
from app.core import ranker, world
from app.core.futures_backtest import monthly_profit, run, summary
from app.core.futures_contracts import Contracts
from app.core.nse_panels import INDEXES, Nse
from app.core.world import Levels, Links, Market
from app.services import nse_model
from app.services.exit_review import exit_plan

logger = logging.getLogger(__name__)

WORLD_FEED = "futures-world.json"
VERSION = "2026-12-25.1"  # change when the conditions or their timing change
STOPS = (200_000.0, 300_000.0, 400_000.0, None)  # monthly loss limits compared on the page
STOP_RUNS = 4
# The markets the risk desk shakes one by one, for both accounts.
SHAKEN = ("us", "ustech", "oil", "gold", "copper", "china", "japan", "uk", "dollar", "inr", "us10y")


def markets(cfg: FuturesWorldConfig) -> list[Market]:
    return [Market(**m.model_dump()) for m in cfg.markets]


def made_by(cfg: FuturesConfig) -> str:
    assert cfg.world is not None
    names = [m.model_dump() for m in cfg.world.markets]
    return json.dumps([nse_model.picked_by(cfg), VERSION, cfg.world.weight, names])


# -- prices --------------------------------------------------------------------------------------


def read_prices(state: Path) -> pd.DataFrame:
    path = state / "world.parquet"
    if not path.exists():
        return pd.DataFrame({"sym": [], "d": [], "c": []})
    out = pd.read_parquet(path)
    out["d"] = pd.to_datetime(out["d"]).astype("datetime64[ns]")
    return out


def save_prices(state: Path, new: pd.DataFrame) -> None:
    """Replace each market that came; keep the stored one otherwise."""
    old = read_prices(state)
    kept = sorted(set(old["sym"]) - set(new["sym"]))
    out = pd.concat([old[old["sym"].isin(kept)], new], ignore_index=True)
    out.to_parquet(state / "world.parquet", compression="zstd", index=False)


def behind(prices: pd.DataFrame, plan: FuturesWorldConfig) -> list[str]:
    """American markets still without the S&P 500's latest day: the free source is late."""
    last = prices.groupby("sym")["d"].max()
    american = [m.symbol for m in plan.markets if m.group in ("us", "twins", "metals", "energy")]
    lead = last.get("^GSPC")
    if lead is None:
        return american
    return [s for s in american if s not in last or last[s] < lead]


def _midnight(day: dt.date) -> pd.Timestamp:
    out: pd.Timestamp = pd.to_datetime(day.isoformat())
    return out


def series(prices: pd.DataFrame) -> dict[str, pd.Series]:
    out = {}
    for symbol, rows in prices.groupby("sym"):
        out[str(symbol)] = pd.Series(rows["c"].to_numpy(float), pd.DatetimeIndex(rows["d"]))
    return {s: x.sort_index() for s, x in out.items()}


# -- scores --------------------------------------------------------------------------------------


def _even(scores: pd.DataFrame) -> pd.DataFrame:
    return scores.sub(scores.mean(axis=1), axis=0).div(scores.std(axis=1), axis=0)


def combine(plain: pd.DataFrame, own: pd.DataFrame, weight: float) -> pd.DataFrame:
    """The plain ranking and the world-aware model, each on the same scale per day."""
    other = own.reindex(index=plain.index, columns=plain.columns)
    return (1 - weight) * _even(plain) + weight * _even(other)


def widen(data: Nse, levels: Levels, links: Links) -> Nse:
    stock, market = world.conditions(data, levels, links)
    columns = data.close.columns
    wide = {k: v.reindex(columns=columns) for k, v in stock.items()}
    return replace(data, stock=data.stock | wide, market=data.market | market)


def update_scores(
    state: Path, data: Nse, stock_scores: pd.DataFrame, levels: Levels, links: Links
) -> pd.DataFrame:
    """The world-aware model's scores since 2012. Only the last session's may be replaced: its
    orders wait for the next open, and the night abroad belongs to it."""
    path = state / f"world-scores_{ranker.VERSION}_{VERSION}.parquet"
    old = pd.DataFrame()
    if path.exists():
        old = pd.read_parquet(path)
        old.index = pd.DatetimeIndex(pd.to_datetime(old.index))
        old = old[old.index < data.days[-1]]
    since = None if old.empty else (old.index[-1] + pd.Timedelta(days=1)).date()
    logger.info("scoring with other markets from %s", since or ranker.FIRST_YEAR)
    new = ranker.model_scores(widen(data, levels, links), stock_scores, since)
    out = new if old.empty else pd.concat([old, new])
    for stale in state.glob("world-scores_*.parquet"):
        stale.unlink()
    out.astype(np.float32).to_parquet(path, compression="zstd")
    return out


def stored(state: Path, plain: pd.DataFrame, weight: float) -> pd.DataFrame:
    """The combined scores as last made, without scoring anything again."""
    own = pd.read_parquet(state / f"world-scores_{ranker.VERSION}_{VERSION}.parquet")
    own.index = pd.DatetimeIndex(pd.to_datetime(own.index))
    return combine(plain, own, weight)


# -- what the page shows -------------------------------------------------------------------------


def stop_table(
    cfg: FuturesConfig, data: Nse, scores: pd.DataFrame, contracts: Contracts
) -> list[dict[str, Any]]:
    """The same account with other monthly loss limits (BACKTEST), over a few repeats."""
    entry = next(p for p in cfg.plays if p.family == "ranking")
    plan, params = exit_plan(entry, cfg.follow_exit_debate), nse_model.account_params(cfg)
    play = plan.play(entry)
    panels = nse_model.backtest_panels(data, cfg.contracts.sector_of())
    start, recent = pd.Timestamp(scores.index[0]).date(), cfg.exits.recent_from.isoformat()
    rng, spread = np.random.default_rng(2), scores.std(axis=1)
    found: dict[float | None, list[dict[str, float]]] = {limit: [] for limit in STOPS}
    for turn in range(STOP_RUNS):
        noise = pd.DataFrame(rng.normal(0, 0.15, scores.shape), scores.index, scores.columns)
        values = scores if turn == 0 else scores + noise.mul(spread, axis=0)
        signals = nse_model._dated(nse_model.pick(cfg, data, values, contracts))
        placed = nse_model._dated(ranker.ranks(values))
        for limit in STOPS:
            points, fills = run(
                replace(params, month_loss_limit=limit or math.inf),
                panels,
                [(play, signals)],
                start=start,
                ranks=placed,
                exits={play.key: plan.rule},
                contracts=contracts,
            )
            body = summary(points, fills, cfg.capital, cfg.target_per_month)
            months = monthly_profit(points, cfg.capital)
            late = [v for m, v in months.items() if m >= recent[:7]]
            found[limit].append(
                {
                    "net": points[-1].equity - cfg.capital,
                    "avg_month_pct": body["avg_month_pct"],
                    "recent_month_pct": 100 * float(np.mean(late)) / cfg.capital,
                    "worst_month_pct": body["worst_month_pct"],
                    "worst_fall_pct": body["worst_fall_pct"],
                }
            )
    return [
        {"limit": limit, "live": limit == cfg.risk.month_loss_limit, "runs": len(rows)}
        | {k: round(float(np.mean([r[k] for r in rows])), 2) for k in rows[0]}
        for limit, rows in found.items()
    ]


def _moves(levels: Levels, prices: Mapping[str, pd.Series]) -> list[dict[str, Any]]:
    """Every market now: overnight (today, if it closes before India), a week, a month."""
    night = levels.night().iloc[-1]
    # Asia: its last session, which India's close already knew, plus what came after.
    day = levels.over(1).iloc[-1]
    week, month = levels.over(5).iloc[-1], levels.over(20).iloc[-1]
    out = []
    for m in levels.markets:
        last = prices[m.symbol].dropna()
        out.append(
            {
                "key": m.key,
                "name": m.name,
                "group": m.group,
                "rate": m.rate,
                "same_day": m.same_day,
                "price": round(float(last.iloc[-1]), 4),
                "price_date": last.index[-1].date().isoformat(),
                "day_pct": _pct(day[m.key] if m.same_day else night[m.key], m),
                "week_pct": _pct(week[m.key], m),
                "month_pct": _pct(month[m.key], m),
            }
        )
    return out


def _pct(value: float, market: Market) -> float | None:
    """Percent, or points for a yield."""
    if not np.isfinite(value):
        return None
    return round(100 * (float(value) if market.rate else math.expm1(float(value))), 2)


def section(
    cfg: FuturesConfig,
    data: Nse,
    levels: Levels,
    links: Links,
    prices: Mapping[str, pd.Series],
    ranked: Sequence[str],
    connections: Mapping[str, Any],
) -> dict[str, Any]:
    """Tonight's part of the feed: how the world moved and what that means for each stock."""
    implied = links.implied(levels.night()).iloc[-1]
    last = len(data.days) - 1
    real: dict[str, set[str]] = {}
    for link in connections["links"]:
        real.setdefault(link["stock"], set()).add(link["market"])
    shaken = replace(levels, markets=[m for m in levels.markets if m.key in SHAKEN])
    return {
        "markets": _moves(levels, prices),
        "exposures": world.exposures(data, shaken, ranked),
        "effects": {
            f"{s}.NS": {
                "effect_pct": round(100 * float(implied[s]), 2),
                "from": world.explain(links, levels, last, s, real.get(s, set())),
            }
            for s in ranked
            if s in implied.index and np.isfinite(implied[s])
        },
    }


def studies(
    cfg: FuturesConfig,
    data: Nse,
    levels: Levels,
    links: Links,
    plain: pd.DataFrame,
    scores: pd.DataFrame,
    contracts: Contracts,
) -> dict[str, Any]:
    """The slow part, once an evening: which links are real, whether they help, which stop fits."""
    names = [s for s in cfg.contracts.margin_pct]
    stocks = [n.removesuffix(".NS") for n in names if n.removesuffix(".NS") not in INDEXES]
    return {
        "connections": world.connections(data, levels, sorted(stocks)),
        "evidence": world.evidence(data, levels, links, plain, scores),
        "stops": stop_table(cfg, data, scores, contracts),
    }


def lead_with_world(reasons: Mapping[str, str], effects: Mapping[str, Any]) -> dict[str, str]:
    """Say first what moved abroad, when it matters for the stock."""
    out = {}
    for symbol, text in reasons.items():
        found = effects.get(symbol)
        parts = [
            f"{p['name']} {p['moved_pct']:+.1f}% overnight"
            for p in (found or {}).get("from", [])[:2]
            if abs(p["effect_pct"]) >= 0.05
        ]
        out[symbol] = ", ".join([*parts, text]) if parts else text
    return out


def write(path: Path, feed: dict[str, Any]) -> None:
    """Prices are in the plain feed; they are not stored twice."""
    slim = {d: {k: v for k, v in day.items() if k != "quotes"} for d, day in feed["days"].items()}
    nse_model.write_feed(path, feed | {"days": slim})


def read(path: Path, plain: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The feed with the plain one's prices put back; sessions without prices are left out."""
    feed = nse_model.read_feed(path)
    if feed is None or plain is None:
        return None
    days = {
        d: day | {"quotes": plain["days"][d]["quotes"]}
        for d, day in feed["days"].items()
        if d in plain["days"]
    }
    return feed | {"days": days} if feed["day"] in days else None


def make(
    cfg: FuturesConfig,
    state: Path,
    data: Nse,
    ranking: tuple[pd.DataFrame, dict[str, list[ranker.Rule]], pd.DataFrame],
    fut: pd.DataFrame,
    contracts: Contracts,
    path: Path,
    opens: dt.date,
    final: bool,
    now: dt.datetime,
    waiting: Sequence[str],
) -> dict[str, Any]:
    """The whole feed of the second account. The tests and studies are made once per session."""
    assert cfg.world is not None
    account = cfg.world_account()
    plain, rules, own = ranking
    prices = series(read_prices(state))
    levels = world.levels(prices, markets(cfg.world), data.days, _midnight(opens))
    links = world.links(data, levels)
    scores = combine(plain, update_scores(state, data, own, levels, links), cfg.world.weight)
    before = nse_model.read_feed(path)
    today = data.days[-1].date().isoformat()
    if before and before["day"] == today and before.get("picked_by") == made_by(cfg):
        tests, found = before["tests"], before["world"]["studies"]
    else:
        tests = nse_model.run_tests(account, data, scores, contracts, with_race=False)
        found = studies(account, data, levels, links, plain, scores, contracts)
    tables = {n: nse_model.read_table(state, n) for n in ("opt", "dlv", "part")}
    tables |= {"fut": fut, "vix": pd.read_parquet(state / "vix.parquet")}
    stamp = now.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    feed = nse_model.make_feed(account, fut, data, scores, rules, tests, contracts, tables, stamp)
    ranked = [str(s) for s in scores.iloc[-1].dropna().index if s not in INDEXES]
    here = section(cfg, data, levels, links, prices, ranked, found["connections"])
    return feed | {
        "picked_by": made_by(cfg),
        "reasons": lead_with_world(feed["reasons"], here["effects"]),
        "world": here
        | {"final": final, "opens": opens.isoformat(), "waiting": list(waiting), "studies": found},
    }
