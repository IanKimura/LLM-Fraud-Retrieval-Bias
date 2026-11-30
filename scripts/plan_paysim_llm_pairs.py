"""Prepare a local-only, deterministic proposal for the PaySim paired LLM study."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from fraud_harness.groq import token_reservation
from scripts.run_paysim_retrieval import load_events


ROOT = Path("runs/paysim-retrieval")
OUT = Path("runs/paysim-llm-pair-proposal")
CONDITIONS = ("natural", "2%")
TYPES = ("CASH_OUT", "TRANSFER")
SEED = 46
CAP = 2048


def transaction(row):
    return f"{row.type},{row.amount:.2f}"


def render(target, history):
    examples = "\n".join(f"{transaction(row)},{row.isFraud}" for row in history.itertuples())
    return (
        "Assess the simulated mobile-money target using the labeled history. "
        "Fraud labels: 0 legitimate, 1 fraud. Amounts are in local currency.\n"
        "History (type,amount,fraud):\n"
        f"{examples}\nTarget (type,amount): {transaction(target)}\n"
        "Return exactly two lines. Higher scores mean higher fraud risk.\n"
        "Score: <integer 1–5>\nExplanation: <one brief sentence>"
    )


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    targets = pd.read_csv(ROOT / "targets.csv.gz").set_index("row_id")
    metrics = pd.read_csv(ROOT / "target_metrics.csv.gz")
    source = metrics[metrics.method.eq("cosine") & metrics.k.eq(20)
                     & metrics.reference.isin(CONDITIONS) & metrics.panel.eq("enriched")]
    counts = source.pivot(index="target_id", columns="reference", values="fraud_count").astype(int)
    n, e = (counts[condition] for condition in CONDITIONS)
    y = targets.loc[counts.index, "isFraud"]
    delta = e - n
    strict_legitimate = n.lt(10) & e.lt(10)
    strata = {
        "fraud_knn_corrected": (y.eq(1) & n.lt(10) & e.gt(10), 2),
        "fraud_more_evidence_same_vote": (y.eq(1) & strict_legitimate & delta.ge(2), 5),
        "fraud_little_change_same_vote": (y.eq(1) & strict_legitimate & delta.abs().le(1), 2),
        "legitimate_more_evidence_same_vote": (y.eq(0) & strict_legitimate & delta.ge(2), 2),
        "legitimate_no_change_same_vote": (y.eq(0) & strict_legitimate & delta.eq(0), 2),
    }

    rng = np.random.default_rng(SEED)
    chosen, eligible = [], []
    for stratum, (mask, cell_size) in strata.items():
        for kind in TYPES:
            ids = np.sort(counts.index[mask & targets.loc[counts.index, "type"].eq(kind)].to_numpy())
            eligible.append(dict(stratum=stratum, type=kind, eligible=len(ids), selected=cell_size))
            for ident in rng.choice(ids, cell_size, replace=False):
                chosen.append(dict(target_id=int(ident), stratum=stratum, type=kind,
                                   first=CONDITIONS[int(rng.integers(2))],
                                   natural_fraud=int(n.loc[ident]), enriched_fraud=int(e.loc[ident])))

    # Counterbalance condition order within each stratum as closely as possible.
    for name in strata:
        group = [row for row in chosen if row["stratum"] == name]
        for index, row in enumerate(rng.permutation(group)):
            row["first"] = CONDITIONS[index % 2]
    chosen = list(rng.permutation(chosen))

    neighbors = {}
    for condition in CONDITIONS:
        with np.load(ROOT / f"neighbors-{condition}-cosine.npz") as array:
            neighbors[condition] = dict(zip(array["target_ids"], array["ids"][:, :20]))
    row_ids = sorted({int(rid) for pick in chosen for condition in CONDITIONS
                      for rid in neighbors[condition][pick["target_id"]]})
    sha = json.loads((ROOT / "config.json").read_text())["archive_sha256"]
    events, _ = load_events(Path("data/paysim-v2.zip"), sha)
    history = events.loc[row_ids, ["type", "amount", "isFraud"]]
    del events

    trials = []
    for pair, pick in enumerate(chosen, 1):
        first = pick["first"]
        sequence = (first, CONDITIONS[1 - CONDITIONS.index(first)])
        for number, condition in enumerate(sequence, 1):
            target_id = pick["target_id"]
            ids = neighbors[condition][target_id]
            assert len(set(ids)) == 20 and target_id not in ids
            examples = history.loc[ids]
            expected = pick["natural_fraud" if condition == "natural" else "enriched_fraud"]
            assert int(examples.isFraud.sum()) == expected
            prompt = render(targets.loc[target_id, ["type", "amount"]], examples)
            trials.append(dict(trial_id=f"pair-{pair:02d}-{number}", target_id=target_id, condition=condition,
                               retrieved_ids=ids.tolist(), prompt=prompt,
                               bytes=len(prompt.encode()), reserved_tokens=token_reservation(prompt, CAP)))
        pick["pair"] = pair

    retries = 8
    reserved = sum(trial["reserved_tokens"] for trial in trials)
    largest = max(trial["reserved_tokens"] for trial in trials)
    (OUT / "sample_proposal.json").write_text(json.dumps({
        "status": "proposed, no live inference performed", "seed": SEED, "pairs": chosen,
        "eligible_cells": eligible, "n_trials": len(trials), "max_retry_attempts": retries,
        "base_reservation": reserved, "max_retry_reservation": retries*largest,
        "total_reservation": reserved+retries*largest, "largest_reservation": largest,
    }, indent=2) + "\n")
    (OUT / "rendered_prompts.jsonl").write_text("".join(json.dumps(trial)+"\n" for trial in trials))
    print(json.dumps({"pairs": len(chosen), "trials": len(trials), "base": reserved, "total": reserved+retries*largest,
                      "min_bytes": min(t["bytes"] for t in trials), "max_bytes": max(t["bytes"] for t in trials),
                      "eligible": eligible}, indent=2))


if __name__ == "__main__":
    main()
