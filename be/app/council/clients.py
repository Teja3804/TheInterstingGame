"""Council participants that call other models: free OpenRouter models and Codex (ChatGPT plan).

Network and subprocess calls are injectable so tests never touch either. Keys are never
logged, printed or put in error messages.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from app.config import REPO_ROOT
from app.council.config import CodexSettings, OpenRouterSettings


@dataclass(frozen=True)
class Reply:
    text: str | None
    error: str | None
    seconds: float


class Participant(Protocol):
    name: str

    def ask(self, prompt: str) -> Reply: ...


@dataclass(frozen=True)
class HttpResult:
    status: int
    headers: dict[str, str]
    body: Any


Transport = Callable[[str, str, dict[str, str], dict[str, Any] | None, float], HttpResult]
Sleeper = Callable[[float], None]


def urllib_transport(
    method: str, url: str, headers: dict[str, str], body: dict[str, Any] | None, timeout: float
) -> HttpResult:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
            return HttpResult(response.status, dict(response.headers.items()), _json_or_text(raw))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        return HttpResult(exc.code, dict(exc.headers.items()), _json_or_text(raw))


def _json_or_text(raw: str) -> Any:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def load_api_key(settings: OpenRouterSettings) -> str | None:
    value = os.environ.get(settings.api_key_env)
    if value:
        return value.strip()
    path = Path(settings.key_file).expanduser()
    if not path.is_file():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        name, _, raw = line.partition("=")
        if name.strip() == settings.api_key_env and raw.strip():
            return raw.strip().strip('"').strip("'")
    return None


def _error_message(body: Any) -> str:
    """A short, key-free description of an OpenRouter error body."""
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict):
            message = str(error.get("message", "error"))
            metadata = error.get("metadata")
            if isinstance(metadata, dict) and metadata.get("raw"):
                message += f" ({str(metadata['raw'])[:200]})"
            return message[:400]
    return str(body)[:200]


class OpenRouterAccount:
    """Account-level calls: which free models exist and how many free requests remain."""

    def __init__(
        self, settings: OpenRouterSettings, api_key: str, transport: Transport = urllib_transport
    ):
        self._settings = settings
        self._key = api_key
        self._transport = transport

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._key}", "Content-Type": "application/json"}

    def free_models(self) -> list[str]:
        result = self._transport("GET", f"{self._settings.base_url}/models", {}, None, 30)
        if result.status != 200 or not isinstance(result.body, dict):
            raise RuntimeError(f"model list unavailable (HTTP {result.status})")
        return [
            str(item["id"])
            for item in result.body.get("data", [])
            if str(item.get("id", "")).endswith(":free")
        ]

    def free_requests_remaining(self) -> int | None:
        result = self._transport("GET", f"{self._settings.base_url}/key", self._headers(), None, 30)
        if result.status != 200 or not isinstance(result.body, dict):
            return None
        data = result.body.get("data", {})
        daily = data.get("free_model_daily_requests") if isinstance(data, dict) else None
        if isinstance(daily, dict) and isinstance(daily.get("remaining"), int):
            return int(daily["remaining"])
        return None


class OpenRouterParticipant:
    def __init__(
        self,
        model: str,
        settings: OpenRouterSettings,
        api_key: str,
        transport: Transport = urllib_transport,
        sleep: Sleeper = time.sleep,
    ):
        if not model.endswith(":free"):
            raise ValueError("only free OpenRouter models may take part")
        self.name = f"openrouter/{model}"
        self.model = model
        self.requests = 0  # calls made (failed ones count toward the free daily limit too)
        self._settings = settings
        self._key = api_key
        self._transport = transport
        self._sleep = sleep

    def ask(self, prompt: str) -> Reply:
        started = time.monotonic()
        body = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": self._settings.max_tokens,
            "temperature": self._settings.temperature,
            "reasoning": {"exclude": True},
        }
        headers = {
            "Authorization": f"Bearer {self._key}",
            "Content-Type": "application/json",
            "X-Title": "Short-Term Investment Intelligence council",
        }
        error = "no attempt made"
        for attempt in range(self._settings.max_retries + 1):
            wait = 5.0
            self.requests += 1
            try:
                result = self._transport(
                    "POST",
                    f"{self._settings.base_url}/chat/completions",
                    headers,
                    body,
                    self._settings.timeout_seconds,
                )
            except (OSError, TimeoutError) as exc:
                error = f"network error: {type(exc).__name__}"
                retryable = True
            else:
                ok_body = isinstance(result.body, dict) and not result.body.get("error")
                if result.status == 200 and ok_body:
                    text = _choice_text(result.body)
                    if text and _finish_reason(result.body) == "length":
                        error = (
                            f"answer cut off at the {self._settings.max_tokens}-token limit "
                            f"({len(text.split())} words received)"
                        )
                        retryable = True
                        wait = 1.0
                    elif text:
                        return Reply(text, None, time.monotonic() - started)
                    else:
                        error = "empty answer (the model may have spent its token budget thinking)"
                        retryable = True
                        wait = 1.0
                else:
                    error = f"HTTP {result.status}: {_error_message(result.body)}"
                    # OpenRouter can also report an upstream failure inside a 200 response.
                    retryable = result.status in (200, 429, 500, 502, 503, 504)
                    wait = _retry_after(result)
            if not retryable or attempt == self._settings.max_retries:
                break
            self._sleep(wait)
        return Reply(None, error, time.monotonic() - started)


def _choice_text(body: dict[str, Any]) -> str:
    choices = body.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    content = message.get("content")
    return content.strip() if isinstance(content, str) else ""


def _finish_reason(body: dict[str, Any]) -> str:
    choices = body.get("choices") or []
    return str(choices[0].get("finish_reason") or "") if choices else ""


def _retry_after(result: HttpResult) -> float:
    for key, value in result.headers.items():
        if key.lower() == "retry-after":
            try:
                return min(60.0, max(1.0, float(value)))
            except ValueError:
                break
    if isinstance(result.body, dict):
        metadata = (result.body.get("error") or {}).get("metadata") or {}
        seconds = metadata.get("retry_after_seconds") if isinstance(metadata, dict) else None
        if isinstance(seconds, int | float):
            return min(60.0, max(1.0, float(seconds)))
    return 10.0


Runner = Callable[[list[str], str, float, Path], subprocess.CompletedProcess[str]]


def subprocess_runner(
    command: list[str], stdin: str, timeout: float, cwd: Path
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command, input=stdin, capture_output=True, text=True, timeout=timeout, cwd=cwd, check=False
    )


class CodexParticipant:
    """GPT through the Codex CLI signed in with the ChatGPT plan; read-only sandbox."""

    def __init__(self, settings: CodexSettings, runner: Runner = subprocess_runner):
        self.name = "codex/" + (settings.model or "chatgpt-plan-default")
        self._settings = settings
        self._runner = runner

    def ask(self, prompt: str) -> Reply:
        started = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="council-codex-") as scratch:
            out_file = Path(scratch) / "answer.md"
            workdir = REPO_ROOT if self._settings.read_repo else Path(scratch)
            command = [
                self._settings.command,
                "exec",
                "--ephemeral",
                "--skip-git-repo-check",
                "--sandbox",
                "read-only",
                "--cd",
                str(workdir),
                "--output-last-message",
                str(out_file),
            ]
            if self._settings.model:
                command += ["--model", self._settings.model]
            if self._settings.reasoning_effort:
                command += ["--config", f"model_reasoning_effort={self._settings.reasoning_effort}"]
            command.append("-")
            try:
                completed = self._runner(command, prompt, self._settings.timeout_seconds, workdir)
            except FileNotFoundError:
                return Reply(
                    None,
                    "codex command not found (install @openai/codex)",
                    time.monotonic() - started,
                )
            except subprocess.TimeoutExpired:
                return Reply(
                    None,
                    f"codex timed out after {self._settings.timeout_seconds:.0f}s",
                    time.monotonic() - started,
                )
            text = out_file.read_text(encoding="utf-8").strip() if out_file.is_file() else ""
            if completed.returncode == 0 and text:
                return Reply(text, None, time.monotonic() - started)
            detail = (completed.stderr or "").strip().splitlines()[-3:]
            hint = " | ".join(line[:200] for line in detail)
            if re.search(r"log ?in|logged|auth|401", hint, re.IGNORECASE):
                hint += " (run: codex login --device-auth)"
            return Reply(
                None,
                f"codex exit {completed.returncode}: {hint or 'no answer'}",
                time.monotonic() - started,
            )
