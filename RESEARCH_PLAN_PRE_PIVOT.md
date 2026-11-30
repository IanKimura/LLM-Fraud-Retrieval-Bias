# Research Plan

## Project overview
**Working title:** Reasoning or Majority Voting? Investigating LLM Decision-Making in Retrieval-Augmented Fraud Detection

**Course:** UCLA STAT 425 — LLMs and Agents

This project is inspired by *Understanding Structured Financial Data with LLMs: A Case Study on Fraud Detection* (FinFRE-RAG). It is an independent behavioral extension using a simplified retrieval pipeline, not an exact replication or an attempt to achieve state-of-the-art fraud detection.

## Objective
Investigate whether retrieval-augmented LLM predictions benefit from transaction features beyond retrieved label distributions, how sensitive predictions are to changes in those labels, and whether structured prompting improves behavior in misleading contexts. Behavioral evidence does not establish the model's internal reasoning mechanism.

## Research questions and hypotheses
### RQ1 — Does the LLM add value beyond nearest-neighbor voting?
Compare unweighted and similarity-weighted KNN, direct LLM prediction, LLM with target features and retrieved labels only, and LLM with target features and full labeled examples. Keep neighborhoods fixed across retrieval-based conditions. Hypothesis: full examples improve predictions relative to labels alone, particularly in naturally misleading neighborhoods.

### RQ2 — How sensitive are predictions to historical labels?
For each target, freeze the retrieved feature vectors and manipulate displayed labels to produce 0%, 25%, 50%, 75%, and 100% fraud proportions (for 20 neighbors). Randomize label assignments with recorded seeds; repeat assignments where feasible. Keep genuine labels separately. Measure within-target score changes and prediction flips. Also examine unmodified neighborhoods separately. Hypothesis: risk scores increase with displayed fraud prevalence. This is a diagnostic intervention, not a realistic deployment evaluation.

### RQ3 — Can structured prompting improve decision-making?
Compare a baseline prompt against a prompt asking for explicit feature comparisons between the target and historical examples, including both classes when present. Cross prompts with the RQ2 conditions and evaluate on genuine neighborhoods as well. Hypothesis: structured prompting reduces harmful label sensitivity without sacrificing genuine-context performance. Reduced sensitivity alone is not evidence of improvement.

## Proposed technical setup (subject to pilot)
- Budget: $0 additional monetary spending; no paid API or cloud compute.
- Development: local Python repository managed in Codex; M4 Mac with 16 GB unified memory.
- Primary candidate: GPT-OSS-20B through Groq free inference, subject to actual availability, limits and data-use permissions.
- Secondary candidate: quantized Gemma 3-12B through Ollama, subject to memory and speed benchmarks. Optional, not required. Do not silently substitute models within an experiment.
- Dataset: undecided. Consider IEEE-CIS, CCF, or a public interpretable fraud dataset. Synthetic data with known generating rules is an optional diagnostic supplement. Check license, leakage, feature semantics, class prevalence and external API permissions before selection.
- Retrieval: simple cosine nearest neighbors on consistently preprocessed features; proposed 10 features and 20 examples. Feature selection and scaling fit on reference data only. Categorical encoding, missing values and feature count to be finalized after dataset selection. No target labels in prompts or retrieval.
- Output: ordinal risk score 1–5 plus short explanation; proposed positive threshold >=4, fixed before test evaluation.
- Inference: record exact model identifier, provider, quantization, chat template if accessible, temperature, top-p, reasoning settings, token limits and seeds. Paper-inspired initial temperature 0.6 and top-p 0.95 if supported; final settings selected in pilot and frozen. No fine-tuning.

## Experimental design and evaluation
Split reference, validation/pilot and held-out test records before fitting preprocessing or selecting features. Prevent duplicate/self retrieval and target leakage. Choose chronological or stratified splits based on dataset and document rationale. Freeze retrieval, prompts, thresholds and conditions before final evaluation.

Start with a 10–20 target pilot; proposed behavioral sample 100–200 targets enriched for fraud, with identical targets across conditions. Determine final size from measured throughput, quota and available time. If feasible, separately evaluate a naturally imbalanced held-out sample for population-relevant precision, recall, F1 and MCC. Do not compare enriched-sample F1 or precision directly with published naturally imbalanced results. Report class counts and sample selection.

Behavioral metrics: within-target risk-score change, prediction flip rate, majority-label agreement, and accuracy conditional on whether genuine retrieved majority is correct. Specify tie handling for KNN and weighted voting; use validation to set any tunable thresholds. Use paired comparisons and target-level bootstrap confidence intervals where feasible; repeated prompts or label assignments are not independent targets. Report uncertainty, failures, invalid outputs and missing predictions. Do not treat explanations as proof of reasoning.

