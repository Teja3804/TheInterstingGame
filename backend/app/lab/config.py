"""Loads config/strategy_lab.yaml."""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field

from app.config import REPO_ROOT

LAB_CONFIG_PATH = REPO_ROOT / "config" / "strategy_lab.yaml"


class ParamRule(BaseModel):
    type: Literal["int", "float", "choice"]
    min: float = 0.0
    max: float = 0.0
    choices: list[float] | None = None


class Family(BaseModel):
    description: str
    params: dict[str, ParamRule] = Field(default_factory=dict)


class Filters(BaseModel):
    regime: list[str]
    min_score: ParamRule


class PromotionGuidance(BaseModel):
    min_closed_trades: int = Field(ge=0)
    min_edge_vs_baseline_r: float
    max_top3_profit_share: float = Field(gt=0, le=1)


class Knob(BaseModel):
    type: Literal["int", "float", "choice"] = "choice"
    min: float | None = None
    max: float | None = None
    choices: list[str] | None = None


class Limit(BaseModel):
    min: float | None = None
    max: float | None = None


class Variant(BaseModel):
    name: str
    knobs: dict[str, Any] = Field(default_factory=dict)


class DeskConfig(BaseModel):
    window_sessions: int = Field(gt=20)
    windows: int = Field(ge=1)
    your_rules: dict[str, Limit]
    auto_apply_min_windows_won: int = Field(ge=1)
    knobs: dict[str, Knob]
    variants: list[Variant]


class Periods(BaseModel):
    development_end: dt.date
    final_test_start: dt.date


class FinalTest(BaseModel):
    min_trades: int = Field(ge=1)
    keep_fraction: float = Field(ge=0)


class Copies(BaseModel):
    max_entry_overlap: float = Field(gt=0, le=1)


class Approval(BaseModel):
    alpha: float = Field(gt=0, lt=1)
    min_trades: int = Field(ge=2)
    min_edge_vs_baseline_r: float
    max_top3_profit_share: float = Field(gt=0, le=1)
    min_positive_years_share: float = Field(ge=0, le=1)
    final_test: FinalTest
    copies: Copies


class LabConfig(BaseModel):
    market: str
    # Test ideas on the watchlist plus the market's research-only stocks (watchlists.yaml).
    use_research_symbols: bool = False
    periods: Periods
    approval: Approval
    seats: int = Field(default=3, ge=2)
    ideas_per_member: int = Field(ge=1)
    max_paper_ideas: int = Field(ge=0)
    max_votes_per_member: int = Field(ge=0)
    families: dict[str, Family]
    execution: dict[str, ParamRule] = Field(default_factory=dict)
    filters: Filters
    promotion_guidance: PromotionGuidance
    desk: DeskConfig


def load_lab_config(path: Path = LAB_CONFIG_PATH) -> LabConfig:
    with path.open(encoding="utf-8") as handle:
        return LabConfig.model_validate(yaml.safe_load(handle))
