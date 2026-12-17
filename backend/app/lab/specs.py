"""Strategy ideas as data: validation against config ranges and signal building.

Models only ever supply a family name and numbers. Anything outside config/strategy_lab.yaml
is rejected, so no model-written code runs. Pure: no network, no files, no database.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from app.core import families, strategies
from app.core.strategies import Signals
from app.lab.config import LabConfig

REGIME_FILTERS = {"any", "bullish_only", "not_bearish"}


class IdeaError(ValueError):
    """A proposal that does not fit the allowed families, parameters or filters."""


@dataclass(frozen=True)
class Idea:
    family: str
    params: dict[str, float]
    regime: str = "any"
    min_score: float | None = None
    hypothesis: str = field(default="", compare=False)
    # Own stop / target / holding limit; empty = the project's execution (config/risk.yaml).
    execution: dict[str, float] = field(default_factory=dict)

    @property
    def key(self) -> str:
        """Canonical identity, so the same idea is never counted as two trials."""
        params = ",".join(f"{k}={_fmt(v)}" for k, v in sorted(self.params.items()))
        score = "-" if self.min_score is None else _fmt(self.min_score)
        key = f"{self.family}({params})|regime={self.regime}|min_score={score}"
        if self.execution:
            key += "|exec=" + ",".join(f"{k}={_fmt(v)}" for k, v in sorted(self.execution.items()))
        return key

    def describe(self, config: LabConfig) -> str:
        text = config.families[self.family].description
        params = ", ".join(f"{k} = {_fmt(v)}" for k, v in sorted(self.params.items()))
        extra = []
        if self.regime != "any":
            extra.append(f"only when the Nifty 50 regime is {self.regime.replace('_', ' ')}")
        if self.min_score is not None:
            extra.append(f"only when the opportunity score is at least {_fmt(self.min_score)}")
        own = (
            " Own exits: "
            + ", ".join(f"{k} = {_fmt(v)}" for k, v in sorted(self.execution.items()))
            + "."
            if self.execution
            else ""
        )
        return (
            f"{self.family} ({params or 'no parameters'}): {text}"
            + (f" Entry filter: {'; '.join(extra)}." if extra else "")
            + own
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "family": self.family,
            "params": dict(self.params),
            "regime": self.regime,
            "min_score": self.min_score,
            "hypothesis": self.hypothesis,
            "execution": dict(self.execution),
        }


def _fmt(value: float) -> str:
    return f"{value:g}"


def _number(value: Any) -> Any:
    """Numbers written as text ("63") are read as numbers; anything else is left as given."""
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return value
    return value


def validate(raw: Any, config: LabConfig) -> Idea:
    if not isinstance(raw, dict):
        raise IdeaError("an idea must be a JSON object")
    family = raw.get("family")
    if family not in config.families:
        raise IdeaError(f"unknown family {family!r}")
    spec = config.families[family]
    given = raw.get("params") or {}
    if not isinstance(given, dict):
        raise IdeaError("params must be an object")
    unknown = set(given) - set(spec.params)
    if unknown:
        raise IdeaError(f"{family}: unknown parameter(s) {sorted(unknown)}")
    params: dict[str, float] = {}
    for name, rule in spec.params.items():
        if name not in given:
            raise IdeaError(f"{family}: missing parameter {name}")
        value = _number(given[name])
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise IdeaError(f"{family}.{name} must be a number")
        if rule.type == "choice":
            if float(value) not in (rule.choices or []):
                raise IdeaError(f"{family}.{name}={value} must be one of {rule.choices}")
            params[name] = float(value)
            continue
        if rule.type == "int":
            if float(value) != int(value):
                raise IdeaError(f"{family}.{name} must be a whole number")
            value = int(value)
        if not rule.min <= value <= rule.max:
            raise IdeaError(f"{family}.{name}={value} is outside {rule.min:g}..{rule.max:g}")
        params[name] = float(value)
    if family == "score_model" and params["exit_below"] >= params["buy"]:
        raise IdeaError("score_model: exit_below must be lower than buy")
    if family == "relative_strength" and params["exit_below"] >= params["enter_above"]:
        raise IdeaError("relative_strength: exit_below must be lower than enter_above")
    if family == "momentum_rank" and params["exit_rank"] >= params["enter_rank"]:
        raise IdeaError("momentum_rank: exit_rank must be lower than enter_rank")
    if family == "sector_rotation" and params["exit_share"] < params["top_share"]:
        raise IdeaError("sector_rotation: exit_share must be at least top_share")
    if family == "rsi_reversion" and params["exit_above"] <= params["enter_below"]:
        raise IdeaError("rsi_reversion: exit_above must be higher than enter_below")
    filters = raw.get("filters") or {}
    if not isinstance(filters, dict):
        raise IdeaError("filters must be an object")
    regime = filters.get("regime", raw.get("regime", "any")) or "any"
    if regime not in REGIME_FILTERS or regime not in config.filters.regime:
        raise IdeaError(f"unknown regime filter {regime!r}")
    min_score = _number(filters.get("min_score", raw.get("min_score")))
    if min_score is not None:
        if isinstance(min_score, bool) or not isinstance(min_score, int | float):
            raise IdeaError("min_score must be a number")
        rule = config.filters.min_score
        if not rule.min <= min_score <= rule.max:
            raise IdeaError(f"min_score={min_score} is outside {rule.min:g}..{rule.max:g}")
        min_score = float(min_score)
        if min_score == 0:
            min_score = None
    hypothesis = str(raw.get("hypothesis", ""))[:600]
    execution: dict[str, float] = {}
    given_exec = raw.get("execution") or {}
    if not isinstance(given_exec, dict):
        raise IdeaError("execution must be an object")
    for name, value in ((n, _number(v)) for n, v in given_exec.items()):
        exec_rule = config.execution.get(name)
        if exec_rule is None:
            raise IdeaError(f"unknown execution setting {name!r}")
        rule = exec_rule
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise IdeaError(f"execution.{name} must be a number")
        if rule.type == "int" and float(value) != int(value):
            raise IdeaError(f"execution.{name} must be a whole number")
        if not rule.min <= value <= rule.max:
            raise IdeaError(f"execution.{name}={value} is outside {rule.min:g}..{rule.max:g}")
        execution[name] = float(value)
    return Idea(family, params, str(regime), min_score, hypothesis, execution)


_JSON_BLOCK = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def extract_proposals(text: str) -> list[Any]:
    """JSON objects (or lists of them) found in fenced code blocks of a model's answer."""
    found: list[Any] = []
    for block in _JSON_BLOCK.findall(text):
        try:
            value = json.loads(block.strip())
        except json.JSONDecodeError:
            continue
        if isinstance(value, list):
            found.extend(value)
        elif isinstance(value, dict) and isinstance(value.get("ideas"), list):
            found.extend(value["ideas"])
        else:
            found.append(value)
    return found


