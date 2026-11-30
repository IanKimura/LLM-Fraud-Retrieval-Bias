"""Copy explicitly authorized aggregate tables and figures from completed local runs."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path("runs")
STAGES = {
    "phase-1": ("paysim-class-conditional-feasibility", (
        "split_audit.json", "distribution_overlap.csv", "density_bins.csv", "search_probe.csv",
        "class_conditional_amount_density.png", "class_conditional_amount_density.svg")),
    "phase-2": ("paysim-class-conditional", (
        "protocol.json", "seal.json", "frozen_models.json", "reference_counts.csv",
        "validation_grid.csv", "validation_operating_points.csv", "validation_support.json",
        "validation_runtime.json", "score_receipt.json", "holdout_summary.json",
        "holdout_operating_points.csv", "holdout_ranking_calibration.csv", "paired_intervals.csv",
        "prior_calibration_ablation.csv", "stability.csv", "likelihood_curves.csv", "reliability_bins.csv",
        *(f"figures/{stem}.{ext}" for stem in (
            "01_precision_recall", "02_low_fpr_roc", "03_operating_points", "04_score_distributions",
            "05_transaction_type", "06_reference_population", "07_calibration", "08_likelihood_ratio")
          for ext in ("png", "svg")))),
    "phase-3": ("paysim-phase3-developer/final-report-200", (
        "performance.csv", "paired_summary.csv", "technical.json",
        *(f"{stem}.{ext}" for stem in ("classification", "paired_classification_changes",
                                        "primary_paired_effects", "primary_risk_transitions")
          for ext in ("png", "svg")))),
}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify public files only; no private inputs")
    args = parser.parse_args()
    out = Path("publication")
    manifest = out / "phases_manifest.json"
    if args.check:
        saved = json.loads(manifest.read_text())
        allowed = {f"{stage}/{name}" for stage, (_, files) in STAGES.items() for name in files}
        if set(saved["files"]) != allowed:
            raise SystemExit("Publication allowlist mismatch")
        for relative, expected in saved["files"].items():
            if sha256(out / relative) != expected:
                raise SystemExit(f"Publication checksum mismatch: {relative}")
        print(f"Verified {len(allowed)} publication artifacts")
        return
    hashes = {}
    for stage, (source, files) in STAGES.items():
        for name in files:
            target = out / stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / source / name, target)
            hashes[f"{stage}/{name}"] = sha256(target)
    manifest.write_text(json.dumps({
        "source": "Completed PaySim runs E-020–E-023 and E-032",
        "phase_3": {"configs": "ABCDE", "targets": 200, "model": "openai/gpt-oss-20b",
                    "seed": 42, "temperature": 0.6, "top_p": 0.95, "reasoning_effort": "medium",
                    "completion_cap": 2048, "classification_threshold": 4, "bootstrap_seed": 53,
                    "bootstrap_replicates": 5000},
        "files": hashes,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
