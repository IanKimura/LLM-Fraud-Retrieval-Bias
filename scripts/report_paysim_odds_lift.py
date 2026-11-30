"""Summarize the frozen class-aware PaySim experiment and render figures."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


METHODS = ["natural cosine", "2% cosine", "constant", "adaptive"]
LABELS = {"natural cosine": "Natural cosine", "2% cosine": "2% cosine",
          "constant": "Constant boost", "adaptive": "Adaptive odds lift"}
COLORS = ["#52677e", "#b06931", "#238780", "#474ca1"]
POINTS = ["o", "s", "D", "P"]
PROXIMITY = ["mean_cosine", "min_cosine", "mean_log_distance", "max_log_distance"]


def division(num, den):
    return num / den if den else np.nan


def metrics(data):
    result = []
    for name, rows in data.groupby("method"):
        truth, pred = rows.label.eq(1), rows.prediction
        tp, fp, tn, fn = (int(mask.sum()) for mask in (
            truth & pred, ~truth & pred, ~truth & ~pred, truth & ~pred))
        result.append({
            "method": name, "tp": tp, "fp": fp, "tn": tn, "fn": fn,
            "recall": division(tp, tp+fn), "fpr": division(fp, fp+tn),
            "precision": division(tp, tp+fp), "f1": division(2*tp, 2*tp+fp+fn),
            "mcc": division(tp*tn-fp*fn, np.sqrt(float((tp+fp)*(tp+fn)*(tn+fp)*(tn+fn)))),
        })
    return pd.DataFrame(result).set_index("method").loc[METHODS].reset_index()


def paired(data, config):
    rng = np.random.default_rng(config["bootstrap_seed"])
    comparisons = [(name, "natural cosine") for name in METHODS[1:]]
    comparisons += [("adaptive", "constant"), ("adaptive", "2% cosine")]
    columns = ["prediction", "strict_misleading", "fraud_share", *PROXIMITY]
    intervals, transitions = [], []
    for (panel, label), group in data.groupby(["panel", "label"]):
        wide = group.pivot(index="target_id", columns="method", values=columns).astype(float)
        n = len(wide)
        draws = rng.integers(n, size=(config["bootstrap_replicates"], n))
        for after, before in comparisons:
            pred_after, pred_before = (wide["prediction"][name].to_numpy() for name in (after, before))
            was_right, is_right = pred_before == label, pred_after == label
            transitions.append(dict(panel=panel, label=label, after=after, before=before, n=n,
                                    corrections=int((~was_right & is_right).sum()),
                                    new_errors=int((was_right & ~is_right).sum()),
                                    both_correct=int((was_right & is_right).sum()),
                                    both_wrong=int((~was_right & ~is_right).sum())))
            for measure in columns:
                delta = (wide[measure][after] - wide[measure][before]).to_numpy()
                lo, hi = np.quantile(delta[draws].mean(axis=1), [.025, .975])
                intervals.append(dict(panel=panel, label=label, after=after, before=before, n=n,
                                      metric=("recall" if label else "fpr") if measure == "prediction" else measure,
                                      delta=delta.mean(), lower=lo, upper=hi))
    return pd.DataFrame(intervals), pd.DataFrame(transitions)


def figures(root, evaluation, natural, rates, config):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.labelcolor": "#203145",
                         "text.color": "#203145", "axes.titleweight": "bold",
                         "figure.facecolor": "white", "savefig.facecolor": "white"})
    path = root / "figures"
    path.mkdir(exist_ok=True)

    def save(fig, name, title, note):
        fig.suptitle(title, x=.08, y=.97, ha="left", fontsize=17, fontweight="bold")
        fig.text(.08, .025, note, fontsize=9, color="#526176")
        for ax in fig.axes:
            ax.grid(axis="y", alpha=.2, zorder=0)
        fig.tight_layout(rect=(.04, .07, .99, .85), w_pad=2.0)
        for extension in ("png", "svg"):
            fig.savefig(path / f"{name}.{extension}", dpi=210)
        plt.close(fig)

    validation = pd.read_csv(root / "validation_selection.csv")
    with np.load(root / "validation_votes.npz") as archive:
        votes, truth = archive["fraud_counts"], archive["true_labels"]
        lift = archive["diagnostics"][:, -1]
    validation["changed_fraud_counts"] = (votes != votes[:, :, :1]).sum(axis=1).ravel()
    validation["fraud_targets_changed"] = (votes[:, truth == 1] != votes[:, truth == 1, :1]).sum(axis=1).ravel()
    validation["legitimate_targets_changed"] = (
        votes[:, truth == 0] != votes[:, truth == 0, :1]
    ).sum(axis=1).ravel()
    cutoff = config["k"] // 2
    validation["prediction_flips"] = ((votes > cutoff) != (votes[:, :, :1] > cutoff)).sum(axis=1).ravel()
    validation.to_csv(root / "validation_mechanism.csv", index=False)
    pd.DataFrame([
        {"label": label, "n": int((truth == label).sum()),
         "positive_lift": int(((truth == label) & (lift > 0)).sum())}
        for label in (0, 1)
    ]).to_csv(root / "validation_lift_support.csv", index=False)
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.1))
    for method, color, marker in zip(METHODS[2:], COLORS[2:], POINTS[2:]):
        rows = validation[validation.method.eq(method)]
        axes[0].plot(rows["lambda"], rows.changed_fraud_counts, marker=marker, color=color,
                     label=LABELS[method])
        axes[1].plot(rows["lambda"], 100*rows.recall, marker=marker, color=color, alpha=.85)
    axes[0].set(title="Neighborhood composition", xlabel="Boost strength λ",
                ylabel="Targets with a changed fraud count")
    axes[0].legend(frameon=False, fontsize=9)
    axes[1].set(title="Classification", xlabel="Boost strength λ", ylabel="Validation fraud recall (%)",
                ylim=(0, 15))
    base = validation.iloc[0]
    if validation.prediction_flips.eq(0).all():
        note = f"Chronological validation · all settings recovered {base.tp:,} of {base.positives:,} frauds with {base.fp:,} false positives"
    else:
        note = "Chronological validation · settings were selected before evaluation"
    save(fig, "04_validation_mechanism", "Neighborhood composition and recall during validation", note)

    enriched = evaluation[evaluation.panel.eq("enriched")]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5))
    for label, ax in enumerate(axes):
        for name, color, marker in zip(METHODS, COLORS, POINTS):
            subset = enriched[enriched.method.eq(name) & enriched.label.eq(label)]
            counts = subset.fraud_count.value_counts(normalize=True).reindex(range(21), fill_value=0)
            ax.plot(counts.index*5, counts*100, marker=marker, ms=4, label=LABELS[name],
                    color=color, alpha=.85)
        ax.axvline(50, ls="--", color="#8795a5", lw=1)
        ax.set(title="Fraud targets" if label else "Legitimate targets",
               xlabel="Fraud share of the 20 neighbors (%)", ylabel="Targets (%)")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper right", bbox_to_anchor=(.98,.90),
               ncol=4, frameon=False, fontsize=9)
    save(fig, "01_fraud_share", "Fraud representation after class-aware reranking",
         "Separate enriched panel · 1,000 targets per class · dashed line marks a tied vote")

    fig, ax = plt.subplots(figsize=(11, 5.5))
    for name, color, marker in zip(METHODS, COLORS, POINTS):
        row = natural[natural.method.eq(name)].iloc[0]
        ax.scatter(row.fpr*100, row.recall*100, s=85, marker=marker, color=color,
                   alpha=.85, label=f"{LABELS[name]}  ({row.tp} TP, {row.fp} FP)")
    ax.set(xlabel="False-positive rate (%)", ylabel="Fraud recall (%)")
    ax.set_ylim(bottom=0)
    ax.legend(loc="lower right", frameon=False)
    save(fig, "02_recall_fpr", "Recall and false positives on the natural panel",
         "Same 57 fraud and 2,943 legitimate targets · points may overlap when predictions coincide")

    fig, axes = plt.subplots(1, 2, figsize=(11, 5.4))
    for label, ax in enumerate(axes):
        subset = rates[rates.label.eq(label)].set_index("method").loc[METHODS]
        base_cos = subset.loc["natural cosine", "mean_cosine"]
        base_dist = subset.loc["natural cosine", "mean_log_distance"]
        for name, color, marker in zip(METHODS, COLORS, POINTS):
            row = subset.loc[name]
            ax.scatter((row.mean_cosine - base_cos)*1e6, row.mean_log_distance - base_dist,
                       color=color, s=80, marker=marker, alpha=.85,
                       label=f"{LABELS[name]} ({20-row.overlap:.2f})")
        ax.axhline(0, color="#8795a5", lw=.8)
        ax.axvline(0, color="#8795a5", lw=.8)
        ax.set(title="Fraud targets" if label else "Legitimate targets",
               xlabel="Change in mean cosine (millionths)", ylabel="Change in mean log-amount distance")
        ax.ticklabel_format(axis="y", style="plain", useOffset=False)
        ax.legend(loc="best", fontsize=8, frameon=False)
    save(fig, "03_relevance", "Changes in neighbor relevance after reranking",
         "Enriched panel · differences from natural cosine · parentheses show mean number of replaced neighbors")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=Path("runs/paysim-odds-lift"))
    args = parser.parse_args()
    root = args.directory
    config = json.loads((root / "frozen_selection.json").read_text())["config"]
    data = pd.read_csv(root / "evaluation_targets.csv.gz")
    assert not data.duplicated(["method", "target_id"]).any()
    assert data.groupby("target_id").method.nunique().eq(4).all()
    natural = metrics(data[data.panel.eq("natural")])
    natural.to_csv(root / "natural_classification.csv", index=False)
    measures = ["fraud_share", "strict_misleading", "tie", "overlap", *PROXIMITY]
    enriched = data[data.panel.eq("enriched")]
    rates = enriched.groupby(["method", "label"])[measures].mean()
    rates["n"] = enriched.groupby(["method", "label"]).size()
    rates.reset_index().to_csv(root / "enriched_neighborhoods.csv", index=False)
    typed = enriched[enriched.type.isin(("CASH_OUT", "TRANSFER"))]
    group = typed.groupby(["method", "type", "label"])
    group[measures].mean().join(group.size().rename("n")).to_csv(root / "enriched_by_type.csv")
    enriched.groupby(["method", "label", "fraud_count"]).size().rename("n").to_csv(
        root / "enriched_fraud_share_distribution.csv")
    intervals, transitions = paired(data, config)
    intervals.to_csv(root / "paired_intervals.csv", index=False)
    transitions.to_csv(root / "paired_transitions.csv", index=False)
    figures(root, data, natural, rates.reset_index(), config)
    print(natural.to_string(index=False))


if __name__ == "__main__":
    main()
