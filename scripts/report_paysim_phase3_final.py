"""Analyze recorded Phase 3 responses and generate figures from complete pairs."""

import argparse
from contextlib import closing
import json
import sqlite3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import binomtest, rankdata

from scripts.run_paysim_phase3 import PLAN
from scripts.run_paysim_phase3_final import OUT, attempts, design


def auc(y, score):
    n = y.sum()
    return (rankdata(score)[y].sum() - n * (n + 1) / 2) / (n * (~y).sum())


def metrics(y, pred, score):
    recall, fpr = pred[y].mean(), pred[~y].mean()
    return np.array([recall, fpr, (recall + 1 - fpr) / 2, auc(y, score)])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--targets", type=int, choices=[50, 200], default=200)
    n = parser.parse_args().targets
    groups, prompts = design()
    cohort = pd.read_csv(PLAN / "private_cohort.csv").set_index("target_id")
    output = OUT / f"final-report-{n}"
    output.mkdir(exist_ok=True)
    with closing(sqlite3.connect(OUT / "spend.sqlite3")) as db:
        raw = dict(db.execute("SELECT id,outcome FROM group_slots WHERE outcome IS NOT NULL"))
        amounts = {i: (reserve, charge) for i, reserve, charge in db.execute("SELECT id,reserved,charge FROM attempts")}
    rows, all_attempts, selected_ids = [], [], set()
    for g in groups[:n]:
        rid = g["target_id"]
        for r, pair in zip(g["runs"], attempts(1, g)):
            selected_ids.update(pair)
            condition = r["condition"]
            data = None
            for identifier in pair:
                if identifier not in raw:
                    continue
                data = json.loads(raw[identifier])
                reply = data["reply"]
                usage = dict(reply.get("token_usage") or {})
                details = reply["raw_response"] if isinstance(reply.get("raw_response"), dict) else {}
                reasoning = ((details.get("usage") or {}).get("completion_tokens_details") or {}).get("reasoning_tokens")
                usage["reasoning_tokens"] = reasoning if reasoning is not None else usage.get("reasoning_tokens")
                all_attempts.append(dict(attempt_id=identifier, condition=condition, **usage,
                                         http_status=reply["http_status"], error=reply["error_code"],
                                         truncated=reply["truncated"], latency_ms=data["latency_ms"],
                                         recorded_at=data["recorded_at"], cost=amounts[identifier][1]))
            reply = data["reply"] if data else {}
            rows.append(dict(target_id=rid, condition=condition, type=cohort.at[rid, "type"],
                             truth=cohort.at[rid, "isFraud"], score=data.get("score") if data else None,
                             explanation=data.get("explanation") if data else None,
                             recorded=data is not None, truncated=reply.get("truncated"),
                             finish_reason=reply.get("finish_reason"), error=reply.get("error_code")))
    results = pd.DataFrame(rows)
    results.to_csv(output / "predictions.csv", index=False)
    a = pd.DataFrame(all_attempts)
    a.to_csv(output / "attempts.csv", index=False)
    technical = dict(planned=len(rows), recorded=int(results.recorded.sum()), valid=int(results.score.notna().sum()),
                     truncated=int(results.truncated.eq(True).sum()), attempts=len(a),
                     retries=int(a.attempt_id.str.endswith("-2").sum()),
                     billed_usd=float(a.cost.sum() / 10**12),
                     unresolved_usd=sum(amounts[i][0] for i in a.attempt_id if amounts[i][1] is None) / 10**12,
                     total_ledger_hold_usd=sum(res if ch is None else ch for i, (res, ch) in amounts.items() if i in selected_ids) / 10**12,
                     runtime_s=float(a.recorded_at.max() - (a.recorded_at - a.latency_ms/1000).min()),
                     latency_median_ms=float(a.latency_ms.median()), latency_p95_ms=float(a.latency_ms.quantile(.95)),
                     tokens={c: dict(total=int(a[c].sum()), available=int(a[c].notna().sum()))
                             for c in ["prompt_tokens", "completion_tokens", "total_tokens", "reasoning_tokens"] if c in a})
    (output / "technical.json").write_text(json.dumps(technical, indent=2) + "\n")
    print(json.dumps(technical, indent=2))
    wide = results.pivot(index="target_id", columns="condition", values="score")
    wide["Statistical"] = cohort.score
    cls = wide.ge(4)
    cls["Statistical"] = cohort.statistical_prediction.astype(bool)
    truth = cohort.isFraud.astype(bool)
    performance = []
    for name in wide:
        ids = wide.index[wide[name].notna()]
        y, pred, score = truth.loc[ids].to_numpy(), cls.loc[ids, name].to_numpy(), wide.loc[ids, name].to_numpy()
        if len(np.unique(y)) < 2:
            continue
        perf = metrics(y, pred, score)
        performance.append(dict(configuration=name, n=len(y), fraud=int(y.sum()), legitimate=int((~y).sum()),
                                tp=int((y & pred).sum()), fp=int((~y & pred).sum()),
                                fn=int((y & ~pred).sum()), tn=int((~y & ~pred).sum()),
                                **dict(zip(["recall", "fpr", "balanced_accuracy", "roc_auc"], perf))))
    pd.DataFrame(performance).to_csv(output / "performance.csv", index=False)
    summaries, paired = [], []
    comparisons = [("C", "D"), ("A", "B"), ("B", "C"), ("A", "C"), ("A", "D"), ("A", "E"), ("D", "E")]
    comparisons += [("Statistical", c) for c in "ABCDE"]
    for base, test in comparisons:
        ids = wide.dropna(subset=[base, test]).index
        y = truth.loc[ids].to_numpy()
        if len(np.unique(y)) < 2:
            continue
        p, q = cls.loc[ids, base].to_numpy(), cls.loc[ids, test].to_numpy()
        s, t = wide.loc[ids, base].to_numpy(), wide.loc[ids, test].to_numpy()
        d = t-s
        corrected, introduced = (p != y) & (q == y), (p == y) & (q != y)
        counts = dict(corrected_fraud=int((corrected & y).sum()), missed_fraud=int((introduced & y).sum()),
                      corrected_legitimate=int((corrected & ~y).sum()), new_fp=int((introduced & ~y).sum()))
        rng = np.random.default_rng(53)
        pools = [np.flatnonzero(y), np.flatnonzero(~y)]
        draws = np.concatenate([rng.choice(pool, (5000, len(pool))) for pool in pools], axis=1)
        ci = np.quantile([metrics(y[i], q[i], t[i])-metrics(y[i], p[i], s[i]) for i in draws], [.025, .975], axis=0)
        row = dict(base=base, test=test, n=len(y), fraud=int(y.sum()), legitimate=int((~y).sum()), **counts)
        wrong_to_right, right_to_wrong = int(corrected.sum()), int(introduced.sum())
        row["mcnemar_exact_p"] = binomtest(wrong_to_right, wrong_to_right+right_to_wrong).pvalue if (wrong_to_right+right_to_wrong) else 1
        if base != "Statistical":
            row.update(score_up=int((d>0).sum()), score_down=int((d<0).sum()), score_same=int((d==0).sum()),
                       score_mean=float(d.mean()), score_median=float(np.median(d)),
                       score_low=float(np.quantile(d[draws].mean(axis=1), .025)),
                       score_high=float(np.quantile(d[draws].mean(axis=1), .975)))
        for j, name in enumerate(["recall", "fpr", "balanced_accuracy", "roc_auc"]):
            row.update({name+"_change": (metrics(y,q,t)-metrics(y,p,s))[j], name+"_low":ci[0,j],name+"_high":ci[1,j]})
        summaries.append(row)
        for i,rid in enumerate(ids):
            paired.append(dict(target_id=rid, base=base, test=test, truth=int(y[i]), base_score=s[i], score=t[i],
                               base_prediction=p[i], prediction=q[i], corrected=corrected[i], introduced=introduced[i]))
    comparisons_table = pd.DataFrame(summaries)
    if not comparisons_table.empty:
        secondary = comparisons_table.loc[~(comparisons_table.base.eq("C") & comparisons_table.test.eq("D")),
                                          "mcnemar_exact_p"].sort_values()
        adjusted = (secondary * np.arange(len(secondary), 0, -1)).cummax().clip(upper=1)
        comparisons_table["mcnemar_secondary_holm_p"] = adjusted
    comparisons_table.to_csv(output / "paired_summary.csv", index=False)
    pd.DataFrame(paired).to_csv(output / "paired_targets.csv", index=False)
    if not summaries:
        return
    plt.rcParams.update({"font.size":11, "axes.spines.top":False, "axes.spines.right":False, "svg.fonttype":"none"})
    performance = pd.DataFrame(performance).set_index("configuration")
    primary = pd.DataFrame(paired).query("base=='C' and test=='D'")
    fig, axes = plt.subplots(1,2,figsize=(11,4.5),layout="constrained")
    for ax, cols, label in zip(axes, [["recall","fpr"],["balanced_accuracy","roc_auc"]],
                              ["Recall and false-positive rate", "Balanced accuracy and ROC-AUC"]):
        performance[cols].rename(columns={"recall":"Recall","fpr":"False-positive rate",
                                          "balanced_accuracy":"Balanced accuracy","roc_auc":"ROC-AUC"}).plot.bar(
            ax=ax,color=["#126b75","#b55e3c"],rot=0,width=.72)
        ax.set(title=label, xlabel="", ylim=(0,1), ylabel="Proportion")
        ax.grid(axis="y",alpha=.2)
    for ax in axes:
        for container in ax.containers:
            ax.bar_label(container, labels=[f"{bar.get_height():.2f}" for bar in container],
                         padding=3, fontsize=8)
    save(fig, output / "classification")
    counts = pd.DataFrame(summaries).query("base != 'Statistical'").copy()
    counts.index = counts.test + " vs " + counts.base
    fig, ax = plt.subplots(figsize=(8, 4.8), layout="constrained")
    ax.barh(counts.index, counts.corrected_fraud + counts.corrected_legitimate, color="#126b75", label="Corrected")
    ax.barh(counts.index, -(counts.missed_fraud + counts.new_fp), color="#b55e3c", label="New errors")
    ax.axvline(0, color="#444444", lw=.8)
    ax.invert_yaxis()
    ax.set(xlabel="Paired target count", title="Corrections and newly introduced errors")
    ax.legend()
    save(fig, output / "paired_classification_changes")
    if primary.empty:
        return
    fig, axes = plt.subplots(1,2,figsize=(10,4.4),layout="constrained")
    for ax, (label, name) in zip(axes, [(1,"Fraudulent"),(0,"Legitimate")]):
        d = primary[primary.truth.eq(label)]
        table = pd.crosstab(d.score, d.base_score).reindex(index=range(5,0,-1),columns=range(1,6),fill_value=0)
        image=ax.imshow(table, cmap="Blues", vmin=0, vmax=max(1,table.to_numpy().max()))
        for i in range(5):
            for j in range(5):
                value=table.iloc[i,j]
                ax.text(j,i,str(value),ha="center",va="center", color="white" if value>image.norm.vmax*.55 else "#132846")
        ax.set(xticks=range(5), xticklabels=range(1,6),yticks=range(5),yticklabels=range(5,0,-1),
               xlabel="C risk score",ylabel="D risk score",title=f"{name} targets (n={len(d)})")
    save(fig,output/"primary_risk_transitions")
    contrast = comparisons_table.query("base == 'C' and test == 'D'").iloc[0]
    terms = ["recall", "fpr", "balanced_accuracy", "roc_auc"]
    center = np.array([contrast[key + "_change"] for key in terms]) * 100
    low = np.array([contrast[key + "_low"] for key in terms]) * 100
    high = np.array([contrast[key + "_high"] for key in terms]) * 100
    fig, ax = plt.subplots(figsize=(8, 3.8), layout="constrained")
    y_positions = np.arange(len(terms))
    ax.hlines(y_positions, low, high, color="#126b75", lw=2)
    ax.scatter(center, y_positions, color="#126b75", zorder=3)
    ax.axvline(0, color="#555555", linestyle="--", lw=1)
    ax.set(yticks=y_positions, yticklabels=["Fraud recall","False-positive rate","Balanced accuracy","ROC-AUC"],
           xlabel="D minus C, percentage points",
           title="Effect of adding frozen statistical evidence (95% paired intervals)")
    ax.invert_yaxis()
    ax.grid(axis="x", alpha=.2)
    save(fig, output / "primary_paired_effects")
    primary = primary.assign(delta=primary.score-primary.base_score).merge(
        results.pivot(index="target_id", columns="condition", values="explanation")[["C","D"]], on="target_id")
    example_rows = []
    for label, subset in [
        ("correction",primary[primary.corrected]), ("introduced error",primary[primary.introduced]),
        ("largest increase",primary[primary.delta.gt(0)].sort_values(["delta","target_id"],ascending=[False,True])),
        ("largest decrease",primary[primary.delta.lt(0)].sort_values(["delta","target_id"])),
        ("unchanged score",primary[primary.delta.eq(0)]),
    ]:
        if not subset.empty:
            row = subset.iloc[0].to_dict()
            example_rows.append(dict(category=label, **row))
    pd.DataFrame(example_rows).to_csv(output / "explanation_examples.csv", index=False)


def save(fig, path):
    for fmt in ("png","svg"):
        fig.savefig(path.with_suffix("."+fmt),dpi=220,facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
