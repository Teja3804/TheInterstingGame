"""NSE's public end-of-day files: futures and options prices, delivery shares and who holds index
futures (nsearchives.nseindia.com). Free, official, published each evening after the close.

One request at a time with a pause between them. A day whose futures file is missing (404) is a
holiday or not published yet, and is left out; nothing is filled in."""

from __future__ import annotations

import datetime as dt
import html
import http.client
import io
import logging
import re
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

BASE = "https://nsearchives.nseindia.com/"
PAUSE = 0.3
NEW_FORMAT = dt.date(2024, 7, 1)  # the contract file changed its layout during this month


class NseError(RuntimeError):
    """NSE could not be reached or sent something unreadable."""


@dataclass
class NseDay:
    futures: pd.DataFrame
    options: pd.DataFrame
    delivery: pd.DataFrame
    holders: pd.DataFrame


def _get(path: str) -> bytes | None:
    """The file, or None when NSE says it does not exist."""
    request = urllib.request.Request(BASE + path, headers={"User-Agent": "Mozilla/5.0"})
    problem = ""
    for attempt in range(4):
        time.sleep(PAUSE + 5 * attempt)
        try:
            with urllib.request.urlopen(request, timeout=40) as reply:  # noqa: S310
                data: bytes = reply.read()
                return data
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            problem = f"HTTP {exc.code}"
        except (OSError, http.client.HTTPException) as exc:  # the latter: cut off half way
            problem = type(exc).__name__
    raise NseError(f"{path}: {problem}")


def _unzip(raw: bytes) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        out: pd.DataFrame = pd.read_csv(z.open(z.namelist()[0]), low_memory=False)
    return out


def contract_path(day: dt.date) -> str:
    if day >= NEW_FORMAT:
        return f"content/fo/BhavCopy_NSE_FO_0_0_0_{day:%Y%m%d}_F_0000.csv.zip"
    month = day.strftime("%b").upper()
    return (
        f"content/historical/DERIVATIVES/{day.year}/{month}/fo{day:%d}{month}{day.year}bhav.csv.zip"
    )


def parse_contracts(x: pd.DataFrame) -> pd.DataFrame:
    """Either layout as one table: kind F or O, one row per contract."""
    if "FinInstrmTp" in x.columns:
        kinds = {"STF": "F", "IDF": "F", "STO": "O", "IDO": "O"}
        return pd.DataFrame(
            {
                "kind": x["FinInstrmTp"].map(kinds),
                "sym": x["TckrSymb"],
                "exp": pd.to_datetime(x["XpryDt"]),
                "k": x["StrkPric"],
                "call": x["OptnTp"].astype(str).str[0] == "C",
                "o": x["OpnPric"],
                "h": x["HghPric"],
                "l": x["LwPric"],
                "c": x["ClsPric"],
                "s": x["SttlmPric"],
                "n": x["TtlTradgVol"],
                "val": x["TtlTrfVal"] / 1e5,
                "oi": x["OpnIntrst"],
                "lot": x["NewBrdLotQty"],
                "u": x["UndrlygPric"],
            }
        )
    x = x.rename(columns=str.strip)
    return pd.DataFrame(
        {
            "kind": x["INSTRUMENT"].str.strip().str[:3].map({"FUT": "F", "OPT": "O"}),
            "sym": x["SYMBOL"],
            "exp": pd.to_datetime(x["EXPIRY_DT"], format="%d-%b-%Y", errors="coerce"),
            "k": x["STRIKE_PR"],
            "call": x["OPTION_TYP"].astype(str).str[0] == "C",
            "o": x["OPEN"],
            "h": x["HIGH"],
            "l": x["LOW"],
            "c": x["CLOSE"],
            "s": x["SETTLE_PR"],
            "n": x["CONTRACTS"],
            "val": x["VAL_INLAKH"],
            "oi": x["OPEN_INT"],
            "lot": np.nan,
            "u": np.nan,
        }
    )


def futures_table(contracts: pd.DataFrame, day: dt.date) -> pd.DataFrame:
    """The three nearest futures of every symbol."""
    f = contracts[contracts["kind"] == "F"].sort_values(["sym", "exp"]).copy()
    f["i"] = f.groupby("sym").cumcount()
    f = f[f["i"] < 3].drop(columns=["kind", "k", "call"])
    f["d"] = day.isoformat()
    return f.reset_index(drop=True)


