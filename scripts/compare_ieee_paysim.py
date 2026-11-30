"""Transfer the PaySim neighborhood matrix to the IEEE-CIS validation window."""

import argparse
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from scripts.audit_ieee_cis import CLOCK, ID, KEYS, LABEL, NUMS, Retrieval, boundaries, load

K = (5, 10, 20, 50)
REFERENCES = {"natural": None, "0.5%": .005, "1%": .01, "2%": .02, "5%": .05, "10%": .10}
OUT = Path("runs/ieee-cis-comparison")


def reference_samples(history, n=100_000):
    rng = np.random.default_rng(42)
    legit, fraud = (rng.permutation(history.index[history[LABEL].eq(c)]) for c in (0, 1))
    for condition, rate in REFERENCES.items():
        count = round(n * (history[LABEL].mean() if rate is None else rate))
        if count > len(fraud) or n-count > len(legit):
            raise ValueError(f"Insufficient unique reference rows for {condition}")
        yield condition, history.loc[np.r_[legit[:n-count], fraud[:count]]]


def summarize(targets):
    return targets.groupby(["reference","k","panel","label"],as_index=False).agg(
        n=("target_id","size"), fraud_share=("fraud_share","mean"),
        homogeneous=("homogeneous","mean"), tied=("tied","mean"),
        strict_misleading=("strict_misleading","mean"), mean_neighbor_value=("mean_neighbor_value","mean"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path)
    args = parser.parse_args()
    started = perf_counter()
    OUT.mkdir(parents=True,exist_ok=True)
    frame, _ = load(args.input)
    a,b = boundaries(frame[CLOCK])
    hist = frame.loc[frame[CLOCK] < a].copy()
    val = frame.loc[(frame[CLOCK] >= a) & (frame[CLOCK] < b)].copy()
    del frame
    natural = val.sample(n=3000,random_state=43)
    remaining = val.loc[~val.index.isin(natural.index)]
    extra = pd.concat([remaining[remaining[LABEL].eq(y)].sample(n=1000,random_state=44+y) for y in (0,1)])
    targets = pd.concat([natural.assign(panel="natural"),extra.assign(panel="enriched")])
    signatures = pd.util.hash_pandas_object(targets[KEYS],index=False)
    fitted = Retrieval(hist, NUMS)
    identifiers, rows, refs = [], [], []
    for condition, ref in reference_samples(hist):
        started_condition = perf_counter()
        index = Retrieval(ref, NUMS, fitted=fitted)
        refs.append(dict(reference=condition, n=len(ref), fraud=int(ref[LABEL].sum())))
        identifiers.extend((condition,int(rid)) for rid in ref[ID])
        for rid,target in targets.iterrows():
            neighbors, scores = index.ordinary_neighbors(target,signatures.at[rid],max(K))
            labels = index.labels[neighbors]
            truth = int(target[LABEL])
            for k in K:
                fraud = int(labels[:k].sum())
                rows.append((condition,k,target.panel,truth,int(target[ID]),fraud/k,fraud in (0,k),
                             fraud*2==k,(fraud*2<k if truth else fraud*2>k),float(scores[:k].mean())))
        print(condition, refs[-1]["fraud"], round(perf_counter()-started_condition,2), flush=True)
    detailed = pd.DataFrame(rows,columns=["reference","k","panel","label","target_id","fraud_share",
                                           "homogeneous","tied","strict_misleading","mean_neighbor_value"])
    detailed.to_csv(OUT/"ieee_targets.csv.gz",index=False)
    pd.DataFrame(identifiers,columns=["reference","target_id"]).to_csv(OUT/"reference_ids.csv.gz",index=False)
    ieee = summarize(detailed).assign(dataset="IEEE-CIS")
    pay = pd.read_csv("runs/paysim-retrieval/class_neighborhoods.csv").query("method == 'cosine'")
    pay = pay[[c for c in ieee if c!="dataset"]].assign(dataset="PaySim")
    combined = pd.concat([pay,ieee],ignore_index=True)
    combined.to_csv(OUT/"dataset_comparison.csv",index=False)
    plots(combined, {r["reference"]: 100 * r["fraud"] / r["n"] for r in refs})
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    info = dict(validation_boundaries=[a,b], reference_counts=refs,
                panels=[dict(panel=p,label=int(y),n=int(n)) for (p,y),n in targets.groupby(["panel",LABEL]).size().items()],
                runtime_s=perf_counter()-started,peak_rss_mib=peak/(1024**2 if sys.platform=="darwin" else 1024))
    (OUT/"run.json").write_text(json.dumps(info,indent=2)+"\n")
    print(json.dumps(info,indent=2))


def plots(data, ieee_rates):
    plt.rcParams.update({"axes.spines.top":False,"axes.spines.right":False,"font.size":10})
    colors = {"PaySim":"#9c5134","IEEE-CIS":"#226979"}
    fig, axes = plt.subplots(1,2,figsize=(10,4.1),layout="constrained")
    for ax, measure, title in zip(axes,["strict_misleading","fraud_share"],
                                  ["Misleading-majority rate","Mean fraction of retrieved fraud"]):
        sub = data.query("panel == 'enriched' and reference == 'natural'").sort_values("k")
        for (dataset,label), part in sub.groupby(["dataset","label"]):
            ax.plot(part.k,part[measure]*100,marker="o",color=colors[dataset],
                    ls="-" if label else "--",label=f"{dataset} · {'fraud' if label else 'legitimate'}")
        ax.set(title=title, xlabel="Neighborhood size k",ylabel="Percent",xticks=K,ylim=(-1,102))
        ax.grid(axis="y",alpha=.2)
    axes[1].legend(frameon=False,fontsize=9)
    save(fig,"natural_reference_by_size")
    fig,ax = plt.subplots(figsize=(8.4,4.3),layout="constrained")
    sub = data.query("panel == 'enriched' and k == 20 and label == 1")
    for dataset, part in sub.groupby("dataset"):
        pay_rates = json.loads(Path("runs/paysim-retrieval/run_metadata.json").read_text())["reference_counts"]
        ordinals = ({c:100*v["fraud_prevalence"] for c,v in pay_rates.items()}
                    if dataset == "PaySim" else ieee_rates)
        part = part.assign(rate=part.reference.map(ordinals)).sort_values("rate")
        ax.plot(part.rate,part.strict_misleading*100,marker="o",label=dataset,color=colors[dataset])
        natural = part[part.reference.eq("natural")]
        ax.scatter(natural.rate,natural.strict_misleading*100,s=115,facecolors="none",edgecolors=colors[dataset])
    ax.set(xscale="log",xlabel="Reference fraud prevalence (%)",ylabel="Misleading-majority rate (%)",
           title="Fraud targets at k=20 · circles mark natural reference")
    ax.grid(axis="y",alpha=.2)
    ax.legend(frameon=False)
    save(fig,"reference_prevalence_k20")


def save(fig, name):
    for fmt in ("png","svg"):
        fig.savefig(OUT/f"{name}.{fmt}",dpi=220,facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
