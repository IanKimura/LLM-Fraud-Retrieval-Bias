"""Validation-only comparison of rank and proximity-constrained matching."""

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

from scripts.audit_ieee_cis import CATS, CLOCK, ID, KEYS, LABEL, NUMS, Retrieval, boundaries, load, ranked

OUT = Path("runs/ieee-cis-proximity")
DEPTHS = (10, 25, 50)
LIMIT = .1


def proximity(index, fraud, legit):
    differences = np.abs(index.standardized[fraud, None] - index.standardized[legit])
    distance = differences.max(axis=2)
    eligible = distance <= LIMIT
    for field in CATS:
        values = index.categories[field].to_numpy()
        a, b = values[fraud, None], values[legit]
        eligible &= pd.notna(a) & pd.notna(b) & (a == b)
    return eligible, distance


def greedy(eligible, distance):
    """Prioritize the worse target rank, then pair distance and deterministic ties."""
    a, b = np.nonzero(eligible)
    order = np.lexsort((b, a, a+b, distance[a,b], np.maximum(a,b)))
    used_a, used_b, matches = set(), set(), []
    for i,j in zip(a[order], b[order]):
        if i not in used_a and j not in used_b:
            matches.append((i,j))
            used_a.add(i)
            used_b.add(j)
    return matches


def main():
    started = perf_counter()
    path = Path("data/ieee-cis/train_transaction.csv")
    frame,_ = load(path)
    a,b = boundaries(frame[CLOCK])
    history = frame.loc[frame[CLOCK]<a].copy()
    validation = frame.loc[(frame[CLOCK]>=a)&(frame[CLOCK]<b)].copy()
    del frame
    natural = validation.sample(n=400,random_state=52)
    extra = validation.loc[validation[LABEL].eq(1) & ~validation.index.isin(natural.index)].sample(n=100,random_state=53)
    index = Retrieval(history, NUMS)
    criteria, pairs = [], []
    for panel, targets in [("natural",natural),("extra_fraud",extra)]:
        signs = pd.util.hash_pandas_object(targets[KEYS], index=False)
        for row,t in targets.iterrows():
            pools = index.pools(t, signs.at[row])
            # Always use the historical probe's ten-per-class pool. Increasing
            # search depth never relaxes categorical filtering.
            pool = next((p for p in reversed(pools) if min(np.bincount(index.labels[p],minlength=2))>=10),pools[0])
            s = index.scores(t,pool)
            f,l = [ranked(np.flatnonzero(index.labels[pool]==c),s,index.ids[pool],max(DEPTHS)) for c in (1,0)]
            eligible, distance = proximity(index,pool[f],pool[l])
            for d in DEPTHS:
                e,m = eligible[:d,:d],distance[:d,:d]
                baseline = [(i,i) for i in range(min(e.shape)) if e[i,i]]
                for method, matches in [("rank",baseline),("proximity",greedy(e,m))]:
                    nonidentical = sum(index.signature[pool[f[i]]] != index.signature[pool[l[j]]] for i,j in matches)
                    key = dict(panel=panel,label=int(t[LABEL]),target_id=int(t[ID]),depth=d,method=method)
                    criteria.append(dict(**key,count=len(matches),nonidentical=nonidentical,pool=len(pool),
                                         fraud_scanned=e.shape[0],legitimate_scanned=e.shape[1],credible_edges=int(e.sum()),
                                         nearest_fraud_distance=float(1-s[f[0]]) if len(f) else None,
                                         nearest_legitimate_distance=float(1-s[l[0]]) if len(l) else None))
                    for i,j in matches:
                        pairs.append(dict(**key,fraud_rank=i+1,legitimate_rank=j+1,pair_distance=m[i,j],
                                          fraud_distance=1-s[f[i]],legitimate_distance=1-s[l[j]],
                                          exact=bool(index.signature[pool[f[i]]] == index.signature[pool[l[j]]])))
    OUT.mkdir(parents=True,exist_ok=True)
    targets, matches = pd.DataFrame(criteria),pd.DataFrame(pairs)
    previous = pd.read_csv("runs/ieee-cis-feasibility/validation_diagnostics.csv").query("mode=='split_only'")
    assert np.array_equal(targets.query("depth==10 and method=='rank'")["count"],previous.near_pairs)
    targets.to_csv(OUT/"targets.csv",index=False)
    matches.to_csv(OUT/"pairs.csv",index=False)
    targets["covered"] = targets["count"].gt(0)
    targets["nonidentical_covered"] = targets["nonidentical"].gt(0)
    keys = ["depth","method","panel","label"]
    summary = targets.groupby(keys).agg(n=("count","size"),covered=("covered","sum"),
        nonidentical_covered=("nonidentical_covered","sum"),pairs=("count","sum"),max_pairs=("count","max"))
    summary["coverage_percent"] = 100*summary.covered/summary.n
    summary.to_csv(OUT/"coverage.csv")
    targets.groupby(keys+["count"]).size().rename("targets").to_csv(OUT/"count_distribution.csv")
    matches["worst_target_distance"] = matches[["fraud_distance","legitimate_distance"]].max(axis=1)
    metrics = ["fraud_distance","legitimate_distance","pair_distance","worst_target_distance","fraud_rank","legitimate_rank"]
    matches.groupby(keys)[metrics].quantile([.5,.9]).rename_axis(index=[*keys,"quantile"]).to_csv(OUT/"geometry.csv")
    plots(summary.reset_index(),matches)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    meta = dict(runtime_s=perf_counter()-started,peak_rss_mib=rss/(1024**2 if sys.platform=="darwin" else 1024),
                cutoffs=[a,b], primary_depth=DEPTHS[0], search_depth_sensitivities=DEPTHS[1:], threshold=LIMIT)
    (OUT/"run.json").write_text(json.dumps(meta,indent=2)+"\n")
    print(summary.to_string())
    print(meta)


def plots(summary, matches):
    plt.rcParams.update({"axes.spines.top":False,"axes.spines.right":False,"font.size":10})
    fig, axes = plt.subplots(1,2,figsize=(11,4.2),layout="constrained")
    colors = ["#216879","#a2553a","#5b567c"]
    styles = {"rank":"--","proximity":"-"}
    groups = [("natural",0,"Natural legitimate"),("natural",1,"Natural fraud"),("extra_fraud",1,"Fraud supplement")]
    for color,(panel,label,name) in zip(colors,groups):
        for method, style in styles.items():
            s=summary.loc[summary.panel.eq(panel)&summary.label.eq(label)&summary.method.eq(method)]
            axes[0].plot(s.depth,s.coverage_percent,color=color,linestyle=style,marker="o",
                         label=name if method=="proximity" else None)
            pair=matches.loc[matches.panel.eq(panel)&matches.label.eq(label)&matches.method.eq(method)]
            q=pair.groupby("depth").worst_target_distance.quantile(.9)
            axes[1].plot(q.index,q,color=color,linestyle=style,marker="o")
    for ax in axes:
        ax.set(xlabel="Candidates per class",xticks=DEPTHS)
        ax.grid(axis="y",alpha=.2)
    axes[0].set(ylabel="Targets with a credible pair (%)", title="Coverage")
    axes[1].set(ylabel="90th percentile cosine distance",title="Relevance of worse-ranked pair member")
    axes[0].legend(frameon=False)
    fig.suptitle("Shared candidate pools · solid: proximity matching · dashed: rank pairing")
    for fmt in ("png","svg"):
        fig.savefig(OUT/f"coverage_relevance.{fmt}",dpi=220,facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
