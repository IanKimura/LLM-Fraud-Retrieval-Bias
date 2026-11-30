"""Groq Chat Completions adapter for a single, manually verified Free pilot."""

from contextlib import closing
from dataclasses import asdict, replace
from http.client import HTTPException
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .inference import ModelConfig, Reply


MODEL = "openai/gpt-oss-20b"
ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
USER_AGENT = "UCLA-STAT425-synthetic-pilot/1.0"
CONTEXT = 131_072
COMPLETION_LIMIT = 65_536
ATTEMPTS_PER_TRIAL = 2
MAX_RETRY_WAIT = 15
HEADERS = (
    "retry-after", "x-ratelimit-remaining-requests", "x-ratelimit-remaining-tokens",
    "x-ratelimit-limit-requests", "x-ratelimit-limit-tokens",
    "x-ratelimit-reset-requests", "x-ratelimit-reset-tokens",
)
PARAMETERS = {
    "temperature", "top_p", "seed", "max_completion_tokens", "reasoning_effort",
    "reasoning_format", "response_format",
}


def load_api_key(env_file: Path = Path(".env")) -> str:
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key and env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            name, separator, value = line.partition("=")
            if separator and name.strip() == "GROQ_API_KEY":
                key = value.strip()
                if len(key) >= 2 and key[0] == key[-1] and key[0] in "\"'":
                    key = key[1:-1]
                break
    if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
        raise ValueError("Set a valid GROQ_API_KEY in the environment or local .env")
    return key


def token_reservation(prompt: str, completion_cap: int) -> int:
    """Conservative byte-based input estimate with room for the chat template."""
    return len(prompt.encode("utf-8")) + 256 + completion_cap


