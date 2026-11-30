"""Export an explicit allowlist of reviewed research outputs from local runs."""

import gzip
import hashlib
import json
from pathlib import Path
import shutil

import pandas as pd


RUNS = Path("runs")
PUBLIC = Path("publication")
TABLES = {
    "paysim-retrieval": (
        "class_neighborhoods.csv", "type_neighborhoods.csv", "knn_natural.csv",
        "knn_enriched_class_conditional.csv", "knn_by_type.csv", "fraud_proportion_distribution.csv",
        "paired_contrasts.csv", "robustness.csv", "report_metadata.json",
    ),
    "paysim-odds-lift": (
        "validation_selection.csv", "validation_mechanism.csv", "validation_lift_support.csv",
        "frozen_selection.json", "natural_classification.csv", "enriched_neighborhoods.csv",
        "enriched_by_type.csv", "enriched_fraud_share_distribution.csv", "paired_intervals.csv",
        "paired_transitions.csv", "evaluation_runtime.json",
    ),
    "paysim-llm-pairs": ("strata_summary.csv", "usage_by_condition.csv", "explanation_counts.csv"),
}
PUBLIC_PAIR_COLUMNS = [
    "pair", "stratum", "type", "truth", "first", "natural_fraud", "enriched_fraud", "delta_fraud",
    "natural_knn", "enriched_knn", "natural_score", "enriched_score", "delta_score",
    "complete_valid", "identical_prompt", "natural_error", "enriched_error",
    "natural_prediction", "enriched_prediction", "threshold_up", "threshold_down",
    "corrected", "new_error", "natural_knn_agreement", "enriched_knn_agreement",
]


def digest(path, *, compressed_csv=False):
    opener = gzip.open if compressed_csv else Path.open
    with opener(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main():
    for run, names in TABLES.items():
        kind = run.removeprefix("paysim-")
        directory = PUBLIC / kind
        directory.mkdir(parents=True, exist_ok=True)
        for name in names:
            shutil.copyfile(RUNS / run / name, directory / name)
        figures = directory / "figures"
        figures.mkdir(exist_ok=True)
        for figure in sorted((RUNS / run / "figures").glob("*.png")):
            shutil.copyfile(figure, figures / figure.name)

    retrieval = RUNS / "paysim-retrieval"
    llm = RUNS / "paysim-llm-pairs"
    metadata = json.loads((retrieval / "run_metadata.json").read_text())
    metadata.pop("validation_ids")
    write_json(PUBLIC / "retrieval" / "run_summary.json", metadata)
    shutil.copyfile(RUNS / "paysim-audit-v2.json", PUBLIC / "dataset_audit.json")
    pairs = pd.read_csv(llm / "paired_results.csv", usecols=PUBLIC_PAIR_COLUMNS)
    pairs[PUBLIC_PAIR_COLUMNS].to_csv(PUBLIC / "llm-pairs" / "paired_scores.csv", index=False)

    plan = json.loads((llm / "sample_proposal.json").read_text())
    runtime = json.loads((llm / "execution.json").read_text())
    write_json(PUBLIC / "reproduction_manifest.json", {
        "retrieval_config": "configs/paysim_retrieval.json",
        "odds_lift_config": "configs/paysim_odds_lift.json",
        "private_artifact_sha256": {
            **{name: digest(retrieval / name, compressed_csv=True)
               for name in ("targets.csv.gz", "reference_samples.csv.gz")},
            **runtime["hashes"],
        },
        "digest_scope": "CSV files are hashed after decompression; JSON and JSONL are hashed as bytes.",
        "llm_run": {
            "sampling_seed": plan["seed"],
            "bootstrap_seed": 47,
            "bootstrap_replicates": 5000,
            "eligibility_counts": plan["eligible_cells"],
            "model": "openai/gpt-oss-20b",
            "temperature": 0.6, "top_p": 0.95, "seed": 42, "reasoning_effort": "medium",
            "reasoning_format": "hidden", "response_format": "text",
            "completion_cap": 2048, "fraud_threshold": 4,
            "max_http_attempts": runtime["max_attempts"], "max_retries": runtime["retry_allowance"],
            "reservation_limit": runtime["reserved_token_cap"],
            "reserved_tokens_used": runtime["reserved_tokens"], "http_attempts": runtime["http_attempts_reserved"],
            "elapsed_seconds": runtime["ended_epoch"] - runtime["first_launch_epoch"],
            "run_status": runtime["status"],
        },
    })


if __name__ == "__main__":
    main()
