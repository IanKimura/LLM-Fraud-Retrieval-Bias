"""Select and freeze local classifiers, then score the sealed features without outcomes."""

import argparse
import json
from pathlib import Path
import platform
import resource
from time import perf_counter
import zipfile

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

from fraud_harness.class_conditional import (
    ConditionalIndex, CosineIndex, TYPES, calibrate, design, features, operating_threshold,
)
from scripts.seal_paysim_class_conditional import DATA, FIELDS, OLD, ROOT, digest


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def read_inputs():
    seal = json.loads((ROOT / "seal.json").read_text())
    for path, key in ((ROOT / "protocol.json", "protocol_sha256"),
                      (ROOT / "sealed_features.csv.gz", "sealed_features_sha256"),
                      (DATA, "archive_sha256"), (OLD, "excluded_prior_panels_sha256")):
        if digest(path) != seal[key]:
            raise ValueError(f"Seal verification failed for {path}")
    config = json.loads((ROOT / "protocol.json").read_text())
    target = pd.read_csv(ROOT / "sealed_features.csv.gz").set_index("row_id")
    assert "isFraud" not in target
    with zipfile.ZipFile(DATA) as archive, archive.open(archive.namelist()[0]) as source:
        development = pd.read_csv(source, usecols=FIELDS+["isFraud"], nrows=seal["development_prefix_rows"],
                                  dtype={"step":"int16", "type":"category", "isFraud":"int8"})
    assert development.step.le(600).all() and len(development) == seal["development_prefix_rows"]
    validation = development[development.step.gt(500)].copy()
    counts = {
        name: {str(label): int(count) for label, count in validation.loc[
            validation.step.between(*config["splits"][name]), "isFraud"].value_counts().items()}
        for name in ("select", "calibrate", "threshold")
    }
    if any(set(count) != {"0", "1"} for count in counts.values()):
        raise ValueError(f"Validation class support failure: {counts}")
    excluded = set(target.nameOrig) | set(target.nameDest) | set(validation.nameOrig) | set(validation.nameDest)
    ref = development.loc[
        development.step.le(500) & ~development.nameOrig.isin(excluded) & ~development.nameDest.isin(excluded),
        ["type", "amount", "isFraud"],
    ].copy()
    return config, target, validation, ref, counts


def sample_references(reference, config):
    rng = np.random.default_rng(config["seed"])
    fraud = rng.permutation(reference.index[reference.isFraud.eq(1)])
    legit = rng.choice(reference.index[reference.isFraud.eq(0)], config["reference_size"], replace=False)
    thresholds = {
        "natural": round(reference.isFraud.mean() * config["reference_size"]),
        "enriched": round(config["enriched_fraud_share"] * config["reference_size"]),
    }
    return {
        **{name: reference.loc[np.sort(np.r_[fraud[:count], legit[:config["reference_size"]-count]])]
           for name, count in thresholds.items()},
        "full": reference,
    }


def recall_at(scores, y, target_fpr):
    threshold, budget = operating_threshold(y, scores, target_fpr)
    pred = scores > threshold
    return int((pred & y).sum()), int((pred & ~y).sum()), threshold, budget


