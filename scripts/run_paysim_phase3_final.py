"""Run the approved, frozen 200-target Developer evaluation in two blocks."""

import argparse
import fcntl
import json
from pathlib import Path
import time

from fraud_harness.groq import _remaining, _seconds, load_api_key
from fraud_harness.groq_paid import PaidGroqTransport
from fraud_harness.spend import CONTEXT, COMPLETION_CAP, Phase3Spend
from scripts.run_paysim_phase3 import HASHES, PLAN
from scripts.run_paysim_phase3_developer import OUT, attempts, final_outcome, run_group, valid
from scripts.seal_paysim_class_conditional import digest

STATE = OUT / "final-last-response.json"
ENVELOPE = CONTEXT + COMPLETION_CAP


def design():
    for filename, expected in HASHES.items():
        if digest(PLAN / filename) != expected:
            raise ValueError(f"Frozen input changed: {filename}")
    proposal = json.loads((PLAN / "proposal.json").read_text())
    if digest(Path("configs/paysim_phase3_prompts.json")) != proposal["prompt_template_sha256"]:
        raise ValueError("Frozen template changed")
    designs = {d["targets"]: d["schedule"] for d in proposal["designs"] if d["design"] == "ABCDE"}
    first = {g["target_id"] for g in designs[50]}
    ordered = designs[50] + [g for g in designs[200] if g["target_id"] not in first]
    assert len({g["target_id"] for g in ordered}) == 200 and first <= {g["target_id"] for g in designs[200]}
    groups = [dict(target_id=g["target_id"], runs=[dict(condition=c, seed=42) for c in g["order"]])
              for g in ordered]
    prompts = {(r["target_id"], r["configuration"]): r["prompt"] for r in
               map(json.loads, (PLAN / "rendered_prompts.jsonl").read_text().splitlines())}
    return groups, prompts


class PacedTransport(PaidGroqTransport):
    def attempt(self, *args):
        if STATE.exists():
            last = json.loads(STATE.read_text())
            headers = last["headers"]
            if _remaining(headers, "x-ratelimit-remaining-requests") == 0:
                raise SystemExit("Daily request quota exhausted")
            available = _remaining(headers, "x-ratelimit-remaining-tokens")
            wait = 1.0
            if available is None or available < ENVELOPE:
                wait = max(wait, _seconds(headers.get("x-ratelimit-reset-tokens")) or 61)
            wait = max(wait, last["reply"].get("retry_after_seconds") or 0)
            if wait > 120 and last["recorded_at"] + wait > time.time():
                raise SystemExit("Provider cooldown exceeds two minutes; resume after cooldown")
            time.sleep(max(0, last["recorded_at"] + wait - time.time()))
        result = super().attempt(*args)
        temporary = STATE.with_suffix(".tmp")
        temporary.write_text(json.dumps({k: result[k] for k in ("headers", "recorded_at", "reply")}
                                        | {"reply": {"retry_after_seconds": result["reply"]["retry_after_seconds"]}}))
        temporary.replace(STATE)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--diagnostic-only", action="store_true")
    parser.add_argument("--block", type=int, choices=(50, 200), default=50)
    args = parser.parse_args()
    groups, prompts = design()
    if not args.execute:
        print(f"Frozen targets: {len(groups)}. First condition: {groups[0]['runs'][0]['condition']}.")
        return
    stage = dict(stage=1, model="openai/gpt-oss-20b")
    with (OUT / "paid.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        db = OUT / "spend.sqlite3"
        if (STATE.exists() or (OUT / "preflights.jsonl").exists()) and not db.exists():
            raise SystemExit("Restore the existing spending ledger before resuming")
        ledger = Phase3Spend(db)
        transport = PacedTransport(load_api_key(), ledger)
        group = groups[0]
        ids = attempts(1, group)
        diagnostic = ledger.outcome(ids[0][0])
        if diagnostic is None:
            ledger.hold_group(f"1-{group['target_id']}", [i for pair in ids for i in pair], stage["model"])
            r = group["runs"][0]
            diagnostic = transport.attempt(ids[0][0], prompts[group["target_id"], r["condition"]],
                                           stage["model"], r["seed"])
        print(json.dumps(dict(diagnostic_http=diagnostic["reply"]["http_status"],
                              valid=valid(diagnostic), error=diagnostic["reply"]["error_code"],
                              usage=diagnostic["reply"]["token_usage"], headers=diagnostic["headers"],
                              cost=diagnostic.get("charge_picodollars"),
                              latency_ms=diagnostic["latency_ms"])), flush=True)
        headroom = _remaining(diagnostic["headers"], "x-ratelimit-remaining-requests")
        minute = _remaining(diagnostic["headers"], "x-ratelimit-remaining-tokens")
        if not valid(diagnostic) or headroom is None or headroom < 499 or minute is None or minute < ENVELOPE:
            raise SystemExit("Diagnostic did not establish response validity and headroom; no continuation")
        if args.diagnostic_only:
            return
        for index, group in enumerate(groups[:args.block], 1):
            if not run_group(ledger, transport, stage, group, prompts, lambda: None):
                results = [final_outcome(ledger, pair) for pair in attempts(1, group)]
                if not all(valid(r) or (r and r["billing_verified"] and r["reply"]["truncated"])
                           for r in results):
                    raise SystemExit("Invalid or incomplete group; inspect saved response")
                print(f"Group {index}: preserved billed truncation as a missing score; no retry", flush=True)
            print(f"Completed group {index}/{args.block}; ledger USD {ledger.committed()/10**12:.8f}", flush=True)


if __name__ == "__main__":
    main()
