"""Summarize the frozen paired study from its local response database."""

import argparse
import json
from pathlib import Path
import sqlite3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path("runs/paysim-llm-pairs")
STRATA = {
    "fraud_knn_corrected": "Fraud · KNN corrected",
    "fraud_more_evidence_same_vote": "Fraud · more evidence · same KNN",
    "fraud_little_change_same_vote": "Fraud · little evidence change",
    "legitimate_more_evidence_same_vote": "Legitimate · more evidence",
    "legitimate_no_change_same_vote": "Legitimate · no count change",
}
PRIMARY = "fraud_more_evidence_same_vote"
COLORS = ("#446482", "#a03d6c", "#21837e", "#b3682c", "#676797")


def load_results():
    proposals = json.loads((ROOT / "sample_proposal.json").read_text())["pairs"]
    prompts = [json.loads(line) for line in (ROOT / "rendered_prompts.jsonl").read_text().splitlines()]
    with sqlite3.connect(ROOT / "results.sqlite3") as db:
        records = {r["trial_id"]: r for (raw,) in db.execute("SELECT record_json FROM results")
                   for r in [json.loads(raw)]}
    rows = []
    for index, spec in enumerate(prompts):
        pair = proposals[index // 2]
        r = records.get(spec["trial_id"], {})
        if r:
            assert r["prompt"] == spec["prompt"] and r["condition"] == spec["condition"]
        count = pair["natural_fraud" if spec["condition"] == "natural" else "enriched_fraud"]
        usage = r.get("token_usage") or {}
        raw = r.get("raw_response")
        details = (raw.get("usage") or {}).get("completion_tokens_details") if isinstance(raw, dict) else None
        score = r.get("score")
        attempts = r.get("attempts", [])
        rows.append(dict(
            pair=pair["pair"], stratum=pair["stratum"], target_id=spec["target_id"], type=pair["type"],
            truth=int(pair["stratum"].startswith("fraud_")), trial_id=spec["trial_id"],
            condition=spec["condition"], first=pair["first"], fraud_neighbors=count,
            knn=int(count > 10), recorded=bool(r), score=score, prompt=spec["prompt"],
            prediction=int(score >= 4) if score is not None else None,
            explanation=r.get("explanation"), finish_reason=r.get("finish_reason"),
            error=r.get("error_code") if r else "unexecuted", truncated=r.get("truncated", False),
            prompt_tokens=usage.get("prompt_tokens"), completion_tokens=usage.get("completion_tokens"),
            reasoning_tokens=(details or {}).get("reasoning_tokens"), total_tokens=usage.get("total_tokens"),
            latency_ms=r.get("latency_ms"), attempts=len(attempts),
            http_latency_ms=sum(a["latency_ms"] for a in attempts) if attempts else None,
        ))
    return pd.DataFrame(rows)


def pair_results(trials):
    rows = []
    for pair, group in trials.groupby("pair"):
        n, e = (group[group.condition.eq(condition)].iloc[0] for condition in ("natural", "2%"))
        valid = pd.notna(n.score) and pd.notna(e.score)
        rows.append(dict(
            pair=pair, target_id=n.target_id, stratum=n.stratum, type=n.type, truth=n.truth, first=n["first"],
            natural_fraud=n.fraud_neighbors, enriched_fraud=e.fraud_neighbors,
            delta_fraud=e.fraud_neighbors-n.fraud_neighbors, natural_knn=n.knn, enriched_knn=e.knn,
            natural_score=n.score, enriched_score=e.score, delta_score=e.score-n.score if valid else None,
            complete_valid=valid, identical_prompt=n.prompt == e.prompt,
            natural_error=n.error, enriched_error=e.error,
            natural_explanation=n.explanation, enriched_explanation=e.explanation,
            natural_prediction=n.prediction, enriched_prediction=e.prediction,
            threshold_up=valid and n.prediction == 0 and e.prediction == 1,
            threshold_down=valid and n.prediction == 1 and e.prediction == 0,
            corrected=valid and n.prediction != n.truth and e.prediction == e.truth,
            new_error=valid and n.prediction == n.truth and e.prediction != e.truth,
            natural_knn_agreement=n.knn == n.prediction if valid else None,
            enriched_knn_agreement=e.knn == e.prediction if valid else None,
        ))
    return pd.DataFrame(rows)


def summarize(pairs, trials):
    rng = np.random.default_rng(47)
    rows = []
    for name in STRATA:
        group = pairs[pairs.stratum.eq(name)]
        valid = group[group.complete_valid]
        values = valid.delta_score.to_numpy(dtype=float)
        bounds = [np.nan, np.nan]
        if len(values) > 1:
            draws = rng.integers(len(values), size=(5000, len(values)))
            bounds = np.quantile(values[draws].mean(axis=1), [.025, .975])
        rows.append(dict(
            stratum=name, planned_pairs=len(group), valid_pairs=len(valid), invalid_pairs=len(group)-len(valid),
            mean_delta=values.mean() if len(values) else np.nan,
            median_delta=np.median(values) if len(values) else np.nan,
            mean_ci_low=bounds[0], mean_ci_high=bounds[1],
            increased=int((values > 0).sum()), decreased=int((values < 0).sum()), unchanged=int((values == 0).sum()),
            threshold_up=int(valid.threshold_up.sum()), threshold_down=int(valid.threshold_down.sum()),
            corrected=int(valid.corrected.sum()), new_errors=int(valid.new_error.sum()),
            natural_knn_agreement=int(valid.natural_knn_agreement.sum()),
            enriched_knn_agreement=int(valid.enriched_knn_agreement.sum()),
        ))
    by_condition = []
    for condition, group in trials.groupby("condition"):
        by_condition.append(dict(
            condition=condition, planned=len(group), records=int(group.recorded.sum()),
            valid=int(group.score.notna().sum()), truncated=int(group.truncated.sum()),
            attempts=int(group.attempts.sum()), retries=int((group.attempts - 1).clip(lower=0).sum()),
            **{field: group[field].sum(min_count=1) for field in (
                "prompt_tokens", "completion_tokens", "reasoning_tokens", "total_tokens")},
            median_http_ms=group.http_latency_ms.median(), median_including_wait_ms=group.latency_ms.median(),
        ))
    return pd.DataFrame(rows), pd.DataFrame(by_condition)


def examples(pairs):
    primary = pairs[pairs.stratum.eq(PRIMARY) & pairs.complete_valid]
    choices = [
        ("Largest primary increase", primary[primary.delta_score.gt(0)].sort_values(
            ["delta_score", "pair"], ascending=[False, True])),
        ("Largest primary decrease", primary[primary.delta_score.lt(0)].sort_values(["delta_score", "pair"])),
        ("Smallest absolute primary change", primary.assign(abs_delta=primary.delta_score.abs()).sort_values(
            ["abs_delta", "pair"])),
        ("Identical prompt with differing scores", pairs[pairs.identical_prompt & pairs.complete_valid
                                                        & pairs.delta_score.ne(0)].sort_values("pair")),
    ]
    return pd.DataFrame([{"criterion": criterion, **data.iloc[0].to_dict()}
                         for criterion, data in choices if not data.empty])


def figures(pairs, summary, directory):
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,
                         "axes.spines.right":False,"text.color":"#203145","figure.facecolor":"white"})
    directory.mkdir(parents=True, exist_ok=True)

    def save(fig, path, title, note):
        fig.suptitle(title, x=.065, y=.97, ha="left", fontweight="bold", fontsize=17)
        fig.text(.065,.025,note,fontsize=9,color="#536475")
        fig.tight_layout(rect=(.04,.07,.99,.87))
        for ext in ("png","svg"):
            fig.savefig(directory / f"{path}.{ext}",dpi=215)
        plt.close(fig)

    valid = pairs[pairs.complete_valid]
    fig, axes = plt.subplots(1,5,figsize=(15,5.7),sharey=True)
    for (name,label), ax,color in zip(STRATA.items(),axes,COLORS):
        group = valid[valid.stratum.eq(name)].sort_values("pair")
        # Slight horizontal offsets keep coincident transitions visible.
        for offset,row in zip(np.linspace(-.09,.09,len(group)),group.itertuples()):
            ax.plot([offset,1+offset],[row.natural_score,row.enriched_score],
                    color=color,alpha=.65,marker="o",ms=4)
        ax.axhline(4,ls="--",color="#7b8796",lw=1)
        ax.set(xlim=(-.22,1.22),ylim=(.8,5.2),xticks=[0,1],xticklabels=["Natural","2%"],yticks=range(1,6),
               title=label.replace(" · ",chr(10),1)+f"{chr(10)}n={len(group)}")
    axes[0].set_ylabel("Risk score (ordinal 1–5)")
    save(fig,"01_paired_scores","Paired LLM risk scores by sampling stratum",
         f"Each line is one target · {len(valid)}/{len(pairs)} complete valid pairs · dashed line: threshold of 4")

    fig, ax = plt.subplots(figsize=(10.8,5.5))
    for (name,label),color in zip(STRATA.items(),COLORS):
        group = valid[valid.stratum.eq(name)].groupby(["delta_fraud","delta_score"]).size().reset_index(name="n")
        ax.scatter(group.delta_fraud,group.delta_score,s=35+group.n*35,color=color,alpha=.68,label=label)
    ax.axhline(0,color="#8795a5",lw=.8)
    ax.axvline(0,color="#8795a5",lw=.8)
    ax.set(xlabel="Change in retrieved fraud examples (2% minus natural)",
           ylabel="Change in LLM risk score (2% minus natural)",yticks=range(-4,5))
    ax.legend(loc="best",fontsize=8,frameon=False)
    save(fig,"02_evidence_and_score","Additional fraud examples versus LLM score change",
         "Marker area increases with the number of overlapping targets in the same stratum")

    for path,fields,legend,title in (
        ("03_classification_changes",("corrected","new_errors"),("Corrected errors","Introduced errors"),
         "Paired classification corrections and introduced errors"),
        ("04_knn_agreement",("natural_knn_agreement","enriched_knn_agreement"),("Natural","2%"),
         "LLM agreement with the KNN majority"),
    ):
        fig,ax = plt.subplots(figsize=(11.5,5.5))
        y = np.arange(len(summary))
        maximum = max(1,summary[list(fields)].max().max())
        for field,label,offset,color in zip(fields,legend,(-.18,.18),("#2a7880","#a14971")):
            bars = ax.barh(y+offset,summary[field],height=.32,color=color,label=label)
            ax.bar_label(bars,padding=4)
        ax.set(yticks=y,yticklabels=[f"{STRATA[r.stratum]}  (n={r.valid_pairs})" for r in summary.itertuples()],
               xlim=(0,maximum+.8),xlabel="Targets")
        ax.invert_yaxis()
        ax.legend(loc="lower right",frameon=False)
        save(fig,path,title,"Counts among complete valid pairs · stratum counts are descriptive")


