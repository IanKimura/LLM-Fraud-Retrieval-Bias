"""Run approved local PaySim retrieval and save the frozen samples and neighborhoods."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
from time import perf_counter
import zipfile

import numpy as np
import pandas as pd


COLUMNS = ["step", "type", "amount", "nameOrig", "nameDest", "isFraud"]
EVENT = COLUMNS[:-1]
NATURAL = "natural"
COSINE = "cosine"
DISTANCE = "amount_distance"


def load_events(path, checksum):
    with path.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != checksum:
            raise ValueError("PaySim archive does not match the approved checksum")
    with zipfile.ZipFile(path) as archive:
        member, = archive.namelist()
        with archive.open(member) as file:
            events = pd.read_csv(file, usecols=COLUMNS, dtype={
                "step": "int16", "type": "category", "amount": "float64", "isFraud": "int8",
            })
    # Labels are excluded from the event identity. Fail closed if duplicate labels disagree.
    duplicate = events.duplicated(EVENT, keep=False)
    repeated = events.loc[duplicate]
    if repeated.duplicated(EVENT + ["isFraud"]).sum() != repeated.duplicated(EVENT).sum():
        raise ValueError("Identical source events have conflicting labels")
    unique = events.drop_duplicates(EVENT)
    return unique, int(len(events) - len(unique))


def freeze(events, config):
    ref = events[events.step <= config["reference_end"]]
    val = events[events.step.between(config["reference_end"] + 1, config["validation_end"])]
    pool = events[events.step > config["validation_end"]]
    rng = np.random.default_rng(config["reference_seed"])
    orders = {label: rng.permutation(ref.index[ref.isFraud.eq(label)]) for label in (0, 1)}
    references = {}
    for name, prevalence in config["prevalences"].items():
        count = config["reference_size"]
        positives = round(count * (ref.isFraud.mean() if prevalence is None else prevalence))
        ids = np.sort(np.concatenate((orders[1][:positives], orders[0][:count - positives])))
        if len(ids) != count:
            raise ValueError(f"Insufficient unique records for reference condition {name}")
        references[name] = ref.loc[ids].copy()

    rng = np.random.default_rng(config["target_seed"])
    natural_ids = rng.choice(pool.index, size=config["natural_targets"], replace=False)
    others = pool.drop(natural_ids)
    enriched_ids = [
        rng.choice(index, size=min(len(index), config["enriched_per_class"]), replace=False)
        for label in (0, 1)
        for index in [others.index[others.isFraud.eq(label)]]
    ]
    targets = pd.concat([
        pool.loc[np.sort(natural_ids)].assign(panel="natural"),
        others.loc[np.sort(np.concatenate(enriched_ids))].assign(panel="enriched"),
    ])
    validation = val.groupby("isFraud").sample(n=6, random_state=config["target_seed"])
    log_amount = np.log1p(ref.amount.to_numpy())
    types = sorted(ref.type.unique())
    return references, targets, validation, (types, float(log_amount.mean()), float(log_amount.std()))


def inputs(ref, targets, preprocess):
    types, center, scale = preprocess
    lookup = {name: index for index, name in enumerate(types)}
    accounts, _ = pd.factorize(pd.concat([ref.nameOrig, ref.nameDest, targets.nameOrig, targets.nameDest]))
    n, m = len(ref), len(targets)
    ref_accounts = np.column_stack((accounts[:n], accounts[n:2*n]))
    target_accounts = np.column_stack((accounts[2*n:2*n+m], accounts[2*n+m:]))

    def encode(rows):
        codes = rows.type.map(lookup).to_numpy(dtype=np.int64)
        amount = np.log1p(rows.amount.to_numpy()).astype(np.float64)
        vectors = np.column_stack((np.eye(len(types), dtype=np.float32)[codes],
                                   ((amount - center) / scale).astype(np.float32)))
        vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
        return codes, amount, vectors

    return encode(ref), encode(targets), ref_accounts, target_accounts


def top_k(scores, k):
    """Input columns are in source-row order. Stable source IDs break boundary ties."""
    valid = int(np.isfinite(scores).sum())
    n = min(k, valid)
    if n == 0:
        return np.array([], dtype=np.int64)
    cutoff = np.partition(scores, len(scores) - n)[-n]
    above = np.flatnonzero(scores > cutoff)
    tied = np.flatnonzero(scores == cutoff)[:n - len(above)]
    selected = np.concatenate((above, tied))
    return selected[np.lexsort((selected, -scores[selected]))]


def retrieve(ref, targets, preprocess, method, k, block, verify=False):
    r, q, r_accounts, q_accounts = inputs(ref, targets, preprocess)
    ref_ids = ref.index.to_numpy()
    ref_label = ref.isFraud.to_numpy()
    positions = np.full((len(targets), k), -1, dtype=np.int64)
    values = np.full((len(targets), k), np.nan)
    cut_ties = np.zeros(len(targets), dtype=np.int32)
    exclusions = np.zeros(len(targets), dtype=np.int32)
    for start in range(0, len(targets), block):
        end = min(start + block, len(targets))
        if method == COSINE:
            batch = q[2][start:end] @ r[2].T
        else:
            batch = -np.abs(q[1][start:end, None] - r[1])
        for offset, scores in enumerate(batch, start):
            a, b = q_accounts[offset]
            denied = ((r_accounts[:, 0] == a) | (r_accounts[:, 0] == b)
                      | (r_accounts[:, 1] == a) | (r_accounts[:, 1] == b)
                      | (ref_ids == targets.index[offset]))
            exclusions[offset] = denied.sum()
            if method == DISTANCE:
                denied |= r[0] != q[0][offset]
            if verify:
                # Independent scalar eligibility and full stable ranking, without partition.
                target_ids = {targets.nameOrig.iloc[offset], targets.nameDest.iloc[offset]}
                allowed = np.fromiter((
                    rid != targets.index[offset] and not target_ids.intersection((sender, recipient))
                    and (method == COSINE or kind == targets.type.iloc[offset])
                    for rid, sender, recipient, kind in zip(ref_ids, ref.nameOrig, ref.nameDest, ref.type)
                ), dtype=bool, count=len(ref))
                assert np.array_equal(~denied, allowed)
                expected_scores = (np.sum(q[2][offset].astype("float64") * r[2], axis=1)
                                   if method == COSINE else -np.abs(q[1][offset] - r[1]))
                np.testing.assert_allclose(scores, expected_scores, atol=2e-7, rtol=1e-7)
                candidates = np.flatnonzero(allowed)
                order = np.argsort(-scores[candidates], kind="stable")
                expected = candidates[order[:k]]
            scores[denied] = -np.inf
            chosen = top_k(scores, k)
            if verify:
                np.testing.assert_array_equal(chosen, expected)
            positions[offset, :len(chosen)] = chosen
            values[offset, :len(chosen)] = scores[chosen] * (1 if method == COSINE else -1)
            if len(chosen) == k:
                cutoff = scores[chosen[-1]]
                cut_ties[offset] = np.count_nonzero(scores == cutoff) - np.count_nonzero(scores[chosen] == cutoff)
    valid = positions >= 0
    return {
        "ids": np.where(valid, ref_ids[positions], -1),
        "labels": np.where(valid, ref_label[positions], -1),
        "values": values,
        "same_type": valid & (r[0][positions] == q[0][:, None]),
        "extra_ties_at_50": cut_ties,
        "excluded_accounts": exclusions,
    }


def summarize_targets(targets, output, condition, method, sizes):
    frames = []
    truth = targets.isFraud.to_numpy()
    for k in sizes:
        labels = output["labels"][:, :k]
        scores = output["values"][:, :k]
        valid = (labels >= 0).all(axis=1)
        fraud = (labels == 1).sum(axis=1)
        p = fraud / k
        majority = np.sign(2 * fraud - k)
        correct = majority == (2 * truth - 1)
        wrong = majority == (1 - 2 * truth)
        decision = majority > 0
        weighted = np.full(len(targets), np.nan)
        if method == COSINE:
            weight = np.maximum(scores, 0)
            signed = (weight * (2 * labels - 1)).sum(axis=1)
            weighted = np.where(weight.sum(axis=1) > 0, signed > 0, decision).astype(float)
        frames.append(pd.DataFrame({
            "target_id": targets.index, "panel": targets.panel.to_numpy(), "type": targets.type.to_numpy(),
            "label": truth, "reference": condition, "method": method, "k": k, "valid": valid,
            "fraud_count": np.where(valid, fraud, np.nan), "fraud_share": np.where(valid, p, np.nan),
            "homogeneity": np.where(valid, np.maximum(p, 1 - p), np.nan),
            "homogeneous": np.where(valid, (fraud == 0) | (fraud == k), np.nan),
            "mixed": np.where(valid, (fraud > 0) & (fraud < k), np.nan),
            "tied": np.where(valid, majority == 0, np.nan),
            "strict_agreement": np.where(valid, correct, np.nan),
            "strict_misleading": np.where(valid, wrong, np.nan),
            "pred_unweighted": np.where(valid, decision, np.nan),
            "pred_weighted": np.where(valid, weighted, np.nan),
            "mean_neighbor_value": scores.mean(axis=1), "kth_neighbor_value": scores[:, -1],
            "same_type_share": np.where(valid, output["same_type"][:, :k].mean(axis=1), np.nan),
            "extra_ties_at_50": output["extra_ties_at_50"],
            "excluded_account_rows": output["excluded_accounts"],
        }))
    return frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=Path("data/paysim-v2.zip"))
    parser.add_argument("--config", type=Path, default=Path("configs/paysim_retrieval.json"))
    parser.add_argument("--output", type=Path, default=Path("runs/paysim-retrieval"))
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    start = perf_counter()
    events, removed = load_events(args.archive, config["archive_sha256"])
    references, targets, validation, preprocess = freeze(events, config)
    ref_window = events[events.step <= config["reference_end"]]
    audit = {
        "unique_rows": len(events), "duplicate_events_removed": removed,
        "eligible_reference_fraud_rate": ref_window.isFraud.mean(),
        "preprocessing": dict(zip(("types", "log_amount_mean", "log_amount_scale"), preprocess)),
        "software": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__},
        "validation_ids": validation.index.tolist(),
        "reference_counts": {name: {
            "total": len(ref), "fraud": int(ref.isFraud.sum()),
            "legitimate": len(ref) - int(ref.isFraud.sum()), "fraud_prevalence": ref.isFraud.mean(),
        } for name, ref in references.items()},
        "target_counts": targets.groupby(["panel", "isFraud"], observed=True).size().unstack().to_dict("index"),
        "repeated_endpoint_targets": int((
            targets.nameOrig.isin(pd.concat([targets.nameOrig, targets.nameDest]).value_counts().loc[lambda s: s > 1].index)
            | targets.nameDest.isin(pd.concat([targets.nameOrig, targets.nameDest]).value_counts().loc[lambda s: s > 1].index)
        ).sum()),
    }
    del events, ref_window
    audit["prepare_seconds"] = perf_counter() - start
    validation_start = perf_counter()
    for method in (COSINE, DISTANCE):
        retrieve(references[NATURAL], validation, preprocess, method, max(config["k"]), 4, verify=True)
    # Stress the deterministic partial-selection boundary separately.
    np.testing.assert_array_equal(top_k(np.array([0, 1, 1, -np.inf, 1]), 2), [1, 2])
    np.testing.assert_array_equal(top_k(np.array([-np.inf, 1]), 2), [1])
    audit["brute_force_seconds"] = perf_counter() - validation_start
    print(f"Brute-force verification passed on {len(validation)} validation rows for both methods.", flush=True)

    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "config.json").write_text(args.config.read_text())
    targets.rename_axis("row_id").to_csv(args.output / "targets.csv.gz")
    pd.concat([ref[["isFraud"]].assign(reference=name) for name, ref in references.items()]).rename_axis(
        "row_id").to_csv(args.output / "reference_samples.csv.gz")
    frames = []
    audit["retrieval_seconds"] = {}
    for name, ref in references.items():
        for method in (COSINE, DISTANCE):
            clock = perf_counter()
            result = retrieve(ref, targets, preprocess, method, max(config["k"]), config["block_size"])
            frames.extend(summarize_targets(targets, result, name, method, config["k"]))
            np.savez_compressed(args.output / f"neighbors-{name}-{method}.npz",
                                target_ids=targets.index.to_numpy(), **result)
            audit["retrieval_seconds"][f"{name}/{method}"] = perf_counter() - clock
            print(f"{name} {method}: {audit['retrieval_seconds'][f'{name}/{method}']:.2f}s", flush=True)
    pd.concat(frames, ignore_index=True).to_csv(args.output / "target_metrics.csv.gz", index=False)
    audit["total_seconds"] = perf_counter() - start
    (args.output / "run_metadata.json").write_text(json.dumps(audit, indent=2) + "\n")


if __name__ == "__main__":
    main()
