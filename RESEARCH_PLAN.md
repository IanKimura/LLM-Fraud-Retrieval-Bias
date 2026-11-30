# When Does Retrieval Mislead Large Language Models?

## An Analysis of Neighborhood Distributions in Fraud Detection

UCLA STAT 425 · LLMs and Agents

**Current scope, 2026-11-29.** Complete the statistical retrieval analysis in one working day at $0 additional cost. The former LLM label-manipulation design and one-day inference proposal are preserved in the [prior research plan](RESEARCH_PLAN_PRE_PIVOT.md). This document governs the pivot. The core protocol was approved and executed under D-018.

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
