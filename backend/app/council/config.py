"""Loads config/council.yaml. No tunable council values live in code."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from app.config import REPO_ROOT

COUNCIL_CONFIG_PATH = REPO_ROOT / "config" / "council.yaml"


class OpenRouterSettings(BaseModel):
    enabled: bool
    base_url: str
    api_key_env: str
    key_file: str
    seats: int = Field(ge=0)
    preferred_models: list[str]
    benched: list[str] = Field(default_factory=list)
    max_tokens: int = Field(gt=0)
    temperature: float = Field(ge=0)
    timeout_seconds: float = Field(gt=0)
    max_retries: int = Field(ge=0)
    daily_reserve: int = Field(ge=0)


class CodexSettings(BaseModel):
    enabled: bool
    command: str
    model: str | None = None
    reasoning_effort: str | None = None
    timeout_seconds: float = Field(gt=0)
    read_repo: bool


class ClaudeSettings(BaseModel):
    enabled: bool


class CouncilConfig(BaseModel):
    runs_dir: str
    max_debate_rounds: int = Field(ge=0)
    max_context_chars: int = Field(gt=0)
    anonymize: bool
    openrouter: OpenRouterSettings
    codex: CodexSettings
    claude: ClaudeSettings
    blocked_context_globs: list[str]

    def runs_path(self) -> Path:
        path = Path(self.runs_dir)
        return path if path.is_absolute() else REPO_ROOT / path


def load_council_config(path: Path = COUNCIL_CONFIG_PATH) -> CouncilConfig:
    with path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    return CouncilConfig.model_validate(raw)
