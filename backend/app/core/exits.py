"""When to leave a trade. Pure: no network, no DB, no I/O.

The ranking says which stocks to hold; this rule says how far a held stock may fall in the ranking
before it is closed. The exit department (app.services.exit_review, app.lab.exit_lab) studies past
exits and proposes changes to these few numbers; nothing else about an exit can be changed."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass

from app.core.futures import LONG, Position, Signal

FADED = "no longer ranked well"
UNRANKED = "left the ranking"
TRAIL = "gave back part of its best profit"


@dataclass(frozen=True)
class ExitRule:
    keep_rank: float = 0.65  # a long must rank above this (0..1), a short below one minus it
    winner_slack: float = 0.0  # a trade in profit may rank this much worse; below zero = sooner
    loser_slack: float = 0.0  # the same for a trade at a loss
    winner_from: float = 0.0  # profit, in units of the first risk, from which it is a winner
    confirm: int = 1  # evenings in a row out of favour before it closes
    unranked: int = 1  # evenings in a row without a rank before it closes
    swap_lead: float = 0.0  # keep a faded stock unless a free candidate on its side ranks this
    # much better; one that crossed to the other half of the ranking always closes. 0 = off
    cooldown: int = 0  # sessions before a stock closed at a loss may be opened again on that side
    trail: float = (
        0.0  # close after giving back this many units of risk from the best close; 0 = off
    )

    def limit(self, profit: float) -> float:
        slack = self.winner_slack if profit > self.winner_from else 0.0
        if profit < 0:
            slack = self.loser_slack
        return min(1.0, max(0.0, self.keep_rank - slack))

    def params(self) -> dict[str, float]:
        return asdict(self)


def favour(position: Position, rank: float) -> float:
    """The rank seen from the trade's side: 1 is best for a long and for a short alike."""
    return rank if position.side == LONG else 1 - rank


def profit_in_risk(position: Position, price: float | None = None) -> float:
    risk = abs(position.entry_price - position.stop)
    now = position.mark if price is None else price
    return position.sign * (now - position.entry_price) / risk if risk > 0 else 0.0


def leaving(
    positions: Mapping[str, Position],
    recent: Sequence[Mapping[str, float]],
    rules: Mapping[str, ExitRule],
    prices: Mapping[str, float] | None = None,
    offers: Mapping[str, Sequence[float]] | None = None,
) -> dict[str, str]:
    """Held stocks to close at the next open, with the reason. `recent` holds the ranks of the
    latest evenings, newest first; `rules` maps a strategy to its rule; `prices` are today's
    closes (a position's own mark is still yesterday's when this is asked); `offers` holds, per
    side, how well the stocks that could replace it rank (seen from that side)."""
    out: dict[str, str] = {}
    faded: list[tuple[float, str]] = []
    for symbol, p in positions.items():
        rule = rules.get(p.strategy)
        if rule is None:
            continue
        price = (prices or {}).get(symbol)
        profit = profit_in_risk(p, price)
        best = max(profit, profit_in_risk(p, p.best) if p.best else profit)
        if rule.trail > 0 and best - profit >= rule.trail and best > 0:
            out[symbol] = TRAIL
            continue
        seen = [_number(day.get(symbol)) for day in recent]
        missing = 0
        for value in seen:
            if value is not None:
                break
            missing += 1
        if missing >= max(1, rule.unranked):
            out[symbol] = UNRANKED
            continue
        if missing:
            continue
        limit = rule.limit(profit)
        evenings = seen[: max(1, rule.confirm)]
        if len(evenings) == max(1, rule.confirm) and all(
            v is not None and favour(p, v) < limit for v in evenings
        ):
            now = favour(p, evenings[0] or 0.0)
            if rule.swap_lead > 0 and now >= 0.5:
                faded.append((now, symbol))
            else:
                out[symbol] = FADED
    # The worst-ranked stock gets the best replacement; without a clear one the stock stays.
    free = {side: sorted(values, reverse=True) for side, values in (offers or {}).items()}
    for now, symbol in sorted(faded):
        p = positions[symbol]
        waiting = free.get(p.side) or []
        if waiting and waiting[0] - now >= rules[p.strategy].swap_lead:
            waiting.pop(0)
            out[symbol] = FADED
    return out


def offers_from(
    signals: Iterable[Signal], ranks: Mapping[str, float], held: Iterable[str]
) -> dict[str, list[float]]:
    """How well today's candidates that are not held rank, per side."""
    taken = set(held)
    out: dict[str, list[float]] = {}
    for x in signals:
        rank = _number(ranks.get(x.symbol))
        if x.symbol not in taken and rank is not None:
            out.setdefault(x.side, []).append(rank if x.side == LONG else 1 - rank)
    return out


def resting(
    closed_at_loss: Mapping[tuple[str, str], int], rules: Mapping[str, ExitRule], signal: Signal
) -> bool:
    """Whether this stock lost money on this side too recently to be opened again.
    `closed_at_loss` maps (stock, side) to the sessions since."""
    rule = rules.get(signal.play.key)
    since = closed_at_loss.get((signal.symbol, signal.side))
    return rule is not None and since is not None and since < rule.cooldown


def _number(value: float | None) -> float | None:
    return value if value is not None and math.isfinite(value) else None