def options_table(contracts: pd.DataFrame, futures: pd.DataFrame, day: dt.date) -> pd.DataFrame:
    """One row per symbol: totals of calls and puts, and the prices of a few key options."""
    near = futures[futures["i"] == 0].set_index("sym")
    w = contracts[(contracts["kind"] == "O") & contracts["sym"].isin(near.index)].copy()
    w["px"] = w["sym"].map(near["s"])
    w = w[w["exp"] <= w["sym"].map(near["exp"]) + pd.Timedelta(days=35)]
    totals = pd.DataFrame(index=pd.Index(sorted(w["sym"].unique()), name="sym"))
    for column in ("oi", "n", "val"):
        for name, call in (("c", True), ("p", False)):
            total = w[w["call"] == call].groupby("sym")[column].sum()
            totals[f"{column}_{name}"] = total.reindex(totals.index).fillna(0)
    # The first expiry at least six days away, so prices are not all time decay.
    late = w["exp"] >= pd.Timestamp(day) + pd.Timedelta(days=6)
    first = w["exp"].where(late).groupby(w["sym"]).transform("min")
    last = w["exp"].groupby(w["sym"]).transform("max")
    p = w[(w["exp"] == first.fillna(last)) & (w["oi"] > 0) & (w["s"] > 0)].copy()
    p["away"] = p["k"] / p["px"] - 1
    wanted = {
        "ac": (True, -0.04, 0.04, 0.0),
        "ap": (False, -0.04, 0.04, 0.0),
        "oc": (True, 0.03, 0.12, 0.06),
        "op": (False, -0.12, -0.03, -0.06),
    }
    for name, (call, low, high, at) in wanted.items():
        z = p[(p["call"] == call) & p["away"].between(low, high)].copy()
        z["miss"] = (z["away"] - at).abs()
        z = z.sort_values("miss").groupby("sym").first()
        totals[name + "_k"], totals[name + "_s"] = z["k"], z["s"]
    totals["oexp"] = p.groupby("sym")["exp"].first()
    for name, call in (("mc", True), ("mp", False)):
        totals[name + "_k"] = p[p["call"] == call].sort_values("oi").groupby("sym")["k"].last()
    totals["d"] = day.isoformat()
    return totals.reset_index()


def _delivery(day: dt.date) -> pd.DataFrame:
    raw = _get(f"products/content/sec_bhavdata_full_{day:%d%m%Y}.csv")
    if raw is None:
        return pd.DataFrame()
    q = pd.read_csv(io.BytesIO(raw)).rename(columns=str.strip)
    q = q[q["SERIES"].str.strip() == "EQ"]
    return pd.DataFrame(
        {
            "sym": q["SYMBOL"].str.strip(),
            "vol": pd.to_numeric(q["TTL_TRD_QNTY"], errors="coerce"),
            "dlv": pd.to_numeric(q["DELIV_PER"], errors="coerce"),
            "d": day.isoformat(),
        }
    )


def _holders(day: dt.date) -> pd.DataFrame:
    raw = _get(f"content/nsccl/fao_participant_oi_{day:%d%m%Y}.csv")
    if raw is None:
        return pd.DataFrame()
    q = pd.read_csv(io.BytesIO(raw), skiprows=1).rename(columns=str.strip)
    q = q[["Client Type", "Future Index Long", "Future Index Short"]].astype(str)
    q["d"] = day.isoformat()
    return q


def fetch_day(day: dt.date) -> NseDay | None:
    """Everything for one session, or None while the futures file is not published. Delivery and
    holders usually come a little later the same evening: without them the day counts as not
    published yet, so every score uses the same inputs."""
    raw = _get(contract_path(day))
    if raw is None:
        return None
    contracts = parse_contracts(_unzip(raw))
    futures = futures_table(contracts, day)
    if len(futures) < 100 or "NIFTY" not in set(futures["sym"]):
        raise NseError(f"{day}: only {len(futures)} futures rows")
    delivery, holders = _delivery(day), _holders(day)
    if delivery.empty or holders.empty:
        logger.info("%s: delivery or holders file not published yet", day)
        return None
    return NseDay(futures, options_table(contracts, futures, day), delivery, holders)


def fetch_option_prices(day: dt.date, months: dict[str, dict[str, float]]) -> pd.DataFrame | None:
    """Every traded option of one session within 25% of the future. `months`: stock -> last day of
    each of its futures -> its close. None while the file is not published."""
    raw = _get(contract_path(day))
    if raw is None:
        return None
    x = parse_contracts(_unzip(raw))
    x = x[(x["kind"] == "O") & x["sym"].isin(months) & (x["n"] > 0) & (x["c"] > 0)].copy()
    x["exp"] = x["exp"].dt.strftime("%Y-%m-%d")
    near = [
        months[s].get(e, 0) * 0.75 <= k <= months[s].get(e, 0) * 1.25
        for s, e, k in zip(x["sym"], x["exp"], x["k"], strict=True)
    ]
    x = x.loc[near, ["sym", "exp", "k", "call", "o", "h", "l", "c", "n"]]
    if len(x) < 500:
        raise NseError(f"{day}: only {len(x)} option prices")
    x["d"] = day.isoformat()
    return x.reset_index(drop=True)


_SCAN = re.compile(
    r"<pfCode>([^<]+)</pfCode>.*?<p>([\d.]+)</p>.*?<priceScan>([\d.]+)</priceScan>", re.S
)


def parse_margins(text: str) -> pd.DataFrame:
    """Share price and price scan range (the SPAN part of the margin, per share) of each stock."""
    rows = []
    for block in text.split("<phyPf>")[1:]:
        found = _SCAN.search(block.split("</phyPf>")[0])
        if found and float(found[2]) > 0:
            rows.append((html.unescape(found[1]), float(found[2]), float(found[3])))
    return pd.DataFrame(rows, columns=["sym", "p", "scan"])


def fetch_margins(day: dt.date) -> pd.DataFrame | None:
    """NSE Clearing's margin file of one session (kept since 2011). None when there is none."""
    raw = _get(f"archives/nsccl/span/nsccl.{day:%Y%m%d}.s.zip")
    if raw is None:
        return None
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            out = parse_margins(z.read(z.namelist()[0]).decode("latin1"))
    except (zipfile.BadZipFile, KeyError, IndexError) as exc:
        raise NseError(f"{day}: margin file unreadable") from exc
    if len(out) < 50:
        raise NseError(f"{day}: only {len(out)} stocks in the margin file")
    out["d"] = day.isoformat()
    return out
