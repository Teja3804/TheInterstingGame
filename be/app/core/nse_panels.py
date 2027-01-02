"""Turns NSE's daily futures, options and delivery files into price panels and conditions.

Pure: no network, no DB, no I/O. The input covers every stock that had futures on each date, so
companies that later failed are included. Every condition for a day uses only data published by
that evening.

Columns of the inputs (written by app.providers.nse):
- fut: sym, exp, o, h, l, c, s (settlement), n (contracts traded), val (lakh INR), oi, lot, u
  (share price), i (0 = nearest expiry), d (date)
- opt: per stock and day, open interest and value of calls (c) and puts (p), prices of the
  options nearest the money (ac, ap) and about 6% away (oc, op), strikes with most interest
- dlv: share of traded shares that were delivered; part: index futures held by investor type
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.core.futures_strategies import season

INDEXES = ("NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY")
UNIVERSE = 150  # the most traded stock futures each day
MIN_AGE = 65  # sessions a stock must have had futures

# Old NSE symbols and the ones they became, so a stock keeps one history.
RENAMED = {
    "TATAMOTORS": "TMPV",
    "ZOMATO": "ETERNAL",
    "LTI": "LTM",
    "LTIM": "LTM",
    "MCDOWELL-N": "UNITDSPR",
    "SRTRANSFIN": "SHRIRAMFIN",
    "SESAGOA": "VEDL",
    "SSLT": "VEDL",
    "MOTHERSUMI": "MOTHERSON",
    "HINDLEVER": "HINDUNILVR",
    "BHARTI": "BHARTIARTL",
    "INFOSYSTCH": "INFY",
    "HEROHONDA": "HEROMOTOCO",
    "UTIBANK": "AXISBANK",
    "ADANITRANS": "ADANIENSOL",
    "IBULHSGFIN": "SAMMAANCAP",
    "L&TFH": "LTF",
    "BAJAUTOFIN": "BAJFINANCE",
    "CROMPGREAV": "CGPOWER",
    "MUNDRAPORT": "ADANIPORTS",
    "GMRINFRA": "GMRAIRPORT",
    "NIITTECH": "COFORGE",
    "KPIT": "BSOFT",
    "WELGUJ": "WELCORP",
    "GUJFLUORO": "FLUOROCHEM",
    "CADILAHC": "ZYDUSLIFE",
}
# Demergers (and one bonus) that show up as a price fall without a change in contract size.
DEMERGERS = {
    "ABFRL": "2025-05-22",
    "ABIRLANUVO": "2016-01-20",
    "ADANIENT": "2015-06-03",
    "ARVIND": "2018-11-28",
    "BSOFT": "2019-01-24",
    "CENTURYTEX": "2019-10-11",
    "CGPOWER": "2016-03-15",
    "IDFC": "2015-10-01",
    "LT": "2013-07-11",
    "PEL": "2022-08-30",
    "SIEMENS": "2025-04-07",
    "SINTEX": "2017-05-25",
    "TATACHEM": "2020-03-04",
    "TMPV": "2025-10-14",
    "TRIVENI": "2011-05-03",
    "VEDL": "2026-04-30",
}
_NOT_STOCKS = r"^CNX|NIFTY|^NSE|DJIA|S&P|FTSE|INDIAVIX|JUNIOR|NFTY"
_FRACTIONS = np.array(sorted({a / b for a in range(1, 21) for b in range(1, 21)}))


@dataclass
class Nse:
    """Panels: one row per session, one column per symbol. Prices are one continuous series per
    stock built from the contract actually held (rolled three days before expiry) and adjusted
    for splits, so their changes are what a futures position earned."""

    open: pd.DataFrame
    high: pd.DataFrame
    low: pd.DataFrame
    close: pd.DataFrame
    atr: pd.DataFrame
    volatility: pd.DataFrame
    value: pd.DataFrame  # traded value of all contracts, lakh INR
    traded: pd.DataFrame
    factor: pd.DataFrame  # split factor that applied that morning
    universe: pd.DataFrame  # the most traded stocks on that day
    stock: dict[str, pd.DataFrame]  # conditions per stock
    market: dict[str, pd.Series]  # conditions of the market

    @property
    def days(self) -> pd.DatetimeIndex:
        return pd.DatetimeIndex(self.close.index)


def _clean(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    out["sym"] = out["sym"].replace(RENAMED)
    out["d"] = pd.to_datetime(out["d"])
    return out


def chain(fut: pd.DataFrame) -> pd.DataFrame:
    """One row per stock and day: the contract held into that close, with the same contract's
    previous price and the split factor."""
    f = fut.sort_values(["sym", "d", "exp"])
    f["left"] = (f["exp"] - f["d"]).dt.days
    f["px"] = np.where((f["n"] > 0) & (f["c"] > 0), f["c"], f["s"])
    middle = (f["h"] + f["l"] + f["c"]) / 3
    f["size"] = np.where(f["n"] >= 5, f["val"] * 1e5 / f["n"] / middle.where(f["h"] > 0), np.nan)
    order = {d: i for i, d in enumerate(np.sort(f["d"].unique()))}
    f["t"] = f["d"].map(order)
    before = f[["sym", "exp", "t", "px", "size"]].copy()
    before["t"] += 1
    before.columns = pd.Index(["sym", "exp", "t", "px0", "size0"])
    f = f.merge(before, on=["sym", "exp", "t"], how="left")
    g = f[f["left"] >= 3].sort_values(["sym", "t", "exp"]).groupby(["sym", "t"]).first()
    g = g.reset_index()
    first = np.where((g["n"] > 0) & (g["o"] > 0), g["o"], g["px"])
    jump, size = pd.Series(first, g.index) / g["px0"], g["size"] / g["size0"]
    # A split or bonus: the price jumps and the contract grows to match.
    split = (
        ((jump < 0.85) | (jump > 1.18))
        & (size * jump).between(0.80, 1.25)
        & ((size < 0.9) | (size > 1.12))
    )
    g["factor"] = 1.0
    for i in g.index[split]:
        near = np.abs(np.log(_FRACTIONS * float(size[i]))).argmin()
        g.loc[i, "factor"] = float(_FRACTIONS[near])
    for symbol, day in DEMERGERS.items():
        at = (g["sym"] == symbol) & (g["d"] == pd.Timestamp(day))
        g.loc[at, "factor"] = jump[at]
    return g


def _logs(frame: pd.DataFrame) -> pd.DataFrame:
    values = frame.to_numpy(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.log(np.where(values > 0, values, np.nan))
    return pd.DataFrame(out, frame.index, frame.columns)


def build(
    fut: pd.DataFrame,
    opt: pd.DataFrame,
    dlv: pd.DataFrame,
    part: pd.DataFrame,
    vix: pd.Series,
) -> Nse:
    f = _clean(fut).drop_duplicates(["sym", "d", "exp"])
    f = f[(f["s"] > 0) & (~f["sym"].str.contains(_NOT_STOCKS) | f["sym"].isin(INDEXES))]
    g = chain(f)
    days = pd.DatetimeIndex(np.sort(g["d"].unique()))

    def held(column: str) -> pd.DataFrame:
        return g.pivot(index="d", columns="sym", values=column).reindex(days)

    live = held("px").notna()
    factor = held("factor").fillna(1.0)
    basis = held("px0") * factor
    change = (held("px") / basis - 1).clip(-0.9, 3)
    traded = held("n") > 0
    close = (1 + change.fillna(0)).cumprod().where(live)
    start = close / (1 + change.fillna(0))
    symbols = close.columns

    def price(column: str) -> pd.DataFrame:
        raw = held(column)
        return (start * raw / basis).where(traded & basis.notna() & (raw > 0), close)

    opens = price("o")
    high = pd.DataFrame(np.fmax(np.fmax(price("h"), close), opens), days, symbols)
    low = pd.DataFrame(np.fmin(np.fmin(price("l"), close), opens), days, symbols)

    def per_day(column: str, which: int) -> pd.DataFrame:
        part_ = f[f["i"] == which].drop_duplicates(["sym", "d"])
        return part_.pivot(index="d", columns="sym", values=column).reindex(
            index=days, columns=symbols
        )

    totals = f.groupby(["d", "sym"])[["val", "oi"]].sum()
    value = totals["val"].unstack().reindex(index=days, columns=symbols).fillna(0.0)
    interest = totals["oi"].unstack().reindex(index=days, columns=symbols)
    near, following = per_day("s", 0), per_day("s", 1)
    usual_value = value.rolling(20, min_periods=10).median()
    stocks = [s for s in symbols if s not in INDEXES]
    place = usual_value[stocks].rank(axis=1, ascending=False)
    age = live.cumsum()
    universe = ((place <= UNIVERSE) & live[stocks] & (age[stocks] >= MIN_AGE)).reindex(
        columns=symbols, fill_value=False
    )

    returns = close.pct_change(fill_method=None).where(live)
    nifty = close["NIFTY"].ffill()
    market = nifty.pct_change(fill_method=None)
    vol60 = returns.rolling(60, min_periods=40).std()
    vol20 = returns.rolling(20, min_periods=15).std()

    def rank(x: pd.DataFrame) -> pd.DataFrame:
        return x.where(universe).rank(axis=1, pct=True) - 0.5

    x: dict[str, pd.DataFrame] = {}
    # -- price
    for n in (1, 2, 3, 5, 10, 20, 40, 63, 126):
        x[f"ret{n}"] = rank(close / close.shift(n) - 1)
    x["mom12"] = rank(close.shift(21) / close.shift(250) - 1)
    five, ten = close.rolling(5).mean(), close.rolling(10).mean()
    x["dist5"] = (close / five - 1).clip(-0.15, 0.15) * 10
    x["gap510"] = (five / ten - 1).clip(-0.15, 0.15) * 10
    above = (five > ten).astype(float)
    earlier = above.shift(1).rolling(10).sum()
    rose = ((above == 1) & (earlier == 0)).astype(float).rolling(3).max()
    fell = ((above == 0) & (earlier == 10)).astype(float).rolling(3).max()
    x["cross"] = rose - fell
    for n in (20, 50, 200):
        x[f"dist{n}"] = rank(close / close.rolling(n, min_periods=int(n * 0.7)).mean() - 1)
    x["vol60"], x["volchg"] = rank(vol60), rank(vol20 / vol60)
    x["volself"] = vol20.rolling(500, min_periods=120).rank(pct=True) - 0.5
    beta = (
        returns.rolling(250, min_periods=60)
        .cov(market)
        .div(market.rolling(250, min_periods=60).var(), axis=0)
    )
    x["beta"] = rank(beta)
    x["max20"] = rank(returns.rolling(20, min_periods=15).max())
    x["min20"] = rank(returns.rolling(20, min_periods=15).min())
    x["skew"] = rank(returns.rolling(60, min_periods=40).skew())
    x["hi250"] = rank(close / high.rolling(250, min_periods=60).max())
    x["lo250"] = rank(close / low.rolling(250, min_periods=60).min())
    last = close.shift(1)
    span = np.fmax(high, last) - np.fmin(low, last)
    atr = pd.DataFrame(span, days, symbols).rolling(14).mean()
    x["closepos"] = (close - low) / (high - low).where(high > low) - 0.5
    x["range"] = rank((high - low) / atr)
    x["night20"] = rank(_logs(opens / last).rolling(20, min_periods=15).sum())
    x["day20"] = rank(_logs(close / opens).rolling(20, min_periods=15).sum())
    x["night1"] = (opens / last - 1).clip(-0.1, 0.1) * 10
    x["day1"] = (close / opens - 1).clip(-0.1, 0.1) * 10
    own = returns.sub(beta.mul(market, axis=0))  # the move the market does not explain
    spread = own.rolling(120, min_periods=50).std()
    for n in (5, 20, 60):
        x[f"res{n}"] = rank(own.rolling(n, min_periods=int(n * 0.7)).sum() / (spread * n**0.5))
    sums = {n: returns.rolling(n, min_periods=max(1, int(n * 0.7))).sum() for n in (1, 5, 20)}
    for n, peers in _peers(own, sums, universe).items():
        x[f"peergap{n}"], x[f"peerret{n}"] = rank(sums[n] - peers), rank(peers)
    x["season"] = season(close.ffill(limit=5), 10).clip(-0.05, 0.05) * 20
    # -- futures: gap between contracts, open interest, turnover
    ahead = (following / near - 1).clip(-0.05, 0.05)
    x["roll"], x["rollchg"] = rank(ahead), rank(ahead - ahead.shift(5))
    x["rollown"] = rank(ahead - ahead.rolling(60, min_periods=30).mean())
    held_shares = _logs(interest) + _logs(factor).cumsum()
    for n in (1, 5, 20):
        x[f"oi{n}"] = rank(held_shares - held_shares.shift(n))
    x["oilevel"] = held_shares.rolling(250, min_periods=60).rank(pct=True) - 0.5
    x["oiturn"] = rank(interest.where(interest > 0) * near / (usual_value * 1e5))
    x["valsurge"] = rank(value / usual_value.shift(1))
    x["val5"] = rank(value.rolling(5).mean() / value.rolling(60, min_periods=40).mean())
    x["build5"] = (held_shares - held_shares.shift(5)).clip(-0.3, 0.3) * _signs(sums[5]) * 3
    x["rolled"], x["liq"] = rank(1 - per_day("oi", 0) / interest), rank(usual_value)
    x |= _options(_clean(opt), near, value, vol20, days, symbols, rank)
    x |= _delivery(_clean(dlv), returns, days, symbols, rank)
    state = _market_state(close, sums, universe, held_shares, market, nifty, f, days)
    state |= _outside(part, vix, days)
    volatility_ahead = x.pop("_iv").where(universe).median(axis=1)
    state["ivm"] = volatility_ahead.rolling(250, min_periods=60).rank(pct=True) - 0.5
    return Nse(opens, high, low, close, atr, vol60, value, traded, factor, universe, x, state)


def _peers(
    own: pd.DataFrame, sums: Mapping[int, pd.DataFrame], universe: pd.DataFrame
) -> dict[int, pd.DataFrame]:
    """Average move of the six stocks each stock moved most alike over the past year. Worked out
    from past moves only: a sector list would exist only for companies that survived."""
    values, days = own.to_numpy(), own.index
    out = {n: np.full(own.shape, np.nan) for n in sums}
    for a in range(130, len(days), 20):
        cols = np.where(universe.iloc[a - 1].to_numpy())[0]
        if len(cols) < 12:
            continue
        past = pd.DataFrame(values[max(0, a - 250) : a][:, cols])
        alike = past.corr(min_periods=60).to_numpy(copy=True)
        np.fill_diagonal(alike, np.nan)
        closest = np.argsort(-np.nan_to_num(alike, nan=-9.0), axis=1)[:, :6]
        for n, moves in sums.items():
            block = moves.iloc[a : a + 20, cols].to_numpy()[:, closest]
            known = np.isfinite(block)
            total = np.where(known, block, 0.0).sum(axis=2)
            count = known.sum(axis=2)
            out[n][a : a + 20, cols] = np.where(count > 0, total / np.maximum(count, 1), np.nan)
    return {n: pd.DataFrame(v, own.index, own.columns) for n, v in out.items()}


def _signs(frame: pd.DataFrame) -> pd.DataFrame:
    return (frame > 0).astype(float) - (frame < 0).astype(float)


def _options(
    opt: pd.DataFrame,
    near: pd.DataFrame,
    value: pd.DataFrame,
    vol20: pd.DataFrame,
    days: pd.DatetimeIndex,
    symbols: pd.Index,
    rank: object,
) -> dict[str, pd.DataFrame]:
    assert callable(rank)
    o = opt[opt["sym"].isin(symbols)].drop_duplicates(["sym", "d"]).copy()
    o["ten"] = (pd.to_datetime(o["oexp"]) - o["d"]).dt.days.clip(lower=1)

    def get(column: str) -> pd.DataFrame:
        wide = o.pivot(index="d", columns="sym", values=column)
        return wide.reindex(index=days, columns=symbols).astype(float)

    x: dict[str, pd.DataFrame] = {}
    both = (get("ac_s") + get("ap_s")) / near
    root = (get("ten") / 365) ** 0.5
    iv: pd.DataFrame = (both / (0.8 * root)).clip(0.05, 3)  # the swing option prices expect, a year
    ratio = _logs((get("oi_p") + 1) / (get("oi_c") + 1))
    x["pcr"], x["pcr5"] = rank(ratio), rank(ratio - ratio.shift(5))
    x["pcrown"] = rank(ratio - ratio.rolling(60, min_periods=30).mean())
    x["pcrvol"] = rank(_logs((get("val_p") + 1) / (get("val_c") + 1)))
    money = get("val_c") + get("val_p")
    x["optact"] = rank(money / value.where(value > 0))
    share = _logs((money + 1) / (value + 1))
    x["optactown"] = rank(share - share.rolling(60, min_periods=30).mean())
    x["iv"], x["iv5"] = rank(iv), rank(iv / iv.shift(5))
    x["ivrv"] = rank(iv / (vol20 * 252**0.5))
    x["ivown"] = iv.rolling(250, min_periods=60).rank(pct=True) - 0.5
    lean = (get("op_s") / get("op_k") - get("oc_s") / get("oc_k")) / (both / 2)
    x["skewo"], x["skewo5"] = rank(lean), rank(lean - lean.shift(5))
    x["cpgap"] = rank((get("ac_s") - get("ap_s") - (near - get("ac_k"))) / near)
    x["tocall"], x["toput"] = rank(get("mc_k") / near - 1), rank(get("mp_k") / near - 1)
    x["_iv"] = iv
    return x


def _delivery(
    dlv: pd.DataFrame,
    returns: pd.DataFrame,
    days: pd.DatetimeIndex,
    symbols: pd.Index,
    rank: object,
) -> dict[str, pd.DataFrame]:
    assert callable(rank)
    q = dlv[dlv["sym"].isin(symbols)].drop_duplicates(["sym", "d"])

    def get(column: str) -> pd.DataFrame:
        wide = q.pivot(index="d", columns="sym", values=column)
        return wide.reindex(index=days, columns=symbols).astype(float)

    share = get("dlv")
    share = share.where((share > 0) & (share <= 100))
    usual = share.rolling(60, min_periods=30).mean()
    shares = share * get("vol")
    surge = shares / shares.rolling(60, min_periods=30).mean()
    return {
        "dlv": rank(share),
        "dlvown": rank(share - usual),
        "dlv5": rank(share.rolling(5).mean() - usual),
        "dlvvol": rank(surge),
        "dlvdir": rank((_signs(returns) * surge).rolling(10).mean()),
    }


def _market_state(
    close: pd.DataFrame,
    sums: Mapping[int, pd.DataFrame],
    universe: pd.DataFrame,
    held_shares: pd.DataFrame,
    market: pd.Series,
    nifty: pd.Series,
    fut: pd.DataFrame,
    days: pd.DatetimeIndex,
) -> dict[str, pd.Series]:
    swings = market.rolling(20).std()
    average = nifty.rolling(100, min_periods=60).mean()
    over = (close > close.rolling(50, min_periods=35).mean()).astype(float)
    expiry = fut[fut["i"] == 0].groupby("d")["exp"].agg(lambda q: q.mode().iloc[0])
    left = (expiry.reindex(days) - days.to_series()).dt.days
    apart = sums[20].where(universe).std(axis=1)
    interest = (held_shares - held_shares.shift(5)).where(universe).mean(axis=1)
    return {
        "mvol": swings.rolling(750, min_periods=120).rank(pct=True) - 0.5,
        "mtrend": ((nifty / average - 1) * 10).clip(-1, 1),
        "m20": (nifty / nifty.shift(20) - 1).clip(-0.15, 0.15) * 5,
        "m5": (nifty / nifty.shift(5) - 1).clip(-0.1, 0.1) * 10,
        "breadth": over.where(universe).mean(axis=1) - 0.5,
        "disp": apart.rolling(500, min_periods=100).rank(pct=True) - 0.5,
        "toexp": left.clip(0, 35) / 35,
        "avgoi": interest.clip(-0.2, 0.2) * 5,
    }


def _outside(part: pd.DataFrame, vix: pd.Series, days: pd.DatetimeIndex) -> dict[str, pd.Series]:
    """India VIX, and how much of the index futures held by each group is long."""
    every = days.union(pd.DatetimeIndex(vix.index))
    level = vix.reindex(every).ffill().reindex(days)
    out = {
        "vix": level.rolling(500, min_periods=100).rank(pct=True) - 0.5,
        "vix5": (level / level.shift(5) - 1).clip(-0.4, 0.4),
    }
    p = part.copy()
    p["d"] = pd.to_datetime(p["d"])
    kind = p["Client Type"].astype(str).str.strip().str.upper().str[:3]
    for name in ("FII", "CLI", "PRO"):
        q = p[kind == name].drop_duplicates("d").set_index("d")
        long = pd.to_numeric(q["Future Index Long"], errors="coerce").reindex(days)
        short = pd.to_numeric(q["Future Index Short"], errors="coerce").reindex(days)
        share = long / (long + short) - 0.5
        out[name + "net"], out[name + "net5"] = share, share - share.shift(5)
    return out


def last_day(data: Nse) -> dt.date:
    day: dt.date = data.days[-1].date()
    return day
