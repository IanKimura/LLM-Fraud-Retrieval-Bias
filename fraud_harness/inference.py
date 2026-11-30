"""Provider-independent inference contract and durable trial records."""

from dataclasses import asdict, dataclass, field
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from time import perf_counter
from typing import Protocol


@dataclass(frozen=True)
class ModelConfig:
    """Settings safe to persist. Adapters receive credentials separately."""

    backend: str
    model: str
    parameters: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Trial:
    prompt: str
    config: ModelConfig
    trial_id: str
    target_id: str
    split: str
    condition: str
    actual_label: int
    retrieved_ids: tuple[str, ...] = ()
    genuine_labels: tuple[int, ...] = ()
    displayed_labels: tuple[int, ...] = ()
    seed: int | None = None


@dataclass(frozen=True)
class Reply:
    text: str | None = None
    raw_response: dict | str | None = None
    finish_reason: str | None = None
    truncated: bool = False
    token_usage: dict[str, int] | None = None
    error_code: str | None = None
    http_status: int | None = None
    retry_after_seconds: float | None = None
    attempts: tuple[dict, ...] = ()


class Backend(Protocol):
    name: str

    def infer(self, prompt: str, config: ModelConfig) -> Reply:
        """Return a normalized reply. Expected provider errors belong in Reply."""


def parse_response(text: str) -> tuple[int, str]:
    """Parse the two-field output contract used by the synthetic prompts."""
    match = re.fullmatch(
        r"Score:[ \t]*([1-5])[ \t]*\r?\nExplanation:[ \t]*(.+)",
        text.strip(),
        flags=re.DOTALL,
    )
    if match is None or not match[2].strip():
        raise ValueError("Expected one Score field (integer 1–5) and an explanation")
    explanation = match[2].strip()
    if re.search(r"^[ \t]*(?:Score|Explanation):", explanation, flags=re.MULTILINE):
        raise ValueError("Repeated output field")
    return int(match[1]), explanation


def _json(value: object) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


class TrialStore:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)

    def run(self, trial: Trial, backend: Backend) -> tuple[dict, bool]:
        """Return (record, resumed). One completed attempt per trial key."""
        if backend.name != trial.config.backend:
            raise ValueError("Backend does not match the trial configuration")

        request = asdict(trial)
        key = hashlib.sha256(_json({"schema": 1, "trial": request}).encode()).hexdigest()
        connection = sqlite3.connect(self.path)
        try:
            with connection:
                connection.execute("""
                    CREATE TABLE IF NOT EXISTS results (
                        trial_key TEXT PRIMARY KEY,
                        record_json TEXT NOT NULL
                    )
                """)
                # Serialize the lookup and write, including the backend call between them.
                connection.execute("BEGIN IMMEDIATE")
                previous = connection.execute(
                    "SELECT record_json FROM results WHERE trial_key = ?", (key,)
                ).fetchone()
                if previous is not None:
                    return json.loads(previous[0]), True

                started = perf_counter()
                try:
                    reply = backend.infer(trial.prompt, trial.config)
                except TimeoutError:
                    reply = Reply(error_code="timeout")
                latency_ms = (perf_counter() - started) * 1000

                score = explanation = None
                error_code = reply.error_code
                if error_code is None:
                    if reply.truncated:
                        error_code = "truncated"
                    elif reply.text is None or not reply.text.strip():
                        error_code = "missing_output"
                    else:
                        try:
                            score, explanation = parse_response(reply.text)
                        except ValueError:
                            error_code = "malformed_output"

                record = {
                    "schema_version": 1,
                    "trial_key": key,
                    **request,
                    **asdict(reply),
                    "score": score,
                    "explanation": explanation,
                    "latency_ms": latency_ms,
                    "error_code": error_code,
                }
                serialized = _json(record)
                connection.execute("INSERT INTO results VALUES (?, ?)", (key, serialized))
                return json.loads(serialized), False
        finally:
            connection.close()
