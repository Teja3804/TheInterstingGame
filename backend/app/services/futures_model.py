"""Storage and daily running of the futures plan's learned strategy (app.core.learned).

The history is scored once per model version; after that each new session is scored alone, by the
current year's model, and earlier scores are never changed."""

from __future__ import annotations

import bisect
import datetime as dt
import io
import json
import logging
import zlib
from collections.abc import Sequence
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import learned
from app.core.futures_strategies import Panels, market_is
from app.core.learned import Dividend, Features
from app.models import CorporateAction, FuturesModel
from app.services.calendars import utc_now

logger = logging.getLogger(__name__)

SCALE = 60_000  # scores are 0..1; stored as whole numbers, 65535 = no score
NONE = 65_535


# -- storage -----------------------------------------------------------------------------------


def read(db: Session, key: str, version: str) -> bytes | None:
    row = db.scalar(select(FuturesModel).where(FuturesModel.key == key))
    return zlib.decompress(row.data) if row is not None and row.version == version else None


def write(db: Session, key: str, version: str, data: bytes) -> None:
    row = db.scalar(select(FuturesModel).where(FuturesModel.key == key))
    if row is None:
        row = FuturesModel(key=key)
        db.add(row)
    row.version, row.data = version, zlib.compress(data, 6)
    row.updated_at = utc_now().replace(tzinfo=None)
    db.commit()


def read_json(db: Session, key: str, version: str) -> dict[str, Any] | None:
    raw = read(db, key, version)
    if raw is None:
        return None
    out: dict[str, Any] = json.loads(raw)
    return out


def _pack(scores: pd.DataFrame) -> bytes:
    values = np.nan_to_num(scores.to_numpy(float) * SCALE, nan=NONE).round().astype(np.uint16)
    out = io.BytesIO()
    np.savez(
        out,
        values=values,
        days=np.array([d.isoformat() for d in scores.index]),
        symbols=np.array([str(s) for s in scores.columns]),
    )
    return out.getvalue()


def _unpack(raw: bytes) -> pd.DataFrame:
    with np.load(io.BytesIO(raw), allow_pickle=False) as f:
        values = f["values"].astype(float)
        days = [dt.date.fromisoformat(str(d)) for d in f["days"]]
        symbols = [str(s) for s in f["symbols"]]
    values[values == NONE] = np.nan
    return pd.DataFrame(values / SCALE, index=days, columns=symbols)


def stored_scores(db: Session) -> pd.DataFrame:
    raw = read(db, "scores", learned.VERSION)
    return pd.DataFrame() if raw is None else _unpack(raw)


# -- running -----------------------------------------------------------------------------------


def dividends(db: Session, panels: Panels) -> list[Dividend]:
    """Paid dividends as a share of the previous close (dividend-adjusted prices: close enough
    to tell a large one from a small one)."""
    close = panels.close.ffill()
    days = [d.toordinal() for d in close.index]
    out: list[Dividend] = []
    rows = db.scalars(select(CorporateAction).where(CorporateAction.action_type == "dividend"))
    for row in rows:
        if row.symbol not in close.columns:
            continue
        i = bisect.bisect_left(days, row.date.toordinal())
        price = float(close[row.symbol].iloc[i - 1]) if 0 < i <= len(days) else float("nan")
        if price > 0:
            out.append(Dividend(row.symbol, row.date, 100 * float(row.value) / price))
    return out


def update_scores(db: Session, panels: Panels, paid: Sequence[Dividend]) -> pd.DataFrame:
    """All scores so far, with any session after the last stored one added."""
    old = stored_scores(db)
    last = panels.close.index[-1]
    if not old.empty and old.index[-1] >= last:
        return old
    since = None if old.empty else old.index[-1] + dt.timedelta(days=1)
    logger.info("scoring sessions from %s to %s", since or learned.FIRST_YEAR, last)
    new = learned.walk_forward(panels, paid, since).dropna(how="all")
    if new.empty:
        return old
    scores = new if old.empty else pd.concat([old, new])
    write(db, "scores", learned.VERSION, _pack(scores))
    return scores


# -- what it sees now --------------------------------------------------------------------------


def next_month_history(close: pd.DataFrame, day: dt.date, years: int = 8) -> dict[str, Any]:
    """How each stock did against the average stock in the calendar month after `day`, over the
    earlier years. Stocks with fewer than `years` years are left out."""
    month = day.month % 12 + 1
    monthly = close.copy()
    monthly.index = pd.PeriodIndex(pd.to_datetime(list(close.index)), freq="M")
    change = monthly.groupby(level=0).last().pct_change(fill_method=None).iloc[1:]
    if change.index[-1] == pd.Period(day, freq="M"):
        change = change.iloc[:-1]  # this month is not finished
    relative = change.sub(change.mean(axis=1), axis=0) * 100
    same = relative[[p.month == month for p in relative.index]]
    count = same.count()
    rows: list[dict[str, Any]] = [
        {
            "symbol": str(s),
            "avg_pct": round(float(same[s].mean()), 1),
            "beat": int((same[s] > 0).sum()),
            "years": int(count[s]),
        }
        for s in same.columns
        if count[s] >= years
    ]
    rows.sort(key=lambda r: r["avg_pct"], reverse=True)
    return {"month": month, "best": rows[:8], "worst": rows[-8:][::-1] if len(rows) > 8 else []}


def outlook(
    panels: Panels, f: Features, scores: pd.DataFrame, tradable: Sequence[str], top: int = 8
) -> dict[str, Any]:
    """The model's ranking on the latest session with the conditions behind it, for the page."""
    day = panels.close.index[-1]
    if scores.empty or day not in scores.index:
        return {}
    allowed = set(tradable)
    row = scores.loc[day].dropna()
    row = row[[s for s in row.index if s in allowed]].sort_values(ascending=False)

    def lines(part: pd.Series) -> list[dict[str, Any]]:
        return [
            {
                "symbol": str(s),
                "place": int(row.index.get_loc(s)) + 1,
                "stands_out": learned.stands_out(learned.conditions(f, str(s), day)),
            }
            for s in part.index
        ]

    kinds = {k: bool(market_is(panels.index, k).iloc[-1]) for k in (1, 2, 3)}
    return {
        "day": day.isoformat(),
        "stocks": len(row),
        "market": {
            "swings": "calm" if kinds[1] else "jumpy" if kinds[2] else "normal",
            "rising": kinds[3],
        },
        "best": lines(row.iloc[:top]),
        "worst": lines(row.iloc[-top:][::-1]),
        "season": next_month_history(panels.close, day),
    }
