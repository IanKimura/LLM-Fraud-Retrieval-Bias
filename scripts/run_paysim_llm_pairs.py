"""Execute only the hash-pinned, approved PaySim paired prompts."""

import argparse
from contextlib import closing
import fcntl
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import time

import numpy as np
import pandas as pd

from fraud_harness.groq import GroqBackend, MODEL, PilotBudget, load_api_key, token_reservation
from fraud_harness.inference import ModelConfig, Trial, TrialStore


PROPOSAL = Path("runs/paysim-llm-pair-proposal")
FROZEN = Path("runs/paysim-retrieval")
OUT = Path("runs/paysim-llm-pairs")
EXPECTED = {
    "sample_proposal.json": "0901ac99677d1180de09b050318d61ae2a4cffe1df521daad88bfa80cc553e32",
    "rendered_prompts.jsonl": "7fcb48edc8ed340ea5015817272f4f17f59d7d98f1013dc207f2a9ec8bacb5a9",
}
CONFIG = ModelConfig("groq", MODEL, {
    "temperature": 0.6, "top_p": 0.95, "reasoning_effort": "medium", "seed": 42,
    "max_completion_tokens": 2048, "reasoning_format": "hidden", "response_format": {"type": "text"},
})
CAP, ATTEMPTS, RETRIES = 183_407, 60, 8


