"""Validate, freeze and evaluate the approved local odds-lift reranker."""

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from scripts.run_paysim_retrieval import inputs, load_events, top_k


def odds_lift(fraud, n, prior_fraud, prior_n, strength):
    if n == 0 or not 0 < prior_fraud < prior_n or fraud * prior_n <= prior_fraud * n:
        return 0.0
    prior = prior_fraud / prior_n
    local = (fraud + strength * prior) / (n + strength)
    return math.log(local / (1 - local)) - math.log(prior / (1 - prior))


def local_window(order, ordered_amounts, target_amount, denied, cap, radius):
    # At most cap eligible rows are needed on either side. Include all exact
    # amount ties at the slice boundaries before ranking by distance and row ID.
    i = np.searchsorted(ordered_amounts, target_amount)
    reach = cap + len(denied)
    lo, hi = max(0, i-reach), min(len(order), i+reach)
    if lo:
        lo = np.searchsorted(ordered_amounts, ordered_amounts[lo], side="left")
    if hi < len(order):
        hi = np.searchsorted(ordered_amounts, ordered_amounts[hi-1], side="right")
    candidates = order[lo:hi]
    distances = np.abs(ordered_amounts[lo:hi] - target_amount)
    keep = (distances <= radius) & ~np.isin(candidates, denied)
    ids, distances = candidates[keep], distances[keep]
    return ids[np.lexsort((ids, distances))[:cap]]


def rerank(base, union, scores, labels, boost, scale_floor):
    if boost == 0:
        return base
    boundary = float(scores[base[-1]])
    scale = max(1 - boundary, scale_floor)
    adjusted = (scores[union].astype("float64") - boundary) / scale + boost * labels[union]
    return union[np.lexsort((union, -adjusted))[:len(base)]]


def select_lambda(frame, allowance):
    baseline = frame[frame["lambda"].eq(0)].iloc[0]
    # All settings use the same negatives, so apply the constraint in counts.
    maximum_fp = int(baseline.fp) + math.floor(allowance * baseline.negatives)
    eligible = frame[frame.fp.le(maximum_fp)]
    best = eligible.sort_values(["tp", "fp", "lambda"], ascending=[False, True, True]).iloc[0]
    return float(best["lambda"]), maximum_fp


def prepare(ref, target_features, preprocess):
    r, q, ra, qa = inputs(ref, target_features, preprocess)
    yes = ref.isFraud.to_numpy()
    types = np.unique(r[0])
    amount_orders = {}
    historical_counts = {}
    for type_code in types:
        idx = np.flatnonzero(r[0] == type_code)
        idx = idx[np.lexsort((idx, r[1][idx]))]
        amount_orders[type_code] = (idx, r[1][idx])
        historical_counts[type_code] = (len(idx), int(yes[idx].sum()))
    accounts = defaultdict(list)
    for row, (a, b) in enumerate(ra):
        accounts[a].append(row)
        if b != a:
            accounts[b].append(row)
    return r, q, qa, yes, amount_orders, historical_counts, accounts


