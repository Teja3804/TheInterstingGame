"""The exit department: which exit rule the account uses, what every exited stock did
afterwards, and how its replacement compares (PAPER). The nightly study of past exits comes
from the ranking job (BACKTEST) and rule changes from the models' debate (app.lab.exit_lab)."""

from __future__ import annotations

import datetime as dt
import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields, replace
from typing import Any

from app.config import REPO_ROOT, FuturesPlayConfig
from app.core import exit_review as review
from app.core.exit_review import Trade
from app.core.exits import ExitRule
from app.core.futures import Play

EXITS_FILE = "futures-exits.json"  # written by `python -m app.lab export`
RULE_FIELDS = tuple(f.name for f in fields(ExitRule))
TRADE_FIELDS = ("stop_atr", "target_r", "max_hold")


def read_exits() -> dict[str, Any]:
    try:
        raw = json.loads((REPO_ROOT / "data" / EXITS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


@dataclass(frozen=True)
class ExitPlan:
    """The ranking trades' complete way out: the rule, the stop, the target and the time limit."""

    rule: ExitRule
    stop_atr: float
    target_r: float | None
    max_hold: int

    def values(self) -> dict[str, float]:
        return self.rule.params() | {
            "stop_atr": self.stop_atr,
            "target_r": self.target_r or 0.0,
            "max_hold": self.max_hold,
        }

    def changed(self, values: Mapping[str, Any]) -> ExitPlan:
        """This plan with some numbers replaced; a target of 0 means none."""
        own = {k: v for k, v in values.items() if k in RULE_FIELDS}
        for name in ("confirm", "unranked", "cooldown"):
            if name in own:
                own[name] = int(own[name])
        target = values.get("target_r", self.target_r) or None
        return ExitPlan(
            replace(self.rule, **own),
            float(values.get("stop_atr", self.stop_atr)),
            float(target) if target else None,
            int(values.get("max_hold", self.max_hold)),
        )

    def play(self, entry: FuturesPlayConfig) -> Play:
        return Play(
            entry.key, entry.name, self.stop_atr, self.target_r, self.max_hold, entry.priority
        )

    def words(self) -> list[str]:
        r, out = self.rule, []
        share = round(100 * (1 - r.keep_rank))
        out.append(
            f"A long closes when it falls out of the best {share}% of the ranking, a short when "
            f"it leaves the worst {share}%."
        )
        if r.confirm > 1:
            out.append(f"It must stay out for {r.confirm} evenings in a row first.")
        if r.winner_slack:
            out.append(
                f"A trade in profit may rank {abs(100 * r.winner_slack):.0f} points "
                f"{'worse' if r.winner_slack > 0 else 'better'} than that before it closes."
            )
        if r.loser_slack:
            out.append(
                f"A trade at a loss closes {abs(100 * r.loser_slack):.0f} points "
                f"{'later' if r.loser_slack > 0 else 'sooner'}."
            )
        if r.swap_lead:
            out.append(
                "Swap check: a fading stock that still ranks in the right half is sold only when "
                f"its replacement ranks at least {100 * r.swap_lead:.0f} points better."
            )
        if r.cooldown:
            out.append(
                f"A stock closed at a loss is not opened again on that side for {r.cooldown} "
                "sessions."
            )
        if r.trail:
            out.append(f"A trade closes after giving back {r.trail:g} times its first risk.")
        out.append(
            f"Stop at {self.stop_atr:g} times the usual daily range, "
            + (
                f"target at {self.target_r:g} times the risk"
                if self.target_r
                else "no fixed target"
            )
            + f", {self.max_hold} sessions at most."
        )
        return out


def exit_plan(entry: FuturesPlayConfig, approved: bool = True) -> ExitPlan:
    """The rule in config/futures.yaml, or the change the exit debate got approved."""
    own = {k: v for k, v in entry.params.items() if k in RULE_FIELDS}
    base = ExitPlan(ExitRule(**own), entry.stop_atr, entry.target_r, entry.max_hold)  # type: ignore[arg-type]
    change = read_exits().get("rule") if approved else None
    return base.changed(change) if change else base


# -- following a stock after its exit ------------------------------------------------------------


def follow(
    after: dict[str, dict[str, Any]],
    trades: Sequence[Trade],
    days: Mapping[str, Any],
    sessions: int,
) -> bool:
    """Extend every closed trade's price path with the feed's sessions, in the prices of the day
    it was closed (splits undone, chained into the next contract when its own ends). Safe to
    repeat; also fills in exits from before this was kept. Returns whether anything changed."""
    changed = False
    ordered = sorted(days)
    for t in trades:
        if t.closed is None or t.estimate:
            continue
        track = after.get(t.key)
        if track is None:
            track = {"contract": t.contract, "scale": 1.0, "path": []}
            after[t.key] = track
        if "swing_pct" not in track:  # the stock's usual daily range when it was sold
            sold = next((d for d in ordered if d >= t.closed), None)
            swing = (days[sold]["quotes"].get(t.symbol) or {}).get("atr_pct") if sold else None
            if swing:
                track["swing_pct"], changed = swing, True
        path = track["path"]
        for k, day in enumerate(ordered):
            if day < t.closed or (path and day <= path[-1][0]) or len(path) > sessions:
                continue
            quote = days[day]["quotes"].get(t.symbol)
            if quote is None:
                continue
            if day > t.closed:
                track["scale"] /= quote.get("factor") or 1.0
            contracts = quote["contracts"]
            if track["contract"] not in contracts:
                same = [c for c in contracts if c[:7] == str(track["contract"])[:7]]
                nearest = same[0] if same else min(contracts)
                old = days[ordered[k - 1]]["quotes"].get(t.symbol) if k and not same else None
                known = (old or {}).get("contracts", {})
                if track["contract"] in known and nearest in known:
                    track["scale"] *= known[track["contract"]][3] / known[nearest][3]
                track["contract"] = nearest
            o, c = contracts[track["contract"]][0], contracts[track["contract"]][3]
            path.append([day, round(o * track["scale"], 4), round(c * track["scale"], 4)])
            changed = True
    return changed


class Followed:
    """Closed trades with their price paths, and today's live prices on top."""

    def __init__(
        self,
        trades: Sequence[Trade],
        after: Mapping[str, Mapping[str, Any]],
        moved: Mapping[str, tuple[float, str]],
        today: str | None,
    ) -> None:
        self.trades = trades
        self.by_key = {t.key: t for t in trades}
        self._after, self._moved, self._today = after, moved, today

    def path(self, t: Trade) -> list[list[Any]]:
        return list((self._after.get(t.key) or {}).get("path", []))

    def last_close(self, t: Trade) -> float | None:
        path = self.path(t)
        return float(path[-1][2]) if path else None

    def now(self, t: Trade) -> float | None:
        """The latest price: today's when the market has moved it, else the last close."""
        close = self.last_close(t)
        moved = self._moved.get(t.symbol)
        if close is None or moved is None:
            return close
        return close * moved[0]

    def sessions(self, t: Trade) -> int:
        """Sessions since the day it was closed (that day is 0)."""
        done = max(0, len(self.path(t)) - 1)
        return done + (1 if t.symbol in self._moved and not t.estimate else 0)

    def price_on(self, t: Trade, day: str) -> float | None:
        """The opening price on `day`, or the exit price on the day it was closed."""
        if day == t.closed:
            return t.exit
        row = next((p for p in self.path(t) if p[0] >= day), None)
        if row is not None:
            return float(row[1])
        return self.last_close(t) if day == self._today else None

    def gain_while(self, sold: Trade, held: Trade) -> float | None:
        """What `sold` would have made, had it been kept, while `held` was in the account."""
        start = self.price_on(sold, held.opened)
        if held.closed is None:
            end = self.now(sold)
        else:
            row = next((p for p in self.path(sold) if p[0] >= held.closed), None)
            # Closed at the open, or during the day by its stop: then the day's close is nearest.
            end = None if row is None else row[2 if held.reason.startswith("stop") else 1]
        if start is None or end is None:
            return None
        return sold.sign * (float(end) - start) * sold.shares

    def band(self, t: Trade, wait: int, least: float, share: float) -> float:
        """The move that makes a real difference: a share of what this stock usually moves in
        `wait` sessions, so a jumpy stock needs more than a calm one."""
        swing = (self._after.get(t.key) or {}).get("swing_pct") or 0.0
        return max(least, share * float(swing) * math.sqrt(wait))

    def move_after(self, t: Trade, ahead: int) -> float | None:
        path = self.path(t)
        if len(path) <= ahead or not t.exit:
            return None
        return 100 * t.sign * (float(path[ahead][2]) / t.exit - 1)


def iso_week(day: str) -> str:
    year, week, _ = dt.date.fromisoformat(day).isocalendar()
    return f"{year}-{week:02d}"


def verdict(
    view: Followed,
    wait: int,
    band: float,
    enough: int,
    share: float = 0.0,
    ahead: Mapping[str, float] | None = None,
) -> dict[str, Any]:
    """Do the account's own exits come at the right time? (PAPER) `ahead` says, per closed trade,
    how much more its replacement made than keeping it would have, over the same days. It can excuse
    early exits only when it covers most of them and is beyond luck itself."""
    done = [t for t in view.trades if t.closed and t.exit]
    scored = [(t, m) for t in done if (m := view.move_after(t, wait)) is not None]
    marks = [review.judge(m, wait, wait, view.band(t, wait, band, share)) for t, m in scored]
    values = [m for _, m in scored]
    mean, t_stat = review.mean_and_t(values, [iso_week(str(t.closed)) for t, _ in scored])
    kept = [t.sign * (float(view.path(t)[wait][2]) - (t.exit or 0.0)) * t.shares for t, _ in scored]
    known = [t for t, _ in scored if ahead and t.key in ahead]
    swapped = [ahead[t.key] for t in known] if ahead else []
    gain, gain_t = review.mean_and_t(swapped, [iso_week(str(t.closed)) for t in known])
    covered = len(swapped) >= max(0.7 * len(scored), enough)
    state = review.timing(mean, t_stat, len(scored), enough)
    if state == "too early" and covered and (gain or 0) > 0 and (gain_t or 0) >= 2:
        state = "worth it"  # the stocks went on, but what replaced them did better still
    return {
        "exits": len(done),
        "judged": len(scored),
        "needed": enough,
        "wait": wait,
        "band_pct": band,
        "too_early": marks.count("too early"),
        "right": marks.count("right"),
        "no_difference": marks.count("no difference"),
        "avg_after_pct": None if mean is None else round(mean, 2),
        "t": None if t_stat is None else round(t_stat, 1),
        "missed": round(sum(v for v in kept if v > 0)),
        "avoided": round(-sum(v for v in kept if v < 0)),
        "swapped": len(swapped),
        "swaps_ahead": round(sum(swapped)),
        "swaps_t": None if gain_t is None else round(gain_t, 1),
        "state": state,
        "label": "PAPER",
    }
