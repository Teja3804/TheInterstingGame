"""The past test of the Nifty option account, made with the account's own engine on minute prices.

    python -m app.nifty_test swings INDEX_FOLDER OUT.parquet
    python -m app.nifty_test prepare OPTION_FOLDER OUT_FOLDER
    python -m app.nifty_test run OUT_FOLDER STATE RESULT.json

Made by hand, not every night. Sources, both free and public:
- options by the minute, ten strikes each side of the price, nearest expiry, Nov 2021 to Nov 2026:
  releases of github.com/Ved-Aghera-15/dhan-nifty-sensex-options-1min (unpacked);
- Nifty by the minute since 2017: github.com/technovusin/nifty50-historical-data (folder 1min).
STATE holds `nifty-swings.parquet` and `nifty-eves.parquet` (NSE's closing prices of every strike
on the evening before each weekly expiry, for the far protection the minute set does not reach),
both on branch `nse-data`."""

from __future__ import annotations

import datetime as dt
import gzip
import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.config import get_settings
from app.core import nifty_options as core
from app.core import nifty_swings as sw
from app.core import option_math as om
from app.services.nifty_options import gauge, plan_rules

OPENS = 9 * 60 + 15
INDIA = 19800  # seconds ahead of UTC


def swings(folder: Path, out: Path) -> None:
    """One row a session from Nifty's minute closes."""
    names = ["Timestamp", "Open", "Close"]
    t = pd.concat(
        pd.read_csv(f, usecols=names) for f in sorted(folder.glob("1min/*/*.csv"))
    ).drop_duplicates("Timestamp")
    t["d"] = t["Timestamp"].str[:10]
    clock = t["Timestamp"].str
    t["m"] = clock[11:13].astype(int) * 60 + clock[14:16].astype(int) - OPENS
    t = t[t["m"].between(0, sw.MINUTES - 1)].sort_values(["d", "m"])
    rows: list[sw.Swing] = []
    for day, g in t.groupby("d"):
        if len(g) < 300:
            continue
        line = g.set_index("m")["Close"].reindex(range(sw.MINUTES)).ffill().bfill().tolist()
        before = rows[-1].close if rows else None
        rows.append(sw.measure(str(day), float(g["Open"].iloc[0]), line, before))
    pd.DataFrame(rows, columns=list(sw.Swing._fields)).to_parquet(out, index=False)
    print(len(rows), rows[0].date, rows[-1].date)


def prepare(folder: Path, out: Path) -> None:
    """The minute set as one table a year."""
    out.mkdir(parents=True, exist_ok=True)
    years: dict[int, list[pd.DataFrame]] = {}
    for f in sorted(folder.glob("**/NIFTY_*.json.gz")):
        for name, s in json.loads(gzip.decompress(f.read_bytes()))["series"].items():
            if not s.get("timestamp"):
                continue
            clock = np.array(s["timestamp"], dtype="int64") + INDIA
            t = pd.DataFrame(
                {
                    "day": clock // 86400,
                    "m": (clock % 86400) // 60 - OPENS,
                    "k": np.array(s["strike"], dtype="float32"),
                    "call": name.endswith("CALL"),
                    "o": np.array(s["open"], dtype="float32"),
                    "c": np.array(s["close"], dtype="float32"),
                    "spot": np.array(s["spot"], dtype="float32"),
                }
            )
            year = int(pd.Timestamp(int(clock[0]), unit="s").year)
            years.setdefault(year, []).append(t[t["m"].between(0, sw.MINUTES - 1) & (t["c"] > 0)])
    for year, parts in years.items():
        t = pd.concat(parts, ignore_index=True).drop_duplicates(["day", "m", "k", "call"])
        t.to_parquet(out / f"nifty_{year}.parquet", compression="zstd", index=False)
        print(year, len(t), t["day"].nunique())


