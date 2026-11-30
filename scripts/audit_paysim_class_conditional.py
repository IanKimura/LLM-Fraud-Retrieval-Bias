"""Reference-only PaySim distribution analysis and nearest-distance feasibility probe."""

import hashlib
import json
from pathlib import Path
from time import perf_counter
import zipfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


OUT = Path("runs/paysim-class-conditional-feasibility")
TYPES = ("CASH_OUT", "TRANSFER")
ORDERS = (5, 10, 20)
COLORS = ("#245c92", "#a34970")


def radius(query, sorted_amounts, reference_sender, reference_recipient, sender, recipient, m):
    """Return the m-th eligible absolute distance; no labels enter a query."""
    right = int(np.searchsorted(sorted_amounts, query))
    left = right - 1
    found = 0
    while left >= 0 or right < len(sorted_amounts):
        dl = query - sorted_amounts[left] if left >= 0 else np.inf
        dr = sorted_amounts[right] - query if right < len(sorted_amounts) else np.inf
        if dl <= dr:
            pos, distance = left, dl
            left -= 1
        else:
            pos, distance = right, dr
            right += 1
        if reference_sender[pos] in (sender, recipient) or reference_recipient[pos] in (sender, recipient):
            continue
        found += 1
        if found == m:
            return float(distance)
    return np.inf


def load_reference():
    source = Path("data/paysim-v2.zip")
    settings = json.loads(Path("configs/paysim_retrieval.json").read_text())
    with source.open("rb") as handle:
        assert hashlib.file_digest(handle, "sha256").hexdigest() == settings["archive_sha256"]
    old = Path("runs/paysim-retrieval")
    evaluated = pd.read_csv(old / "targets.csv.gz", usecols=["row_id", "step", "nameOrig", "nameDest", "isFraud"])
    endpoints = set(evaluated.nameOrig).union(evaluated.nameDest)
    accessed_times = set(evaluated.step)
    panel_ids = set(evaluated.row_id)
    ref = []
    later = residual = residual_disjoint = residual_steps_unrepresented = 0
    span = set()
    validation_endpoints, residual_endpoints = set(), set()
    fields = ["step", "type", "amount", "nameOrig", "nameDest", "isFraud"]
    with zipfile.ZipFile(source) as zipped, zipped.open(zipped.namelist()[0]) as handle:
        for chunk in pd.read_csv(handle, usecols=fields, chunksize=250_000):
            ref.append(chunk[chunk.step.le(500)].copy())
            validation = chunk.loc[chunk.step.between(501, 600), ["nameOrig", "nameDest"]]
            validation_endpoints.update(validation.nameOrig)
            validation_endpoints.update(validation.nameDest)
            later_index = chunk.loc[chunk.step.gt(600), ["step", "nameOrig", "nameDest"]]
            later += len(later_index)
            span.update(later_index.step.unique())
            remaining = later_index.loc[~later_index.index.isin(panel_ids)]
            residual += len(remaining)
            disjoint = remaining.loc[~remaining.nameOrig.isin(endpoints) & ~remaining.nameDest.isin(endpoints)]
            residual_disjoint += len(disjoint)
            residual_endpoints.update(disjoint.nameOrig)
            residual_endpoints.update(disjoint.nameDest)
            residual_steps_unrepresented += int((~remaining.step.isin(accessed_times)).sum())
    audit = {
        "latest_window_rows": later,
        "prior_individual_targets": len(evaluated),
        "prior_fraud_targets": int(evaluated.isFraud.sum()),
        "latest_window_count_available_from_prior_audit": 1600,
        "residual_rows": residual,
        "residual_fraud_from_prior_aggregates": 1600 - int(evaluated.isFraud.sum()),
        "residual_without_endpoint_shared_with_prior_targets": residual_disjoint,
        "observed_latest_steps": len(span), "steps_with_prior_individual_targets": len(accessed_times),
        "latest_rows_at_steps_without_a_prior_individual_target": residual_steps_unrepresented,
        "latest_step_range": [int(min(span)), int(max(span))],
    }
    membership = pd.read_csv(old / "reference_samples.csv.gz", usecols=["row_id", "reference"])
    frozen_ids = membership.loc[membership.reference.eq("natural"), "row_id"]
    reference = pd.concat(ref)
    later_endpoints = validation_endpoints | residual_endpoints
    frozen = reference.loc[frozen_ids]
    enriched_ids = membership.loc[membership.reference.eq("2%"), "row_id"]
    pools = {"natural": frozen, "2%": reference.loc[enriched_ids]}
    audit["reference_if_globally_purged_against_validation_and_residual_endpoints"] = {}
    for name, frame in pools.items():
        kept = frame.loc[~frame.nameOrig.isin(later_endpoints) & ~frame.nameDest.isin(later_endpoints)]
        audit["reference_if_globally_purged_against_validation_and_residual_endpoints"][name] = {
            "rows": len(kept), "fraud": int(kept.isFraud.sum()),
            "CASH_OUT_fraud": int((kept.type.eq("CASH_OUT") & kept.isFraud.eq(1)).sum()),
            "TRANSFER_fraud": int((kept.type.eq("TRANSFER") & kept.isFraud.eq(1)).sum()),
        }
    return reference, frozen, audit


