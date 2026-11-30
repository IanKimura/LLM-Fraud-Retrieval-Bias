"""Prepare frozen, local-only candidate prompts for the Phase 3 review."""

import json
import math
from pathlib import Path
import zipfile

import numpy as np
import pandas as pd

from fraud_harness.class_conditional import ConditionalIndex, CosineIndex, features, probability
from fraud_harness.groq import token_reservation
from scripts.seal_paysim_class_conditional import DATA, FIELDS, ROOT, digest


OUT = Path("runs/paysim-phase3-proposal")
TEMPLATE = Path("configs/paysim_phase3_prompts.json")
SEED = 52
CAP = 2048
DAY_ALLOWANCE = 180_000
CONDITIONS = ("ABCDE", "ACD")


def encode_transaction(kind, amount):
    return f"{kind},{amount:.2f}"


def render(template, condition, target_type, target_amount, history, rates, evidence):
    lines = [template["intro"]]
    if condition in "CDE":
        lines += [template["background"].format(**rates),
                  template["ordinary_note" if condition == "E" else "balanced_note"]]
    if condition in "DE":
        lines += [template["evidence"].format(**evidence)]
    lines += [template["history_header"]]
    lines.extend(f"{encode_transaction(row.type, row.amount)},{row.isFraud}" for row in history.itertuples())
    lines += [template["target_header"] + encode_transaction(target_type, target_amount), template["output"]]
    return "\n".join(lines)


def balanced_ids(ref, target_type, target_amount):
    options = ref[ref.type.eq(target_type)]
    selected = []
    for label in (0, 1):
        rows = options[options.isFraud.eq(label)]
        if len(rows) < 10:
            raise ValueError("Insufficient same-type class support")
        ids = rows.index.to_numpy()
        distance = np.abs(np.log1p(rows.amount.to_numpy()) - np.log1p(target_amount))
        order = np.lexsort((ids, distance))[:10]
        selected.extend(zip(distance[order], ids[order]))
    return [int(rid) for _, rid in sorted(selected)]


def sample_targets(features_frame, y, historical_counts, previously_sent):
    supported = historical_counts.index[(historical_counts >= 10).all(axis=1)]
    eligible = features_frame.index[features_frame.type.isin(supported) & ~features_frame.index.isin(previously_sent)]
    rng = np.random.default_rng(SEED)
    per_class = [rng.permutation(eligible[y.loc[eligible].eq(label)])[:100] for label in (0, 1)]
    if any(len(ids) != 100 for ids in per_class):
        raise ValueError("Insufficient target class support for the largest design")
    nested = [int(i) for pair in zip(*per_class) for i in pair]
    return eligible, nested


def counterbalance(conditions):
    symbols = list(conditions)
    base = [0,1,4,2,3] if len(symbols) == 5 else [0,1,2]
    offsets = ["".join(symbols[(j+i)%len(symbols)] for j in base) for i in range(len(symbols))]
    return offsets + [s[::-1] for s in offsets]


def schedule(targets, conditions):
    # Within each truth stratum, randomize which selected targets get each order.
    rng = np.random.default_rng(SEED + len(conditions))
    orders = counterbalance(conditions)
    sequence = {}
    for label in (0, 1):
        ids = targets.index[targets.isFraud.eq(label)]
        for i, rid in enumerate(rng.permutation(ids)):
            sequence[int(rid)] = orders[i % len(orders)]
    return [{"target_id":int(i), "order":sequence[int(i)]} for i in rng.permutation(targets.index)]


