"""Compare target similarity for natural and balanced histories using saved prompts."""

import json
import resource
import sys
from time import perf_counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from scripts.compare_ieee_paysim import OUT, save
from scripts.plan_paysim_phase3 import load_study
from scripts.run_paysim_phase3 import PLAN


def main():
    started = perf_counter()
    _, ref, pool, y = load_study()
    ref_amount = np.log1p(ref.amount)
    center, scale = ref_amount.mean(), ref_amount.std(ddof=0)
    rows = []
    for row in map(json.loads, (PLAN/"rendered_prompts.jsonl").read_text().splitlines()):
        condition = row["configuration"]
        if condition not in ("A","B"):
            continue
        rid = row["target_id"]
        near = ref.loc[row["neighbor_ids"]]
        z = (np.log1p(pool.at[rid,"amount"])-center)/scale
        zh = (np.log1p(near.amount.to_numpy())-center)/scale
        same_type = near.type.eq(pool.at[rid,"type"]).to_numpy(dtype=float)
        cosine = (same_type+z*zh)/(np.sqrt(1+z*z)*np.sqrt(1+zh*zh))
        rows.append((rid,int(y.at[rid]),condition,float(cosine.mean())))
    a = pd.DataFrame(rows,columns=["target_id","label","condition","similarity"])
    p = a.pivot(index=["target_id","label"],columns="condition",values="similarity").reset_index()
    p["loss"] = p.A-p.B
    p["dataset"] = "PaySim"
    audit = pd.read_csv("runs/ieee-cis-feasibility/validation_diagnostics.csv")
    audit = audit.query("mode == 'split_only' and panel == 'natural'")
    i = audit.rename(columns={"target_class":"label","similarity_loss":"loss"}).assign(dataset="IEEE-CIS")
    combined = pd.concat([p[["dataset","label","loss"]],i[["dataset","label","loss"]]])
    summary = combined.groupby(["dataset","label"]).loss.agg(
        n="size", median="median", p10=lambda s:s.quantile(.1),p90=lambda s:s.quantile(.9))
    summary.to_csv(OUT/"balanced_similarity_comparison.csv")
    print(summary.to_string())
    fig,ax=plt.subplots(figsize=(8.5,4.3),layout="constrained")
    labels = []
    for position, ((dataset,label),r) in enumerate(summary.iterrows()):
        color = "#226979" if dataset == "IEEE-CIS" else "#9c5134"
        ax.hlines(position,r.p10,r.p90,color=color,lw=2)
        ax.scatter(r["median"],position,color=color,zorder=2)
        labels.append(f"{dataset} · {'fraud' if label else 'legitimate'} (n={int(r.n)})")
    ax.axvline(0,color="grey",ls="--",lw=1)
    ax.set(yticks=range(len(labels)),yticklabels=labels,
           xlabel="Ordinary minus balanced mean cosine similarity",
           title="Balanced retrieval trade-off · median and 10th–90th percentiles")
    ax.grid(axis="x",alpha=.2)
    save(fig,"balanced_similarity")
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    info = dict(runtime_s=perf_counter()-started, peak_rss_mib=rss/(1024**2 if sys.platform=="darwin" else 1024))
    (OUT/"balanced_geometry_run.json").write_text(json.dumps(info,indent=2)+"\n")
    print(info)


if __name__ == "__main__":
    main()
