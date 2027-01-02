"""One day of Nifty and its options, about every 10 seconds, from the charts of NSE's public website
(www.nseindia.com). Free, no key. NSE shows the latest session until the next one starts."""

from __future__ import annotations

import bisect
import datetime as dt
import json
import urllib.request
from typing import NamedTuple

from app.providers.nse import NseError
from app.providers.nse_live import NseLive

OPENS = 9 * 3600 + 15 * 60
MINUTES = 375
OLD = 300  # seconds: a last trade older than this is no price
SOON = 90  # seconds within which the next trade must come for an order to be filled
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/%5ENSEI?interval=5m&range=1mo"
INDEX_CHART = "api/NextApi/apiClient/indexTrackerApi"
OPTION_CHART = "api/chart-databyindex"
CONTRACTS = "api/option-chain-contract-info"


class Trace(NamedTuple):
    day: dt.date
    seconds: list[int]  # since midnight, India
    prices: list[float]


def parse_trace(text: str, wrapped: bool = False) -> tuple[Trace, list[str]]:
    """A chart's points, and each one's market phase. NSE writes India's clock as if it were UTC."""
    try:
        raw = json.loads(text)
        points = (raw["data"] if wrapped else raw)["grapthData"]
        rows = sorted((int(p[0]) // 1000, float(p[1]), str((*p, "", "")[2])) for p in points)
        rows = [r for r in rows if r[1] > 0]
        if not rows:
            raise NseError("intraday chart: empty")
        day = rows[-1][0] // 86400
        rows = [r for r in rows if r[0] // 86400 == day]
        trace = Trace(
            dt.date(1970, 1, 1) + dt.timedelta(days=day),
            [r[0] % 86400 for r in rows],
            [r[1] for r in rows],
        )
        return trace, [r[2] for r in rows]
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        raise NseError("intraday chart: unreadable answer") from exc


def parse_expiries(text: str) -> list[dt.date]:
    try:
        found = [
            dt.datetime.strptime(x, "%d-%b-%Y").date() for x in json.loads(text)["expiryDates"]
        ]
    except (ValueError, KeyError, TypeError) as exc:
        raise NseError("expiry dates: unreadable answer") from exc
    return sorted(found)


def parse_yahoo(text: str) -> dict[str, tuple[float, list[float], float]]:
    """Session -> its open, its 5-minute closes and its last price, from Yahoo's chart of Nifty."""
    try:
        found = json.loads(text)["chart"]["result"][0]
        quote = found["indicators"]["quote"][0]
        shift = int(found["meta"]["gmtoffset"])
        out: dict[str, tuple[float, list[float], float]] = {}
        for at, opened, close in zip(
            found["timestamp"], quote["open"], quote["close"], strict=True
        ):
            local = int(at) + shift
            if close is None or not OPENS <= local % 86400 < OPENS + 60 * MINUTES:
                continue
            day = (dt.date(1970, 1, 1) + dt.timedelta(days=local // 86400)).isoformat()
            if day not in out:
                out[day] = (float(opened or close), [], 0.0)
            first, closes, _ = out[day]
            out[day] = (first, [*closes, float(close)], float(close))
        return out
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        raise NseError("Yahoo's Nifty chart: unreadable answer") from exc


class NseDay:
    """The running (or last) session. Each option's chart is read once, when first asked for."""

    def __init__(self, source: NseIntraday, trace: Trace, phases: list[str]) -> None:
        self._source, self.day = source, trace.day
        before = [p for s, p in zip(trace.seconds, trace.prices, strict=True) if s < OPENS]
        inside = [
            (s, p)
            for s, p, phase in zip(trace.seconds, trace.prices, phases, strict=True)
            if s >= OPENS and phase != "PO"
        ]
        # The open is the price the pre-open auction ends with.
        self.open = before[-1] if before else inside[0][1] if inside else 0.0
        self.minutes: list[float | None] = [None] * MINUTES
        for s, p in inside:
            m = (s - OPENS) // 60
            if m < MINUTES:
                self.minutes[m] = p
        self.known = max((m for m, p in enumerate(self.minutes) if p is not None), default=-1) + 1
        for m in range(1, self.known):
            if self.minutes[m] is None:
                self.minutes[m] = self.minutes[m - 1]
        self._options: dict[tuple[str, float, str], Trace | None] = {}
        self.failed: list[str] = []

    def index(self, minute: int) -> float | None:
        return self.minutes[minute]

    def closes(self) -> list[float]:
        """Nifty at the end of each minute known so far."""
        return [p for p in self.minutes[: self.known] if p is not None]

    def _trace(self, expiry: dt.date, strike: float, kind: str) -> Trace | None:
        key = expiry.isoformat(), strike, kind
        if key not in self._options:
            try:
                found = self._source.option(expiry, strike, kind)
                self._options[key] = found if found.day == self.day else None
            except NseError as exc:
                self._options[key] = None
                self.failed.append(f"{strike:g} {kind}: {exc}")
        return self._options[key]

    def price(self, expiry: dt.date, strike: float, kind: str, minute: int) -> float | None:
        t = self._trace(expiry, strike, kind)
        if t is None:
            return None
        end = OPENS + 60 * (minute + 1)
        i = bisect.bisect_left(t.seconds, end) - 1
        return t.prices[i] if i >= 0 and t.seconds[i] >= end - OLD else None

    def fill(self, expiry: dt.date, strike: float, kind: str, minute: int) -> float | None:
        t = self._trace(expiry, strike, kind)
        if t is None:
            return None
        end = OPENS + 60 * (minute + 1)
        i = bisect.bisect_left(t.seconds, end)
        return t.prices[i] if i < len(t.seconds) and t.seconds[i] <= end + SOON else None


class NseIntraday(NseLive):
    def expiries(self) -> list[dt.date]:
        return parse_expiries(self._read(CONTRACTS, {"symbol": "NIFTY"}))

    def today(self) -> NseDay:
        query = {"functionName": "getIndexChart", "index": "NIFTY 50", "flag": "1D"}
        trace, phases = parse_trace(self._read(INDEX_CHART, query), wrapped=True)
        return NseDay(self, trace, phases)

    def option(self, expiry: dt.date, strike: float, kind: str) -> Trace:
        name = f"OPTIDXNIFTY{expiry:%d-%m-%Y}{'CE' if kind == 'call' else 'PE'}{strike:.2f}"
        return parse_trace(self._read(OPTION_CHART, {"index": name}))[0]

    def earlier(self) -> dict[str, tuple[float, list[float], float]]:
        """The last month of Nifty in 5-minute steps (Yahoo), for sessions this program missed."""
        try:
            request = urllib.request.Request(YAHOO, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=self._timeout) as reply:
                return parse_yahoo(reply.read().decode("utf-8", "replace"))
        except OSError as exc:
            raise NseError(f"Yahoo's Nifty chart: {type(exc).__name__}") from exc