## Feasibility gate — first implementation milestone
1. Verify free API model access, token/request quotas, supported settings and no paid billing. Use synthetic prompts only until dataset permissions are confirmed.
2. Install Ollama and benchmark a candidate model only after approval; avoid unnecessary downloads. Test identical representative prompts with approximately 20 examples on each available backend.
3. Record latency, token usage, valid-score rate, memory pressure and repeatability. Estimate total calls and elapsed time from measured results.
4. Choose one primary model and finalize dataset, sample sizes and experimental conditions. If API access fails, use local inference with a smaller model if needed; document differences. If both options are constrained, prioritize RQ1 and RQ2 over additional models or prompts.

## Reproducibility and engineering
Save configuration, split IDs, selected features, retrieved IDs, genuine and displayed labels, prompt text, raw response, parsed score, actual label, condition, seed, latency, token counts and errors. Cache completed calls; support checkpoint/resume, bounded retries and quota-aware scheduling. Keep API keys in ignored environment files; never commit secrets or restricted datasets. Save results before plotting. Generate figures only from actual experiment outputs.

## Deliverables
- Reproducible preprocessing, retrieval, inference and evaluation scripts.
- Pilot benchmark and documented final protocol.
- Baseline comparison, label sensitivity curves, misleading-neighborhood analysis and structured-prompt comparison (if feasible).
- Final presentation explaining findings, uncertainty and limitations.

## Open decisions / approval required
Dataset and license; split strategy; feature preprocessing; provider and model availability; inference settings; final sample size and repeats; prompt wording; statistical analysis details; deadline and experiment scope. These are proposals, not finalized choices. Do not run full experiments, download large models, or incur charges without user approval.

## One-day exploratory proposal

Status proposed under the approved eight-hour and $0 constraints. See D-015. Approval is required for the model, dataset and its download, externally submitting the specified simulated fields, design, and research prompt freeze.

- **Model and data.** Use GPT-OSS-20B on Groq Free with the tested 2,048 completion cap, medium reasoning, temperature 0.6, top-p 0.95, and seed 42. Use the publisher's PaySim CSV. Stream it locally with Python's CSV and ZIP readers and record the source version and checksum. Send only transaction type and amount for targets and examples, plus the intended historical labels. Exclude account identifiers, balances, `isFlaggedFraud`, and target labels from prompts. Retain IDs locally for leakage checks. [PaySim data card and CC BY-SA 4.0 license](https://www.kaggle.com/ealaxi/paysim1/metadata)
- **Reference and evaluation.** Propose simulation steps 1–500 for reference, 501–600 for validation, and later steps for the exploratory evaluation. Restrict targets to CASH_OUT and TRANSFER so other transaction types do not dominate the comparisons. Sample three fraud and three legitimate targets with a fixed seed and similar type composition across classes where feasible. Deduplicate transactions, use distinct target senders, and exclude neighbors sharing either account with the target. Document that reference labels are retrospectively available in the simulator and audit class counts and losses before freezing.
- **Retrieval.** Use deterministic cosine KNN over one-hot transaction type and standardized log amount, with transformations fit on reference records only. Freeze the same 20 neighbors and ordering across conditions. Define stable similarity ties by row ID. Propose unweighted and nonnegative similarity-weighted votes, with a documented legitimate tie and all-zero fallback to unweighted vote. Use the existing proposed LLM threshold of 4 and report ordinal changes alongside threshold flips.
- **Calls.** For each target, run direct, labels-only, and genuine full examples for RQ1, plus five shuffled displayed-label prevalences for RQ2. Keep examples and order fixed and record one seeded assignment per level. Use two validation-only calls, one short and one full, before freezing the prompt. Six evaluation targets give 48 calls plus two calibration calls. Keep RQ3 optional and decide based on time and quota alone. The pilot adapter's ten-attempt constructor guard requires a separate explicitly bounded research run configuration. Reuse its ledger and rate-limit logic.
- **Budget and gate.** At 1,664 observed tokens per representative long call, 37 long calls for six targets and one calibration call use about 62,000 tokens. Allowing 1,000 tokens for each of 13 other calls gives about 75,000 tokens before retries. These are planning estimates. Precompute exact local reservations for all rendered prompts before sending, use compact ordered rows, and require total reservations including retry headroom to fit within 190,000 tokens and confirmed account headroom. Use a deterministic smaller target count only if the preflight budget requires it and the user approves. Verify immediate model access and remaining quota at launch. At two long reservations per rolling minute or fewer, reserve about 40–60 minutes for paced inference and recovery.
- **Analysis and figures.** Report paired scores, correctness and coverage for RQ1 with both KNN votes. For RQ2 report each target's score across five levels, its 100%-minus-0% change, threshold flips, and invalid responses. Present counts and the individual pairs, interpret uncertainty at the target level, and keep genuine and manipulated labels separate. Create a per-target sensitivity curve and paired condition plot using recorded outputs only. Leave population-level precision and F1 outside the enriched study.
