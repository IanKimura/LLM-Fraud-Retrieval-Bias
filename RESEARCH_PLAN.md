# When Does Retrieval Mislead Large Language Models?

## Active direction · completed PaySim study

D-035 restores the completed PaySim framework as the primary final project. Use the initial retrieval investigation, Phase 1 mathematical feasibility, Phase 2 sealed statistical evaluation, and Phase 3 downstream LLM comparison. D-031 and E-031/E-032 define the completed one-model, five-condition endpoint. See the [consolidated research summary](PAYSIM_RESEARCH_SUMMARY.md) for the verified results and presentation inventory. Subsequent IEEE-CIS and contrastive research remain exploratory. The historical plans below are preserved.

## An Analysis of Neighborhood Distributions in Fraud Detection

UCLA STAT 425 · LLMs and Agents

**Historical scope, 2026-11-29.** Complete the statistical retrieval analysis in one working day at $0 additional cost. The former LLM label-manipulation design and one-day inference proposal are preserved in the [prior research plan](RESEARCH_PLAN_PRE_PIVOT.md). This document governs the pivot. The core protocol was approved and executed under D-018.

## Research questions

1. **RQ1.** How do retrieved fraud proportions, majority labels, and neighborhood homogeneity differ between fraud and legitimate targets?
2. **RQ2.** How do 5, 10, 20, and 50 neighbors affect composition, similarity, misleading majorities, and KNN performance?
3. **RQ3.** How does changing reference prevalence at fixed database size affect retrieval quality for each target class?
4. **RQ4, optional.** Can GPT-OSS-20B outperform KNN majority voting on selected misleading neighborhoods? Consider this only after the core analysis and separate approval. Reuse the existing inference harness.

## Data and safeguards

Use the publisher's CC BY-SA 4.0 PaySim release. The local audit reports 6,362,620 simulated transactions across steps 1–743. Proposed chronological splits are steps 1–500 (reference), 501–600 (validation), and 601–743 (evaluation). The raw census found 5,561, 1,052, and 1,600 fraud rows in these windows, respectively. Pre-approval evaluation access was limited to counts and schema/missingness checks.

