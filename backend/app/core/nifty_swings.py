"""How much Nifty is expected to swing: a regression on its past daily swings, and the gauge D that
compares it with what the option prices expect. Pure functions.

One row a session: `day`, the sum of squared 5-minute moves between open and close; `night`, the squared
move from the last close to the open; `close`."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np
import pandas as pd

MINUTES = 375  # 9:15 to 15:30
LEAST_ROWS = 300
YEAR = 250
SMALL = 1e-6
STRADDLE = 0.798  # an at-the-money straddle costs this share of the expected swing: sqrt(2 / pi)


class Swing(NamedTuple):
    date: str
    day: float
    night: float
    close: float


@dataclass(frozen=True)
class Forecast:
    day: float  # expected variance of the next session, open to close
    night: float  # the nights' variance as a share of the days', past year


def measure(
    date: str, opened: float, minutes: Sequence[float], before: float | None, upto: int = MINUTES
) -> Swing:
    """A session's swing from its minute closes (`minutes[0]` ends at 9:16). `upto`: minutes known so far."""
    five = [minutes[i] for i in range(4, min(upto, len(minutes)), 5)]
    day = math.log(five[0] / opened) ** 2
    day += sum(math.log(b / a) ** 2 for a, b in zip(five, five[1:], strict=False))
    night = math.log(opened / before) ** 2 if before else 0.0
    return Swing(date, day, night, minutes[min(upto, len(minutes)) - 1])


def _readings(t: pd.DataFrame) -> pd.DataFrame:
    """What is known at the end of each session."""
    return pd.DataFrame(
        {
            "one": 1.0,
            "day": np.log(t["day"]),
            "week": np.log(t["day"].rolling(5).mean()),
            "month": np.log(t["day"].rolling(22).mean()),
            "nights": np.log(t["night"].rolling(5).mean() + SMALL),
            "nights_month": np.log(t["night"].rolling(22).mean() + SMALL),
            "fall": np.log(t["close"]).diff(5).clip(upper=0),
        }
    )


def forecast(rows: Sequence[Swing], half_year: str) -> Forecast | None:
    """For the session after the last row. Learned only from sessions before `half_year` (ISO date)."""
    t = pd.DataFrame(rows, columns=list(Swing._fields))
    t = t[t["day"] > SMALL / 10].reset_index(drop=True)
    if len(t) < LEAST_ROWS:
        return None
    x = _readings(t)
    later = np.log(t["day"]).shift(-1)
    known = x.notna().all(axis=1)
    learn = known & later.notna() & (t["date"].shift(-1) < half_year)
    if learn.sum() < LEAST_ROWS / 2 or not known.iloc[-1]:
        return None
    a, y = x[learn].to_numpy(float), later[learn].to_numpy(float)
    weights = np.linalg.lstsq(a, y, rcond=None)[0]
    spread = float(np.var(y - a @ weights))
    expected = math.exp(float(x.iloc[-1].to_numpy(float) @ weights) + spread / 2)
    year = t.tail(YEAR)
    return Forecast(expected, float(year["night"].mean() / year["day"].mean()))


def half_year_of(date: str) -> str:
    return f"{date[:4]}-{'01' if date[5:7] < '07' else '07'}-01"


def share_left(minute: int, profile: Sequence[float]) -> float:
    """The part of a normal day's variance still to come after `minute`. `profile`: by half hour; the last
    one holds only a quarter of an hour."""
    i = min(minute // 30, len(profile) - 1)
    size = min(30, MINUTES - 30 * i)
    rest = sum(profile[i + 1 :]) + profile[i] * max(0.0, 1 - (minute - 30 * i) / size)
    return rest / sum(profile)


def dearness(straddle: float, index: float, expected_variance: float) -> float:
    """D: the variance the option prices expect until expiry against the one expected from past swings."""
    return (straddle / STRADDLE / index) ** 2 / expected_variance
