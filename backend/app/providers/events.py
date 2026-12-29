"""Company results and block deals from NSE's public website (www.nseindia.com). Free, official.

Read one month at a time with a pause between requests. Kept: when each board meeting on results
is and when it was announced, when results were filed, and how much funds bought and sold in block
deals, as daily totals per stock. No names of people or clients are kept."""

from __future__ import annotations

import csv
import datetime as dt
import http.client
import http.cookiejar
import io
import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

import pandas as pd

from app.providers.nse import NseError

logger = logging.getLogger(__name__)

BASE = "https://www.nseindia.com/"
FIRST_PAGE = "companies-listing/corporate-filings-board-meetings"  # gives the cookies
PAUSE = 0.4
NEW_FILINGS = dt.date(2025, 1, 1)  # results moved to another list during the months after this
# Clients that are funds, banks or insurers, by the words in their name.
FUND = re.compile(
    r"FUND|MUTUAL|INSURANCE|PENSION|MORGAN|GOLDMAN|SOCIETE|MERRILL|CITIGROUP|CREDIT SUISSE|UBS"
    r"|NOMURA|BNP|DEUTSCHE|BARCLAYS|HSBC|JPMORGAN|BOFA|BLACKROCK|VANGUARD|TRUST|AMC"
    r"|ASSET MANAGEMENT|LIFE|SOVEREIGN|GOVERNMENT|MAURITIUS|SINGAPORE|PTE|LLC|CAPITAL GROUP"
    r"|FIDELITY|ABU DHABI|MONETARY"
)
NO_MEETING = re.compile(r"postponed|adjourned|cancel", re.IGNORECASE)


class EventSource:
    def __init__(self) -> None:
        self._open = self._session()

    @staticmethod
    def _session() -> urllib.request.OpenerDirector:
        jar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        opener.addheaders = [("User-Agent", "Mozilla/5.0"), ("Accept", "application/json,*/*")]
        return opener

    def _get(self, path: str, **query: str) -> str:
        url = f"{BASE}{path}?{urllib.parse.urlencode(query)}"
        problem = ""
        for attempt in range(4):
            time.sleep(PAUSE + 8 * attempt)
            try:
                if attempt or not getattr(self, "_ready", False):
                    self._open = self._session()
                    self._open.open(BASE + FIRST_PAGE, timeout=40).read()
                    self._ready = True
                with self._open.open(url, timeout=90) as reply:
                    return str(reply.read().decode("utf-8-sig", "replace"))
            except urllib.error.HTTPError as exc:
                problem = f"HTTP {exc.code}"
            except (OSError, http.client.HTTPException) as exc:
                problem = type(exc).__name__
        raise NseError(f"{path}: {problem}")

    def _rows(self, path: str, first: dt.date, last: dt.date, **query: str) -> list[dict[str, Any]]:
        text = self._get(
            path,
            index="equities",
            from_date=f"{first:%d-%m-%Y}",
            to_date=f"{last:%d-%m-%Y}",
            **query,
        )
        try:
            body = json.loads(text)
        except ValueError as exc:
            raise NseError(f"{path}: not JSON") from exc
        rows = body.get("data", []) if isinstance(body, dict) else body
        if isinstance(body, dict) and len(rows) < int(body.get("totalCount") or 0):
            raise NseError(f"{path}: only {len(rows)} of {body['totalCount']} rows")
        return list(rows)

    def meetings(self, first: dt.date, last: dt.date) -> pd.DataFrame:
        return parse_meetings(self._rows("api/corporate-board-meetings", first, last))

    def filings(self, first: dt.date, last: dt.date) -> pd.DataFrame:
        old = "api/corporates-financial-results"
        rows = [
            *self._rows(old, first, last, period="Quarterly"),
            *self._rows(old, first, last, period="Annual"),
        ]
        if last >= NEW_FILINGS:
            rows += self._rows(
                "api/integrated-filing-results",
                first,
                last,
                type="Integrated Filing- Financials",
                page="1",
                size="20000",
            )
        return parse_filings(rows)

    def blocks(self, first: dt.date, last: dt.date) -> pd.DataFrame:
        text = self._get(
            "api/historicalOR/bulk-block-short-deals",
            **{
                "optionType": "block_deals",
                "from": f"{first:%d-%m-%Y}",
                "to": f"{last:%d-%m-%Y}",
                "csv": "true",
            },
        )
        return parse_blocks(text)


def parse_meetings(rows: list[dict[str, Any]]) -> pd.DataFrame:
    """Board meetings on results: the day, and when it was first announced."""
    out = []
    for r in rows:
        words = f"{r.get('bm_purpose') or ''} {r.get('bm_desc') or ''}"
        if "result" not in words.lower() or NO_MEETING.search(str(r.get("bm_purpose") or "")):
            continue
        out.append((r.get("bm_symbol"), r.get("bm_date"), r.get("bm_timestamp")))
    x = pd.DataFrame(out, columns=["sym", "d", "known"])
    x["d"] = pd.to_datetime(x["d"], format="%d-%b-%Y", errors="coerce")
    x["known"] = pd.to_datetime(x["known"], format="%d-%b-%Y %H:%M:%S", errors="coerce")
    return x.dropna().groupby(["sym", "d"], as_index=False).agg({"known": "min"})


def parse_filings(rows: list[dict[str, Any]]) -> pd.DataFrame:
    """When results reached the exchange. A later correction is not a new result."""
    out = []
    for r in rows:
        if str(r.get("type_Sub") or "Original") != "Original":
            continue
        out.append((r.get("symbol"), r.get("broadCastDate") or r.get("broadcast_Date")))
    x = pd.DataFrame(out, columns=["sym", "at"])
    x["at"] = pd.to_datetime(x["at"], format="%d-%b-%Y %H:%M:%S", errors="coerce")
    return x.dropna().drop_duplicates(ignore_index=True)


def parse_blocks(text: str) -> pd.DataFrame:
    """Block deals as one row per stock and day: funds' buying less selling, in crore."""
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or not rows[0] or "date" not in rows[0][0].lower():
        raise NseError("block deals: not the expected table")
    out = []
    for r in rows[1:]:
        if len(r) < 7:
            continue
        day, symbol, _, client, side, shares, price = (c.strip() for c in r[:7])
        if not FUND.search(client.upper()):
            continue
        value = float(shares.replace(",", "")) * float(price.replace(",", "")) / 1e7
        out.append((symbol, day, value if side.upper().startswith("B") else -value))
    x = pd.DataFrame(out, columns=["sym", "d", "net"])
    x["d"] = pd.to_datetime(x["d"], format="%d-%b-%Y", errors="coerce")
    x["net"] = x["net"].astype(float)
    return x.dropna().groupby(["sym", "d"], as_index=False).agg({"net": "sum"})