class PastDay:
    """One session of the minute set. Strikes it does not reach are priced with the volatility of
    NSE's closing price the evening before expiry."""

    def __init__(self, t: pd.DataFrame, expiry: dt.date, left: int, eves: pd.DataFrame) -> None:
        self._expiry, self._left, self._eves = expiry, left, eves
        spot = t.drop_duplicates("m").set_index("m")["spot"].reindex(range(sw.MINUTES))
        self.spots: list[float] = spot.ffill().bfill().tolist()
        self._strikes = np.sort(t["k"].unique())
        shape = (sw.MINUTES, 2, len(self._strikes))
        self._open, self._close = np.full(shape, np.nan), np.full(shape, np.nan)
        at = (t["m"].to_numpy(), t["call"].to_numpy(int), np.searchsorted(self._strikes, t["k"]))
        self._open[at], self._close[at] = t["o"], t["c"]
        self.modelled = 0

    def index(self, minute: int) -> float | None:
        return self.spots[minute]

    def _column(self, strike: float) -> int | None:
        j = int(np.searchsorted(self._strikes, strike))
        found = j < len(self._strikes) and self._strikes[j] == strike
        return j if found else None

    def _model(self, strike: float, kind: str, minute: int) -> float | None:
        row = self._eves.loc[self._eves["call"] == (kind == core.CALL)]
        if row.empty:
            return None
        near = row.iloc[(row["k"] - strike).abs().to_numpy().argmin()]
        if abs(near["k"] - strike) > 0.005 * strike:
            return None
        if self._left == 1 and minute >= 360:
            return float(near["c"])
        whole = 1.5 / 365  # a night and a day; only the shape between two known ends
        v = om.implied(float(near["c"]), float(near["f"]), strike, whole, kind == core.CALL)
        if v is None:
            return om.TICK
        rest = (1 - minute / sw.MINUTES) / 365 + (0.0 if self._left == 0 else whole)
        return max(om.value(self.spots[minute], strike, rest, v, kind == core.CALL), om.TICK)

    def _at(
        self, table: np.ndarray, expiry: dt.date, strike: float, kind: str, minute: int, back: int
    ) -> float | None:
        if expiry != self._expiry:
            return None
        j, c = self._column(strike), int(kind == core.CALL)
        if j is not None:
            for m in range(minute, max(minute - back, -1), -1):
                if np.isfinite(table[m, c, j]):
                    return float(table[m, c, j])
        self.modelled += 1
        return self._model(strike, kind, minute)

    def price(self, expiry: dt.date, strike: float, kind: str, minute: int) -> float | None:
        return self._at(self._close, expiry, strike, kind, minute, 5)

    def fill(self, expiry: dt.date, strike: float, kind: str, minute: int) -> float | None:
        """The next minute's first price."""
        return self._at(self._open, expiry, strike, kind, min(minute + 1, sw.MINUTES - 1), 1)


def _weekly_ends(days: list[str]) -> dict[str, str]:
    """Each day's nearest weekly expiry: Thursday until August 2025, then Tuesday; the session
    before when that is a holiday."""
    have, out = set(days), {}
    for text in days:
        day = dt.date.fromisoformat(text)
        for ahead in range(9):
            end = day + dt.timedelta(days=ahead)
            if end.weekday() != (3 if end < dt.date(2025, 9, 1) else 1):
                continue
            while end.isoformat() not in have and day <= end <= dt.date.fromisoformat(days[-1]):
                end -= dt.timedelta(days=1)
            if end >= day:
                out[text] = end.isoformat()
                break
    return out


