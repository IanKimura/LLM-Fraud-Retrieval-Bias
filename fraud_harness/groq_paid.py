"""Single-attempt on-demand transport using an already held Phase 3 slot."""

from dataclasses import asdict
import json
import re
from time import perf_counter, time
from urllib.request import Request

from fraud_harness.groq import ENDPOINT, USER_AGENT, GroqBackend, _open
from fraud_harness.inference import parse_response
from fraud_harness.spend import COMPLETION_CAP, RATES

RETRYABLE = {"rate_limit", "timeout", "transport_error", "server_error"}


def payload_for(prompt, model, seed):
    if model not in RATES or type(seed) is not int:
        raise ValueError("Expected a frozen model and integer seed")
    return dict(model=model, messages=[{"role": "user", "content": prompt}],
                stream=False, service_tier="on_demand", temperature=0.6, top_p=0.95,
                seed=seed, max_completion_tokens=COMPLETION_CAP, reasoning_effort="medium",
                include_reasoning=False, response_format={"type": "text"})


class PaidGroqTransport:
    def __init__(self, key, ledger, *, opener=_open):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
            raise ValueError("Invalid Groq credential")
        self._api_key = key
        self.ledger = ledger
        self.opener = opener

    def attempt(self, attempt_id, prompt, model, seed):
        payload = payload_for(prompt, model, seed)
        request = Request(ENDPOINT, data=json.dumps(payload, allow_nan=False).encode(),
                          headers={"Authorization": "Bearer " + self._api_key,
                                   "Content-Type": "application/json", "User-Agent": USER_AGENT})
        self.ledger.claim(attempt_id, model)
        start = perf_counter()
        reply, headers = GroqBackend._send(self, request)
        elapsed = (perf_counter() - start) * 1000
        result = dict(reply=asdict(reply), headers=headers, latency_ms=elapsed, recorded_at=time(), score=None,
                      explanation=None, billing_verified=False)
        if reply.http_status == 200:
            usage = reply.token_usage or {}
            try:
                charge = self.ledger.reconcile(attempt_id, **{
                    field: usage.get(field) for field in ("prompt_tokens", "completion_tokens", "total_tokens")
                })
            except ValueError as exc:
                result["billing_error"] = str(exc)
            else:
                result.update(billing_verified=True, charge_picodollars=charge)
            if reply.finish_reason == "stop" and reply.text:
                try:
                    result["score"], result["explanation"] = parse_response(reply.text)
                except ValueError:
                    pass
        self.ledger.record(attempt_id, result)
        return result
