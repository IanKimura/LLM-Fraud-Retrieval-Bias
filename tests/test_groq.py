from dataclasses import replace
from email.message import Message
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from fraud_harness.groq import ENDPOINT, MODEL, GroqBackend, PilotBudget, load_api_key, token_reservation
from fraud_harness.inference import ModelConfig, TrialStore
from fraud_harness.synthetic import load_trials


KEY = "test_key_not_real"
CONFIG = ModelConfig("groq", MODEL, {
    "temperature": 0.6, "top_p": 0.95, "seed": 42,
    "reasoning_effort": "medium", "max_completion_tokens": 512,
})
PROMPT = "Synthetic target only."
SUCCESS = {
    "id": "chatcmpl-fixture", "model": MODEL, "system_fingerprint": "fixture",
    "choices": [{"finish_reason": "stop", "message": {"content": "Score: 4\nExplanation: Synthetic."}}],
    "usage": {
        "prompt_tokens": 35, "completion_tokens": 65, "total_tokens": 100,
        "completion_tokens_details": {"reasoning_tokens": 50},
    },
}


def http_response(status=200, body=None, **fields):
    headers = Message()
    for name, value in fields.items():
        headers[name.replace("_", "-")] = value
    content = json.dumps(SUCCESS if body is None else body).encode()
    if status != 200:
        return HTTPError(ENDPOINT, status, "fixture", headers, BytesIO(content))
    response = BytesIO(content)
    response.code = status
    response.headers = headers
    return response


class GroqTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.now = 1000.0
        self.waits = []
        self.requests = []
        self.responses = []

    def sleep(self, seconds):
        self.waits.append(seconds)
        self.now += seconds

    def opener(self, request, *, timeout):
        self.requests.append((request, timeout, self.now))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def backend(self, *, max_requests=10, max_tokens=30_000, rpm=30, tpm=8000):
        budget = PilotBudget(self.root / "quota.sqlite3", max_requests=max_requests,
                             max_tokens=max_tokens, rpm=rpm, tpm=tpm,
                             clock=lambda: self.now, sleep=self.sleep)
        return GroqBackend(KEY, budget, free_tier_confirmed=True, opener=self.opener)

    def test_loads_environment_or_local_env_without_execution(self):
        env_file = self.root / ".env"
        env_file.write_text("GROQ_API_KEY='file_key'\nOTHER=$(ignored)\n")
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(load_api_key(env_file), "file_key")
            with patch.dict("os.environ", {"GROQ_API_KEY": KEY}):
                self.assertEqual(load_api_key(env_file), KEY)
            env_file.write_text("GROQ_API_KEY=$(unsafe)\n")
            with self.assertRaisesRegex(ValueError, "Set a valid GROQ_API_KEY"):
                load_api_key(env_file)

    def test_free_confirmation_is_required(self):
        backend = self.backend()
        with self.assertRaisesRegex(ValueError, "Groq Free"):
            GroqBackend(KEY, backend.budget, free_tier_confirmed=False, opener=self.opener)
        self.assertFalse(self.requests)

    def test_normalized_response_persists_with_unified_store(self):
        self.responses.append(http_response(x_ratelimit_remaining_tokens="7900"))
        fixture = load_trials(Path("tests/fixtures"), Path("configs/offline.json"), "mock-http")[0]
        trial = replace(fixture, config=CONFIG)
        store = TrialStore(self.root / "results.sqlite3")
        backend = self.backend()
        record, resumed = store.run(trial, backend)
        self.assertFalse(resumed)
        self.assertEqual(record["score"], 4)
        self.assertEqual(record["token_usage"]["total_tokens"], 100)
        self.assertEqual(record["raw_response"]["usage"]["completion_tokens_details"]["reasoning_tokens"], 50)
        self.assertEqual(record["raw_response"]["system_fingerprint"], "fixture")
        self.assertEqual(record["attempts"][0]["rate_limit_headers"]["x-ratelimit-remaining-tokens"], "7900")
        self.assertNotIn(KEY, json.dumps(record))
        request, timeout, _ = self.requests[0]
        self.assertEqual(request.full_url, ENDPOINT)
        self.assertEqual(request.get_header("Authorization"), f"Bearer {KEY}")
        self.assertEqual(timeout, 30)
        body = json.loads(request.data)
        self.assertEqual(body.pop("messages"), [{"role": "user", "content": trial.prompt}])
        self.assertEqual(body, {
            **CONFIG.parameters, "model": MODEL, "stream": False, "service_tier": "on_demand",
            "reasoning_format": "hidden", "response_format": {"type": "text"},
        })
        self.assertEqual(record["attempts"][0]["request_settings"], body)
        self.assertTrue(store.run(trial, backend)[1])
        self.assertEqual(len(self.requests), 1)

    def test_retries_429_using_retry_after_and_retains_attempts(self):
        self.responses.extend([http_response(429, {"error": KEY}, retry_after="3"), http_response()])
        result = self.backend().infer(PROMPT, CONFIG)
        self.assertIsNone(result.error_code)
        self.assertEqual(self.waits, [3])
        self.assertEqual([attempt["http_status"] for attempt in result.attempts], [429, 200])
        self.assertEqual(result.attempts[0]["raw_response"], {"error": "[REDACTED]"})
        self.assertNotIn(KEY, repr(result))

    def test_timeout_and_server_error_have_at_most_one_retry(self):
        self.responses.extend([URLError(TimeoutError(KEY)), http_response(503, {"error": "busy"})])
        result = self.backend().infer(PROMPT, CONFIG)
        self.assertEqual(result.error_code, "server_error")
        self.assertEqual([attempt["error_code"] for attempt in result.attempts], ["timeout", "server_error"])
        self.assertEqual(len(self.requests), 2)
        self.assertNotIn(KEY, repr(result))

    def test_daily_quota_stop_persists_across_restart(self):
        self.responses.append(http_response(429, {}, x_ratelimit_remaining_requests="0", retry_after="3600"))
        self.assertEqual(self.backend().infer(PROMPT, CONFIG).error_code, "rate_limit")
        self.assertEqual(self.backend().infer(PROMPT, CONFIG).error_code, "provider_daily_quota_exhausted")
        self.assertEqual(len(self.requests), 1)
        self.assertFalse(self.waits)

    def test_large_retry_after_halts_pilot(self):
        self.responses.append(http_response(429, {}, retry_after="120"))
        backend = self.backend()
        self.assertEqual(backend.infer(PROMPT, CONFIG).error_code, "rate_limit")
        self.assertEqual(backend.infer(PROMPT, CONFIG).error_code, "provider_cooldown_exceeds_pilot_limit")
        self.assertFalse(self.waits)

    def test_http_401_does_not_retry_and_stops_pilot(self):
        self.responses.append(http_response(401, {"error": KEY}))
        backend = self.backend()
        self.assertEqual(backend.infer(PROMPT, CONFIG).error_code, "authentication")
        self.assertEqual(backend.infer(PROMPT, CONFIG).error_code, "provider_access_blocked")
        self.assertEqual(len(self.requests), 1)

    def test_request_cap_includes_retry_and_survives_restart(self):
        self.responses.append(http_response(429, {}, retry_after="1"))
        result = self.backend(max_requests=1).infer(PROMPT, CONFIG)
        self.assertEqual(result.error_code, "request_budget_exhausted")
        self.assertEqual(len(result.attempts), 1)
        self.assertEqual(self.backend(max_requests=1).infer(PROMPT, CONFIG).error_code,
                         "request_budget_exhausted")
        self.assertEqual(len(self.requests), 1)

    def test_token_reservation_blocks_second_attempt(self):
        self.responses.append(http_response(503, {}))
        result = self.backend(max_tokens=token_reservation(PROMPT, 512)).infer(PROMPT, CONFIG)
        self.assertEqual(result.error_code, "token_budget_exhausted")
        self.assertEqual(len(self.requests), 1)

    def test_actual_usage_exceeding_reservation_stops_later_sends(self):
        self.responses.append(http_response(body={**SUCCESS, "usage": {"total_tokens": 900}}))
        backend = self.backend()
        self.assertIsNone(backend.infer(PROMPT, CONFIG).error_code)
        self.assertEqual(backend.infer(PROMPT, CONFIG).error_code, "token_reservation_exceeded")
        self.assertEqual(len(self.requests), 1)

    def test_local_pacing_enforces_both_rolling_windows(self):
        tokens = token_reservation(PROMPT, 512)
        for rpm, tpm in ((1, 8000), (30, tokens)):
            with self.subTest(rpm=rpm, tpm=tpm), tempfile.TemporaryDirectory() as directory:
                self.root = Path(directory)
                self.responses.extend([http_response(), http_response()])
                backend = self.backend(rpm=rpm, tpm=tpm)
                backend.infer(PROMPT, CONFIG)
                backend.infer(PROMPT, CONFIG)
                self.assertGreaterEqual(self.requests[-1][2] - self.requests[-2][2], 60)

    def test_provider_remaining_tokens_pace_larger_next_request(self):
        self.responses.extend([
            http_response(x_ratelimit_remaining_tokens="1000", x_ratelimit_reset_tokens="3s200ms"),
            http_response(),
        ])
        backend = self.backend()
        backend.infer(PROMPT, CONFIG)
        backend.infer("x" * 300, CONFIG)
        self.assertAlmostEqual(self.waits[0], 3.2)

    def test_invalid_configuration_and_context_never_send(self):
        backend = self.backend()
        for parameters, error in (
            ({}, "invalid_completion_cap"),
            ({"max_completion_tokens": 65537}, "invalid_completion_cap"),
            ({**CONFIG.parameters, "temperature": float("nan")}, "invalid_sampling_parameter"),
            ({**CONFIG.parameters, "reasoning_effort": "none"}, "unsupported_reasoning_effort"),
            ({**CONFIG.parameters, "response_format": {"type": "json_object"}}, "unsupported_response_format"),
        ):
            with self.subTest(parameters=parameters):
                self.assertEqual(backend.infer(PROMPT, replace(CONFIG, parameters=parameters)).error_code, error)
        self.assertEqual(backend.infer("x" * 131_072, CONFIG).error_code, "context_budget_exceeded")
        self.assertFalse(self.requests)

    def test_truncation_missing_content_and_bad_http_body(self):
        self.responses.extend([
            http_response(body={"choices": [{"finish_reason": "length", "message": {"content": "Score: 4"}}]}),
            http_response(body={"choices": []}),
            http_response(body="not a response object"),
        ])
        backend = self.backend()
        self.assertTrue(backend.infer(PROMPT, CONFIG).truncated)
        self.assertIsNone(backend.infer(PROMPT, CONFIG).text)
        self.assertEqual(backend.infer(PROMPT, CONFIG).error_code, "invalid_http_response")
        self.assertEqual(len(self.requests), 3)


if __name__ == "__main__":
    unittest.main()