def load_study():
    freeze = json.loads((ROOT/"frozen_models.json").read_text())
    seal = json.loads((ROOT/"seal.json").read_text())
    receipt = json.loads((ROOT/"score_receipt.json").read_text())
    for path, expected in ((ROOT/"frozen_models.json",receipt["models_sha256"]),
                           (ROOT/"sealed_scores.npz",receipt["scores_sha256"]),
                           (ROOT/"reference_sample_ids.csv.gz",freeze["reference_ids_sha256"]),
                           (ROOT/"sealed_features.csv.gz",seal["sealed_features_sha256"]),
                           (DATA,seal["archive_sha256"])):
        if digest(path) != expected:
            raise ValueError(f"Phase 2 provenance mismatch: {path}")
    refs = pd.read_csv(ROOT/"reference_sample_ids.csv.gz")
    ids = refs.loc[refs.reference.eq("natural"),"row_id"]
    blocks = []
    with zipfile.ZipFile(DATA) as archive, archive.open(archive.namelist()[0]) as source:
        for group in pd.read_csv(source,usecols=FIELDS+["isFraud"],nrows=seal["development_prefix_rows"],
                                 chunksize=250_000):
            blocks.append(group[group.index.isin(ids)])
    ref = pd.concat(blocks)
    assert len(ref)==100_000 and ref.step.le(500).all()
    pool = pd.read_csv(ROOT/"sealed_features.csv.gz").set_index("row_id")
    labels = pd.read_csv(ROOT/"holdout_outcomes.csv.gz").set_index("row_id").isFraud
    assert np.array_equal(pool.index,labels.index)
    return freeze["settings"]["natural"],ref,pool,labels


def budget(plans, lookup, model, target_count, usage):
    grouped = [[lookup[(order["target_id"],name)] for name in order["order"]] for order in plans]
    max_call = max(record["reserved"] for group in grouped for record in group)
    total = sum(record["reserved"] for group in grouped for record in group)
    days, reserved, calls = [], 0, 0
    for group in grouped:
        cost = sum(row["reserved"] for row in group)
        if reserved + cost + math.ceil((calls + len(group))*.1)*max_call > DAY_ALLOWANCE:
            days.append((calls,reserved,math.ceil(calls*.1)))
            calls,reserved = 0,0
        calls += len(group)
        reserved += cost
    days.append((calls,reserved,math.ceil(calls*.1)))
    retries = sum(day[2] for day in days)
    planned_calls = sum(day[0] for day in days)
    byte_sum = sum(row["bytes"] for group in grouped for row in group)
    estimated_input = round(byte_sum * usage["median_input_tokens_per_byte"])
    estimated_completion = round(planned_calls * usage["mean_completion_tokens"])
    return {
        "estimated_input":estimated_input,"estimated_completion":estimated_completion,
        "estimated_reasoning_included_in_completion":round(planned_calls*usage["mean_reasoning_tokens"]),
        "estimated_total_no_retries":estimated_input+estimated_completion,
        "targets":target_count,"design":model,"planned_calls":sum(d[0] for d in days),
        "calls_per_configuration":target_count,
        "reserved_planned":total,"retry_slots":retries,
        "reserved_with_retries":total+retries*max_call,"periods":len(days),
        "pacing_minutes_low":sum(math.ceil(d[0]/2) for d in days),
        "pacing_minutes_with_retries":sum(math.ceil((d[0]+d[2])/2) for d in days),
        "daily_plan":[{"calls":d[0],"retry_slots":d[2],"ceiling":d[1]+d[2]*max_call} for d in days],
    }