def distributions(reference, frozen):
    amount_cents = np.rint(reference.amount.to_numpy() * 100)
    assert np.isfinite(amount_cents).all() and (amount_cents >= 0).all()
    assert np.max(np.abs(amount_cents - reference.amount.to_numpy() * 100)) < .000001
    statistics, overlap = [], []
    histograms = {}
    for kind, rows in reference.groupby("type"):
        for label in (0, 1):
            values = rows.loc[rows.isFraud.eq(label), "amount"].to_numpy()
            unique, freq = np.unique(values, return_counts=True)
            small = frozen.loc[frozen.type.eq(kind) & frozen.isFraud.eq(label), "amount"].to_numpy()
            small_levels, small_counts = np.unique(small, return_counts=True)
            counts = {
                "transaction_type": kind, "class": label, "rows": len(values),
                "frozen_natural_rows": len(small),
                "frozen_natural_unique_amounts": len(small_levels),
                "frozen_natural_max_multiplicity": int(max(small_counts, default=0)),
                "amount_10m_rows": int((values == 10_000_000).sum()),
                "frozen_amount_10m_rows": int((small == 10_000_000).sum()),
                "unique_amounts": len(unique), "repeated_amount_values": int((freq > 1).sum()),
                "excess_duplicate_rows": len(values) - len(unique),
                "rows_at_repeated_amounts": int(freq[freq > 1].sum()),
                "zero_amount_rows": int((values == 0).sum()),
                "max_multiplicity": int(freq.max()) if len(freq) else 0,
            }
            counts.update({f"levels_multiplicity_ge_{m}": int((freq >= m).sum()) for m in ORDERS})
            if len(values):
                counts.update(dict(zip(("min_amount", "p01_amount", "median_amount", "p99_amount", "max_amount"),
                                       np.quantile(values, [0, .01, .5, .99, 1]))))
            statistics.append(counts)

        if kind not in TYPES:
            continue
        neg = rows.loc[rows.isFraud.eq(0), "amount"].to_numpy()
        pos = rows.loc[rows.isFraud.eq(1), "amount"].to_numpy()
        bins = np.linspace(0, np.log1p(max(neg.max(), pos.max())) + 1e-10, 81)
        c0, _ = np.histogram(np.log1p(neg), bins=bins)
        c1, _ = np.histogram(np.log1p(pos), bins=bins)
        histograms[kind] = (bins, c0, c1)
        shared = np.intersect1d(np.unique(neg), np.unique(pos), assume_unique=True)
        overlap.append({
            "transaction_type": kind, "histogram_overlap_80_bins": float(np.minimum(c0/c0.sum(), c1/c1.sum()).sum()),
            "exact_amounts_in_both_classes": len(shared),
            "fraud_rows_at_shared_amounts": int(np.isin(pos, shared).sum()),
            "legit_only_bins": int(((c0 > 0) & (c1 == 0)).sum()),
            "fraud_only_bins": int(((c1 > 0) & (c0 == 0)).sum()),
            "bins_with_1_to_4_frauds": int(((c1 >= 1) & (c1 <= 4)).sum()),
            "fraud_rows_above_legit_max": int((pos > neg.max()).sum()),
            "fraud_rows_below_legit_min": int((pos < neg.min()).sum()),
        })
    return pd.DataFrame(statistics), pd.DataFrame(overlap), histograms