def replay(rules: core.Rules, folder: Path, state_folder: Path) -> dict[str, Any]:
    plan_cfg = get_settings().futures
    assert plan_cfg is not None and plan_cfg.nifty_options is not None
    profile = plan_cfg.nifty_options.day_profile
    table = pd.read_parquet(state_folder / "nifty-swings.parquet")
    past = [sw.Swing(*row) for row in table.itertuples(index=False)]
    place = {row.date: i for i, row in enumerate(past)}
    eves = pd.read_parquet(state_folder / "nifty-eves.parquet")
    by_eve = dict(tuple(eves.groupby("exp")))
    minutes = pd.concat(pd.read_parquet(f) for f in sorted(folder.glob("nifty_*.parquet")))
    groups = {
        pd.Timestamp(int(str(d)), unit="D").date().isoformat(): g for d, g in minutes.groupby("day")
    }
    days = sorted(d for d in groups if d in place and groups[d]["m"].nunique() > 360)
    ends, order = _weekly_ends(days), {d: i for i, d in enumerate(days)}
    state = core.State(value=rules.capital)
    points, trades, modelled = [], [], 0
    for text in days:
        end = ends.get(text)
        if end is None or end not in order:
            points.append((text, state.value))
            continue
        left = order[end] - order[text]
        if state.legs and state.expiry != end:
            raise ValueError(f"a contract of {state.expiry} is still open on {text}")
        if left > 1:
            points.append((text, state.value))
            continue
        day = dt.date.fromisoformat(text)
        eve = by_eve.get(end, eves.iloc[:0])
        market = PastDay(groups[text], dt.date.fromisoformat(end), left, eve)
        before = past[: place[text]]
        plan = core.Plan(
            day,
            dt.date.fromisoformat(end),
            left,
            gauge(before, text, left, market.spots[0], market.spots, profile),
        )
        value, was = state.value, bool(state.legs)
        seen = core.run(rules, state, plan, market)
        if state.legs and left == 0:
            core.settle(rules, state, day, market.spots[-1], core.SETTLED)
        if was or seen.fills:
            modelled += market.modelled
        if seen.fills and left == 1:
            trades.append([value, None, text, end])
        if was and not state.legs and trades:
            trades[-1][1] = state.value
        points.append((text, state.value))
    return {"points": points, "trades": trades, "modelled": modelled}


def measure(rules: core.Rules, made: dict[str, Any]) -> dict[str, Any]:
    points: list[tuple[str, float]] = made["points"]
    days = [d for d, _ in points]
    values = np.array([v for _, v in points])
    change = np.diff(values, prepend=rules.capital)

    def added(letters: int, since: str = "") -> dict[str, float]:
        out: dict[str, float] = {}
        for d, x in zip(days, change, strict=True):
            if d >= since:
                out[d[:letters]] = out.get(d[:letters], 0.0) + float(x)
        return out

    months = np.array(list(added(7).values()))
    done = [b - a for a, b, *_ in made["trades"] if b is not None]
    fall = float((np.maximum(np.maximum.accumulate(values), rules.capital) - values).max())
    rng = np.random.default_rng(1)
    drawn = [rng.choice(months, len(months)).mean() for _ in range(4000)]
    return {
        "avg_month": round(float(months.mean())),
        "recent_month": round(float(np.mean(list(added(7, "2024-01").values())))),
        "low_month": round(float(np.quantile(drawn, 0.05))),
        "high_month": round(float(np.quantile(drawn, 0.95))),
        "worst_month": round(float(months.min())),
        "worst_day": round(float(change.min())),
        "worst_fall": round(fall),
        "months_up_pct": round(100 * float((months > 0).mean())),
        "won_pct": round(100 * float(np.mean([x > 0 for x in done]))),
        "trades": len(done),
        "trades_per_month": round(len(done) / len(months), 1),
        "years": {y: round(v) for y, v in added(4).items()},
    }


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args[:1] == ["swings"] and len(args) == 3:
        swings(Path(args[1]), Path(args[2]))
    elif args[:1] == ["prepare"] and len(args) == 3:
        prepare(Path(args[1]), Path(args[2]))
    elif args[:1] == ["run"] and len(args) == 4:
        cfg = get_settings().futures
        assert cfg is not None and cfg.nifty_options is not None
        rules = plan_rules(cfg.nifty_options)
        made = replay(rules, Path(args[1]), Path(args[2]))
        days = [d for d, _ in made["points"]]
        twice = replace(rules, gap_points=2 * rules.gap_points, gap_share=2 * rules.gap_share)
        result = {
            "made_on": dt.date.today().isoformat(),
            "first": days[0],
            "last": days[-1],
            "lots": rules.lots,
            **measure(rules, made),
            "double_gap_month": measure(twice, replay(twice, Path(args[1]), Path(args[2])))[
                "avg_month"
            ],
        }
        Path(args[3]).write_text(json.dumps(result, indent=1), encoding="utf-8")
        print(json.dumps(result, indent=1), made["modelled"])
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