_PROMOTE = re.compile(r"^\W*PROMOTE\W*[:\-]\s*(.+)$", re.IGNORECASE | re.MULTILINE)


def parse_votes(text: str, valid_ids: set[str], limit: int) -> list[str]:
    """The last 'PROMOTE: id, id' line; unknown ids are ignored; 'none' means no votes."""
    lines = _PROMOTE.findall(text)
    if not lines:
        return []
    votes: list[str] = []
    for token in re.split(r"[\s,;]+", lines[-1]):
        cleaned = token.strip("`*.()[]")
        if cleaned in valid_ids and cleaned not in votes:
            votes.append(cleaned)
    return votes[:limit]


def signals(
    idea: Idea, frame: pd.DataFrame, regime_labels: pd.Series | None, buy: float, exit_below: float
) -> Signals:
    """Entry and exit signals for one symbol. `frame` holds adjusted OHLC, score, rejected."""
    p = idea.params
    if idea.family == "sma_trend":
        entries, exits = strategies.sma_trend(frame["close"], int(p["window"]))
    elif idea.family == "dip_in_uptrend":
        entries, exits = strategies.dip_in_uptrend(
            frame["close"], p["enter_below"], int(p["exit_window"])
        )
    elif idea.family == "breakout":
        entries, exits = strategies.breakout(
            frame["high"], frame["low"], frame["close"], int(p["enter"]), int(p["leave"])
        )
    elif idea.family == "macd_cross":
        entries, exits = strategies.macd_cross(frame["close"])
    elif idea.family == "score_model":
        entries, exits = strategies.score_model(
            frame["score"], frame["rejected"], p["buy"], p["exit_below"]
        )
    elif idea.family == "bollinger_reversion":
        entries, exits = families.bollinger_reversion(
            frame["close"], int(p["window"]), p["num_std"]
        )
    elif idea.family == "rsi_reversion":
        entries, exits = families.rsi_reversion(
            frame["close"], int(p["period"]), p["enter_below"], p["exit_above"]
        )
    elif idea.family == "volume_breakout":
        if "volume" not in frame:
            raise IdeaError("volume_breakout needs volume data")
        entries, exits = families.volume_breakout(
            frame["high"],
            frame["low"],
            frame["close"],
            frame["volume"],
            int(p["enter"]),
            int(p["leave"]),
            p["volume_multiple"],
        )
    elif idea.family == "near_high":
        entries, exits = families.near_high(
            frame["high"], frame["close"], p["within_pct"], int(p["exit_window"])
        )
    elif idea.family == "volatility_squeeze":
        entries, exits = families.volatility_squeeze(
            frame["close"], int(p["window"]), int(p["lookback"]), p["squeeze_pct"]
        )
    elif idea.family in ("relative_strength", "momentum_rank", "sector_rotation"):
        lookback = int(p["lookback"])
        needed = {
            "relative_strength": "rs",
            "momentum_rank": "rank",
            "sector_rotation": "sector_rank",
        }[idea.family]
        if f"{needed}_{lookback}" not in frame:
            raise IdeaError(
                f"{idea.family} needs the cross-sectional features (lookback {lookback})"
            )
        if idea.family == "relative_strength":
            entries, exits = families.relative_strength(
                frame, lookback, p["enter_above"], p["exit_below"]
            )
        elif idea.family == "momentum_rank":
            entries, exits = families.momentum_rank(
                frame, lookback, p["enter_rank"], p["exit_rank"]
            )
        else:
            entries, exits = families.sector_rotation(
                frame, lookback, p["top_share"], p["exit_share"]
            )
    elif idea.family == "nr_breakout":
        entries, exits = families.nr_breakout(
            frame["high"], frame["low"], frame["close"], int(p["n"]), int(p["trend_window"])
        )
    elif idea.family == "capitulation_reversal":
        if "volume" not in frame:
            raise IdeaError("capitulation_reversal needs volume data")
        entries, exits = families.capitulation_reversal(
            frame["close"], frame["atr"], frame["volume"], p["drop_atr"], p["volume_multiple"]
        )
    elif idea.family == "sector_laggard":
        lookback = int(p["lookback"])
        if f"peer_ret_{lookback}" not in frame:
            raise IdeaError(
                f"sector_laggard needs the cross-sectional features (lookback {lookback})"
            )
        entries, exits = families.sector_laggard(frame, lookback, p["gap_pct"])
    elif idea.family == "turn_of_month":
        entries, exits = families.turn_of_month(frame["close"], int(p["days_before"]))
    elif idea.family == "gap_continuation":
        entries, exits = families.gap_continuation(
            frame["open"], frame["close"], frame["atr"], p["gap_atr"]
        )
    elif idea.family == "baseline":
        entries, exits = strategies.score_model(frame["score"], frame["rejected"], buy, exit_below)
    else:  # pragma: no cover - validate() prevents this
        raise IdeaError(f"unknown family {idea.family!r}")
    allowed = ~frame["rejected"].fillna(True).astype(bool)
    if idea.min_score is not None:
        allowed &= frame["score"] >= idea.min_score
    if idea.regime != "any":
        labels = (
            regime_labels.reindex(frame.index)
            if regime_labels is not None
            else pd.Series(index=frame.index, dtype=object)
        )
        if idea.regime == "bullish_only":
            allowed &= labels == "Bullish"
        else:  # not_bearish: unknown regimes are not allowed either
            allowed &= labels.isin(["Bullish", "Neutral"])
    return entries.fillna(False).astype(bool) & allowed.fillna(False), exits


BASELINE = Idea("baseline", {}, "any", None, "the project's current scoring model")