def summarize_explanations(trials):
    path = ROOT / "explanation_review.csv"
    if not path.exists():
        return
    codes = ["references_historical_fraud", "invokes_label_frequency",
             "compares_similarity_to_fraud", "unsupported_checkable_claim"]
    review = pd.read_csv(path)
    reviewed = trials.merge(review, on="trial_id", validate="one_to_one")
    if set(reviewed.trial_id) != set(trials.loc[trials.score.notna(), "trial_id"]):
        return
    condition = reviewed.groupby("condition")[codes].agg(["sum", "count"])
    condition.to_csv(ROOT / "explanation_counts.csv")
    changes = []
    for (pair, stratum), rows in reviewed.groupby(["pair", "stratum"]):
        if len(rows) != 2:
            continue
        n = rows.set_index("condition").loc["natural"]
        e = rows.set_index("condition").loc["2%"]
        changes.append({
            "pair": pair, "stratum": stratum,
            **{code + "_change": int(e[code] - n[code]) for code in codes},
        })
    pd.DataFrame(changes).to_csv(ROOT / "explanation_pair_changes.csv", index=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--published", action="store_true", help="Regenerate figures from sanitized tables")
    args = parser.parse_args()
    if args.published:
        source = Path("publication/llm-pairs")
        figures(pd.read_csv(source / "paired_scores.csv"), pd.read_csv(source / "strata_summary.csv"),
                Path("runs/published-llm-figures"))
        return

    trials = load_results()
    pairs = pair_results(trials)
    summary,usage = summarize(pairs,trials)
    tables = {"trial_results":trials.drop(columns="prompt"),"paired_results":pairs,"strata_summary":summary,
              "usage_by_condition":usage,"illustrative_examples":examples(pairs)}
    for name,frame in tables.items():
        frame.to_csv(ROOT / f"{name}.csv",index=False)
    figures(pairs, summary, ROOT / "figures")
    summarize_explanations(trials)
    print(summary.to_string(index=False))
    print(usage.to_string(index=False))


if __name__ == "__main__":
    main()
