# Beyond Majority Voting
## Class-conditional evidence for retrieval-augmented fraud detection

An empirical extension of FinFRE-RAG · UCLA STAT 425

Retrieved examples can look similar to a fraudulent transaction while carrying a mostly legitimate label distribution. We study that failure in PaySim, a simulated mobile-money dataset. The completed project traces it from retrieval geometry to class-conditional likelihood evidence, then tests whether that evidence helps an LLM classify transactions.

[Research summary and presentation figures](PAYSIM_RESEARCH_SUMMARY.md) · [Reproduction guide](docs/REPRODUCIBILITY.md) · [Artifact inventory](docs/ARTIFACTS.md) · [Research history](RESEARCH_PLAN.md)

| Stage | Design and finding |
|---|---|
| [Initial retrieval study](publication/retrieval/) | In the class-enriched evaluation panel, **88.3%** of fraud targets had a strictly legitimate majority at k=20 under the natural reference. A 2% fraud reference reduced that to **77.6%**. Validation selected zero boost for both odds-lift variants. |
| [Phase 1 · Feasibility](publication/phase-1/) | Factor transaction type and log amount, then estimate amount density within type and class. Historical sorted-radius lookups matched all **64** brute-force checks. Zero radii motivated a radius floor. |
| [Phase 2 · Statistical evaluation](publication/phase-2/) | On **98,245 previously unscored rows** from an already characterized period, natural-reference density recovered **106 frauds with 88 false positives**, versus **93 and 45** for natural tuned KNN. Recall improved **2.39 percentage points** (paired 95% CI **0.92–3.87**) at the validation-targeted operating point. Realized FPR increased by **0.044 points**. |
| [Phase 3 · Downstream LLM](publication/phase-3/) | On **196 complete C/D pairs**, adding frozen statistical evidence to identical histories and prevalence wording increased recall **10.31 pp** (paired 95% CI **4.12–17.53**), with one additional false positive. The augmented LLM and statistical-only classifier both achieved **64.5% balanced accuracy**. The statistical classifier had higher ROC-AUC (**.827 vs .720**). |

![Paired effect of adding statistical evidence](publication/phase-3/primary_paired_effects.png)

## Method and interpretation

The project uses only transaction type and log-transformed amount. Phase 2 combines smoothed class-conditional type frequencies with nearest-neighbor amount densities, using a boundary correction and radius floor. Models, calibration, and thresholds were frozen on distinct chronological validation segments before residual outcomes were opened. Phase 3 tested five prompt conditions on 200 stratified targets with GPT-OSS-20B and a fixed score threshold. Four responses in condition C truncated and remain missing.

The evidence helped the LLM relative to its evidence-free counterpart. The statistical classifier remained the stronger ranker. Phase 2 comparisons have different realized false-positive rates, and the residual cohort comes from a previously examined period. PaySim is simulated, amount caps affect geometry, and only CASH_OUT and TRANSFER support fraud in the study. The equally stratified Phase 3 sample cannot estimate deployment precision or establish behavior at extremely low false-positive rates.

## Reproduce locally

Run the offline tests and verify the curated data and figures from the repository root:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-phase2.txt
python -m unittest discover -s tests -q
python -m scripts.export_paysim_phases --check
```

The default checks need no dataset or credentials. The [reproduction guide](docs/REPRODUCIBILITY.md) explains which stages can be rebuilt from the publisher archive and which Phase 3 operations require the original private ledger. A hosted rerun can produce different responses and is outside the default workflow.

Code lives in `fraud_harness/` and `scripts/`, settings in `configs/`, tests in `tests/`, and curated figures and results in `publication/`. Local source datasets, exact prompts, responses and ledgers live in ignored directories. The [decision log](DECISION_LOG.md) and [experiment log](EXPERIMENT_LOG.md) preserve the chronology.

## Exploratory extensions

The [IEEE-CIS audit](IEEE_CIS_FEASIBILITY.md) and [contrastive pairing study](IEEE_CIS_PROXIMITY.md) are exploratory. Natural fraud-pair coverage remained sparse under the fixed proximity rule, so no downstream IEEE-CIS experiment was run. Competition records and row-level IEEE-CIS outputs are excluded from this release. [Data and third-party notices](docs/THIRD_PARTY.md)

## References

[FinFRE-RAG paper](https://aclanthology.org/2026.acl-long.1071/) · [PaySim dataset](https://www.kaggle.com/datasets/ealaxi/paysim1) · [Nearest-neighbor density estimation](https://doi.org/10.1214/aoms/1177700079)