Use transaction type and `log1p(amount)` as the proposed predictors. Fit the amount mean and scale and the type vocabulary once on eligible reference rows and use the same transformations under every prevalence condition. Keep step for splitting and drift analysis. Exclude all four balance fields, as advised by the data publisher, and exclude `isFlaggedFraud`, account identifiers, and labels from the feature vectors. Use row and account IDs only for joins, deduplication, and filtering. Remove exact duplicate source events before sampling. Keep distinct events even when their modeling features coincide, and record boundary ties. Exclude candidates sharing either account with the target in either role. Never retrieve the target itself. Report rows removed, insufficient eligible neighborhoods if any, and repeated-account concentrations in evaluation. The retrospective PaySim label is treated as available in the reference window for this simulator analysis. [Publisher data card](https://www.kaggle.com/ealaxi/paysim1/metadata)

## Approved experimental matrix

| Factor | Levels |
|---|---|
| Reference size | 100,000 unique transactions per condition, or reduce every condition equally if eligibility checks require it |
| Reference fraud prevalence | Observed natural reference prevalence, 0.5%, 1%, 2% |
| Neighborhood size | 5, 10, 20, 50 |
| Voting | Unweighted and similarity-weighted |
| Evaluation panels | 3,000 simple random evaluation targets and 2,000 separate fraud-enriched targets (up to 1,000 fraud and 1,000 legitimate after filtering) |

Use a seeded random order without replacement within each reference class. Reuse the eligible class-ordered prefixes across conditions so comparisons have substantial overlap, with the sample size held fixed. Set the natural count to the rounded eligible reference prevalence times 100,000 and report realized counts. Freeze target IDs and cohort membership across conditions. If time permits, rerun reference sampling with two predeclared secondary seeds and show their spread. Report target-type strata within class where cell counts allow, since changing reference prevalence can also change distributions of type and amount. Use validation to inspect geometry, eligibility, tie frequency, and runtime before freezing settings.

## Retrieval and measurements

Use NumPy float32, one-hot type plus standardized log amount, and row-normalized cosine similarity. Score 128 queries at a time against one reference condition with matrix multiplication. Mask shared accounts before selection. Retrieve the exact top 50 once per target and condition, breaking cutoff ties by stable source row ID, then use prefixes for smaller neighborhoods. Check the boundary and account mask against a stable brute-force sort on a small subset. The synthetic sizing check used 48.8 MiB for a 128-by-100,000 score block. Avoid a full target-by-reference matrix.

Use retrieved fraud proportion p, homogeneity max(p, 1−p), strict majority agreement, strict misleading-majority rate, and tie rate. For a fraud target a strict legitimate majority is misleading. For a legitimate target a strict fraud majority is misleading. Ties count as a separate outcome and rates use all targets with sufficient neighborhoods as denominator. For classification, propose predicting legitimate on an exact vote tie. Weighted votes use max(cosine, 0), with unweighted fallback if all weights are zero. Report average and k-th similarity distributions by target class and same-type rates as a geometry check.

Compute class-specific error and false positive rates and the confusion matrix for each panel. Use precision, recall, F1, and MCC for the natural panel, with denominators and undefined values shown explicitly. Use the enriched panel for class-conditional comparisons and display it separately. Report paired differences across k and prevalence. Use target-level paired intervals where appropriate and account for repeated endpoints with an account-level sensitivity analysis if clustering materially affects results. Sparse positive cells and any repeat-seed sensitivity should remain visible in the figures.

## Figures and robustness

1. Retrieved fraud-proportion distributions by target class, with a 50% majority marker.
2. Misleading-majority and tie rates by k and reference prevalence, shown separately for each target class.
3. Mean and k-th neighbor similarity by k, prevalence, and target class.
4. Natural-panel KNN recall–false positive rate trade-off with support counts, using distinct marks for unweighted and weighted voting.

Repeat all conditions on the same frozen reference and target samples with exact type matching followed by absolute log-amount distance. Compare neighbor overlap and unweighted outcomes. Figures use recorded retrieval outputs. Interpret results as local evidence about PaySim and the chosen representation, with special attention to the simulator's time-dependent prevalence and transaction-type patterns.

## Proposed class-aware retrieval extension

Approved under D-020. This extends the completed RQ1–RQ3 analysis. It keeps the PaySim feature representation, reference-only preprocessing, chronological windows, frozen reference IDs and evaluation panels, account exclusions, and final k=20. No LLM is required.

### Candidate A · Local odds-lift reranking

For target x, let B be its ordinary cosine top 20. Let W contain up to 100 eligible same-type transactions nearest by absolute log-amount distance, limited to a distance of 0.25 in log1p(amount). Let n and f be the number of transactions and frauds in W, and let π be fraud prevalence among eligible natural-reference records of the same type. Estimate the local fraud share as p = (f + 20π)/(n + 20), the posterior mean under a Beta prior with mean π and concentration 20. Define the positive odds lift L = max(0, logit(p) − logit(π)). Use B unchanged if n < 20, π is 0 or 1, or L = 0.

Rank candidates from the union of B and W. With cosine similarity sᵢ, ordinary rank-20 cosine s₂₀, and h = max(1 − s₂₀, 10⁻⁶), use score (sᵢ − s₂₀)/h + λL·1[labelᵢ = fraud]. Keep the top 20 with stable row-ID tie-breaking. At λ=0 use the saved ordinary ranking to preserve exact baseline behavior. Only historical labels are used. The amount constraint applies to eligible additions. The objective trades cosine proximity against evidence of fraud enrichment relative to the target type. There is no target-level minimum fraud count.

Prior and window parameters are proposed fixed design choices. A window with very few positive records can yield unstable lift. Large score boosts can still select less similar transactions or favor a simulator-specific amount pattern. Beta shrinkage, the base-neighborhood fallback, and validation false-positive constraints jointly limit these risks.

### Candidate B · Class-conditional distance estimate

Within the same type, let r_c be the absolute log-amount distance to the fifth eligible record of class c and N_c its eligible reference count. Estimate the one-dimensional class density as 5/[2N_c max(r_c, ε)] with ε > 0. Combine the density ratio with the historical type-specific prior odds π/(1−π), giving local odds O. Allocate round[20O/(1+O)] provisional slots to fraud, then take the nearest qualifying records from each class under the same amount bound, filling unused slots from the ordinary ranking without duplicates. Keep the ordinary ranking if either class lacks adequate support for estimation. This adapts the composition to relative class density, but distance floors, repeated amounts, sparse fraud types and estimating two separate radii make it less stable and add choices to validate. Related class-conditional kNN density estimators are established. [K conditional nearest neighbor](https://peerj.com/articles/cs-194/)

### Validation and evaluation proposal

- Primary candidate A. Use the entire chronological validation block for parameter selection. Check λ in {0, 0.25, 0.5, 1, 2}. Keep the existing strict majority rule and legitimate tie-break. Among strengths with validation FPR no more than 0.10 percentage points above natural ordinary cosine, maximize validation fraud recall, then prefer lower FPR, then smaller λ. Include λ=0 as a fallback. Report if no nonzero setting meets the rule or improves validation recall. Treat the guard as a proposed operating constraint, without implying a guarantee on evaluation FPR.
- Compare against saved ordinary cosine retrieval at natural prevalence and the saved 2% reference condition. Use a constant unit fraud boost with the same candidate window as the mechanism ablation, choosing its strength separately by the same validation rule. Report validation operating points, then freeze the selected strengths before any extension evaluation. Validation code receives target features and account IDs for retrieval and labels only for scoring.
- Evaluate once on the unchanged frozen natural and enriched panels. Report per-class fraud-share distributions and strict misleading-majority and tie rates. Use the natural panel for recall, precision, F1, MCC and FPR with denominators. Report corrected and newly introduced errors, paired target-level intervals for selected changes, and CASH_OUT/TRANSFER breakdowns. Interpret existing RQ1–RQ3 results as motivation for an exploratory extension on these already characterized panels.
- Quantify the cost to relevance using mean and rank-20 cosine, mean and maximum absolute log-amount distances, neighborhood overlap and number of promoted records. Compare per-query or batch timings to the ordinary cosine baseline on the same targets. Cache the bounded-window candidate scores once for each target so changes in λ require reranking only. Preserve new outputs in a distinct run directory.
- Figures from actual outputs: fraud-share distributions by target class; natural-panel recall versus FPR with paired correction counts; paired similarity and log-amount degradation annotated with promotion frequency. Use a compact ablation summary to show whether local evidence improved on constant boosting.

## Proposed paired LLM behavior check

Status proposed under D-021 and awaiting approval before live inference. Preserve the completed local studies and the odds-lift null result. Compare exact saved natural and 2% cosine top-20 neighborhoods, with no retrieval changes. The primary question is whether fraud risk scores change for fraud targets with at least two additional fraud neighbors when both KNN majorities remain strictly legitimate.

Use a seeded draw (46) without replacement from the frozen enriched panel, splitting each stratum evenly across CASH_OUT and TRANSFER. Exclude ties from eligibility. Select 4 fraud targets whose KNN vote becomes correct, 10 fraud targets whose fraud count rises by at least two and whose strict legitimate majority remains, 4 fraud targets whose count changes by at most one and whose strict legitimate majority remains, and 8 legitimate controls with unchanged strict legitimate majorities (4 with an increase of at least two and 4 with no change). Counterbalance condition order within each stratum and randomize pair order. Maintain distinct trial IDs even for identical prompts. Three proposed pairs have identical rendered text and are repeatability checks, not evidence contrasts.

Send only simulated transaction type and two-decimal amount for the target and those same fields plus genuine fraud labels for the 20 saved historical rows in their original order. IDs, condition names, target labels, account IDs, balance fields, and existing fraud flags remain outside prompts. Use a fixed two-line Score and Explanation contract and classify scores ≥4 as fraud. Use GPT-OSS-20B on verified Groq Free, medium reasoning, temperature 0.6, top-p 0.95, seed 42, hidden reasoning output, and a 2,048 completion cap.

Proposed local limits are 60 HTTP attempts including up to eight retries, 183,407 reserved tokens, at most one retry per retryable trial, and no retry for malformed or truncated content. With actual 667–788-byte prompts, the reservation is 158,671 for 52 planned calls plus at most 24,736 for retries. Verify current shared quota headroom before execution and monitor provider headers. Use serial pacing within an 8,000-token rolling window and stop on quota exhaustion. Exact day-token headroom is not an API response header; the published quota and known local usage provide a planning estimate rather than an exact live counter.

Report individual paired score differences and their median, range, and positive/zero/negative counts by stratum. Report crossings at score 4, corrections and introduced errors, agreement with KNN, and coverage. Keep invalid, truncated, and incomplete pairs in the ledger and report them separately by condition and stratum. Summarize latency, prompt, completion, and reasoning tokens, and attempts. Identical inputs are useful repeatability controls; seed 42 cannot guarantee response identity. Enrichment changes retrieved records and feature context as well as their class distribution, so this is a paired condition comparison without isolation of labels. The deliberately enriched, small stratified sample cannot estimate population performance.

## Proposed Phase 3 downstream LLM protocol

Status proposed pending approval of one budget and design under D-026. Preserve all frozen Phase 2 models and previous experiments. This is an empirical extension using established statistical tools.

### Cohort, reference, and prompt freeze

Draw equal numbers of fraud and legitimate targets without replacement from the Phase 2 residual cohort, restricted by eligible reference support to CASH_OUT and TRANSFER. Sample randomly within each true class with seed 52 without conditioning on scores, predictions, or disagreement. The candidate 50, 100, and 200 target samples are nested. Randomize target execution order and rotate and reverse condition orders within each class using the saved schedules. Exclude every previously submitted LLM target. This cohort is new to the LLM and comes from a period and holdout already evaluated statistically. It supports a class-conditional analysis of the two supported types. Reserve any later disagreement cohort as explicitly exploratory, outside primary and deployment metrics.

Use the exact frozen natural Phase 2 100,000-row reference with global endpoint exclusions. Ordinary retrieval uses Phase 2 canonical cosine and source-row tie order. Class-conditional retrieval selects the nearest 10 by absolute log-amount distance per class within the target type; merge them in distance/source-ID order. Exclude unsupported types before the random draw. Verify that every target has both classes supported, no shared endpoint and 20 unique rows. A provenance, retrieval, support, or reconstruction failure stops rendering for review. Do not pad, switch cohort, or substitute contexts after launch. Use the frozen natural Phase 2 factored-density pipeline for evidence and the statistical comparator. The components and raw scores are checked against saved Phase 2 artifacts. Compare its frozen 0.1%-validation-FPR binary operating point locally. No statistical binary prediction or label enters a prompt.

The exact wording is in `configs/paysim_phase3_prompts.json`. Reuse the prompt instructions, target serialization, and response contract. A is ordinary cosine. B uses class-balanced history without extra text. C uses the same history as B and adds prevalence and the balanced-retrieval note. D uses C and adds the signed type and amount log likelihood ratios, combined evidence, and validation-calibrated risk estimate. E uses the same cosine history as A, with the corresponding ordinary-retrieval context and the same statistical evidence as D. C and D use identical historical panels; B/C/D and A/E also match order within their groups. Historical full-pool prevalence is 0.08526% and natural sampled-reference prevalence is 0.08500%. The displayed balanced sample is 50% by design. No deployment prior is estimated from the LLM cohort. Keep exact prompts and identifiers in local ignored files.

Plan GPT-OSS-20B through Free, medium reasoning, temperature 0.6, top-p 0.95, seed 42, 2,048 completion tokens, hidden reasoning, on-demand non-streaming text, score 1–5 and explanation, and a frozen score threshold of at least 4. Preserve attempt histories, errors, truncations, latency, tokens, and complete raw responses in a separate run. Verify plan, model access and remaining headroom before each period. Schedule whole targets, preserve the predeclared order and checkpoint distinct trials. Only retry transport, rate limits or provider server errors where the established harness permits, at most once per trial and within the approved per-period allowance. Invalid content and truncation stay recorded. Report missing paired blocks explicitly.

### Prespecified analysis

Primary contrast D−C tests adding frozen statistical evidence to identical prevalence-aware balanced histories. Report paired ordinal differences and increases/decreases/ties; recall, FPR and balanced accuracy (= mean of sensitivity and specificity); ordinal-score ROC-AUC; threshold crossings; corrections and new errors; and methods versus frozen statistical classification alone. Use complete pairs per contrast and show invalid responses and all denominators, including joint completeness if it differs. Bootstrap whole targets within true class for paired changes and AUC, using seed 53 and 5,000 replicates. Report exact two-sided McNemar tests on paired classification correctness with discordant counts, applying Holm adjustment across secondary contrasts if formal tests are reported. Emphasize estimation given small samples and ordinal scores. Even with 25 legitimate targets, the observed FPR moves in four-point steps. Do not report raw precision, F1, or accuracy as deployment measures. Use continuous frozen density scores, alongside its fixed binary operating point, for statistical-only comparisons.

Secondary full-design contrasts are B−A (retrieval package), C−B (prevalence text given balanced history), E−A (joint statistical evidence and context under ordinary retrieval), and D−E (retrieval package with corresponding context). A/C/D loses the isolated B−A and C−B comparisons, the E−A comparison, and the D−E interaction-oriented comparison. A−C then measures the joint effect of balanced retrieval and prevalence text. No contrast isolates label effects from changed neighbors.

Use a single-reviewer explanation rubric fixed before inference. Code references to fraud examples, legitimate evidence, correct prevalence interpretation, use of statistical evidence, and unsupported checkable facts. Flag explicit parroting of the supplied probability or reliance on it without additional evidence. Compare decision agreement with the statistical classifier offline; agreement alone does not establish copying. Record ambiguity, review factual numerical claims against the exact prompt, and select examples by largest positive and negative primary shifts plus a median or unchanged pair with seeded ID tie-breaking. Explanations describe observable text.

### Budget and approval gate

The offline planner renders actual prompts without contacting providers. Estimate tokens from earlier recorded GPT-OSS-20B usage and reserve UTF-8 bytes + 256 framing + 2,048 per attempt. Pack complete target groups with approximately 10% retry headroom rounded up per period and at most 180,000 reserved tokens per fresh quota period, subject to smaller actual headroom. A 200K daily organization cap is not an assurance of availability. The previous paired ledger is experiment-specific and must not be reused unchanged. The offline proposal stores schedules and their exact budget. Reproduce at project root with `python -m scripts.plan_paysim_phase3`. No live runner was added or launched in preparation.

### Phase 3 execution checkpoint

D-027 approves 50 targets under A/C/D. Run `python -m scripts.run_paysim_phase3` for current status without touching the API. The launcher pins the proposal, prompt, cohort, and template hashes. The quota gates are 170,253 tokens and 50 requests for period 1; 170,274 and 50 for period 2; 170,280 and 50 for period 3; and 58,141 and 17 for period 4.

After independently confirming current Free status and available organization headroom, supply the verified amounts and a brief non-secret description of the source. Start with period 1 and advance only after its checkpoint shows completion. Recheck Free headroom before each invocation that may send. Substitute actual verified totals for the placeholders.

```bash
python -m scripts.run_paysim_phase3 --period 1 --confirm-free \
  --available-tokens VERIFIED_TOKENS --available-requests VERIFIED_REQUESTS \
  --quota-evidence 'Source and time of the verified headroom'
```

The runner checkpoints locally, skips completed valid responses, and stops for review after a provider stop, validation failure, or an unmatched attempt. Keep `runs/paysim-phase3/` and the frozen proposal files in place. The current checkpoint has no requests because the first-period quota gate did not clear.

### Developer expansion feasibility

D-029 records the revised Developer authorization and persistent $4 Phase 3 ceiling. The 12,700-call expansion exceeds the worst-case ceiling. Any reduced schedule needs to be approved and frozen before inference. Preserve the original 50-target artifacts, frozen Phase 2 comparator and reference, primary D versus C contrast, and prompt and evaluation rules. See E-027 for the offline budget check.

### Frozen Developer stages and approval gate

D-030 and E-028 supersede the old Free execution schedule and the previously proposed reduced scope. The 12,700 calls are a maximum scope contingent on technical completeness, available runtime, and the cumulative spending gate. The local frozen manifest is `runs/paysim-phase3-developer/manifest.json` with SHA-256 `98d330b8dca410588e8d8eac48eeca4eb50895db1a7616babbecde14341ac2ba`. The launcher verifies the prompt, cohort and template hashes before entering paid mode.

1. Stage 1 includes 175 fraud and 525 legitimate targets under A/B/C/D/E with GPT-OSS-20B. The first ten frozen groups are the 50-call benchmark and count toward Stage 1.
2. Stage 2 adds 325 fraud and 975 legitimate targets under the same settings. The primary cohort then has 2,000 targets.
3. Stage 3 uses GPT-OSS-120B on a nested draw of 150 fraud and 350 legitimate primary targets under A/C/D.
4. Stage 4 uses 25 fraud and 75 legitimate Stage 1 targets, A/C/D and seeds 101, 211, 307, and 401. Each target's 12 planned responses form one budget group.

The original 50 belong to Stage 1 with their original rendered prompts. The remaining members are sampled without replacement within true class using seed 52. The robustness and repeatability subsets use seeds 54 and 55 respectively. Condition order is counterbalanced within true class for every stage, using the established rotation/reversal method. Main inference stays at seed 42, medium reasoning, temperature 0.6, top-p 0.95, text response and 2,048 completion tokens. The transport uses Groq's documented `include_reasoning=false` for GPT-OSS, which preserves the intended final-answer-only response. The earlier request used `reasoning_format=hidden`, which current Groq documentation says is unsupported for GPT-OSS. The threshold remains >=4. D/C isolates adding statistical evidence given the same history and prevalence wording. B/A changes retrieval. C/B adds prevalence context. E/A adds both ordinary-prevalence context and evidence. E/D changes the history and its context. Use the frozen statistical baseline and preserve the previously specified inference analysis.

Reserve a whole target's original and one retry slot per response before starting it. Only 429, timeout, transport and server errors are retryable. Keep full monetary debits for ambiguous charges and stop on an unresolved claim without a response. Persistent evidence and inference state live under the single Developer run directory. Do not copy the database to another live runner, remove it or create a fresh account ledger. Stop after an invalid or incomplete group, at a provider access/quota failure that cannot be handled by the bounded retry, or before a group that exceeds the remaining headroom. Review after the first ten targets using only usage, billing, validity, completeness and runtime. Later stages require eligible, complete predecessors. Report every missing group. Never expand on predictive performance. The benchmark deliberately spaces requests at least 61 seconds apart using the provider-bound token envelope. Revisions to pacing require a separate verified rate-limit plan.

Before any paid command, verify in Console the exact key's project, Developer plan, $5 organization limit, current spend and other traffic, both model permissions and on-demand prices, and effective project/organization RPM, RPD, TPM and any separate input/output limits. Confirm rate and daily request headroom and retain non-secret evidence. For the benchmark with all retry slots require at least 100 available requests and 133,120 effective combined TPM, or an independently validated equivalent when separate limits apply. Reinvoke the same command with refreshed headroom to resume an interrupted benchmark. Review before passing `--stage 1`; subsequent stages use `--stage 2`, `--stage 3`, and `--stage 4` with updated evidence. The unqualified launcher only reports status.

### Completed Phase 3 protocol · single model, frozen 200 targets

D-031 supersedes the 12,700-call Developer execution schedule. Use only GPT-OSS-20B for the previously prepared 100-fraud/100-legitimate nested cohort under A/B/C/D/E. Keep the original 50-target ABCDE schedule as the first block, followed by the remaining 150 in their frozen 200-target order. The first request is configuration C at seed 42. The previously proposed configuration E diagnostic belongs to a target outside this cohort and was never submitted.

The single paid diagnostic uses the persistent $4 ledger and occupies its frozen evaluation slot. Continue only with valid, reconciled usage and adequate quota headers. Use serial requests, a one-second floor between responses and the next send, the provider's remaining TPM and reset headers, and Retry-After. Preserve worst-case monetary charges for uncertain requests and keep the provider's $5 organization cap. Scope expansion depends on spend, runtime and technical feasibility alone. Preserve all previous artifacts.

Primary D versus C adds only the frozen statistical evidence. B versus A assesses retrieval; C versus B adds prevalence context; A versus C combines them; D versus A assesses the complete extension; E versus A adds ordinary-context wording and evidence together. Target scores and threshold (>=4) are fixed. Use target-paired stratified bootstrap intervals with 5,000 replicates and seed 53. Report balanced accuracy and ordinal ROC-AUC along with class-conditional rates. The cohort is stratified and covers CASH_OUT and TRANSFER from a previously characterized PaySim window. Deployment-level predictive value is outside scope.

**Completion.** E-032 reports all 1,000 planned responses and accounts for all invalid outputs and the one retry. Run `python -m scripts.report_paysim_phase3_final --targets 200` for the numerical and visual outputs. D improved paired recall over C with a small observed FPR increase. The frozen statistical classifier matched D's balanced accuracy and had better ROC-AUC. The revised Phase 3 evaluation is closed.

## Proposed IEEE-CIS contrastive retrieval feasibility

Follow [the IEEE-CIS feasibility report](IEEE_CIS_FEASIBILITY.md). Keep the PaySim results and phase history intact. The initial probe is local and uses the published Table 8 fields, chronological history/validation/reserve partitions, and a simple validation-only check of opposite-label candidate support. An authorized copy of the training transaction file is required to run the empirical audit. Preserve the evaluation reserve for later confirmation. See D-032 and E-033.

**Validation completed.** E-034 records real-data audit and comparison results. D-033 proposes a quality-gated variable pair count before any downstream experiment. The final 118,108-transaction window remains reserved.

**Proximity validation completed.** See [IEEE-CIS proximity report](IEEE_CIS_PROXIMITY.md), D-034 and E-035. Recommend consolidating findings before any downstream contrastive experiment.
