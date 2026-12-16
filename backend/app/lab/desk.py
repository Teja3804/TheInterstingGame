"""Desk review of the PAPER account: where it loses money, and which rule changes would have
done better across several separate one-year windows (BACKTEST replays of the paper rules).

The pure functions take fills and day points; `build_desk` reads the database through the
paper service. Nothing here changes the account: applying a change is the judge's step.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import statistics
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from app.core import paper as engine_mod
from app.lab.config import DeskConfig


class KnobError(ValueError):
    """A proposed rule change outside the allowed knobs or ranges."""


def validate_knobs(raw: Any, desk: DeskConfig) -> dict[str, Any]:
    if not isinstance(raw, dict) or not raw:
        raise KnobError("knobs must be a non-empty object")
    out: dict[str, Any] = {}
    for name, value in raw.items():
        rule = desk.knobs.get(name)
        if rule is None:
            raise KnobError(f"unknown knob {name!r}")
        if rule.type == "choice":
            if value not in (rule.choices or []):
                raise KnobError(f"{name} must be one of {rule.choices}")
            out[name] = str(value)
            continue
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise KnobError(f"{name} must be a number")
        if rule.type == "int":
            if float(value) != int(value):
                raise KnobError(f"{name} must be a whole number")
            value = int(value)
        if (rule.min is not None and value < rule.min) or (
            rule.max is not None and value > rule.max
        ):
            raise KnobError(f"{name}={value} is outside {rule.min:g}..{rule.max:g}")
        out[name] = value
    return out


def apply_knobs(base: engine_mod.EngineParams, knobs: Mapping[str, Any]) -> engine_mod.EngineParams:
    params = dataclasses.replace(base, **dict(knobs))
    if params.min_positions > params.max_positions:
        raise KnobError("min_positions cannot exceed max_positions")
    return params


def rule_conflicts(params: engine_mod.EngineParams, desk: DeskConfig) -> list[str]:
    """Which of your paper-account rules these settings break (empty = none)."""
    problems: list[str] = []
    for name, limit in desk.your_rules.items():
        value = getattr(params, name)
        if limit.min is not None and value < limit.min:
            problems.append(f"{name} {value:g} is below your {limit.min:g}")
        if limit.max is not None and value > limit.max:
            problems.append(f"{name} {value:g} is above your {limit.max:g}")
    if params.filler_mode == "off":
        problems.append(
            "no fill-ins: cash can stay above your max_cash_pct and holdings below your minimum"
        )
    elif params.filler_mode == "min_score_only":
        problems.append("fill-ins only at the minimum score: cash and holdings rules can be missed")
    return problems


def summarise(
    points: Sequence[engine_mod.DayPoint],
    fills: Sequence[engine_mod.Fill],
    start_capital: float,
) -> dict[str, Any]:
    peak, worst = start_capital, 0.0
    for p in points:
        peak = max(peak, p.equity)
        worst = max(worst, (1 - p.equity / peak) * 100.0)
    final = points[-1].equity if points else start_capital
    sells = [f for f in fills if f.side == "sell" and f.realized_pnl is not None]
    return {
        "return_pct": round((final / start_capital - 1) * 100.0, 1),
        "final_value": round(final),
        "max_drawdown_pct": round(worst, 1),
        "avg_invested_pct": round(statistics.fmean(p.invested_pct for p in points), 1)
        if points
        else None,
        "sells": len(sells),
        "winning_sells_pct": round(
            100.0 * sum(1 for f in sells if (f.realized_pnl or 0) > 0) / len(sells), 1
        )
        if sells
        else None,
        "costs": round(sum(f.costs for f in fills)),
    }


def _exit_group(reason: str) -> str:
    text = reason.lower()
    for key in ("stop", "target", "time limit", "exit signal", "risk cut", "trim"):
        if text.startswith(key):
            return key
    return "other"


def breakdown(fills: Sequence[engine_mod.Fill]) -> dict[str, Any]:
    """Realised P/L (net of costs) by exit reason, by entry type, by strategy and by stock."""
    lots: dict[str, list[tuple[bool, str]]] = defaultdict(
        list
    )  # symbol -> open buys (filler, strategy)
    by_exit: dict[str, list[float]] = defaultdict(list)
    by_entry: dict[str, list[float]] = defaultdict(list)
    by_strategy: dict[str, list[float]] = defaultdict(list)
    by_stock: dict[str, float] = defaultdict(float)
    for fill in fills:
        if fill.side == "buy":
            lots[fill.symbol].append((fill.reason.startswith("fill-in"), fill.strategy))
            continue
        if fill.realized_pnl is None:
            continue
        filler, strategy = lots[fill.symbol][0] if lots[fill.symbol] else (False, fill.strategy)
        if not fill.reason.startswith("trim") and lots[fill.symbol]:
            lots[fill.symbol].pop(0)
        pnl = float(fill.realized_pnl)
        by_exit[_exit_group(fill.reason)].append(pnl)
        by_entry["fill-in" if filler else "strategy signal"].append(pnl)
        by_strategy[strategy].append(pnl)
        by_stock[fill.symbol] += pnl

    def table(groups: Mapping[str, list[float]]) -> dict[str, dict[str, Any]]:
        return {
            k: {"sells": len(v), "pnl": round(sum(v)), "winners": sum(1 for x in v if x > 0)}
            for k, v in sorted(groups.items(), key=lambda kv: sum(kv[1]))
        }

    ranked = sorted(by_stock.items(), key=lambda kv: kv[1])
    return {
        "by_exit": table(by_exit),
        "by_entry": table(by_entry),
        "by_strategy": table(by_strategy),
        "worst_stocks": [{"symbol": s, "pnl": round(v)} for s, v in ranked[:3]],
        "best_stocks": [{"symbol": s, "pnl": round(v)} for s, v in reversed(ranked[-3:])],
    }


def compare(
    variant: Sequence[Mapping[str, Any]], current: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """How a variant did against the current settings, window by window."""
    won = sum(1 for v, c in zip(variant, current, strict=True) if v["return_pct"] > c["return_pct"])
    return {
        "windows_won": won,
        "windows": len(current),
        "avg_return_pct": round(statistics.fmean(v["return_pct"] for v in variant), 1),
        "avg_drawdown_pct": round(statistics.fmean(v["max_drawdown_pct"] for v in variant), 1),
    }


def auto_applicable(entry: Mapping[str, Any], current: Mapping[str, Any], desk: DeskConfig) -> bool:
    """Inside your rules, won enough windows, and no larger average worst fall."""
    return (
        not entry["conflicts"]
        and entry["vs_current"]["windows_won"]
        >= min(desk.auto_apply_min_windows_won, entry["vs_current"]["windows"])
        and entry["vs_current"]["avg_drawdown_pct"] <= current["vs_current"]["avg_drawdown_pct"]
        and bool(entry["knobs"])
    )


def _money(value: float) -> str:
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 100_000:
        return f"{sign}₹{value / 100_000:.1f} lakh"
    return f"{sign}₹{value:,.0f}"


def facts(desk_record: Mapping[str, Any]) -> list[str]:
    """Plain statements computed from the replays (BACKTEST), for the report and the models."""
    windows = desk_record["windows"]
    current = desk_record["variants"][0]
    lines = []
    per_year = ", ".join(
        f"{w['from'][:7]}→{w['to'][:7]} {r['return_pct']:+.1f}% (Nifty {w['benchmark_return_pct']:+.1f}%)"
        for w, r in zip(windows, current["results"], strict=True)
    )
    lines.append(f"Current paper rules, replayed (BACKTEST), newest year first: {per_year}.")
    b = desk_record["breakdown"]
    entry = b["by_entry"]
    if entry:
        parts = [f"{k}: {v['sells']} exits, {_money(v['pnl'])}" for k, v in entry.items()]
        lines.append("Last year by how the position was opened: " + "; ".join(parts) + ".")
    if b["by_exit"]:
        parts = [f"{k} {v['sells']}× {_money(v['pnl'])}" for k, v in b["by_exit"].items()]
        lines.append("Last year by exit: " + "; ".join(parts) + ".")
    if b["worst_stocks"]:
        lines.append(
            "Worst stocks last year: "
            + ", ".join(f"{s['symbol']} {_money(s['pnl'])}" for s in b["worst_stocks"])
            + f". Costs and slippage: {_money(current['results'][0]['costs'])}."
        )
    better = [
        v
        for v in desk_record["variants"][1:]
        if v["vs_current"]["windows_won"] * 2 > v["vs_current"]["windows"]
    ]
    best: Mapping[str, Any] | None = None
    if better:
        best = max(better, key=lambda v: v["vs_current"]["avg_return_pct"])
        lines.append(
            f"Best change found: {best['name']} beat the current rules in {best['vs_current']['windows_won']} of "
            f"{best['vs_current']['windows']} years (average {best['vs_current']['avg_return_pct']:+.1f}% vs "
            f"{current['vs_current']['avg_return_pct']:+.1f}%)"
            + (
                f"; it breaks your rules ({'; '.join(best['conflicts'])})."
                if best["conflicts"]
                else "; it stays inside your rules."
            )
        )
    else:
        lines.append("No tested change beat the current rules in most years.")
    others = desk_record["variants"][1:]
    if others:
        top = max(others, key=lambda v: v["vs_current"]["avg_return_pct"])
        if top["vs_current"]["avg_return_pct"] > current["vs_current"]["avg_return_pct"] and (
            not better or top is not best
        ):
            lines.append(
                f"Biggest average gain: {top['name']} ({top['vs_current']['avg_return_pct']:+.1f}% a year vs "
                f"{current['vs_current']['avg_return_pct']:+.1f}%), but it beat the current rules in only "
                f"{top['vs_current']['windows_won']} of {top['vs_current']['windows']} years"
                + (
                    f" and breaks your rules ({'; '.join(top['conflicts'])})."
                    if top["conflicts"]
                    else "."
                )
            )
    return lines


def run_variants(
    desk: DeskConfig,
    base: engine_mod.EngineParams,
    windows: Sequence[list[dt.date]],
    build: Callable[[dt.date, str | None], engine_mod.SessionInput],
    replay: Callable[..., tuple[list[engine_mod.Fill], list[engine_mod.DayPoint], int]],
    variants: Sequence[tuple[str, str, Mapping[str, Any]]],
    current_results: Sequence[Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Replay each (id, name, knobs) over every window. The first variant must be the current one
    unless `current_results` is given."""
    out: list[dict[str, Any]] = []
    for vid, name, knobs in variants:
        params = apply_knobs(base, knobs)
        results = []
        for dates in windows:
            fills, points, _ = replay(params, dates, build)
            results.append(summarise(points, fills, base.start_capital))
        reference = (
            current_results
            if current_results is not None
            else (out[0]["results"] if out else results)
        )
        out.append(
            {
                "id": vid,
                "name": name,
                "knobs": dict(knobs),
                "conflicts": rule_conflicts(params, desk),
                "results": results,
                "vs_current": compare(results, reference),
            }
        )
    return out
