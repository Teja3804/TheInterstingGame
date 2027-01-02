"""Futures and option prices of the running session from NSE's public website
(www.nseindia.com). Free, no key.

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
CHAIN = "api/option-chain-v3"


class FutureNow(NamedTuple):
    price: float
    share: float  # the share's price at the same moment
    open: float  # the first trade of the session
    high: float
    low: float


class OptionNow(NamedTuple):
    price: float  # last trade
    open: float  # the first trade of the session; 0 when not shown
    high: float
    low: float
    volume: float  # contracts


class Quoted(NamedTuple):
    """The best buyer and seller of one option at this moment. 0: nobody."""

    bid: float
    ask: float
    price: float
    volume: float


# (last day ISO, strike, "call" or "put")
OptionKey = tuple[str, float, str]
KINDS = {"CE": "call", "PE": "put"}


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


def parse_options(text: str) -> dict[OptionKey, OptionNow]:
    """The options in the same answer that traded today."""
    try:
        out: dict[OptionKey, OptionNow] = {}
        for row in json.loads(text)["data"]:
            if row.get("instrumentType") != "OPTSTK" or row.get("optionType") not in KINDS:
                continue
            names = ("lastPrice", "openPrice", "highPrice", "lowPrice", "totalTradedVolume")
            now = OptionNow(*(float(row[name] or 0) for name in names))
            if now.price > 0 and now.volume > 0:
                last = dt.datetime.strptime(row["expiryDate"], "%d-%b-%Y").date().isoformat()
                out[last, float(row["strikePrice"]), KINDS[row["optionType"]]] = now
        return out
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise NseError("live options: unreadable answer") from exc


def parse_chain(text: str, contract: str) -> dict[OptionKey, Quoted]:
    """Buyers and sellers of every option of one month."""
    try:
        out: dict[OptionKey, Quoted] = {}
        for row in json.loads(text)["records"]["data"]:
            for short, kind in KINDS.items():
                q = row.get(short)
                if q:
                    names = ("buyPrice1", "sellPrice1", "lastPrice", "totalTradedVolume")
                    out[contract, float(row["strikePrice"]), kind] = Quoted(
                        *(float(q.get(name) or 0) for name in names)
                    )
        return out
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise NseError("live option quotes: unreadable answer") from exc


class NseLive:
    def __init__(self, pause: float = 0.4, timeout: float = 15) -> None:
        self._pause, self._timeout = pause, timeout
        self._session: urllib.request.OpenerDirector | None = None

    def session(self, symbol: str) -> tuple[dict[str, FutureNow], dict[OptionKey, OptionNow]]:
        """A stock's futures and options as traded so far today. One request."""
        text = self._read(
            QUOTES,
            {"functionName": "getSymbolDerivativesData", "symbol": symbol.removesuffix(".NS")},
        )
        return parse_futures(text), parse_options(text)

    def quoted(self, symbol: str, contract: str) -> dict[OptionKey, Quoted]:
        """The best buyers and sellers of a stock's options of one month. One request."""
        month = dt.date.fromisoformat(contract).strftime("%d-%b-%Y")
        name = symbol.removesuffix(".NS")
        text = self._read(CHAIN, {"type": "Equity", "symbol": name, "expiry": month})
        return parse_chain(text, contract)

    def _read(self, path: str, query: dict[str, str]) -> str:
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
            url = f"{BASE}{path}?{urllib.parse.urlencode(query)}"
            with self._session.open(url, timeout=self._timeout) as reply:
                text: str = reply.read().decode("utf-8-sig", "replace")
                return text
        except urllib.error.HTTPError as exc:
            self._session = None
            raise NseError(f"live prices: HTTP {exc.code}") from exc
        except (OSError, http.client.HTTPException) as exc:
            self._session = None
            raise NseError(f"live prices: {type(exc).__name__}") from exc