def load_plan():
    for name, digest in EXPECTED.items():
        if hashlib.sha256((PROPOSAL / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Approved artifact changed: {name}")
    plan = json.loads((PROPOSAL / "sample_proposal.json").read_text())
    documents = [json.loads(line) for line in (PROPOSAL / "rendered_prompts.jsonl").read_text().splitlines()]
    assert len(plan["pairs"]) == 26 and len(documents) == 52
    assert len({item["trial_id"] for item in documents}) == len(documents)
    targets = pd.read_csv(FROZEN / "targets.csv.gz", usecols=["row_id", "isFraud"]).set_index("row_id")
    labels = {}
    for condition in ("natural", "2%"):
        with np.load(FROZEN / f"neighbors-{condition}-cosine.npz") as source:
            labels[condition] = dict(zip(source["target_ids"], zip(source["ids"][:, :20], source["labels"][:, :20])))
    trials = []
    for index, row in enumerate(documents):
        pair = plan["pairs"][index // 2]
        cond = row["condition"]
        order = (pair["first"], "2%" if pair["first"] == "natural" else "natural")
        assert pair["target_id"] == row["target_id"] and cond == order[index % 2]
        lines = row["prompt"].splitlines()
        assert len(lines) == 26
        assert all(re.fullmatch(r"[A-Z_]+,\d+\.\d\d,[01]", line) for line in lines[2:22])
        assert re.fullmatch(r"Target \(type,amount\): [A-Z_]+,\d+\.\d\d", lines[22])
        ids, expected_labels = labels[cond][row["target_id"]]
        historical = tuple(int(line[-1]) for line in lines[2:22])
        assert row["retrieved_ids"] == ids.tolist() and historical == tuple(expected_labels.tolist())
        assert token_reservation(row["prompt"], 2048) == row["reserved_tokens"]
        trials.append(Trial(
            prompt=row["prompt"], config=CONFIG, trial_id=row["trial_id"], target_id=str(row["target_id"]),
            split="paysim_frozen_enriched", condition=cond, actual_label=int(targets.loc[row["target_id"], "isFraud"]),
            retrieved_ids=tuple(map(str, ids)), genuine_labels=historical, displayed_labels=historical, seed=42,
        ))
    assert sum(row["reserved_tokens"] for row in documents) + RETRIES * max(
        row["reserved_tokens"] for row in documents) == CAP
    return plan, documents, trials


def stored_records(path):
    if not path.is_file():
        return {}
    with closing(sqlite3.connect(path)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='results'").fetchone():
            return {}
        records = (json.loads(raw) for (raw,) in db.execute("SELECT record_json FROM results"))
        return {record["trial_id"]: record for record in records}


class PairedBudget(PilotBudget):
    """Keep the eight retry slots separate from first attempts."""

    def totals(self):
        if not self.path.is_file():
            return 0, 0, None
        with closing(sqlite3.connect(self.path)) as db:
            count, total = db.execute("SELECT count(*), coalesce(sum(tokens),0) FROM quota").fetchone()
            stop = db.execute("SELECT reason FROM pilot_stop LIMIT 1").fetchone()
            return count, total, stop[0] if stop else None

    def start_trial(self, first_attempts):
        self.first_attempts = first_attempts
        self.started = False

    def reserve(self, tokens):
        if self.started and self.totals()[0] - self.first_attempts >= RETRIES:
            return "retry_allowance_exhausted"
        result = super().reserve(tokens)
        if result is None:
            if not self.started:
                self.first_attempts += 1
            self.started = True
        return result



def execute(plan, docs, trials, key):
    results_path = OUT / "results.sqlite3"
    budget = PairedBudget(OUT / "quota.sqlite3", max_requests=ATTEMPTS, max_tokens=CAP)
    backend = GroqBackend(key, budget, free_tier_confirmed=True)
    store = TrialStore(results_path)
    completed = stored_records(results_path)
    wall_start = time.time()
    existing_path = OUT / "execution.json"
    state = json.loads(existing_path.read_text()) if existing_path.exists() else {
        "first_launch_epoch": wall_start, "hashes": EXPECTED, "max_attempts": ATTEMPTS,
        "reserved_token_cap": CAP, "retry_allowance": RETRIES,
    }
    existing_path.write_text(json.dumps({**state, "status": "running"}, indent=2) + "\n")
    reason = "completed schedule"
    try:
        for pair in range(len(plan["pairs"])):
            indexes = [i for i in (pair * 2, pair * 2 + 1) if trials[i].trial_id not in completed]
            if not indexes:
                continue
            used, reserved, stopped = budget.totals()
            if stopped or used + len(indexes) > ATTEMPTS or reserved + sum(
                docs[i]["reserved_tokens"] for i in indexes
            ) > CAP:
                reason = stopped or "insufficient capacity to complete next pair"
                break
            for i in indexes:
                first_attempts = sum(bool(record["attempts"]) for record in completed.values())
                budget.start_trial(first_attempts)
                record, _ = store.run(trials[i], backend)
                completed[record["trial_id"]] = record
                print(record["trial_id"], record["condition"], f"attempts={len(record['attempts'])}",
                      "recorded" if record["error_code"] is None else record["error_code"], flush=True)
                _, _, stopped = budget.totals()
                if stopped or record["error_code"] in {"request_budget_exhausted", "token_budget_exhausted",
                                                       "provider_token_headroom", "quota_clock_error"}:
                    reason = stopped or record["error_code"]
                    break
            if reason != "completed schedule":
                break
    except BaseException:
        reason = "interrupted"
        raise
    finally:
        count, reserved, _ = budget.totals()
        existing_path.write_text(json.dumps({
            **state, "status": reason, "ended_epoch": time.time(), "http_attempts_reserved": count,
            "reserved_tokens": reserved, "recorded_trials": len(completed),
        }, indent=2) + "\n")
    print(reason, f"{len(completed)} of {len(trials)} trial records", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--confirm-free", action="store_true")
    args = parser.parse_args()
    plan, docs, trials = load_plan()
    if args.verify_only:
        print("52 trials and both approved fingerprints verified.")
        return
    if not args.confirm_free:
        parser.error("Confirm Groq Free and current headroom before sending")
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "execution.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for name in EXPECTED:
            shutil.copyfile(PROPOSAL / name, OUT / name)
        execute(plan, docs, trials, load_api_key())


if __name__ == "__main__":
    main()
