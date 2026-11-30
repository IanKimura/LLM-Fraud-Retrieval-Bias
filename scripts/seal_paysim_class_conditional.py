"""Seal residual PaySim rows from features and endpoint IDs only."""

import hashlib
import json
from pathlib import Path
import zipfile

import pandas as pd


ROOT = Path("runs/paysim-class-conditional")
DATA = Path("data/paysim-v2.zip")
FIELDS = ["step", "type", "amount", "nameOrig", "nameDest"]
OLD = Path("runs/paysim-retrieval/targets.csv.gz")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    seal = ROOT / "seal.json"
    if seal.exists():
        raise SystemExit("The holdout is already sealed")
    archive_hash = json.loads(Path("configs/paysim_retrieval.json").read_text())["archive_sha256"]
    if digest(DATA) != archive_hash:
        raise ValueError("Unexpected PaySim archive")
    previously = pd.read_csv(OLD, usecols=["row_id", "nameOrig", "nameDest"])
    endpoints = set(previously.nameOrig).union(previously.nameDest)
    before, later, keep = 0, False, []
    with zipfile.ZipFile(DATA) as zip_file, zip_file.open(zip_file.namelist()[0]) as source:
        for chunk in pd.read_csv(source, usecols=FIELDS, chunksize=250_000):
            development = chunk.step.le(600)
            assert not ((~development).cummax() & development).any()
            assert not (later and development.any())
            later = later or not development.all()
            before += int(development.sum())
            candidates = chunk.loc[~development & ~chunk.index.isin(previously.row_id)]
            candidates = candidates.loc[~candidates.nameOrig.isin(endpoints) & ~candidates.nameDest.isin(endpoints)]
            keep.append(candidates)
    locked = pd.concat(keep)
    assert len(locked) == 98_245 and locked.index.is_unique and locked.step.between(601, 743).all()
    path = ROOT / "sealed_features.csv.gz"
    locked.rename_axis("row_id").to_csv(path, compression={"method":"gzip","mtime":0})
    config = Path("configs/paysim_class_conditional.json")
    (ROOT / "protocol.json").write_bytes(config.read_bytes())
    seal.write_text(json.dumps({
        "rows": len(locked), "development_prefix_rows": before, "archive_sha256": archive_hash,
        "sealed_features_sha256": digest(path), "protocol_sha256": digest(config),
        "excluded_prior_panels_sha256": digest(OLD),
    }, indent=2) + "\n")
    print(seal.read_text())


if __name__ == "__main__":
    main()
