"""Futures prices of the running session from NSE's public website (www.nseindia.com). Free, no key.

Read once per stock at each site update, for the stocks the PAPER accounts hold or have ordered."""

from __future__ import annotations

import datetime as dt
import http.client
import http.cookiejar
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import NamedTuple

from app.providers.nse import NseError

BASE = "https://www.nseindia.com/"
FIRST_PAGE = "get-quotes/derivatives?symbol=SBIN"  # gives the cookies
QUOTES = "api/NextApi/apiClient/GetQuoteApi"


class FutureNow(NamedTuple):
    price: float
    share: float  # the share's price at the same moment
    open: float  # the first trade of the session
    high: float
    low: float


def parse_futures(text: str) -> dict[str, FutureNow]:
    """Contract (its last day, ISO) -> its session so far. Contracts nobody traded are left out."""
    try:
        rows = json.loads(text)["data"]
        out: dict[str, FutureNow] = {}
        for row in rows:
            if row.get("instrumentType") != "FUTSTK":
                continue
            names = ("lastPrice", "underlyingValue", "openPrice", "highPrice", "lowPrice")
            now = FutureNow(*(float(row[name] or 0) for name in names))
            if min(now) > 0 and float(row.get("totalTradedVolume") or 0) > 0:
                last = dt.datetime.strptime(row["expiryDate"], "%d-%b-%Y").date()
                out[last.isoformat()] = now
        return out
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise NseError("live futures: unreadable answer") from exc


class NseLive:
    def __init__(self, pause: float = 0.4, timeout: float = 15) -> None:
        self._pause, self._timeout = pause, timeout
        self._session: urllib.request.OpenerDirector | None = None

    def futures(self, symbol: str) -> dict[str, FutureNow]:
        query = {
            "functionName": "getSymbolDerivativesData",
            "symbol": symbol.removesuffix(".NS"),
        }
        time.sleep(self._pause)
        try:
            if self._session is None:
                jar = http.cookiejar.CookieJar()
                session = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
                session.addheaders = [
                    ("User-Agent", "Mozilla/5.0"),
                    ("Accept", "application/json,*/*"),
                ]
                session.open(BASE + FIRST_PAGE, timeout=self._timeout).read()
                self._session = session
            url = f"{BASE}{QUOTES}?{urllib.parse.urlencode(query)}"
            with self._session.open(url, timeout=self._timeout) as reply:
                text = reply.read().decode("utf-8-sig", "replace")
        except urllib.error.HTTPError as exc:
            self._session = None
            raise NseError(f"live futures: HTTP {exc.code}") from exc
        except (OSError, http.client.HTTPException) as exc:
            self._session = None
            raise NseError(f"live futures: {type(exc).__name__}") from exc
        return parse_futures(text)