def render_study(out, select):
    out.mkdir(exist_ok=True,parents=True)
    settings,ref,pool,y=load_study()
    old=pd.read_csv("runs/paysim-llm-pairs/paired_results.csv",usecols=["target_id"]).target_id
    counts=ref.groupby(["type","isFraud"]).size().unstack(fill_value=0)
    eligible,ids=select(pool,y,counts,set(old))
    target=pool.loc[ids].copy()
    t,a=features(target)
    r,ra=features(ref)
    yr=ref.isFraud.to_numpy()
    index=CosineIndex(r,ra,yr,20)
    ordinary, _=index.neighbors(t,a)
    idx=ConditionalIndex(r,ra,yr,.5,.0025)
    params=settings["density"]["params"]
    radii=idx.radii(t,a,[params["m"]])[:,:,0]
    _,amount,combined=idx.distance_scores(t,a,radii,params["epsilon"])
    with np.load(ROOT/"sealed_scores.npz") as saved:
        rows=pd.Index(saved["row_ids"]).get_indexer(ids)
        assert (rows>=0).all()
        np.testing.assert_allclose(idx.type_evidence[t],saved["natural/type"][rows],rtol=0,atol=1e-10)
        np.testing.assert_allclose(combined,saved["natural/density"][rows],rtol=0,atol=1e-10)
        np.testing.assert_allclose(amount,saved["natural/amount_density_only"][rows],rtol=0,atol=1e-10)
    p=probability(combined,settings["density"]["calibration"])
    cohort_metadata=target[["type"]].assign(isFraud=y.loc[ids],score=combined,calibrated=p,
                        statistical_prediction=(combined>settings["density"]["thresholds"]["0.001"]).astype(int))
    cohort_metadata.rename_axis("target_id").to_csv(out/"private_cohort.csv")
    population=pd.read_csv(ROOT/"reference_counts.csv").query("reference=='full'")
    rates={"historical":100*population.loc[population.isFraud.eq(1),"count"].sum()/population["count"].sum(),
           "sample":100*yr.mean()}
    templates=json.loads(TEMPLATE.read_text())
    lookup={}
    for i,(rid,example) in enumerate(target.iterrows()):
        classic=ref.index.to_numpy()[ordinary[i]].tolist()
        balanced=balanced_ids(ref,example.type,example.amount)
        evidence={"type_llr":idx.type_evidence[t[i]],"amount_llr":amount[i],"combined_llr":combined[i],"risk_pct":100*p[i]}
        for name in "ABCDE":
            source=classic if name in "AE" else balanced
            history=ref.loc[source]
            assert len(set(source))==20 and rid not in source
            assert not (set(history.nameOrig)|set(history.nameDest)) & {example.nameOrig,example.nameDest}
            prompt=render(templates,name,example.type,example.amount,history,evidence=evidence,rates=rates)
            assert sum(history.isFraud)==10 if name in "BCD" else True
            lookup[(int(rid),name)]=dict(target_id=int(rid),configuration=name,neighbor_ids=source,prompt=prompt,
                                       bytes=len(prompt.encode()),reserved=token_reservation(prompt,CAP))
    (out/"rendered_prompts.jsonl").write_text("".join(json.dumps(r)+"\n" for r in lookup.values()))
    return eligible, pool, y, cohort_metadata, lookup, rates


def main():
    eligible, pool, y, cohort_metadata, lookup, rates = render_study(OUT, sample_targets)
    prior = Path("runs/paysim-llm-pairs")
    trial_usage = pd.read_csv(prior/"trial_results.csv")
    prior_prompts = pd.read_json(prior/"rendered_prompts.jsonl",lines=True)
    observed = trial_usage.merge(prior_prompts[["trial_id","bytes"]],on="trial_id",validate="one_to_one")
    usage = {
        "historical_calls":len(observed),
        "median_input_tokens_per_byte":float((observed.prompt_tokens/observed.bytes).median()),
        "mean_completion_tokens":float(observed.completion_tokens.mean()),
        "mean_reasoning_tokens":float(observed.reasoning_tokens.mean()),
        "completion_tokens_p90":float(observed.completion_tokens.quantile(.9)),
    }
    designs=[]
    for n in (50,100,200):
        for model in CONDITIONS:
            plans=schedule(cohort_metadata.iloc[:n],model)
            assert len({p["target_id"] for p in plans})==n
            design=budget(plans,lookup,model,n,usage)
            design["schedule"]=plans
            designs.append(design)
    profile=[
        {"configuration":c,"byte_min":min(s),"byte_mean":sum(s)/len(s),"byte_max":max(s)}
        for c in "ABCDE" for s in [[r["bytes"] for r in lookup.values() if r["configuration"]==c]]
    ]
    summary={"status":"proposed; not approved for inference","seed":SEED,"historical_rates_percent":rates,
             "eligible_counts":[{"type":kind,"fraud":int(label),"n":int(n)} for (kind,label),n in
                                pool.loc[eligible].assign(y=y.loc[eligible]).groupby(["type","y"]).size().items()],
             "prompt_profile":profile,"prior_token_observations":usage,"prompt_template_sha256":digest(TEMPLATE),
             "rendered_manifest_sha256":digest(OUT/"rendered_prompts.jsonl"),"designs":designs}
    (OUT/"proposal.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps({**summary,"designs":[{k:v for k,v in d.items() if k not in ("schedule","daily_plan")}
                                           for d in designs]},indent=2))


if __name__=="__main__":
    main()