class PilotBudget:
    """Persist attempted calls and reservations across restarts of one pilot."""

    def __init__(self, path: Path, *, max_requests: int, max_tokens: int,
                 rpm: int = 30, tpm: int = 8_000, clock=time.time, sleep=time.sleep):
        if not (1 <= max_requests <= 60 and 1 <= max_tokens <= 200_000
                and 1 <= rpm <= 30 and 1 <= tpm <= 8_000):
            raise ValueError("Pilot caps must fit within the documented Free limits")
        self.path = path
        self.limits = (max_requests, max_tokens, rpm, tpm)
        self.clock = clock
        self.sleep = sleep
        path.parent.mkdir(parents=True, exist_ok=True)

    def _connect(self):
        return sqlite3.connect(self.path)

    def stop(self, reason: str) -> None:
        with closing(self._connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO pilot_stop VALUES (?)", (reason,))

    def reserve(self, tokens: int) -> str | None:
        """Return an error code when the attempt cannot be sent."""
        max_requests, max_tokens, rpm, tpm = self.limits
        while True:
            with closing(self._connect()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("CREATE TABLE IF NOT EXISTS quota (at REAL, tokens INTEGER)")
                db.execute("CREATE TABLE IF NOT EXISTS policy (limits TEXT)")
                db.execute("CREATE TABLE IF NOT EXISTS pilot_stop (reason TEXT UNIQUE)")
                policy = json.dumps(self.limits)
                saved = db.execute("SELECT limits FROM policy").fetchone()
                if saved is None:
                    db.execute("INSERT INTO policy VALUES (?)", (policy,))
                elif saved != (policy,):
                    raise ValueError("Use the original quota limits when resuming a pilot ledger")
                halted = db.execute("SELECT reason FROM pilot_stop LIMIT 1").fetchone()
                if halted:
                    return halted[0]

                events = db.execute("SELECT at, tokens FROM quota ORDER BY at").fetchall()
                if len(events) >= max_requests:
                    return "request_budget_exhausted"
                if tokens > tpm or sum(count for _, count in events) + tokens > max_tokens:
                    return "token_budget_exhausted"
                now = self.clock()
                active = [(at, count) for at, count in events if now - at < 60.1]
                if len(active) < rpm and sum(count for _, count in active) + tokens <= tpm:
                    db.execute("INSERT INTO quota VALUES (?, ?)", (now, tokens))
                    return None
                wait = active[0][0] + 60.11 - now
                if wait > 61:
                    return "quota_clock_error"
            self.sleep(wait)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _open(request, *, timeout):
    return build_opener(_NoRedirect()).open(request, timeout=timeout)


def _seconds(value: str | None) -> float | None:
    if value is None:
        return None
    if re.fullmatch(r"\d+(?:\.\d+)?", value):
        return float(value)
    units = {"h": 3600, "m": 60, "s": 1, "ms": .001}
    parts = re.findall(r"(\d+(?:\.\d+)?)(ms|h|m|s)", value)
    if parts and "".join(n + unit for n, unit in parts) == value:
        return sum(float(n) * units[unit] for n, unit in parts)
    return None


def _remaining(headers, name):
    value = headers.get(name, "")
    return int(value) if re.fullmatch(r"\d{1,12}", value) else None


class GroqBackend:
    name = "groq"

    def __init__(self, api_key: str, budget: PilotBudget, *,
                 free_tier_confirmed: bool, opener=_open, retry_server_errors: bool = True):
        if not free_tier_confirmed:
            raise ValueError("Confirm the organization is on Groq Free before configuring the adapter")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", api_key):
            raise ValueError("Invalid Groq credential")
        self._api_key = api_key
        self.budget = budget
        self.opener = opener
        self.retry_server_errors = retry_server_errors
        self._token_headroom: tuple[int, float] | None = None

    def infer(self, prompt: str, config: ModelConfig) -> Reply:
        parameters = config.parameters
        if config.backend != self.name or config.model != MODEL or parameters.keys() - PARAMETERS:
            return Reply(error_code="unsupported_configuration")
        cap = parameters.get("max_completion_tokens")
        if type(cap) is not int or not 1 <= cap <= COMPLETION_LIMIT:
            return Reply(error_code="invalid_completion_cap")
        if parameters.get("response_format", {"type": "text"}) != {"type": "text"}:
            return Reply(error_code="unsupported_response_format")
        if parameters.get("reasoning_effort", "medium") not in ("low", "medium", "high"):
            return Reply(error_code="unsupported_reasoning_effort")
        if parameters.get("reasoning_format", "hidden") != "hidden":
            return Reply(error_code="unsupported_reasoning_format")

        for name, upper in (("temperature", 2), ("top_p", 1)):
            value = parameters.get(name, upper)
            if type(value) not in (int, float) or not 0 <= value <= upper:
                return Reply(error_code="invalid_sampling_parameter")
        if "seed" in parameters and type(parameters["seed"]) is not int:
            return Reply(error_code="invalid_sampling_parameter")

        reservation = token_reservation(prompt, cap)
        if reservation > CONTEXT:
            return Reply(error_code="context_budget_exceeded")
        payload = {
            "model": MODEL, "messages": [{"role": "user", "content": prompt}],
            "stream": False, "service_tier": "on_demand",
            "reasoning_format": "hidden", "response_format": {"type": "text"},
            **parameters,
        }
        request = Request(ENDPOINT, data=json.dumps(payload, allow_nan=False).encode(),
                          headers={"Authorization": "Bearer " + self._api_key,
                                   "Content-Type": "application/json", "User-Agent": USER_AGENT})
        request_settings = {name: value for name, value in payload.items() if name != "messages"}
        attempts = []
        for _ in range(ATTEMPTS_PER_TRIAL):
            if self._token_headroom is not None:
                remaining, reset_at = self._token_headroom
                wait = reset_at - self.budget.clock()
                if remaining < reservation and wait > 0:
                    if wait > MAX_RETRY_WAIT:
                        return Reply(error_code="provider_token_headroom", attempts=tuple(attempts))
                    self.budget.sleep(wait)
            blocked = self.budget.reserve(reservation)
            if blocked:
                return Reply(error_code=blocked, attempts=tuple(attempts))
            start = time.perf_counter()
            reply, headers = self._send(request)
            attempts.append({
                **asdict(reply), "rate_limit_headers": headers, "request_settings": request_settings,
                "reserved_tokens": reservation, "latency_ms": (time.perf_counter() - start) * 1000,
            })

            usage = reply.token_usage or {}
            reported = max(usage.get("total_tokens", 0),
                           usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0))
            if reported > reservation:
                self.budget.stop("token_reservation_exceeded")
                break
            if _remaining(headers, "x-ratelimit-remaining-requests") == 0:
                self.budget.stop("provider_daily_quota_exhausted")
                break
            if reply.http_status in (401, 402, 403):
                self.budget.stop("provider_access_blocked")
                break

            remaining = _remaining(headers, "x-ratelimit-remaining-tokens")
            if remaining is not None:
                reset = _seconds(headers.get("x-ratelimit-reset-tokens"))
                self._token_headroom = (
                    remaining, self.budget.clock() + (60.1 if reset is None else reset),
                )

            retry = reply.error_code in ("rate_limit", "timeout", "transport_error") or (
                self.retry_server_errors and reply.error_code == "server_error"
            )
            if not retry:
                break
            delay = max(reply.retry_after_seconds or 0, 2)
            if delay > MAX_RETRY_WAIT:
                self.budget.stop("provider_cooldown_exceeds_pilot_limit")
                break
            # Honor the cooldown before another trial can send, even after the final retry.
            self.budget.sleep(delay)
        return replace(reply, attempts=tuple(attempts))

    def _send(self, request):
        try:
            response = self.opener(request, timeout=30)
        except HTTPError as error:
            response = error
        except (URLError, OSError, HTTPException) as error:
            reason = error.reason if isinstance(error, URLError) else error
            code = "timeout" if isinstance(reason, TimeoutError) else "transport_error"
            return Reply(error_code=code), {}

        with response:
            status = response.code
            headers = {name: response.headers[name] for name in HEADERS if name in response.headers}
            headers = {name: value.replace(self._api_key, "[REDACTED]") for name, value in headers.items()}
            try:
                body = response.read().decode("utf-8", errors="replace")
            except (OSError, HTTPException) as error:
                code = "timeout" if isinstance(error, TimeoutError) else "transport_error"
                return Reply(error_code=code, http_status=status), headers
        body = body.replace(self._api_key, "[REDACTED]")
        try:
            raw = json.loads(body)
            if not isinstance(raw, dict):
                raw = body
        except ValueError:
            raw = body

        if status != 200:
            retry_after = _seconds(headers.get("retry-after"))
            if retry_after is not None and not math.isfinite(retry_after):
                retry_after = None
            code = {429: "rate_limit", 401: "authentication", 403: "forbidden"}.get(status)
            if code is None:
                code = "server_error" if 500 <= status < 600 else "http_error"
            return Reply(raw_response=raw, error_code=code, http_status=status,
                         retry_after_seconds=retry_after), headers
        if not isinstance(raw, dict):
            return Reply(raw_response=raw, error_code="invalid_http_response", http_status=status), headers

        usage = raw.get("usage")
        token_usage = None
        if isinstance(usage, dict):
            token_usage = {name: count for name, count in usage.items() if type(count) is int and count >= 0}
        choices = raw.get("choices")
        choice = choices[0] if isinstance(choices, list) and choices else {}
        choice = choice if isinstance(choice, dict) else {}
        message = choice.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        finish = choice.get("finish_reason")
        return Reply(
            text=content if isinstance(content, str) else None,
            raw_response=raw, finish_reason=finish if isinstance(finish, str) else None,
            truncated=finish == "length", token_usage=token_usage, http_status=status,
        ), headers
