"""Local IEEE-CIS development audit and cosine retrieval feasibility probe."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import resource
import sys
from time import perf_counter
from zipfile import ZipFile

import numpy as np
import pandas as pd

CLOCK, LABEL, ID = "TransactionDT", "isFraud", "TransactionID"
CATS = ["card1", "card2", "addr1", "P_emaildomain", "card6"]
NUMS = ["TransactionAmt", "C13", "C14", "C1"]
FEATURES = [CLOCK, *NUMS, *CATS]
KEYS = [*NUMS, *CATS]


def load(path):
    fields = [ID, LABEL, *FEATURES]
    if path.suffix.lower() != ".zip":
        with path.open(newline="") as file:
            columns = len(next(csv.reader(file)))
        return pd.read_csv(path, usecols=fields), columns
    with ZipFile(path) as archive:
        members = [s for s in archive.namelist() if Path(s).name == "train_transaction.csv"]
        if len(members) != 1:
            raise ValueError("Expected one train_transaction.csv entry")
        with archive.open(members[0]) as file:
            columns = len(next(csv.reader([file.readline().decode("utf-8-sig")])))
        with archive.open(members[0]) as file:
            return pd.read_csv(file, usecols=fields), columns


def boundaries(clock):
    ticks = np.sort(clock.to_numpy())
    a, b = (ticks[int(len(ticks) * p)] for p in (.60, .80))
    if a == b or ticks[0] == a:
        raise ValueError("Insufficient distinct timestamps at the proposed cutoffs")
    return int(a), int(b)


def ranked(indices, scores, ids, k):
    if len(indices) > k:
        values = scores[indices]
        cutoff = np.partition(values, len(values)-k)[len(values)-k]
        indices = indices[values >= cutoff]
    return indices[np.lexsort((ids[indices], -scores[indices]))[:k]]


class Retrieval:
    def __init__(self, historical, numeric, fitted=None):
        self.numeric = numeric
        if fitted is None:
            raw = historical[numeric]
            self.median = raw.median().fillna(0)
            filled = raw.fillna(self.median)
            self.mean = filled.mean()
            self.scale = filled.std(ddof=0).replace(0, 1)
        else:
            self.median, self.mean, self.scale = fitted.median, fitted.mean, fitted.scale
        self.standardized = self.transform(historical)
        norms = np.linalg.norm(self.standardized, axis=1, keepdims=True)
        self.normed = self.standardized / np.where(norms > 0, norms, 1)
        self.categories = historical[CATS]
        self.values = {c: {v: np.asarray(indices) for v, indices in
                           historical.groupby(c, sort=False).indices.items()} for c in CATS}
        self.ids = historical[ID].to_numpy()
        self.labels = historical[LABEL].to_numpy()
        self.signature = pd.util.hash_pandas_object(historical[KEYS], index=False).to_numpy()

    def transform(self, frame):
        return ((frame[self.numeric].fillna(self.median) - self.mean) / self.scale).to_numpy()

    def pools(self, target, signature):
        candidates = np.flatnonzero(self.signature != signature)
        pools = [candidates]
        for c in CATS:
            v = target[c]
            if pd.isna(v):
                continue
            match = self.values[c].get(v)
            if match is None:
                break
            narrowed = np.intersect1d(pools[-1], match, assume_unique=True)
            if not len(narrowed):
                break
            pools.append(narrowed)
        return pools

    def scores(self, target, indices):
        z = ((target[self.numeric].astype(float).fillna(self.median) - self.mean) / self.scale).to_numpy(dtype=float)
        norm = np.linalg.norm(z)
        return self.normed[indices] @ (z / norm) if norm else np.zeros(len(indices))

    def ordinary_neighbors(self, target, signature, k):
        pools = self.pools(target, signature)
        candidates = next((p for p in reversed(pools) if len(p) >= k), pools[0])
        scores = self.scores(target, candidates)
        top = ranked(np.arange(len(candidates)), scores, self.ids[candidates], k)
        return candidates[top], scores[top]

    def probe(self, target, signature, k=20):
        pools = self.pools(target, signature)
        # Preserve the deepest nonempty bucket and report its coverage separately.
        base = pools[-1]
        # A k-floor backoff restores typical top-k coverage without padding.
        ordinary = next((p for p in reversed(pools) if len(p) >= k), pools[0])
        m = k // 2
        same_counts = np.bincount(self.labels[ordinary], minlength=2)
        balanced = next((p for p in reversed(pools) if min(np.bincount(self.labels[p], minlength=2)) >= m),
                        pools[0])
        scores = self.scores(target, np.arange(len(self.ids)))
        strict_top = ranked(base, scores, self.ids, k)
        top = ranked(ordinary, scores, self.ids, k)
        same_pool_balanced = (np.concatenate([ranked(ordinary[self.labels[ordinary] == label], scores,
                                                      self.ids, m) for label in (0, 1)])
                              if min(same_counts) >= m else np.array([], dtype=int))
        fraud = ranked(balanced[self.labels[balanced] == 1], scores, self.ids, m)
        legit = ranked(balanced[self.labels[balanced] == 0], scores, self.ids, m)
        n = min(len(fraud), len(legit))
        a, b = fraud[:n], legit[:n]
        diffs = np.abs(self.standardized[a] - self.standardized[b])
        # Pair by target rank for inspection. Raw category differences and missing
        # values are kept distinct from the imputed standardized numerical probe.
        near = (diffs <= .1).all(axis=1)
        mismatches = {}
        for c in CATS:
            values = self.categories[c].to_numpy()
            va, vb = values[a], values[b]
            both = pd.notna(va) & pd.notna(vb)
            match = both & (va == vb)
            near &= match
            mismatches[f"observed_mismatches_{c}"] = int((both & ~match).sum())
            mismatches[f"missing_in_either_{c}"] = int((~both).sum())
        def mean(indices):
            return float(scores[indices].mean()) if len(indices) else None
        def best(indices):
            return float(1-scores[indices[0]]) if len(indices) else None
        record = dict(strict_pool=len(base), strict_fraud=int(self.labels[base].sum()),
                      strict_k_found=len(strict_top), strict_mean_similarity=mean(strict_top),
                      strict_retrieved_fraud_share=float(self.labels[strict_top].mean()) if len(strict_top) else None,
                      ordinary_pool=len(ordinary),
                      ordinary_fraud=int(same_counts[1]), balanced_pool=len(balanced), k_found=len(top),
                      ordinary_mean=mean(top), balanced_mean=mean(np.r_[a,b]),
                      same_pool_balanced_mean=mean(same_pool_balanced),
                      same_pool_ten_each=bool(min(same_counts)>=m), pairs=n,
                      fraud_distance=best(fraud), legitimate_distance=best(legit),
                      exact_pairs=int((self.signature[a] == self.signature[b]).sum()),
                      near_pairs=int(near.sum()))
        record.update({f"mean_abs_z_delta_{f}": float(diffs[:,j].mean()) if n else None
                       for j, f in enumerate(self.numeric)})
        record.update(mismatches)
        return record, [(int(self.ids[u]),int(self.ids[v])) for u,v in zip(a,b)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, default=Path("runs/ieee-cis-feasibility"))
    args = parser.parse_args()
    if not args.input.is_file():
        parser.error("Supply the authorized Kaggle train_transaction.csv or its ZIP file")
    if not args.output.resolve().is_relative_to(Path("runs").resolve()):
        parser.error("Use a local output path under ignored runs/")
    args.output.mkdir(parents=True,exist_ok=True)
    started = perf_counter()
    with args.input.open("rb") as handle:
        fingerprint = hashlib.file_digest(handle, "sha256").hexdigest()
    frame, source_columns = load(args.input)
    if frame[CLOCK].isna().any():
        raise ValueError("Missing TransactionDT prevents safe chronological partitioning")
    a,b = boundaries(frame[CLOCK])
    hist = frame.loc[frame[CLOCK] < a].copy()
    val = frame.loc[(frame[CLOCK] >= a) & (frame[CLOCK] < b)].copy()
    eval_count = int((frame[CLOCK] >= b).sum())
    selected_columns = len(frame.columns)
    dtype = frame[FEATURES].dtypes.astype(str)
    del frame
    dev = pd.concat([hist,val],ignore_index=True)
    if dev[ID].duplicated().any() or not dev[LABEL].isin([0,1]).all():
        raise ValueError("Development ID uniqueness or binary outcome check failed")
    stats = []
    for name in FEATURES:
        for label, rows in [("all",dev), *dev.groupby(LABEL)]:
            s = rows[name]
            r = dict(feature=name,label=label,dtype=dtype[name],missing=int(s.isna().sum()),
                     unique=int(s.nunique()),n=len(s))
            if name not in CATS:
                r.update(s.quantile([0,.25,.5,.75,1]).rename({0:"min",.25:"p25",.5:"median",.75:"p75",1:"max"}))
            else:
                r["mode_share"] = s.value_counts(dropna=True,normalize=True).max()
            stats.append(r)
    pd.DataFrame(stats).to_csv(args.output/"feature_audit.csv",index=False)
    temporal = dev.groupby(dev[CLOCK]//604800)[LABEL].agg(rows="size",fraud="sum",rate="mean")
    temporal.to_csv(args.output/"weekly_development.csv",index_label="elapsed_week")
    hist_sig = pd.util.hash_pandas_object(hist[KEYS],index=False)
    val_sig = pd.util.hash_pandas_object(val[KEYS],index=False)
    proxy = ["card1", "card2", "addr1"]
    hproxy = pd.util.hash_pandas_object(hist[proxy].dropna(),index=False)
    vproxy = pd.util.hash_pandas_object(val[proxy].dropna(),index=False)
    signature_labels = pd.DataFrame({"key":hist_sig,"label":hist[LABEL]}).groupby("key").label.nunique()
    summary = dict(input_sha256=fingerprint, selected_columns=selected_columns, source_columns=source_columns,
                   rows=len(dev)+eval_count, historical_rows=len(hist),
                   validation_rows=len(val), sealed_rows=eval_count, boundaries=[a,b],
                   history_fraud=int(hist[LABEL].sum()), validation_fraud=int(val[LABEL].sum()),
                   duplicate_feature_rows=int(hist_sig.duplicated(keep=False).sum()),
                   conflicting_history_feature_groups=int((signature_labels>1).sum()),
                   full_feature_duplicates_including_time=int(dev[FEATURES].duplicated(keep=False).sum()),
                   validation_exact_history_matches=int(val_sig.isin(hist_sig).sum()),
                   validation_complete_proxy_rows=len(vproxy),
                   validation_proxy_matches=int(vproxy.isin(hproxy).sum()))
    del dev
    sample = val.sample(n=min(400,len(val)),random_state=52)
    extra = val.loc[val[LABEL].eq(1) & ~val.index.isin(sample.index)]
    extra = extra.sample(n=min(100,len(extra)),random_state=53)
    results, examples = [], []
    for numeric in [NUMS, [CLOCK,*NUMS]]:
        index = Retrieval(hist,numeric)
        for panel, targets in [("natural",sample),("extra_fraud",extra)]:
            for rid, target in targets.iterrows():
                row,pairs = index.probe(target,val_sig.at[rid])
                mode = "with_time" if CLOCK in numeric else "split_only"
                results.append(dict(panel=panel,mode=mode,target_class=int(target[LABEL]),**row))
                if panel == "natural" and mode == "split_only" and pairs and len(examples)<3:
                    examples.append(dict(target_id=int(target[ID]), fraud_legitimate_ids=pairs))
    diagnostics = pd.DataFrame(results)
    diagnostics["similarity_loss"] = diagnostics.ordinary_mean - diagnostics.balanced_mean
    diagnostics["same_pool_similarity_loss"] = diagnostics.ordinary_mean - diagnostics.same_pool_balanced_mean
    diagnostics["ten_pairs"] = diagnostics.pairs.eq(10)
    diagnostics.to_csv(args.output/"validation_diagnostics.csv",index=False)
    diagnostics.groupby(["mode","panel","target_class"])[
        ["strict_pool","strict_fraud","ordinary_pool","balanced_pool","fraud_distance","legitimate_distance",
         "ordinary_mean","balanced_mean","similarity_loss","same_pool_similarity_loss","ten_pairs","same_pool_ten_each","exact_pairs","near_pairs"]
    ].agg(["size","mean","median"]).to_csv(args.output/"validation_summary.csv")
    (args.output/"private_example_ids.json").write_text(json.dumps(examples,indent=2)+"\n")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1,2,figsize=(9,3.6),layout="constrained")
    axes[0].plot(temporal.index,temporal.rate*100,color="#216879",marker=".")
    axes[0].set(xlabel="Elapsed week",ylabel="Fraud (%)",title="Development prevalence")
    natural = diagnostics.query("mode == 'split_only' and panel == 'natural'")
    distances = [natural[c].dropna() for c in ["fraud_distance","legitimate_distance"]]
    axes[1].boxplot(distances)
    axes[1].set(xticklabels=["Fraud","Legitimate"],ylabel="Cosine distance",title="Nearest reference neighbor")
    for fmt in ["png","svg"]:
        fig.savefig(args.output/f"development_diagnostics.{fmt}",dpi=200)
    plt.close(fig)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    summary.update(runtime_s=perf_counter()-started,peak_rss_mib=peak/(1024**2 if sys.platform=="darwin" else 1024))
    (args.output/"audit.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps(summary,indent=2))


if __name__ == "__main__":
    main()