def plot(histograms):
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False,
                         "axes.spines.right": False, "font.size": 11})
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 7), sharex="col")
    for column, (kind, (bins, c0, c1)) in enumerate(histograms.items()):
        for color, label, counts in zip(COLORS, ("Legitimate", "Fraud"), (c0, c1)):
            density = counts / (counts.sum() * np.diff(bins))
            axes[0, column].stairs(density, bins, label=f"{label} (n={counts.sum():,})", color=color, linewidth=1.7)
            axes[1, column].stairs(np.cumsum(counts) / counts.sum(), bins, baseline=None, color=color, linewidth=1.7)
        axes[0, column].set_title(kind)
        axes[0, column].set_ylabel("Within-class density")
        axes[0, column].legend(frameon=False, fontsize=9)
        axes[1, column].set(xlabel="log(1 + transaction amount)", ylabel="Cumulative share", ylim=(0, 1.02))
        for ax in axes[:, column]:
            ax.grid(axis="y", alpha=.22)
    fig.suptitle("Historical amount distributions differ within transaction type",
                 x=.08, ha="left", fontsize=17, fontweight="bold")
    fig.text(.08, .023, "PaySim reference steps 1–500 · 80 common bins per type · densities normalized separately by class",
             fontsize=9, color="#526176")
    fig.tight_layout(rect=(.035, .065, .995, .92))
    for ext in ("png", "svg"):
        fig.savefig(OUT / f"class_conditional_amount_density.{ext}", dpi=210, facecolor="white")
    plt.close(fig)


def timed_probe(reference, frozen):
    rng = np.random.default_rng(48)
    result = []
    for label, population in (("full_reference", reference), ("frozen_natural_100k", frozen)):
        for kind in TYPES:
            by_type = population[population.type.eq(kind)]
            query_rows = by_type.iloc[rng.choice(len(by_type), size=1000, replace=False)]
            for c in (0, 1):
                pool = by_type[by_type.isFraud.eq(c)].sort_values("amount", kind="stable")
                amounts = np.log1p(pool.amount.to_numpy())
                a, b = pool.nameOrig.to_numpy(), pool.nameDest.to_numpy()
                queries = list(zip(np.log1p(query_rows.amount), query_rows.nameOrig, query_rows.nameDest))
                start = perf_counter()
                distances = [radius(x, amounts, a, b, s, d, 20) for x, s, d in queries]
                elapsed = perf_counter() - start
                for (x, s, d), got in zip(queries[:8], distances):
                    valid = ~np.isin(a, [s, d]) & ~np.isin(b, [s, d])
                    reference_distances = np.abs(amounts[valid] - x)
                    expected = np.partition(reference_distances, 19)[19] if len(reference_distances) >= 20 else np.inf
                    assert expected == got
                result.append({"population": label, "type": kind, "class": c, "reference_rows": len(pool),
                               "queries": len(queries), "m": 20, "query_seconds": elapsed,
                               "zero_radii": int((np.array(distances) == 0).sum()),
                               "insufficient_queries": int(np.isinf(distances).sum()),
                               "sort_index_bytes_estimate": len(pool)*16, "brute_force_verified_queries": 8})
    return result


def main():
    start = perf_counter()
    OUT.mkdir(parents=True, exist_ok=True)
    reference, frozen, audit = load_reference()
    stats, overlap, histograms = distributions(reference, frozen)
    stats.to_csv(OUT / "class_amount_counts.csv", index=False)
    overlap.to_csv(OUT / "distribution_overlap.csv", index=False)
    rows = []
    for kind, (bins, c0, c1) in histograms.items():
        rows.extend(zip([kind]*len(c0), bins[:-1], bins[1:], c0, c1))
    pd.DataFrame(rows, columns=["type", "lower_log_amount", "upper_log_amount", "legit", "fraud"]).to_csv(
        OUT / "density_bins.csv", index=False)
    plot(histograms)
    measurements = timed_probe(reference, frozen)
    pd.DataFrame(measurements).to_csv(OUT / "search_probe.csv", index=False)
    print(stats.to_string(index=False))
    print(overlap.to_string(index=False))
    print(pd.DataFrame(measurements).to_string(index=False))
    audit["total_runtime_seconds"] = perf_counter() - start
    (OUT / "split_audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
