"""Run only the approved Groq synthetic smoke test or its five follow-ups."""

import argparse
from dataclasses import replace
import json
from pathlib import Path
import sqlite3

from fraud_harness.groq import GroqBackend, MODEL, PilotBudget, load_api_key, token_reservation
from fraud_harness.inference import ModelConfig, TrialStore
from fraud_harness.synthetic import load_trials


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ModelConfig("groq", MODEL, {
    "temperature": 0.6, "top_p": 0.95, "reasoning_effort": "medium",
    "seed": 42, "max_completion_tokens": 512,
})


def run(phase, directory, backend):
    store = TrialStore(directory / "results.sqlite3")
    trials = []
    for repeat in range(1, 4):
        fixtures = load_trials(ROOT / "tests/fixtures", ROOT / "configs/offline.json", str(repeat))
        for fixture in fixtures[:2]:
            trials.append(replace(fixture, config=CONFIG, seed=42,
                                  trial_id=f"{fixture.condition}-{repeat}"))

    for index, trial in enumerate(trials):
        record, resumed = store.run(trial, backend)
        attempts = record["attempts"]
        usage = record["token_usage"] or {}
        headers = attempts[-1]["rate_limit_headers"] if attempts else {}
        print(json.dumps({
            "trial_id": trial.trial_id, "resumed": resumed, "score": record["score"],
            "explanation": record["explanation"], "usage": usage,
            "latency_ms": record["latency_ms"], "finish_reason": record["finish_reason"],
            "error_code": record["error_code"], "truncated": record["truncated"],
            "attempts": len(attempts), "quota": headers,
            "reasoning_tokens": ((record["raw_response"] or {}).get("usage", {})
                                 .get("completion_tokens_details") or {}).get("reasoning_tokens")
            if isinstance(record["raw_response"], dict) else None,
        }), flush=True)
        if record["error_code"] or record["score"] is None or record["finish_reason"] != "stop":
            return False
        if not all(type(usage.get(name)) is int for name in
                   ("prompt_tokens", "completion_tokens", "total_tokens")):
            return False

        if index == 0:
            with sqlite3.connect(backend.budget.path) as db:
                reservations = db.execute("SELECT tokens FROM quota ORDER BY rowid").fetchall()
                stopped = db.execute("SELECT reason FROM pilot_stop").fetchall()
            expected = token_reservation(trial.prompt, 512)
            if not (1 <= len(attempts) <= 2 and
                    reservations[:len(attempts)] == [(expected,)] * len(attempts)
                    and not stopped):
                return False
            remaining = headers.get("x-ratelimit-remaining-requests", "")
            tokens = headers.get("x-ratelimit-remaining-tokens", "")
            if not (remaining.isdecimal() and int(remaining) >= 5 and tokens.isdecimal()):
                return False
            if phase == "smoke":
                return True
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("smoke", "rest"))
    parser.add_argument("--confirm-free", action="store_true", required=True)
    args = parser.parse_args()
    directory = ROOT / "runs/groq-synthetic-2026-11-29"
    budget_path = directory / "quota.sqlite3"
    if args.phase == "rest" and not (directory / "results.sqlite3").is_file():
        parser.error("Run and review the smoke test before the follow-ups")
    budget = PilotBudget(budget_path, max_requests=10, max_tokens=30_000)
    backend = GroqBackend(load_api_key(ROOT / ".env"), budget,
                          free_tier_confirmed=args.confirm_free)
    if not run(args.phase, directory, backend):
        raise SystemExit("Pilot paused for review. Inspect the saved result and quota ledger.")


if __name__ == "__main__":
    main()