def statistical_scores(ref, query, config, selection=None):
    assert "isFraud" not in query
    rt, ra = features(ref)
    y = ref.isFraud.to_numpy(dtype=bool)
    t, a = features(query)
    start = perf_counter()
    cosine = CosineIndex(rt, ra, y, config["k"])
    ordinary, weighted = cosine.scores(t, a)
    runtime = {"cosine_seconds": perf_counter()-start}
    start = perf_counter()
    idx = ConditionalIndex(rt, ra, y, config["type_alpha"], config["kde_grid_step"])
    radii = idx.radii(t, a, config["m"])
    scores = {"type": [({}, idx.type_evidence[t])], "knn": [({}, ordinary)], "weighted_knn": [({}, weighted)]}
    for method, output_ix in (("relative", 0), ("density", 2)):
        specs = [{"m":m,"epsilon":eps} for m in config["m"] for eps in config["radius_floor"]]
        if selection is not None:
            specs = [selection[method]["params"]]
        scores[method] = [(spec, idx.distance_scores(
            t, a, radii[:,:,config["m"].index(spec["m"])], spec["epsilon"])[output_ix]) for spec in specs]
    scores["kde"] = [(spec, idx.kde(t, a, spec["bandwidth"]))
                     for spec in ([selection["kde"]["params"]] if selection else
                                  [{"bandwidth":h} for h in config["kde_bandwidth"]])]
    runtime["class_conditional_seconds"] = perf_counter()-start
    start = perf_counter()
    mean, sd = ra.mean(), ra.std()
    x, x_target = design(rt, (ra-mean)/sd), design(t, (a-mean)/sd)
    grids = {"logistic": [{"C":c} for c in config["logistic_c"]],
             "boosting": [{"max_leaf_nodes":leaves} for leaves in config["boosting_leaves"]]}
    for name, grid in grids.items():
        estimates = []
        for params in ([selection[name]["params"]] if selection else grid):
            kwargs = dict(random_state=config["seed"])
            if name == "logistic":
                model = LogisticRegression(**kwargs, **params, max_iter=300)
            else:
                model = HistGradientBoostingClassifier(**kwargs, **params, learning_rate=.1, l2_regularization=1.,
                     max_iter=config["boosting_max_iter"], early_stopping=False, min_samples_leaf=20)
            model.fit(x,y)
            estimates.append((params,model.decision_function(x_target)))
        scores[name] = estimates
    runtime["discriminative_seconds"] = perf_counter()-start
    return scores, idx, radii, runtime


def extras(scores, idx, radii, query, config, spec):
    t,a = features(query)
    chosen = radii[:,:,config["m"].index(spec["m"])]
    _, amount, _ = idx.distance_scores(t, a, chosen, spec["epsilon"])
    scores["amount_density_only"] = [(spec, amount)]
    scores["knn_majority"] = scores["knn"]
    diagnostics = []
    for kind, name in enumerate(TYPES):
        masks = t == kind
        items = chosen[masks]
        diagnostics.append({"type":name,"queries":int(masks.sum()),
                            "unsupported":int((~np.isfinite(items).all(axis=1)).sum()),
                            "zero_legitimate_radius":int((items[:,0]==0).sum()),
                            "zero_fraud_radius":int((items[:,1]==0).sum()),
                            "below_floor_legitimate":int((items[:,0]<spec["epsilon"]).sum()),
                            "below_floor_fraud":int((items[:,1]<spec["epsilon"]).sum())})
    return diagnostics


def train_validate(refs, val, config, counts, start):
    if (ROOT / "frozen_models.json").exists():
        raise SystemExit("Validation has already frozen a configuration")
    truth = val.isFraud.to_numpy(dtype=bool)
    masks = {name:val.step.between(*config["splits"][name]).to_numpy() for name in counts}
    freeze, records, validation_points, runtimes = {}, [], [], {}
    for reference, ref in refs.items():
        scores, idx, radii, elapsed = statistical_scores(ref,val.drop(columns="isFraud"),config)
        settings = {}
        sel = masks["select"]
        for method, options in scores.items():
            rankings = []
            for sequence, (params, score) in enumerate(options):
                tp, fp, threshold, budget = recall_at(score[sel],truth[sel],config["metric_primary_fpr"])
                records.append(dict(reference=reference,method=method,params=json.dumps(params),
                                    tp=tp,fp=fp,threshold=threshold,fp_budget=budget,order=sequence))
                rankings.append((-tp,fp,sequence))
            best = min(rankings)[2]
            settings[method] = {"params":options[best][0]}
            scores[method] = [options[best]]
        extras(scores,idx,radii,val,config,settings["density"]["params"])
        cal, thresh = masks["calibrate"], masks["threshold"]
        for method, [(params, score)] in scores.items():
            calibration = calibrate(score[cal],truth[cal])
            thresholds = {}
            for fpr in config["operating_fprs"]:
                tp, fp, boundary, budget = recall_at(score[thresh],truth[thresh],fpr)
                if method == "knn_majority":
                    boundary = .5
                    prediction = score[thresh] > boundary
                    tp = int((prediction & truth[thresh]).sum())
                    fp = int((prediction & ~truth[thresh]).sum())
                thresholds[str(fpr)] = boundary
                validation_points.append(dict(reference=reference,method=method,target_fpr=fpr, tp=tp,fp=fp,
                                              fp_budget=budget,threshold=boundary,
                                              positive_count=int(truth[thresh].sum()),
                                              negative_count=int((~truth[thresh]).sum())))
            settings[method] = dict(params=params, calibration=calibration, thresholds=thresholds)
        runtimes[reference] = elapsed
        freeze[reference] = settings
        print(reference, "validated", elapsed, flush=True)
    pd.DataFrame(records).to_csv(ROOT/"validation_grid.csv",index=False)
    pd.DataFrame(validation_points).to_csv(ROOT/"validation_operating_points.csv",index=False)
    dump(ROOT/"frozen_models.json", {"settings":freeze,"protocol_sha256":digest(ROOT/"protocol.json"),
                                     "seal_sha256":digest(ROOT/"seal.json"),"validation_support":counts,
                                     "model_source_sha256":digest(Path("fraud_harness/class_conditional.py")),
                                     "runner_sha256":digest(Path(__file__)),
                                     "reference_ids_sha256":digest(ROOT/"reference_sample_ids.csv.gz")})
    dump(ROOT/"validation_runtime.json", {"components":runtimes,"seconds":perf_counter()-start,"peak_rss":rss()})


