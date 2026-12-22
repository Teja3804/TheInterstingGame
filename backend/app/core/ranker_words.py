"""Plain words for the ranking's conditions, for the site and the order reasons."""

from __future__ import annotations

from collections.abc import Mapping

from app.core.ranker import MONTHS, WEEKDAYS, Rule

# condition: (words when high, words when low)
WORDS: dict[str, tuple[str, str]] = {
    "ret1": ("rose most today", "fell most today"),
    "ret2": ("rose most over 2 days", "fell most over 2 days"),
    "ret3": ("rose most over 3 days", "fell most over 3 days"),
    "ret5": ("one of the week's biggest risers", "one of the week's biggest fallers"),
    "ret10": ("strong over two weeks", "weak over two weeks"),
    "ret20": ("strong over a month", "weak over a month"),
    "ret40": ("strong over two months", "weak over two months"),
    "ret63": ("strong over three months", "weak over three months"),
    "ret126": ("strong over six months", "weak over six months"),
    "mom12": ("strong over the past year", "weak over the past year"),
    "dist5": ("far above its 5-day average", "far below its 5-day average"),
    "gap510": ("5-day average far above the 10-day", "5-day average far below the 10-day"),
    "cross": (
        "5-day average just crossed above the 10-day",
        "5-day average just fell below the 10-day",
    ),
    "dist20": ("far above its 20-day average", "far below its 20-day average"),
    "dist50": ("far above its 50-day average", "far below its 50-day average"),
    "dist200": ("far above its 200-day average", "far below its 200-day average"),
    "vol60": ("a jumpy stock", "a calm stock"),
    "volchg": ("getting jumpier", "calming down"),
    "volself": ("jumpier than usual for itself", "calmer than usual for itself"),
    "beta": ("moves more than the market", "moves less than the market"),
    "max20": ("had a very big up day this month", "had no big up day this month"),
    "min20": ("had no big down day this month", "had a very big down day this month"),
    "skew": ("tends to jump up", "tends to drop suddenly"),
    "hi250": ("near its one-year high", "far below its one-year high"),
    "lo250": ("far above its one-year low", "near its one-year low"),
    "closepos": ("closed at the day's high", "closed at the day's low"),
    "range": ("unusually wide day", "unusually narrow day"),
    "night20": ("bought overnight this month", "sold overnight this month"),
    "day20": ("bought during the day this month", "sold during the day this month"),
    "night1": ("opened well up today", "opened well down today"),
    "day1": ("rose after the open today", "fell after the open today"),
    "res5": ("beat the market this week", "trailed the market this week"),
    "res20": ("beat the market this month", "trailed the market this month"),
    "res60": ("beat the market for three months", "trailed the market for three months"),
    "peergap1": ("ahead of similar stocks today", "behind similar stocks today"),
    "peergap5": ("ahead of similar stocks this week", "behind similar stocks this week"),
    "peergap20": ("ahead of similar stocks this month", "behind similar stocks this month"),
    "peerret1": ("similar stocks rose today", "similar stocks fell today"),
    "peerret5": ("similar stocks rose this week", "similar stocks fell this week"),
    "peerret20": ("similar stocks rose this month", "similar stocks fell this month"),
    "season": ("a good time of year for it", "a bad time of year for it"),
    "roll": ("next month's futures priced high", "next month's futures priced low"),
    "rollchg": ("futures premium rising", "futures premium falling"),
    "rollown": ("futures premium above its usual", "futures premium below its usual"),
    "oi1": ("many new futures positions today", "many futures positions closed today"),
    "oi5": ("many new futures positions this week", "many futures positions closed this week"),
    "oi20": ("many new futures positions this month", "many futures positions closed this month"),
    "oilevel": ("open futures positions near their high", "open futures positions near their low"),
    "oiturn": ("large open positions for its trading", "small open positions for its trading"),
    "valsurge": ("very heavy futures trading today", "very light futures trading today"),
    "val5": ("futures trading picking up", "futures trading drying up"),
    "build5": ("traders adding to a rise", "traders adding to a fall"),
    "rolled": ("positions moved to next month early", "positions not moved to next month yet"),
    "liq": ("among the most traded", "less traded"),
    "pcr": ("many puts open against calls", "many calls open against puts"),
    "pcrown": ("more puts than usual for it", "more calls than usual for it"),
    "pcr5": ("puts building up this week", "calls building up this week"),
    "pcrvol": ("heavy put trading", "heavy call trading"),
    "optact": ("very active options", "quiet options"),
    "optactown": ("options busier than usual", "options quieter than usual"),
    "iv": ("options expect big swings", "options expect small swings"),
    "ivrv": ("options priced above recent swings", "options priced below recent swings"),
    "iv5": ("options getting dearer", "options getting cheaper"),
    "ivown": ("options dear for this stock", "options cheap for this stock"),
    "skewo": ("protection against a fall is dear", "bets on a rise are dear"),
    "skewo5": ("protection getting dearer", "protection getting cheaper"),
    "cpgap": ("calls dear against puts", "puts dear against calls"),
    "tocall": ("far below its biggest call strike", "at its biggest call strike"),
    "toput": ("at its biggest put strike", "far above its biggest put strike"),
    "dlv": ("mostly bought to keep", "mostly day trading"),
    "dlvown": ("more delivery than usual today", "less delivery than usual today"),
    "dlv5": ("more delivery than usual this week", "less delivery than usual this week"),
    "dlvvol": ("delivery volume surge", "very little delivery volume"),
    "dlvdir": ("delivery buying on up days", "delivery selling on down days"),
}
MARKET: dict[str, tuple[str, str]] = {
    "mvol": ("in jumpy markets", "in calm markets"),
    "mtrend": ("when the Nifty is far above its average", "when the Nifty is below its average"),
    "m20": ("after a strong month for the Nifty", "after a weak month for the Nifty"),
    "m5": ("after a strong week for the Nifty", "after a weak week for the Nifty"),
    "breadth": ("when most stocks are rising", "when few stocks are rising"),
    "disp": ("when stocks move very differently", "when stocks move together"),
    "toexp": ("early in the expiry month", "close to expiry"),
    "avgoi": ("when futures positions are building", "when futures positions are shrinking"),
    "vix": ("when India VIX is high", "when India VIX is low"),
    "vix5": ("when India VIX is rising", "when India VIX is falling"),
    "FIInet": ("when foreign funds are long", "when foreign funds are short"),
    "FIInet5": ("when foreign funds are buying", "when foreign funds are selling"),
    "CLInet": ("when small traders are long", "when small traders are short"),
    "CLInet5": ("when small traders are buying", "when small traders are selling"),
    "PROnet": ("when brokers' own desks are long", "when brokers' own desks are short"),
    "PROnet5": ("when brokers' own desks are buying", "when brokers' own desks are selling"),
    "ivm": ("when options are dear", "when options are cheap"),
}