def run_windows(ref, target_features, preprocess, config, settings=None, saved_baseline=None):
    """Retrieval only receives target features and endpoint IDs."""
    clock = perf_counter()
    r, q, qa, labels, orders, counts, accounts = prepare(ref, target_features, preprocess)
    k = config["k"]
    started = perf_counter()
    timing = dict(prepare=started-clock, cosine=0., baseline_selection=0., window=0., rerank=0.)
    methods = ("constant", "adaptive")
    grid = np.array(config["lambda_grid"])
    n = len(target_features)
    selection = settings is None
    vote_counts = np.empty((2, n, len(grid) if selection else 1), dtype=np.int8)
    diagnostics = np.empty((n, 5))
    chosen = {m: [] for m in methods} if not selection else {}
    ordinary = []
    for first in range(0, n, config["block_size"]):
        clock = perf_counter()
        batch = q[2][first:first + config["block_size"]] @ r[2].T
        timing["cosine"] += perf_counter() - clock
        for i, scores in enumerate(batch, first):
            clock = perf_counter()
            a, b = qa[i]
            excluded = np.array(sorted(set(accounts.get(a, ())).union(accounts.get(b, ()))), dtype=np.int64)
            scores[excluded] = -np.inf
            base = top_k(scores, k)
            if len(base) != k:
                raise ValueError("Insufficient eligible ordinary neighbors")
            if saved_baseline is not None:
                np.testing.assert_array_equal(ref.index.to_numpy()[base], saved_baseline[i])
            timing["baseline_selection"] += perf_counter() - clock
            clock = perf_counter()
            kind = q[0][i]
            if kind in orders:
                blocked = excluded[r[0][excluded] == kind]
                prior_n, prior_fraud = counts[kind]
                prior_n -= len(blocked)
                prior_fraud -= int(labels[blocked].sum())
                window = local_window(*orders[kind], q[1][i], blocked,
                                      config["window_size"], config["max_log_amount_distance"])
            else:
                window = np.array([], dtype=np.int64)
                prior_n = prior_fraud = 0
            f = int(labels[window].sum())
            supported = len(window) >= config["minimum_window_support"] and 0 < prior_fraud < prior_n
            lift = odds_lift(f, len(window), prior_fraud, prior_n, config["prior_strength"]) if supported else 0.
            diagnostics[i] = (len(window), f, prior_n, prior_fraud, lift)
            union = np.union1d(base, window) if supported and (f or not selection) else base
            timing["window"] += perf_counter() - clock
            clock = perf_counter()
            for j, method in enumerate(methods):
                factor = float(supported) if method == "constant" else lift
                strengths = grid if selection else [settings[method]]
                if selection and (factor == 0 or f == 0):
                    # B already contains all selectable frauds when W has no fraud.
                    # Boosting those existing frauds leaves the class count unchanged.
                    vote_counts[j, i, :] = labels[base].sum()
                    continue
                for v, strength in enumerate(strengths):
                    picked = rerank(base, union, scores, labels, strength * factor,
                                   config["cosine_scale_floor"])
                    vote_counts[j, i, v] = labels[picked].sum()
                    if not selection:
                        chosen[method].append(picked)
            if not selection:
                ordinary.append(base)
            timing["rerank"] += perf_counter() - clock
        if selection and first // config["block_size"] % 300 == 0:
            print(f"validation retrieval {min(first + len(batch), n):,}/{n:,}", flush=True)
    return vote_counts, diagnostics, timing, chosen, ordinary


def validation_table(results, truth, config):
    positives = int(truth.sum())
    negatives = len(truth) - positives
    rows = []
    for j, method in enumerate(("constant", "adaptive")):
        for index, strength in enumerate(config["lambda_grid"]):
            pred = results[j, :, index] > config["k"] // 2
            tp = int((pred & truth).sum())
            fp = int((pred & ~truth).sum())
            rows.append({"method": method, "lambda": strength, "tp": tp, "fp": fp,
                         "positives": positives, "negatives": negatives,
                         "recall": tp / positives, "fpr": fp / negatives})
    table = pd.DataFrame(rows)
    choices = {}
    for method in ("constant", "adaptive"):
        mask = table.method.eq(method)
        strength, fp_limit = select_lambda(table[mask], config["fpr_allowance"])
        table.loc[mask, "fp_limit"] = fp_limit
        table.loc[mask, "admissible"] = table.loc[mask, "fp"].le(fp_limit)
        table.loc[mask, "selected"] = table.loc[mask, "lambda"].eq(strength)
        choices[method] = strength
    return table, choices