def rss():
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value if platform.system() == "Darwin" else value*1024


def score_holdout(refs, target, config, start):
    frozen_file = ROOT/"frozen_models.json"
    frozen = json.loads(frozen_file.read_text())
    for file, key in ((ROOT/"protocol.json","protocol_sha256"),(ROOT/"seal.json","seal_sha256"),
                      (Path("fraud_harness/class_conditional.py"),"model_source_sha256"),
                      (Path(__file__),"runner_sha256"),
                      (ROOT/"reference_sample_ids.csv.gz","reference_ids_sha256")):
        assert digest(file) == frozen[key]
    runtime, outputs, diagnostics, curves = {}, {}, [], []
    for reference, ref in refs.items():
        selection = frozen["settings"][reference]
        scores, idx, radii, elapsed = statistical_scores(ref,target,config,selection)
        spec = selection["density"]["params"]
        diagnostics.extend({"reference":reference, **row} for row in extras(scores,idx,radii,target,config,spec))
        for method, [(_, score)] in scores.items():
            assert np.isfinite(score).all()
            outputs[f"{reference}/{method}"] = score
        for name in ("CASH_OUT","TRANSFER"):
            t = np.full(500,TYPES.index(name))
            a = np.linspace(0,19,len(t))
            r = idx.radii(t,a,[spec["m"]])[:,:,0]
            _, amount, combined = idx.distance_scores(t,a,r,spec["epsilon"])
            curves.extend(zip([reference]*len(t),[name]*len(t),a,amount,combined))
        runtime[reference] = elapsed
        print(reference, "scored from sealed features", elapsed, flush=True)
    pd.DataFrame(diagnostics).to_csv(ROOT/"stability.csv",index=False)
    pd.DataFrame(curves,columns=["reference","type","log_amount","amount_log_ratio","combined_log_ratio"]).to_csv(
        ROOT/"likelihood_curves.csv",index=False)
    np.savez_compressed(ROOT/"sealed_scores.npz", row_ids=target.index.to_numpy(), **outputs)
    dump(ROOT/"score_receipt.json", {"models_sha256":digest(frozen_file),"scores_sha256":digest(ROOT/"sealed_scores.npz"),
                                    "seconds":perf_counter()-start,"components":runtime,"peak_rss":rss()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["validate","score"])
    phase = parser.parse_args().phase
    start = perf_counter()
    config,target,val,ref,counts = read_inputs()
    refs = sample_references(ref,config)
    counts_table = pd.concat([r.groupby(["type","isFraud"],observed=False).size().rename("count").reset_index()
                              .assign(reference=name) for name,r in refs.items()],ignore_index=True)
    counts_table.to_csv(ROOT/"reference_counts.csv",index=False)
    pd.DataFrame({"reference":name,"row_id":rid} for name,r in refs.items() if name != "full"
                 for rid in r.index).to_csv(ROOT/"reference_sample_ids.csv.gz",index=False,
                                           compression={"method":"gzip","mtime":0})
    dump(ROOT/"validation_support.json",counts)
    print("Validation support",counts,flush=True)
    with threadpool_limits(limits=4):
        if phase == "validate":
            train_validate(refs,val,config,counts,start)
        else:
            score_holdout(refs,target,config,start)


if __name__ == "__main__":
    main()
