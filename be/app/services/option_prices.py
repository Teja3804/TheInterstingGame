"""NSE's option prices beside the nightly ranking: kept in one small file (branch nse-model) and
handed to the option accounts one day at a time. Also the running session's (live tables)."""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import pandas as pd

from app.core.options import CALL, PUT, Bar
from app.models import LiveFuture, LiveOption
from app.providers.nse import fetch_option_prices

FILE = "option-prices.parquet"
TESTS_FILE = "option-tests.json"
SAME = 0.002  # strikes this close are one: after a split NSE rounds them


def stored_days(path: Path) -> list[str]:
    return sorted(pd.read_parquet(path, columns=["d"])["d"].unique()) if path.exists() else []


def missing(path: Path, feed: Mapping[str, Any], keep: int) -> list[str]:
    """Sessions of the ranking whose option prices are not stored: all since the last stored one, or
    just the last session when the file is new."""
    days, have = sorted(feed["days"]), stored_days(path)
    if not have:
        return days[-1:]
    return [d for d in days[-keep:] if d > have[-1]]


def keep(path: Path, feed: Mapping[str, Any], sessions: int) -> list[str]:
    """Add what is missing, oldest first, and drop the oldest days. Returns the days added."""
    added: list[str] = []
    for day in missing(path, feed, sessions):
        months = {
            s.removesuffix(".NS"): {e: float(r[3]) for e, r in q["contracts"].items()}
            for s, q in feed["days"][day]["quotes"].items()
        }
        found = fetch_option_prices(dt.date.fromisoformat(day), months)
        if found is None:
            break  # a later day must not hide this one
        table = pd.concat([pd.read_parquet(path), found]) if path.exists() else found
        last = sorted(table["d"].unique())[-sessions:]
        path.parent.mkdir(parents=True, exist_ok=True)
        table[table["d"].isin(last)].to_parquet(path, compression="zstd", index=False)
        added.append(day)
    return added


def read(path: Path) -> dict[str, pd.DataFrame]:
    if not path.exists():
        return {}
    return {str(d): x for d, x in pd.read_parquet(path).groupby("d")}


def _find(options: Mapping[float, Bar], strike: float) -> Bar | None:
    near = min(options, key=lambda k: abs(k - strike), default=None)
    return options[near] if near is not None and abs(near / strike - 1) < SAME else None


class _Kept:
    """Prices by stock and month, as app.core.options.Chains wants them."""

    def __init__(self) -> None:
        self._futures: dict[str, dict[dt.date, tuple[float, float, int]]] = {}
        self._options: dict[tuple[str, dt.date, str], dict[float, Bar]] = {}
        self._shares: dict[str, float] = {}

    def months(self, symbol: str) -> list[dt.date]:
        return sorted(self._futures.get(symbol, {}))

    def future(self, symbol: str, expiry: dt.date) -> tuple[float, float, int] | None:
        return self._futures.get(symbol, {}).get(expiry)

    def share(self, symbol: str) -> float | None:
        return self._shares.get(symbol)

    def ladder(self, symbol: str, expiry: dt.date, kind: str) -> dict[float, Bar]:
        return self._options.get((symbol, expiry, kind), {})

    def bar(self, symbol: str, expiry: dt.date, strike: float, kind: str) -> Bar | None:
        return _find(self.ladder(symbol, expiry, kind), strike)


class EveningPrices(_Kept):
    def __init__(self, quotes: Mapping[str, Any], options: pd.DataFrame) -> None:
        super().__init__()
        for symbol, q in quotes.items():
            if q.get("spot"):
                self._shares[symbol] = float(q["spot"])
            self._futures[symbol] = {
                dt.date.fromisoformat(e): (float(r[0]), float(r[3]), int(r[4]))
                for e, r in q["contracts"].items()
            }
        for r in options.itertuples(index=False):
            key = (f"{r.sym}.NS", dt.date.fromisoformat(str(r.exp)), CALL if r.call else PUT)
            self._options.setdefault(key, {})[float(r.k)] = Bar(  # type: ignore[arg-type]
                *(float(v) for v in (r.o, r.h, r.l, r.c, r.n))  # type: ignore[arg-type]
            )


class LivePrices(_Kept):
    """What NSE's website showed for `day`. A stock it did not show has no prices here."""

    def __init__(
        self, day: dt.date, futures: Iterable[LiveFuture], options: Iterable[LiveOption]
    ) -> None:
        super().__init__()
        self.rows: dict[tuple[str, str, str], dict[float, LiveOption]] = {}
        for f in futures:
            if f.date == day:
                month = dt.date.fromisoformat(f.contract)
                self._futures.setdefault(f.symbol, {})[month] = (f.open, f.price, 0)
        for o in options:
            if o.date != day:
                continue
            self.rows.setdefault((o.symbol, o.contract, o.kind), {})[o.strike] = o
            if o.price > 0 and o.volume > 0:
                key = (o.symbol, dt.date.fromisoformat(o.contract), o.kind)
                self._options.setdefault(key, {})[o.strike] = Bar(
                    o.open, o.high, o.low, o.price, o.volume
                )

    def row(self, symbol: str, contract: str, strike: float, kind: str) -> LiveOption | None:
        for k, row in self.rows.get((symbol, contract, kind), {}).items():
            if abs(k / strike - 1) < SAME:
                return row
        return None
