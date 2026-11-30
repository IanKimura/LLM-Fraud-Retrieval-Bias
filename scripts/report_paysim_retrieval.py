"""Summarize saved PaySim runs and render presentation figures."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


LABEL = {0: "Legitimate targets", 1: "Fraud targets"}
KEYS = ["method", "reference", "k", "panel"]
MEASURES = ["fraud_share", "homogeneity", "homogeneous", "mixed", "tied",
            "strict_agreement", "strict_misleading", "mean_neighbor_value",
            "kth_neighbor_value", "same_type_share"]
FOCUS_TYPES = ["CASH_OUT", "TRANSFER"]
COLORS = ["#245c92", "#3e8d83", "#b06a2d", "#9d4873"]


def class_tables(valid, frame, root):
    by_class = frame.groupby(KEYS + ["label"]).valid.agg(eligible="size", n="sum")
    stats = valid.groupby(KEYS + ["label"])[MEASURES].mean()
    result = by_class.join(stats).reset_index()
    for index, row in result.iterrows():
        if not row.n:
            continue
        n, p = row.n, row.strict_misleading
        z = 1.959964
        mid = (p + z*z/(2*n)) / (1 + z*z/n)
        width = z*np.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z/n)
        result.loc[index, ["misleading_wilson_low", "misleading_wilson_high"]] = (
            max(0, mid - width), min(1, mid + width))
    result.to_csv(root / "class_neighborhoods.csv", index=False)
    selected = valid[valid.type.isin(FOCUS_TYPES)]
    grouped = selected.groupby(KEYS + ["type", "label"])
    grouped[MEASURES].mean().join(grouped.size().rename("n")).to_csv(root / "type_neighborhoods.csv")
    valid.groupby(KEYS + ["label", "fraud_count"]).size().rename("count").to_csv(
        root / "fraud_proportion_distribution.csv")
    return result


def ratio(n, d):
    return n / d if d else np.nan


def knn_metrics(valid, keys):
    records = []
    for key, group in valid.groupby(keys):
        truth = group.label.to_numpy()
        for vote in ("unweighted", "weighted"):
            prediction = group[f"pred_{vote}"].to_numpy()
            if np.isnan(prediction).any():
                continue
            tp = int(((truth == 1) & (prediction == 1)).sum())
            fp = int(((truth == 0) & (prediction == 1)).sum())
            tn = int(((truth == 0) & (prediction == 0)).sum())
            fn = int(((truth == 1) & (prediction == 0)).sum())
            row = dict(zip(keys, key), vote=vote, tp=tp, fp=fp, tn=tn, fn=fn,
                       recall=ratio(tp, tp + fn), fpr=ratio(fp, fp + tn))
            if row["panel"] == "natural":
                row.update(precision=ratio(tp, tp + fp), f1=ratio(2*tp, 2*tp + fp + fn),
                           mcc=ratio(tp*tn - fp*fn, np.sqrt(float((tp+fp)*(tp+fn)*(tn+fp)*(tn+fn)))))
            records.append(row)
    return pd.DataFrame(records)


def knn_tables(valid, root):
    table = knn_metrics(valid, KEYS)
    type_table = knn_metrics(valid[valid.type.isin(FOCUS_TYPES)], KEYS + ["type"])
    type_table.to_csv(root / "knn_by_type.csv", index=False)
    table[table.panel.eq("natural")].to_csv(root / "knn_natural.csv", index=False)
    table[table.panel.eq("enriched")].drop(columns=["precision", "f1", "mcc"]).to_csv(
        root / "knn_enriched_class_conditional.csv", index=False)
    return table


def paired(valid, root, config, disjoint):
    rng = np.random.default_rng(config["bootstrap_seed"])
    checks = (
        ("k50_minus_k5_natural", ("cosine", "natural", 5), ("cosine", "natural", 50)),
        ("2pct_minus_natural_k20", ("cosine", "natural", 20), ("cosine", "2%", 20)),
        ("2pct_minus_natural_k50", ("cosine", "natural", 50), ("cosine", "2%", 50)),
        ("distance_minus_cosine_natural_k20", ("cosine", "natural", 20), ("amount_distance", "natural", 20)),
        ("distance_minus_cosine_2pct_k20", ("cosine", "2%", 20), ("amount_distance", "2%", 20)),
    )
    results = []
    indexed = valid[valid.panel.eq("enriched")].set_index(["method", "reference", "k"]).sort_index()
    for name, a, b in checks:
        left = indexed.loc[a].set_index("target_id")
        right = indexed.loc[b].set_index("target_id")
        ids = left.index.intersection(right.index)
        for sample_name, allowed in (("all", ids), ("endpoint_disjoint", ids.intersection(disjoint))):
            for label in (0, 1):
                sample_ids = allowed[left.loc[allowed, "label"].eq(label).to_numpy()]
                for measure in ("strict_misleading", "fraud_share"):
                    delta = (right.loc[sample_ids, measure] - left.loc[sample_ids, measure]).to_numpy()
                    if len(delta):
                        draw = rng.integers(len(delta), size=(config["bootstrap_replicates"], len(delta)))
                        low, high = np.quantile(delta[draw].mean(axis=1), [0.025, .975])
                        results.append(dict(contrast=name, sample=sample_name, label=label,
                                            measure=measure, n=len(delta), delta=delta.mean(),
                                            lower=low, upper=high,
                                            higher=int((delta > 0).sum()), lower_count=int((delta < 0).sum())))
    pd.DataFrame(results).to_csv(root / "paired_contrasts.csv", index=False)


def robustness(valid, root, refs, ks):
    records = []
    for ref in refs:
        with np.load(root / f"neighbors-{ref}-cosine.npz") as a, np.load(
            root / f"neighbors-{ref}-amount_distance.npz"
        ) as b:
            np.testing.assert_array_equal(a["target_ids"], b["target_ids"])
            for k in ks:
                a_ids, b_ids = a["ids"][:, :k], b["ids"][:, :k]
                overlap = np.fromiter((len(set(x) & set(y)) / k for x, y in zip(a_ids, b_ids)),
                                      dtype=float, count=len(a_ids))
                same = (a_ids == b_ids).all(axis=1)
                shared = pd.DataFrame({"target_id": a["target_ids"], "set_overlap": overlap, "same_order": same})
                base = valid[(valid.reference == ref) & (valid.k == k)]
                wide = base.pivot(index=["target_id", "panel", "label", "type"], columns="method",
                                  values=["strict_misleading", "fraud_share", "pred_unweighted"]).dropna()
                deltas = pd.DataFrame(index=wide.index)
                for name in ("strict_misleading", "fraud_share", "pred_unweighted"):
                    deltas[name + "_changed"] = wide[name]["cosine"] != wide[name]["amount_distance"]
                    deltas[name + "_delta"] = wide[name]["amount_distance"] - wide[name]["cosine"]
                merged = deltas.reset_index().merge(shared, on="target_id")
                for grouping in (["panel", "label"], ["panel", "label", "type"]):
                    for key, group in merged.groupby(grouping):
                        numeric = group.drop(columns=["target_id", "panel", "label", "type"]).mean().to_dict()
                        records.append(dict(zip(grouping, key), reference=ref, k=k, n=len(group), **numeric))
    result = pd.DataFrame(records)
    result.to_csv(root / "robustness.csv", index=False)
    return result


def figures(valid, summary, knn, robust, root, refs, ks):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.labelcolor": "#203145",
                         "text.color": "#203145", "axes.titleweight": "bold", "figure.facecolor": "white",
                         "axes.facecolor": "white", "savefig.facecolor": "white"})

    def save(fig, name, title, note):
        fig.suptitle(title, x=.07, y=.97, ha="left", fontsize=18, fontweight="bold")
        fig.text(.07, .025, note, fontsize=9, color="#526176")
        handles, labels = [], []
        for ax in fig.axes:
            ax.grid(axis="y", alpha=.2)
            for h, label in zip(*ax.get_legend_handles_labels()):
                if label not in labels:
                    handles.append(h)
                    labels.append(label)
        if handles:
            fig.legend(handles, labels, loc="upper right", bbox_to_anchor=(.98, .91),
                       ncol=min(len(labels), 4), frameon=False, fontsize=9)
        fig.tight_layout(rect=(.04, .07, .99, .83), w_pad=2.5)
        fig.savefig(root / f"{name}.png", dpi=210)
        fig.savefig(root / f"{name}.svg")
        plt.close(fig)

    def panels():
        return plt.subplots(1, 2, figsize=(11.2, 5.0))

    panel = valid[(valid.panel == "enriched") & (valid.method == "cosine")]
    rates = summary[(summary.panel == "enriched") & (summary.method == "cosine")]

    fig, axes = panels()
    for label, ax in enumerate(axes):
        for ref, color in zip(("natural", "2%"), (COLORS[0], COLORS[-1])):
            data = panel[(panel.label == label) & (panel.k == 20) & (panel.reference == ref)]
            shares = data.fraud_share.value_counts(normalize=True).sort_index()
            ax.plot(shares.index * 100, shares * 100, color=color, marker="o", ms=3, label=ref)
        ax.axvline(50, color="#758294", lw=1, ls="--")
        ax.set(title=LABEL[label], xlabel="Fraud share among 20 neighbors (%)", ylabel="Targets (%)",
               xlim=(-2, 102))
    save(fig, "01_fraud_share", "How much fraud is in the neighborhood?",
         "PaySim enriched panel · cosine retrieval · 1,000 targets per class · dashed line marks a tie")

    for along, name, title in (
        ("k", "02_misleading_by_k", "Misleading majorities across neighborhood sizes"),
        ("reference", "03_misleading_by_prevalence", "Misleading majorities across reference prevalences"),
    ):
        fig, axes = panels()
        for label, ax in enumerate(axes):
            sub = rates[rates.label.eq(label)]
            if along == "k":
                for ref, color in zip(refs, COLORS):
                    y = sub[sub.reference.eq(ref)].set_index("k").loc[ks]
                    ax.plot(ks, 100*y.strict_misleading, marker="o", color=color, label=ref)
                ax.set(xlabel="Number of neighbors", xticks=ks)
            else:
                for k, color in zip(ks, COLORS):
                    y = sub[sub.k.eq(k)].set_index("reference").loc[refs]
                    ax.plot(refs, 100*y.strict_misleading, marker="o", color=color, label=f"k = {k}")
                ax.set(xlabel="Reference fraud prevalence")
            ax.set(title=LABEL[label], ylabel="Strict misleading majority (%)", ylim=(0, 103) if label else None)
            if label == 0:
                ax.set_ylim(bottom=0)
        save(fig, name, title, "Enriched panel · cosine retrieval · ties counted separately · panel y-axis scales may differ")

    fig, ax = plt.subplots(figsize=(10.8, 5.7))
    natural = knn[(knn.panel == "natural") & (knn.method == "cosine")]
    for ref, color in zip(refs, COLORS):
        for vote, marker in (("unweighted", "o"), ("weighted", "x")):
            rows = natural[(natural.reference == ref) & (natural.vote == vote)]
            ax.scatter(rows.fpr*100, rows.recall*100, marker=marker, color=color, alpha=.85,
                       s=45, label=ref if vote == "unweighted" else None)
    n_pos = int((natural.tp + natural.fn).max())
    n_neg = int((natural.fp + natural.tn).max())
    ax.set(xlabel="False positive rate (%)", ylabel="Recall (%)", xlim=(0, None), ylim=(0, None))
    save(fig, "04_recall_fpr", "Recall and false-positive trade-off for KNN",
         f"Natural panel · {n_pos} fraud and {n_neg:,} legitimate targets · circles = unweighted, crosses = weighted · each group has four k values")

    fig, axes = panels()
    for label, ax in enumerate(axes):
        for ref, color in zip(refs, COLORS):
            data = panel[(panel.label == label) & (panel.reference == ref) & (panel.k == 50)]
            deficit = np.sort(np.maximum(1 - data.kth_neighbor_value.to_numpy(), 1e-8))
            ax.step(deficit, 100*np.arange(1, len(deficit)+1)/len(deficit), where="post",
                    color=color, label=ref)
        ax.set(title=LABEL[label], xlabel="1 − cosine at rank 50 (log scale)", ylabel="Cumulative targets (%)",
               xscale="log")
    save(fig, "05_similarity", "Neighbor similarities are concentrated near one",
         "Enriched panel · values at or above cosine 1 are plotted at a deficit of 10⁻⁸")

    fig, axes = panels()
    width = .35
    for label, ax in enumerate(axes):
        sub = robust[robust.type.isna() & robust.panel.eq("enriched") & robust.label.eq(label)
                     & robust.k.eq(20)].set_index("reference").loc[refs]
        x = np.arange(len(refs))
        ax.bar(x - width/2, 100*sub.set_overlap, width, color=COLORS[0], label="Shared neighbors")
        ax.bar(x + width/2, 100*sub.strict_misleading_changed, width, color=COLORS[-1],
               label="Changed misleading status")
        ax.set(title=LABEL[label], xlabel="Reference fraud prevalence", ylabel="Percent",
               xticks=x, xticklabels=refs, ylim=(0, 105))
    save(fig, "06_robustness", "Different neighbor sets, mostly stable majority outcomes",
         "Enriched panel · k = 20 · cosine versus exact-type matching plus log-amount distance")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=Path("runs/paysim-retrieval"))
    args = parser.parse_args()
    start = perf_counter()
    root = args.directory
    config = json.loads((root / "config.json").read_text())
    frame = pd.read_csv(root / "target_metrics.csv.gz")
    targets = pd.read_csv(root / "targets.csv.gz")
    assert len(frame) == len(targets) * len(config["prevalences"]) * len(config["k"]) * 2
    assert not frame.duplicated(KEYS + ["target_id"]).any()
    valid = frame[frame.valid]
    assert np.allclose(valid.strict_agreement + valid.strict_misleading + valid.tied, 1)
    assert np.allclose(valid.homogeneous + valid.mixed, 1)
    used, disjoint = set(), []
    for row in targets[targets.panel.eq("enriched")].itertuples():
        endpoints = {row.nameOrig, row.nameDest}
        if not used.intersection(endpoints):
            disjoint.append(row.row_id)
            used.update(endpoints)
    pd.DataFrame({"target_id": disjoint}).to_csv(root / "endpoint_disjoint_sensitivity_ids.csv", index=False)
    summary = class_tables(valid, frame, root)
    knn = knn_tables(valid, root)
    paired(valid, root, config, pd.Index(disjoint))
    refs, ks = list(config["prevalences"]), config["k"]
    robust = robustness(valid, root, refs, ks)
    plots = root / "figures"
    plots.mkdir(exist_ok=True)
    figures(valid, summary, knn, robust, plots, refs, ks)
    seconds = perf_counter() - start
    (root / "report_metadata.json").write_text(json.dumps({"report_seconds": seconds}, indent=2))
    print(f"Summarized {len(frame):,} target-condition rows in {seconds:.2f}s.")


if __name__ == "__main__":
    main()
