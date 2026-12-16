"""The lab's memory: every idea ever tried (trial count matters for overfitting), its
results, which ideas are paper-tracked, member ratings and benched models.

Stored as ledger.json in the state folder (the `research` branch on GitHub).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.council.protocol import Rating, update_scorecard

LEDGER_FILE = "ledger.json"


class LedgerError(ValueError):
    pass


@dataclass
class Ledger:
    trials: list[dict[str, Any]] = field(default_factory=list)
    scorecard: dict[str, dict[str, float]] = field(default_factory=dict)
    benched: list[str] = field(default_factory=list)
    invalid_proposals: int = 0
    days: list[str] = field(default_factory=list)
    # Rule changes the judge applied to the paper account: {"applied": {...} | None, "history": [...]}
    rules: dict[str, Any] = field(default_factory=dict)
    # The judge's latest message for the account owner.
    message: dict[str, Any] = field(default_factory=dict)

    # -- persistence -------------------------------------------------------------------

    @classmethod
    def load(cls, folder: Path) -> Ledger:
        path = folder / LEDGER_FILE
        if not path.is_file():
            return cls()
        raw = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            trials=list(raw.get("trials", [])),
            scorecard=dict(raw.get("scorecard", {})),
            benched=list(raw.get("benched", [])),
            invalid_proposals=int(raw.get("invalid_proposals", 0)),
            days=list(raw.get("days", [])),
            rules=dict(raw.get("rules", {})),
            message=dict(raw.get("message", {})),
        )

    def save(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        body = {
            "version": 1,
            "note": "Research log. BACKTEST = development period only; PAPER = simulated "
            "forward from the date an idea was frozen. Not advice; nothing is traded.",
            "trials": self.trials,
            "scorecard": self.scorecard,
            "benched": self.benched,
            "invalid_proposals": self.invalid_proposals,
            "days": self.days,
            "rules": self.rules,
            "message": self.message,
        }
        (folder / LEDGER_FILE).write_text(json.dumps(body, indent=1), encoding="utf-8")

    # -- queries -----------------------------------------------------------------------

    def keys(self) -> set[str]:
        return {str(t["key"]) for t in self.trials}

    def get(self, trial_id: str) -> dict[str, Any]:
        for trial in self.trials:
            if trial["id"] == trial_id:
                return trial
        raise LedgerError(f"no trial {trial_id}")

    def by_status(self, status: str) -> list[dict[str, Any]]:
        return [t for t in self.trials if t["status"] == status]

    def next_id(self) -> str:
        return f"T{len(self.trials) + 1:04d}"

    # -- changes -----------------------------------------------------------------------

    def add_trial(
        self,
        key: str,
        idea: dict[str, Any],
        proposer: str,
        day: str,
        dev_end: str,
        dev: dict[str, Any],
        baseline_r: float | None,
    ) -> dict[str, Any]:
        if key in self.keys():
            raise LedgerError(f"already tried: {key}")
        expectancy = dev.get("expectancy_r")
        trial = {
            "id": self.next_id(),
            "key": key,
            "idea": idea,
            "proposed_by": proposer,
            "proposed_on": day,
            "dev_end": dev_end,
            "dev": dev,
            "edge_vs_baseline_r": round(expectancy - baseline_r, 3)
            if expectancy is not None and baseline_r is not None
            else None,
            "status": "tested",
            "frozen_at": None,
            "paper": None,
            "votes": 0,
        }
        self.trials.append(trial)
        return trial

    def promote(self, trial_id: str, frozen_at: str, max_paper: int) -> None:
        trial = self.get(trial_id)
        if trial["status"] != "tested":
            raise LedgerError(f"{trial_id} is {trial['status']}, only tested ideas can be promoted")
        if len(self.by_status("paper")) >= max_paper:
            raise LedgerError(f"already {max_paper} paper ideas; retire one first")
        trial["status"] = "paper"
        trial["frozen_at"] = frozen_at

    def retire(self, trial_id: str, reason: str) -> None:
        trial = self.get(trial_id)
        if trial["status"] not in ("paper", "tested"):
            raise LedgerError(f"{trial_id} is already {trial['status']}")
        trial["status"] = "retired"
        trial["retired_reason"] = reason

    def rate(self, ratings: dict[str, Rating]) -> None:
        self.scorecard = update_scorecard(self.scorecard, ratings)
