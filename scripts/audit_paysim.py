"""Stream the PaySim CSV and report aggregate schema and leakage diagnostics."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import zipfile

import numpy as np
import pandas as pd


BALANCES = ["oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]


def audit(path):
    census, checks, amounts = Counter(), Counter(), Counter()
    missing = Counter()
    extrema = [float("inf"), float("-inf")]
    with zipfile.ZipFile(path) as archive:
        member, = (name for name in archive.namelist() if name.endswith(".csv"))
        with archive.open(member) as source:
            for frame in pd.read_csv(source, chunksize=200_000):
                missing.update(frame.isna().sum().to_dict())
                step = frame.step
                extrema = [min(extrema[0], int(step.min())), max(extrema[1], int(step.max()))]
                split = np.select([step <= 500, step <= 600], ["reference", "validation"],
                                  default="evaluation")
                for key, count in frame.assign(split=split).groupby(["split", "type", "isFraud"]).size().items():
                    census["/".join(map(str, key))] += int(count)
                development = frame[step <= 600]
                for label, rows in development.groupby("isFraud"):
                    checks[f"{label}/rows"] += len(rows)
                    checks[f"{label}/flagged"] += int(rows.isFlaggedFraud.sum())
                    checks[f"{label}/amount_zero"] += int((rows.amount == 0).sum())
                    checks[f"{label}/all_balances_unchanged"] += int((
                        (rows.oldbalanceOrg == rows.newbalanceOrig)
                        & (rows.oldbalanceDest == rows.newbalanceDest)
                    ).sum())
                    checks[f"{label}/amount_matches_old_origin"] += int(
                        (rows.amount == rows.oldbalanceOrg).sum())
                    bins = pd.cut(rows.amount, [-np.inf, 100, 1_000, 10_000, 100_000, 1_000_000, np.inf])
                    for interval, count in bins.value_counts(sort=False).items():
                        amounts[f"{label}/{interval}"] += int(count)
    with path.open("rb") as archive_bytes:
        checksum = hashlib.file_digest(archive_bytes, "sha256").hexdigest()
    return {
        "member": member, "archive_sha256": checksum, "step_range": extrema,
        "schema": list(missing), "missing": dict(missing), "counts": dict(census),
        "development_leakage_checks": dict(checks), "development_amount_bins": dict(amounts),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.archive), indent=2, sort_keys=True))
