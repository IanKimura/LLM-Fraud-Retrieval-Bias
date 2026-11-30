"""Freeze all four Developer stages locally, before collecting outcomes."""

import json
from pathlib import Path

import numpy as np

from fraud_harness.spend import COMPLETION_CAP, CONTEXT, RATES
from scripts.plan_paysim_phase3 import TEMPLATE, render_study, schedule
from scripts.run_paysim_phase3 import PLAN
from scripts.seal_paysim_class_conditional import digest

OUT = Path("runs/paysim-phase3-developer")
SEEDS = (101, 211, 307, 401)
SMALL, LARGE = RATES


def select(pool, labels, counts, previously_sent, original_schedule):
    supported = counts.index[(counts >= 10).all(axis=1)]
    eligible = pool.index[pool.type.isin(supported) & ~pool.index.isin(previously_sent)]
    original = {row["target_id"] for row in original_schedule}
    assert original <= set(eligible)
    rng = np.random.default_rng(52)
    strata = []
    for label, total in ((0, 1500), (1, 500)):
        ids = [int(i) for i in eligible if labels.at[i] == label]
        ordered = list(rng.permutation(ids))
        selected = [i for i in ordered if i in original] + [i for i in ordered if i not in original]
        assert len(selected) >= total
        strata.append(selected[:total])
    legit, fraud = strata
    return eligible, legit[:525] + fraud[:175] + legit[525:] + fraud[175:]


def nested(cohort, legitimate, fraud, seed):
    rng = np.random.default_rng(seed)
    return cohort.loc[list(rng.permutation(cohort.index[cohort.isFraud.eq(0)])[:legitimate])
                      + list(rng.permutation(cohort.index[cohort.isFraud.eq(1)])[:fraud])]


def main():
    if (OUT / "manifest.json").exists():
        raise SystemExit("Frozen Developer manifest already exists")
    old = json.loads((PLAN / "proposal.json").read_text())
    original_schedule = next(d["schedule"] for d in old["designs"] if d["targets"] == 50 and d["design"] == "ACD")
    def select_expanded(pool, labels, counts, previously_sent):
        return select(pool, labels, counts, previously_sent, original_schedule)
    _, _, _, cohort, prompts, _ = render_study(OUT, select_expanded)
    prior = {(r["target_id"], r["configuration"]): r for r in
             map(json.loads, (PLAN / "rendered_prompts.jsonl").read_text().splitlines())}
    for row in original_schedule:
        for condition in "ABCDE":
            key = row["target_id"], condition
            assert prompts[key] == prior[key], key
    repeat = nested(cohort.iloc[:700], 75, 25, 55)
    stages = [
        (cohort.iloc[:700], "ABCDE", SMALL, (42,)),
        (cohort.iloc[700:], "ABCDE", SMALL, (42,)),
        (nested(cohort, 350, 150, 54), "ACD", LARGE, (42,)),
        (repeat, "ACD", SMALL, SEEDS),
    ]
    result = []
    for stage, (sample, conditions, model, seeds) in enumerate(stages, 1):
        orders = schedule(sample, conditions)
        groups = []
        for row in orders:
            runs = []
            for seed in seeds:
                order = row["order"]
                runs.extend({"condition": c, "seed": seed} for c in order)
            groups.append({"target_id": row["target_id"], "runs": runs})
        total = sum(len(g["runs"]) for g in groups)
        usage = old["prior_token_observations"]
        input_rate, output_rate = RATES[model]
        avg_input = sum(prompts[g["target_id"], r["condition"]]["bytes"] for g in groups for r in g["runs"])
        expected = (avg_input * usage["median_input_tokens_per_byte"] * input_rate
                    + total * usage["mean_completion_tokens"] * output_rate) / 10**12
        worst = 2 * total * (CONTEXT * input_rate + COMPLETION_CAP * output_rate) / 10**12
        result.append(dict(stage=stage, model=model, groups=groups, calls=total,
                           fraud=int(sample.isFraud.sum()), expected_usd=expected,
                           context_worst_usd=worst))
    assert [s["calls"] for s in result] == [3500, 6500, 1500, 1200]
    assert [s["fraud"] for s in result] == [175, 325, 150, 25]
    manifest = dict(stages=result, template_sha256=digest(TEMPLATE),
                    prompts_sha256=digest(OUT / "rendered_prompts.jsonl"),
                    cohort_sha256=digest(OUT / "private_cohort.csv"))
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(digest(OUT / "manifest.json"))
    print([{k:v for k,v in s.items() if k != "groups"} for s in result])


if __name__ == "__main__":
    main()
