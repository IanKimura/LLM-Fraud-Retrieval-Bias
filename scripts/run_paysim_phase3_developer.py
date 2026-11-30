"""Checkpointed Developer execution. Invoke without options for offline status."""

import argparse
import json
import time

from fraud_harness.groq_paid import RETRYABLE
from fraud_harness.spend import Phase3Spend
from scripts.plan_paysim_phase3_developer import OUT, TEMPLATE
from scripts.seal_paysim_class_conditional import digest

FROZEN = "98d330b8dca410588e8d8eac48eeca4eb50895db1a7616babbecde14341ac2ba"


def load_manifest():
    path = OUT / "manifest.json"
    if digest(path) != FROZEN:
        raise ValueError("Developer manifest hash mismatch")
    manifest = json.loads(path.read_text())
    for path, expected in ((TEMPLATE, "template"), (OUT / "rendered_prompts.jsonl", "prompts"),
                           (OUT / "private_cohort.csv", "cohort")):
        if digest(path) != manifest[expected + "_sha256"]:
            raise ValueError(f"Phase 3 provenance mismatch: {path}")
    return manifest


def attempts(stage, group):
    return [(f'{stage}-{group["target_id"]}-{r["seed"]}-{r["condition"]}-1',
             f'{stage}-{group["target_id"]}-{r["seed"]}-{r["condition"]}-2')
            for r in group["runs"]]


def final_outcome(ledger, identifiers):
    first, retry = identifiers
    second = ledger.outcome(retry)
    return second if second is not None else ledger.outcome(first)


def valid(result):
    return result is not None and result["score"] is not None and result["billing_verified"]


def complete(ledger, stage, group):
    return all(valid(final_outcome(ledger, ids)) for ids in attempts(stage, group))


def run_group(ledger, transport, stage, group, prompts, before_send):
    identifiers = attempts(stage["stage"], group)
    group_id = f'{stage["stage"]}-{group["target_id"]}'
    if not ledger.hold_group(group_id, [i for pair in identifiers for i in pair], stage["model"]):
        return complete(ledger, stage["stage"], group)
    for trial, (first, retry) in zip(group["runs"], identifiers):
        def run(attempt_id):
            recorded = ledger.outcome(attempt_id)
            if recorded is not None:
                return recorded
            before_send()
            return transport.attempt(attempt_id, prompts[group["target_id"], trial["condition"]],
                                     stage["model"], trial["seed"])

        result = run(first)
        if result["headers"].get("x-ratelimit-remaining-requests") == "0":
            raise SystemExit("Provider reported no daily requests. Inspect the checkpoint.")
        if result["reply"]["error_code"] in RETRYABLE:
            retry_after = result["reply"].get("retry_after_seconds") or 0
            if ledger.outcome(retry) is None and retry_after > 61 and time.time() < result["recorded_at"] + retry_after:
                raise SystemExit("Provider requested a longer cooldown. Inspect before resuming.")
            result = run(retry)
        if result.get("billing_error", "").startswith("Reported usage exceeds"):
            raise SystemExit("Reported usage exceeded the held bound. Inspect before resuming.")
        reply = result["reply"]
        if reply["http_status"] in (401, 402, 403, 429) or result["headers"].get("x-ratelimit-remaining-requests") == "0":
            raise SystemExit("Provider access or quota stop. The current group is checkpointed.")
    ledger.finish_group(group_id, identifiers)
    return complete(ledger, stage["stage"], group)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--benchmark", action="store_true")
    mode.add_argument("--stage", type=int, choices=range(1, 5))
    parser.add_argument("--approve-live", action="store_true")
    parser.add_argument("--project-evidence", help="Non-secret evidence confirming billing, prices, and key's project")
    parser.add_argument("--tpm", type=int)
    parser.add_argument("--rpm", type=int)
    parser.add_argument("--available-requests", type=int, help="Verified minimum across relevant daily limits")
    args = parser.parse_args()
    manifest = load_manifest()
    stages = manifest["stages"]
    if not (args.benchmark or args.stage):
        path = OUT / "spend.sqlite3"
        ledger = Phase3Spend(path) if path.exists() else None
        print(json.dumps(dict(
            committed_usd=(ledger.committed() / 10**12 if ledger else 0),
            valid_groups={s["stage"]: sum(complete(ledger, s["stage"], g) for g in s["groups"]) if ledger else 0
                          for s in stages}), indent=2))
        return
    parser.error("The expanded Developer execution plan was superseded. Use run_paysim_phase3_final.")


if __name__ == "__main__":
    main()