def evaluation_rows(ref, targets, others):
    results = []
    baseline = others["natural cosine"][0]
    for name, (neighbor_ids, labels, cosine) in others.items():
        positions = ref.index.get_indexer(neighbor_ids.ravel())
        if (positions < 0).any():
            raise ValueError(f"Missing saved neighbors in {name}")
        amounts = np.log1p(ref.amount.to_numpy()[positions]).reshape(neighbor_ids.shape)
        distance = np.abs(amounts - np.log1p(targets.amount.to_numpy())[:, None])
        overlap = np.fromiter((len(set(a) & set(b)) for a, b in zip(neighbor_ids, baseline)), dtype=int)
        frauds = labels.sum(axis=1)
        majority = np.sign(2 * frauds - labels.shape[1])
        truth = targets.isFraud.to_numpy()
        results.append(pd.DataFrame({
            "target_id": targets.index, "panel": targets.panel.to_numpy(), "type": targets.type.to_numpy(),
            "label": truth, "method": name, "fraud_count": frauds, "fraud_share": labels.mean(axis=1),
            "strict_misleading": majority == (1 - 2 * truth), "tie": majority == 0,
            "prediction": majority > 0, "overlap": overlap, "mean_cosine": cosine.mean(axis=1),
            "min_cosine": cosine.min(axis=1), "mean_log_distance": distance.mean(axis=1),
            "max_log_distance": distance.max(axis=1),
        }))
    return pd.concat(results, ignore_index=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["validate", "evaluate"])
    parser.add_argument("--out", type=Path, default=Path("runs/paysim-odds-lift"))
    args = parser.parse_args()
    start = perf_counter()
    baseline = Path("runs/paysim-retrieval")
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    if args.phase == "validate":
        config_text = Path("configs/paysim_odds_lift.json").read_text()
        (out / "config.json").write_text(config_text)
    config = json.loads((out / "config.json").read_text())
    metadata = json.loads((baseline / "run_metadata.json").read_text())["preprocessing"]
    preprocess = (metadata["types"], metadata["log_amount_mean"], metadata["log_amount_scale"])
    old_config = json.loads((baseline / "config.json").read_text())
    events, _ = load_events(Path("data/paysim-v2.zip"), old_config["archive_sha256"])
    references = pd.read_csv(baseline / "reference_samples.csv.gz")
    ref = events.loc[references.loc[references.reference.eq("natural"), "row_id"]]
    k = config["k"]
    if args.phase == "validate":
        validation = events.loc[events.step.between(old_config["reference_end"] + 1, old_config["validation_end"])]
        del events
        counts, diag, timing, _, _ = run_windows(ref, validation.drop(columns="isFraud"), preprocess, config)
        table, choices = validation_table(counts, validation.isFraud.to_numpy().astype(bool), config)
        table.to_csv(out / "validation_selection.csv", index=False)
        np.savez_compressed(out / "validation_votes.npz", target_ids=validation.index.to_numpy(),
                            true_labels=validation.isFraud.to_numpy(), fraud_counts=counts, diagnostics=diag)
        (out / "frozen_selection.json").write_text(json.dumps({
            "strengths": choices, "config": config, "validation_seconds": perf_counter()-start,
            "component_seconds": timing, "reference_archive_sha256": old_config["archive_sha256"],
        }, indent=2) + "\n")
        print(table.to_string(index=False))
        return

    frozen = json.loads((out / "frozen_selection.json").read_text())
    if frozen["config"] != config:
        raise ValueError("Evaluation configuration differs from the freeze")
    targets = pd.read_csv(baseline / "targets.csv.gz").set_index("row_id")
    all_refs = events.loc[np.sort(references.row_id.unique())]
    del events
    others = {}
    for name, file_label in (("natural cosine", "natural"), ("2% cosine", "2%")):
        with np.load(baseline / f"neighbors-{file_label}-cosine.npz") as data:
            np.testing.assert_array_equal(data["target_ids"], targets.index.to_numpy())
            others[name] = tuple(data[field][:, :k] for field in ("ids", "labels", "values"))
    features = targets.drop(columns=["isFraud", "panel"])
    _, diag, timing, choice, _ = run_windows(
        ref, features, preprocess, config, frozen["strengths"], others["natural cosine"][0])
    r, q, _, _ = inputs(ref, features, preprocess)
    for method, positions in choice.items():
        rows = np.stack(positions)
        ids = ref.index.to_numpy()[rows]
        cosine = np.einsum("nd,nkd->nk", q[2].astype("float64"), r[2][rows].astype("float64"))
        others[method] = (ids, ref.isFraud.to_numpy()[rows], cosine)
    # Use the same float64 direct cosine measurement for all reported methods.
    for method in ("natural cosine", "2% cosine"):
        ids, labels, _ = others[method]
        types, center, scale = preprocess
        historical = all_refs.loc[ids.ravel()]
        t = historical.type.map({name: i for i, name in enumerate(types)}).to_numpy(dtype=int)
        z = ((np.log1p(historical.amount.to_numpy()) - center) / scale).astype("float32")
        vecs = np.column_stack((np.eye(len(types), dtype="float32")[t], z))
        vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
        cosine = np.einsum("nd,nkd->nk", q[2].astype("float64"),
                           vecs.reshape(len(targets), k, -1).astype("float64"))
        others[method] = (ids, labels, cosine)
    rows = evaluation_rows(all_refs, targets, others)
    rows.to_csv(out / "evaluation_targets.csv.gz", index=False)
    np.savez_compressed(out / "evaluation_neighbors.npz", target_ids=targets.index.to_numpy(),
                        diagnostics=diag, **{name: data[0] for name, data in others.items()})
    (out / "evaluation_runtime.json").write_text(json.dumps({
        "total_seconds": perf_counter()-start, "component_seconds": timing,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