def phrase(name: str) -> str:
    """Words for one on/off condition, such as `ret5-` or `*vix+`."""
    if name == "any":
        return "at any time"
    whole = name.startswith("*")
    bare = name.lstrip("*")
    if bare in WEEKDAYS:
        return f"on {bare}s"
    if bare in MONTHS:
        return f"in {bare}"
    table = MARKET if whole else WORDS
    high, low = table[bare[:-1]]
    return high if bare.endswith("+") else low


def rule_words(rule: Rule) -> str:
    parts = [phrase(n) for n in dict.fromkeys((rule.first, rule.second)) if n != "any"]
    when = " and ".join(parts) or "at any time"
    side = "Buy" if rule.effect > 0 else "Short"
    return f"{side} for {rule.hold} days: {when}"


def stands_out(now: Mapping[str, float], count: int = 3) -> str:
    """The most unusual conditions of a stock today. What the model sees, not proof of why it
    chose the stock."""
    sizes = {k: abs(v) for k, v in now.items() if k in WORDS and v == v and k != "liq"}
    # Skip near-duplicates such as three spans of the same thing.
    chosen: list[str] = []
    families: set[str] = set()
    for key in sorted(sizes, key=lambda k: -sizes[k]):
        family = key.rstrip("0123456789")
        if sizes[key] < 0.4 or family in families:
            continue
        families.add(family)
        chosen.append(phrase(key + ("+" if now[key] > 0 else "-")))
        if len(chosen) == count:
            break
    return ", ".join(chosen)
