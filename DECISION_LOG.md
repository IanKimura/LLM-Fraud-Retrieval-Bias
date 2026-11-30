# Decision log

Record significant decisions in chronological order. Use a stable `D-NNN` ID and the local decision date. Each entry records the decision, status, context and motivation, alternatives, rationale, evidence, and trade-offs. Use **proposed**, **approved**, **rejected**, or **superseded**. Record approval or rejection with its date and source. When replacing a decision, mark the old entry superseded, preserve its original text and history, and link both entries by ID.

Label the basis of supporting evidence as **measured**, **literature**, **provider documentation**, **constraint**, or **untested**. A decision may have multiple bases. Cite the relevant source or experiment ID. For retrospectively logged entries below, the date is the date of the documented setup or review. The original drafting dates of research-plan proposals are unknown. Where prior records do not explain why an alternative was preferred, leave the rationale open.

### D-001 · 2026-11-29 · Behavioral scope and spending

- **Decision and status.** Approved. Build a simplified behavioral extension of FinFRE-RAG under a strict $0 additional spending limit. Work incrementally and require approval before finalizing the protocol or beginning live inference.
- **Context and motivation.** The UCLA STAT 425 project asks how LLM predictions respond to retrieved features, label prevalence, and prompts.
- **Alternatives and rationale.** Exact replication and a state-of-the-art comparison fall outside the stated course scope. Simplified retrieval and controlled comparisons directly address the behavioral questions within the authorized project.
- **Evidence.** Constraint from the user's initial request and [project guide](AGENTS.md). Literature motivation from FinFRE-RAG's neighborhood-majority observations. [Paper, §§3–4](https://aclanthology.org/2026.acl-long.1071/)
- **Trade-offs.** Results will describe model behavior under the tested interventions. They provide limited comparability with the paper's pipeline and cannot establish internal reasoning.

### D-002 · 2026-11-29 · Local development and benchmark scaffold

- **Decision and status.** Approved initial setup scope. Keep the research documents and paper in place, add a README and ignore rules, and defer scaffold creation. The proposed benchmark implementation uses existing native Python 3.12 and standard-library HTTP, JSON, and tests.
- **Context and motivation.** The initial task required a lightweight setup without installations. Keep credentials, local data, model files, caches, and raw outputs out of Git.
- **Alternatives and rationale.** The default Python 3.9 was also available. The setup recommends the existing arm64 Python 3.12 with a virtual environment. Additional packages and directories can be evaluated when an implementation need arises.
- **Evidence.** Measured environment and setup checks in [E-001](EXPERIMENT_LOG.md#e-001--2026-11-29--environment-and-repository-inspection) and [E-003](EXPERIMENT_LOG.md#e-003--2026-11-29--setup-verification). [Setup notes](README.md)
- **Trade-offs.** The recommended interpreter path is machine-specific. The ignore rules were tested on representative paths, and the repository scaffold remains a proposal.

### D-003 · 2026-11-29 · Models, providers, and feasibility sequence

- **Decision and status.** Proposed. Start with mocked synthetic prompts. After approval, assess GPT-OSS-20B via Groq Free as the primary candidate and optionally assess quantized Gemma 3-12B via local Ollama using the same representative prompt text.
- **Context and motivation.** Establish score validity, resource use, and throughput before sizing the experiment. The Mac has 16 GB of unified memory and the project has a $0 spending cap.
- **Alternatives and rationale.** Groq and local Ollama are the documented candidates. Groq avoids local weight loading and has published free limits. Ollama can keep inference local and requires a model download and a memory check. A smaller local model is a contingent option in the plan and has no approved identifier.
- **Evidence.** Measured environment and provider documentation in [E-001](EXPERIMENT_LOG.md#e-001--2026-11-29--environment-and-repository-inspection) and [E-002](EXPERIMENT_LOG.md#e-002--2026-11-29--provider-documentation-review).
- **Trade-offs.** Quotas may constrain Groq throughput. An Ollama model's disk size cannot establish peak memory use. Different models and serving stacks limit what cross-backend comparisons establish. Access and performance remain untested.

### D-004 · 2026-11-29 · Dataset, splits, and preprocessing

- **Decision and status.** Proposed. Keep reference, validation/pilot, and held-out partitions separate. Fit preprocessing and feature selection on reference records and check self retrieval, duplicates, target leakage, and time availability.
- **Context and motivation.** The dataset must support feature comparisons and provide enough positives and usable genuine neighborhoods. Any external transfer requires license, provider terms, and approval checks.
- **Alternatives and rationale.** The plan lists IEEE-CIS, CCF, and an interpretable public dataset, with synthetic data as a possible diagnostic supplement. Chronological and stratified splits are open alternatives. Chronological splits can model historical availability when meaningful timestamps exist. Stratification can help preserve rare-class counts. No dataset, split, encoding, imputation, or feature-selection algorithm has been selected.
- **Evidence.** Literature documents anonymized fields in CCF and IEEE-CIS and potential leakage in PaySim. Dataset suitability and permissions are untested. [Research plan](RESEARCH_PLAN.md) · [Paper, Limitations and Appendix A](https://aclanthology.org/2026.acl-long.1071/)
- **Trade-offs.** Temporal separation can leave smaller or differently distributed positive samples. Anonymization can limit semantic interpretation, and meaningfully named features can still leak downstream information.

### D-005 · 2026-11-29 · Feature count, retrieval, and voting controls

- **Decision and status.** Proposed. Use cosine nearest neighbors with approximately 10 selected features and 20 examples. Hold neighborhoods fixed across retrieval-based conditions. Include unweighted and similarity-weighted KNN, direct LLM, labels-only LLM, and full-examples LLM controls.
- **Context and motivation.** The controls estimate how much adding retrieved features changes predictions relative to label information and simple voting.
- **Alternatives and rationale.** The paper uses random-forest ranking and categorical filtering with backoff before numeric cosine retrieval. The simplified design proposes cosine over consistently preprocessed features. The ranking method, handling of missing categories and zero vectors, negative similarity weights, and ties remain open.
- **Evidence.** Literature motivates initial feature and neighborhood counts. Prompt sizes and retrieval quality for this project are untested. [Paper, §§3–4 and Appendix D](https://aclanthology.org/2026.acl-long.1071/) · [Research plan](RESEARCH_PLAN.md)
- **Trade-offs.** Encoding and scaling affect which cases appear close. Full examples change both the information provided and prompt length. Even-sized neighborhoods require an explicit tie rule.

### D-006 · 2026-11-29 · Label intervention, prompts, and inference settings

- **Decision and status.** Proposed. Manipulate displayed prevalence at 0%, 25%, 50%, 75%, and 100% with 20 neighbors. Preserve genuine labels and record assignment seeds. Cross baseline and feature-comparison prompts with the intervention and evaluate genuine contexts. Use an ordinal 1–5 score with brief explanation, a candidate positive threshold of 4, and paper-inspired starting values of temperature 0.6 and top-p 0.95 where supported.
- **Context and motivation.** Estimate within-target sensitivity and test whether explicit feature comparisons improve behavior in misleading genuine contexts.
- **Alternatives and rationale.** Genuine contexts establish behavior with actual historical labels. Manipulated contexts vary the displayed signal while retrieved features stay fixed. The paper compares ordinal and binary outputs, motivating an ordinal starting point. Final wording, assignment and generation repeats, reasoning effort, token caps, and decoding settings await pilot evidence and approval.
- **Evidence.** Literature motivation from the paper's score comparison and majority-label observations. The expected sensitivity and structured-prompt benefit are untested hypotheses. [Paper, §§4.2–4.3 and Appendix B](https://aclanthology.org/2026.acl-long.1071/) · [Research plan](RESEARCH_PLAN.md)
- **Trade-offs.** Equal prevalence can produce unequal weighted votes. Extreme proportions omit a class. Structured prompts may compress scores or increase output length. Generated explanations are qualitative outputs.

### D-007 · 2026-11-29 · Sampling, evaluation, and statistical analysis

- **Decision and status.** Proposed. Consider a 10–20 target research pilot and 100–200 fraud-enriched behavioral targets, with shared targets across conditions. Evaluate natural-prevalence precision, recall, F1, and MCC separately if feasible. Consider paired comparisons and target-level bootstrap intervals.
- **Context and motivation.** Enrichment can support behavioral contrasts involving rare positives. A separate naturally imbalanced sample supports prevalence-relevant performance estimates.
- **Alternatives and rationale.** The plan considers prioritizing RQ1 and RQ2 if resources constrain the full design. Pairing preserves within-target comparisons. Target-level resampling keeps repeat assignments and generations grouped. Final sampling, endpoints, subgroup definitions, invalid-output handling, and statistical analysis remain open.
- **Evidence.** Practical constraint and planning arithmetic. Five prevalences by two prompts by 100–200 targets at one assignment per cell implies 1,000–2,000 calls before genuine-context runs and other ablations. Throughput and subgroup feasibility are untested. [Research plan](RESEARCH_PLAN.md) · [Feasibility plan](docs/REPRODUCIBILITY.md#feasibility-benchmark-plan)
- **Trade-offs.** Enriched precision and F1 are prevalence-dependent. Sparse subgroups can yield wide intervals. Repeats consume calls without increasing the number of independent targets.

### D-008 · 2026-11-29 · Contemporaneous research documentation

- **Decision and status.** Approved by the user in the documentation milestone. Maintain linked decision and experiment logs alongside the research plan, including informative failures and supersession history.
- **Context and motivation.** Preserve why significant choices were made and what evidence supports them for the final academic presentation or report.
- **Alternatives and rationale.** The user explicitly requested contemporaneous records of decisions and results. No competing workflow was documented.
- **Evidence.** Constraint from the user's documentation request. [Persistent project instructions](AGENTS.md#research-documentation)
- **Trade-offs.** Logging adds milestone work. Limit individual entries to choices and tests that materially affect interpretation, validity, reproducibility, resources, or outcomes.

### D-009 · 2026-11-29 · Offline backend and fixture output contract

- **Decision and status.** Approved implementation scope. Use a typed standard-library backend interface and a fixture-backed mock. The backend receives prompt and model configuration. The runner owns trial labels, parsing, and persistence.
- **Context and motivation.** Exercise the experiment path without spending, using external services, or deciding the research prompt. The fixed case list bounds execution to seven mock calls per invocation.
- **Alternatives and rationale.** Provider SDK adapters would require provider-specific integration and verification. A single mock with deterministic short and long responses exercises the shared contract and lets tests deliberately trigger malformed, missing, truncated, timeout, and rate-limit outcomes. A strict two-field parser avoids guessing which integer is the score.
- **Evidence.** Measured offline behavior in E-004. [Backend contract](fraud_harness/inference.py) · [Mock scenarios](tests/fixtures/responses.json)
- **Trade-offs.** The fixtures establish wiring and error classification. Provider response formats, credentials, context limits, retry timing, and token budgets still need verification before live use. Synthetic runs cannot establish model quality.

### D-010 · 2026-11-29 · Checkpoint keys and attempt persistence

- **Decision and status.** Approved implementation scope. Use SQLite with one atomic record per request/configuration/trial identity. The key includes the complete prompt, trial metadata, repeat ID, and mock response fixture fingerprint. Resume completed outcomes, including recorded failures.
- **Context and motivation.** The offline benchmark needs durable failure records and repeatable restarts while keeping intentional repeats independent.
- **Alternatives and rationale.** A JSONL ledger would be easy to inspect but would require separate coordination to guard partial writes and concurrent duplicate calls. SQLite provides transactional lookup and insertion with a unique key using the standard library. An explicit repeat ID distinguishes fresh trials without clearing prior records.
- **Evidence.** E-004 measured fresh calls, zero-call resume, repeat isolation, and SQLite integrity. The automated tests also exercised concurrent requests for the same key.
- **Trade-offs.** The write transaction spans the mock call and serializes writers. A process interruption before commit may rerun the unfinished trial. The offline runner performs no automatic retries so each injected failure remains visible. Live retry, quota, and concurrency policy remain open.

### D-011 · 2026-11-29 · Groq Chat Completions adapter

- **Decision and status.** Approved adapter preparation only. Add a standard-library HTTPS adapter for the candidate `openai/gpt-oss-20b` behind the shared backend contract. Use non-streaming on-demand text with hidden reasoning, and keep credentials separate from saved settings.
- **Context and motivation.** Preserve the existing synthetic prompts and parser during provider feasibility testing. Save effective settings, rate-limit headers, response payloads, and per-attempt diagnostics.
- **Alternatives and rationale.** JSON Object Mode and JSON Schema are documented but would change the output contract being checked. An SDK could reduce HTTP wiring and add a dependency. A direct HTTPS call gives the adapter control of retry accounting, credential handling, and redirect behavior with the existing runtime.
- **Evidence.** Provider documentation and paper comparison in E-005. Mocked HTTP behavior in E-006. [Adapter](fraud_harness/groq.py)
- **Trade-offs.** Manual account-tier verification is required before inference. The implementation supports the selected text path, and actual API behavior remains untested.

### D-012 · 2026-11-29 · Pilot quotas, retries, and proposed trial matrix

- **Decision and status.** Approved safeguards implementation. The live plan is proposed and awaits approval. Use a persistent SQLite budget ledger, serial requests, rolling reserved quotas, one retry per trial, and stop conditions for provider or local exhaustion. Propose six synthetic trials and up to four additional HTTP attempts, capped at ten requests and 30,000 reserved tokens.
- **Context and motivation.** Retries may consume quota even when responses are missing. Resume must account for sent attempts, and repeated predictions must keep distinct trial IDs.
- **Alternatives and rationale.** Actual-usage-only accounting leaves timeouts and retries unbudgeted. A prompt-byte reservation plus fixed framing allowance and a provider completion cap gives conservative local control without adding a tokenizer. A short smoke test followed by balanced repeats can check both prompt sizes and catch format or quota issues before the rest of the pilot.
- **Evidence.** Public Free limits in E-005. Mock budget checks in E-006. Measured fixture lengths and planning arithmetic in the [pilot plan](docs/REPRODUCIBILITY.md#approval-gated-benchmark-proposal).
- **Trade-offs.** Reservations can overestimate usage, and the provider's accounting can differ. The 512-token candidate cap may truncate responses at medium reasoning effort. The ledger enforces the cap for this pilot and does not see other clients in the organization.

### D-013 · 2026-11-29 · Approved synthetic pilot and truncation stop

- **Decision and status.** Approved. Authorize the six-trial synthetic pilot proposed in D-012, conditional on account, model, and quota verification. Use the approved 512-token completion cap and stop if a trial truncates or fails to produce a valid final answer. The pilot stopped on the first long trial. Any changed completion cap requires review.
- **Context and motivation.** Check actual token usage, parse validity, and quota behavior before approving further live calls or any research configuration.
- **Alternatives and rationale.** The approved smoke gate checks the short prompt first. Continuing after the long truncation or raising the cap in place would violate the approved stop condition and mix configurations.
- **Evidence.** Account checks and client compatibility in E-007. The long response in E-008 used 512 completion tokens, including 510 reasoning tokens, and returned empty final content.
- **Trade-offs.** The fixed configuration exposes the truncation failure clearly, while four planned repeats remain unrun. The two observations support technical comparisons only.

### D-014 · 2026-11-29 · Isolated 2,048-token long-prompt diagnostic

- **Decision and status.** Approved for one new technical diagnostic. Repeat the saved `long-1` request with a 2,048-token completion cap and a new trial ID. Preserve the original trial and stop if the diagnostic truncates.
- **Context and motivation.** The original response used 510 of 512 completion tokens for reasoning and returned no final text. The budget is the suspected constraint.
- **Alternatives and rationale.** Lower reasoning effort would change the model's generation settings. Shortening the prompt would change the provided context. Holding both fixed allows a direct cap comparison at the same seed, with provider sampling and serving variability still possible.
- **Evidence.** Original result E-008. The existing byte-based reservation is 2,841 prompt bytes + 256 framing + 2,048 completion = 5,145 tokens per attempt, or 10,290 with one retry. The 8,000-token rolling window requires pacing between two such attempts.
- **Trade-offs.** The larger cap raises the worst-case quota reservation. One paired technical observation cannot establish repeatability, a reliable truncation rate, or a final cap for research.

### D-015 · 2026-11-29 · One-working-day exploratory scope

**Status update, 2026-11-29.** Superseded by D-016. The original proposal status is preserved below.

- **Decision and status.** The user approved the eight-hour and $0 constraints, one model and one public dataset, RQ1/RQ2 priority, and optional RQ3. The specific protocol in the [one-day proposal](RESEARCH_PLAN_PRE_PIVOT.md#one-day-exploratory-proposal) is proposed and awaits approval. It narrows D-007 for this milestone if approved.
- **Context and motivation.** Prioritize empirical results, statistical summaries, and presentation figures. E-009 produced a valid long answer at 2,048 with medium reasoning, so additional synthetic settings sweeps would displace research time.
- **Alternatives and rationale.** Use GPT-OSS-20B on Groq Free and reuse the existing adapter, parser, and SQLite store. Propose PaySim for its publisher-documented license, interpretable inputs, standard CSV, and simulated rather than personal transaction data. CCF has anonymized PCA features, IEEE-CIS adds preprocessing and usage checks, and the Handbook simulator's raw release uses daily pandas pickle files with separate dataset licensing to verify. Lower reasoning effort or a second backend adds a confound or setup work. RQ3 and population-level metrics are outside the core day plan.
- **Evidence.** E-008 and E-009 provide measured token usage and quota headers. The publisher warns against balance columns that encode cancellation. [PaySim publisher](https://www.kaggle.com/ealaxi/paysim1/metadata) · [Handbook data format](https://fraud-detection-handbook.github.io/fraud-detection-handbook/Chapter_3_GettingStarted/SimulatedDataset.html) · [Groq data controls](https://console.groq.com/docs/your-data)
- **Trade-offs.** The small, enriched, simulator-derived sample supports within-target exploratory contrasts. It offers little precision for aggregate performance and limited generalization to real fraud. Download access has not yet been exercised. Exact call feasibility depends on rendered prompts, observed calibration usage, and available shared quota.

### D-016 · 2026-11-29 · Pivot to statistical neighborhood analysis

- **Decision and status.** Approved direction. Prioritize class-conditional neighborhood composition, neighborhood size effects, and reference-prevalence effects under the eight-hour and $0 constraints. GPT-OSS-20B validation is optional after core analysis. Supersedes D-015 and the former inference-led scope in D-001. The old design remains archived.
- **Context and motivation.** A paired LLM label-intervention grid has substantial token and time costs even at small target counts. Local retrieval supports thousands of targets and deeper class-conditional comparisons within the deadline.
- **Alternatives and rationale.** The six-target inference proposal is retained as history. A retrieval-first study addresses when historical context could mislead a majority-based predictor. Optional LLM work can still test whether actual model behavior follows that signal.
- **Evidence.** E-008 and E-009 measured long-prompt truncation and token usage. E-010 and E-011 verified a local PaySim release and scoped the compute.
- **Trade-offs.** Core results characterize context and its KNN consequences. Claims about how LLMs react to that context require optional RQ4 evidence.

### D-017 · 2026-11-29 · PaySim representation and retrieval matrix

**Status update, 2026-11-29.** Approved for execution by D-018, with amount-distance robustness added. The original proposal status is preserved below.

- **Decision and status.** Proposed for review. Use the original PaySim CSV and the chronological data, split, feature, sampling, prevalence, and voting specifications in the [revised plan](RESEARCH_PLAN.md).
- **Context and motivation.** Preserve interpretable inputs, prevent shared-account and balance leakage, and hold database size and targets fixed when changing class composition.
- **Alternatives and rationale.** Exclude balances because of cancellation-related leakage and omit the existing fraud flag and opaque IDs. Use step as a split variable because class prevalence drifts sharply. Thresholding or duplicating positives would respectively change the retrieval estimand or inflate the influence of individual records. Sample unique records without replacement and keep stable top-k tie handling. Exact blocked cosine avoids an approximate index dependency and permits a direct correctness check.
- **Evidence.** E-010 shows 5,561 reference fraud rows and 1,600 evaluation fraud rows before eligibility filters, plus strong evidence against balance features. E-011 shows that the candidate representation matched transaction type on all retrieved examples in a small validation check. [Publisher data card](https://www.kaggle.com/ealaxi/paysim1/metadata)
- **Trade-offs.** High similarity can compress similarity weights and produce boundary ties. Reference class enrichment can alter type and amount composition. One natural reference sample represents a very rare fraud rate, while the later evaluation window has higher simulator prevalence. Interpret results in this temporal setting and report regime and class counts.

### D-018 · 2026-11-29 · Frozen retrieval matrix and robustness comparison

- **Decision and status.** Approved. Run D-017 with the requested exact-type log-amount-distance robustness check. Use the complete reference and target matrix for both methods.
- **Context and motivation.** Float32 cosine scores can tie or cluster near one, so small rank differences might influence which labels determine a majority.
- **Alternatives and rationale.** Exact amount distance preserves the approved inputs and avoids another model or indexing dependency. The full comparison took about 21 seconds, so a smaller robustness subset would provide less evidence with little time savings. Use 2,000 fixed-seed target-level paired bootstrap replicates and check endpoint-disjoint targets for the key contrasts. Use one frozen reference sampling seed for the approved matrix.
- **Evidence.** E-011 flagged cosine concentration. E-012 verified stable top-k and account masking against brute force. E-013 quantified neighborhood overlap, ties, voting, and uncertainty.
- **Trade-offs.** Results are conditional on a single reference draw, chronological PaySim drift, and two features. Some classifiers share almost identical scores, and alternative neighborhoods can contain different records even when the majority agrees. Paired intervals capture evaluation-target variation conditional on the frozen reference draw.


### D-019 · 2026-11-29 · Proposed class-aware retrieval extension

- **Decision and status.** Proposed for approval. Evaluate a same-type, amount-constrained cosine reranker with a smoothed local fraud odds-lift term. Keep the natural reference database and k=20. Preserve the RQ1–RQ3 results. No LLM inference.
- **Context and motivation.** E-013 found 88.3% misleading majorities for enriched fraud targets at k=20 under natural prevalence, versus 77.6% under the 2% reference condition. Near-identical similarities made conventional weighting largely ineffective. Local evidence can vary even within a fixed database prevalence.
- **Alternatives and rationale.** Considered allocation proportional to a class-conditional nearest-neighbor density estimate. It is interpretable but can be sensitive to sparse or repeated amounts and to separate class bandwidths. A fixed fraud quota risks changing votes even where local evidence is weak. The proposed reranker has a baseline fallback, no enforced target-level class share, and a bounded pool of comparable additions. A constant-boost ablation examines the incremental value of local odds lift. A small validation-only grid controls added engineering and false positives.
- **Evidence.** E-013 provides the observed motivation. Class-conditional neighborhood densities and prior adjustment have precedents. The project-specific hypothesis is whether the bounded adaptive ranking improves PaySim outcomes under frozen controls. SimPO and the student extension motivate the research structure of changing one component and testing it against controlled baselines. [Class-conditional kNN](https://peerj.com/articles/cs-194/) · [SimPO](https://arxiv.org/abs/2405.14734) · [AdaptiveSimPO](https://github.com/benzeng03/AdaptiveSimPO)
- **Trade-offs.** The score is a retrieval heuristic. A validation FPR guard does not ensure the same FPR on the later window. Reuse of previously characterized panels makes the extension exploratory. The method, parameter grid, guard, and metrics are detailed in the [research proposal](RESEARCH_PLAN.md#proposed-class-aware-retrieval-extension). No extension experiments have run.

### D-020 · 2026-11-29 · Approved adaptive odds-lift protocol

- **Decision and status.** Approved. Implement Candidate A from D-019 and the constant-boost ablation on the frozen natural reference. The 20-slot majority rule, existing 2% comparison, validation FPR allowance of 0.10 percentage points, and tie-break order are fixed.
- **Context and motivation.** Compare adaptive local support with global enrichment and with a boost that does not vary by local odds. Separate neighborhood changes from classifier gains and false-positive counts.
- **Alternatives and rationale.** The constant control shares the eligibility, window, prior support, and cosine scaling rules, but uses a unit boost on supported windows even when estimated lift is zero. This removes the local-evidence gate and lift magnitude together. The adaptive boost is one scalar computed per target and applied uniformly to candidate fraud records. The resulting fraud count comes from competition with cosine relevance. At zero boost the routine returns the exact baseline ranking.
- **Evidence.** D-019 specifies equations. Validation uses all 197,240 transactions in steps 501–600. Target labels are withheld from retrieval and used only to score outputs. E-014 onward records correctness and measured outcomes.
- **Trade-offs.** The odds lift is based on a smoothed local share relative to the eligible same-type prior, under a working Beta-binomial model. Dense overlapping windows and simulator fraud structure limit probabilistic interpretation. The unit ablation tests the full adaptive modulation against constant promotion. It does not independently identify the gate and the magnitude effects.

**Execution update, 2026-11-29.** Validation selected λ=0 for both methods under the agreed rule. The unchanged freeze was used on evaluation. The nonzero validation results document a change in neighborhood composition without a change in majority predictions. A future comparison of this reranker against ordinary cosine would require a separately proposed configuration that actually changes the frozen neighborhoods. See E-015 and E-016.

### D-021 · 2026-11-29 · Proposed paired GPT-OSS behavior study

- **Decision and status.** The user accepted the local odds-lift null result without retuning. Proposed for approval: compare GPT-OSS-20B responses on 26 targets under two frozen cosine conditions. Maintain existing RQ1–RQ3 and odds-lift artifacts. No inference before approval.
- **Context and motivation.** The study asks whether scores respond when additional minority examples leave the strict KNN majority unchanged. Ten fraud targets are allocated to this primary contrast. The remaining targets check corrected majorities, stable evidence, and legitimate cases.
- **Alternatives and rationale.** A broad performance benchmark would overreach the stratified sample and deadline. Using the selected adaptive and constant rerankers would provide identical neighborhoods. Label manipulation would change the question. The 26-target allocation leaves quota margin beyond eight reserved retries; an evaluated 28-target design reserved 195,905 tokens and left little room after earlier usage.
- **Evidence.** E-013 and E-016 motivate the contrasts; E-017 verifies exact local prompt rendering and planning. [Protocol](RESEARCH_PLAN.md#proposed-paired-llm-behavior-check) · [Groq limits](https://console.groq.com/docs/rate-limits)
- **Trade-offs.** Type balance and enriched selection help comparison across strata. Small cells and selection on prior KNN behavior limit generalization. Reference enrichment changes neighbors and their features jointly. Three prompts are identical between conditions and serve as repeatability observations.

### D-022 · 2026-11-29 · Approved frozen paired LLM behavior study

- **Decision and status.** Approved exactly as rendered in D-021. Twenty-six pairs, 52 planned calls, up to eight retries, no more than 60 attempts or 183,407 reserved tokens. Keep settings, prompts, order, sample and score ≥4 decision rule fixed during analysis.
- **Context and motivation.** Test whether downstream LLM scores can respond to retrieval changes even when KNN has the same legitimate majority.
- **Alternatives and rationale.** Preserve both genuine neighborhoods and the approved order. Analyze the ten unchanged-majority fraud pairs as primary. Three identical prompts measure response repeatability with a best-effort seed. Do not revisit the odds-lift method.
- **Evidence.** E-017 contains the offline preflight and artifact fingerprints. The current Console showed Free and organization limits of 30 RPM, 1,000 RPD, 8,000 TPM and 200,000 TPD. The activity chart was consistent with about 3.5k previously reported project tokens and can lag. The execution runner checks the approved hashes, completes pairs in adjacent order, and stores results and quota separately.
- **Trade-offs.** A small stratified sample supports paired descriptions. Condition differences bundle example features, labels, and ordering. The Console usage view is not an exact daily token counter. Qualitative explanation coding is descriptive and uses a single reviewer.
- **Explanation review rule.** Code explicit references to historical fraud, explicit appeals to the majority or fraud frequency, explicit target–fraud example similarity, and checkable unsupported claims against the prompt. Keep general plausibility judgments separate from factual errors. Describe shifts in cited evidence with the explanations as written. Choose illustrations by primary maximum increase, decrease if present, smallest absolute primary change, and differing identical-prompt scores if present, breaking ties by scheduled pair ID.

**Execution update, 2026-11-29.** All 26 pairs completed under D-022. E-018 records the primary score changes, legitimate-control false positives, explanation audit, and quota. The odds-lift null result remains accepted and no further experiments were started.

### D-023 · 2026-11-29 · Publication and artifact boundaries

- **Decision and status.** Prepare the submission locally for review. Publish code, documentation, aggregate results, reviewed figures, and sanitized LLM paired scores. Keep the original outputs unchanged under the ignored local run tree. A GitHub remote, publication approval, and any repository license remain pending.
- **Context and motivation.** Let readers inspect the research findings and regenerate the LLM figures without a credential or the raw dataset.
- **Alternatives and rationale.** The private databases and exact sample manifestations provide richer traces but contain unnecessary record-level detail. Publish digest-based provenance and a deterministic reconstruction workflow instead. Cite publisher-hosted material and use a separate curated publication directory.
- **Evidence.** E-019 checks the prepared package against the original outputs and verifies the clean-copy workflow. [Artifact boundaries](docs/ARTIFACTS.md) · [Reproduction](docs/REPRODUCIBILITY.md) · [Third-party notices](docs/THIRD_PARTY.md)
- **Trade-offs.** The public figures can be reproduced from sanitized outputs. Exact private inputs require rebuilding from the publisher archive. Fresh model outputs may differ from the recorded run.

### D-024 · 2026-11-29 · Proposed class-conditional fraud classification

- **Decision and status.** Feasibility audit authorized and complete. Classifier development and evaluation remain proposed. Preserve the previous research plan and all study outputs. E-020 and E-021 document the evidence for reopening with a separate method.
- **Context and motivation.** Odds-lift was limited by available local fraud examples, and ordinary voting discarded minority evidence below the majority threshold. A class-conditional density ratio can compare minority and majority support directly using transaction type and log amount.
- **Alternatives and rationale.** Compare ordinary k=20 KNN, matched-FPR natural and enriched KNN, cosine-weighted KNN, raw class-distance ratios, factored kNN density, Gaussian KDE, logistic regression and shallow gradient boosting. Preserve the old results and match the new eligibility and pools across methods. Prefer a common historical training/reference pool purged of validation and proposed evaluation endpoints for the primary matched comparison, with a predeclared historical replacement sample and explicit exclusions. A query-only mask paired with an unrestricted static-model fit would create different training eligibility.
- **Proposed controls.** Freeze residual evaluation IDs before new validation scoring. Use separate chronological validation segments for hyperparameters, calibration and thresholds. Try common m in {5,10,20} and radius floors {1e-4,1e-3} in log units, with type pseudo-count 0.5. Consider Gaussian KDE bandwidths {0.025,0.10,0.25}, two logistic regularization strengths {0.1,1}, and two shallow boosting leaf caps {7,15}. Keep amount-only evidence neutral if either class lacks support. Report recall at a validation-targeted FPR of 0.1%, with 0.01%, 0.05% and 0.5% secondary thresholds, plus actual counts and resulting evaluation FPR. A constant prior shift is a calibration/operating-point sensitivity only.
- **Evidence.** The class distributions have differing overlap and discrete amount spikes. The residual same-period cohort is feasible by row, but the original study sampled all 143 later steps. Related methods include nearest-neighbor density estimation and prior shift. [Loftsgaarden and Quesenberry](https://doi.org/10.1214/aoms/1177700079) · [K conditional nearest neighbor](https://peerj.com/articles/cs-194/) · [Saerens et al.](https://pubmed.ncbi.nlm.nih.gov/11747533/)
- **Trade-offs.** A new end-of-archive cohort is individually unscored but temporally characterized. Global endpoint purging uses prospective membership IDs without labels, reduces historical support and changes the study population. Boundary correction, finite-radius floors and fallback can affect comparisons with raw distances. New methods may overfit PaySim's amount caps or fail under temporal drift.

### D-025 · 2026-11-29 · Approved Phase 2 seal and analysis contract

- **Decision.** Execute the approved statistical comparison under D-024. The exact 98,245 candidate row IDs and features were sealed without later-window outcomes. Use the full eligible historical population and matched nested 100k natural/2% samples after a single global endpoint purge. Keep all earlier output and publication directories intact.
- **Analysis.** Fit only two inputs. Use three chronological validation segments. Treat recall at the validation-targeted 0.1% FPR as primary. Predeclare the CASH_OUT versus TRANSFER hypothesis and assess it with within-type ROC-AUC versus type-only (constant within type), and paired type-specific recall effects at the overall frozen threshold. Report a recall interaction as a descriptive comparison. Use paired resampling of targets within true class, conditional on the frozen models and reference pools, without treating operating points as independent observations.
- **Implementation choices.** Use support-aware interval lengths, no amount contribution for insufficient class support, and log ratios. KDE uses reflected Gaussian smoothing of a predeclared 0.0025-wide log-amount grid for scalability. Exact cosine candidate reduction exploits one-hot type plus scalar amount, with stable source row order and float64 angular comparison. Use a monotone probability calibration map. Separate probability/prior effects from score ranking.
- **Safeguards.** Before opening outcomes, save settings and thresholds and score the sealed features in a separate command. Endpoint purging uses account membership to establish eligibility and does not use holdout labels. The residual cohort remains same-period and previously characterized in aggregate. No LLM calls, paid services, commits, or pushes.

### D-026 · 2026-11-29 · Proposed Phase 3 downstream experiment

- **Decision and status.** Proposed and awaiting approval. Prefer 50 targets under A/C/D across four Free quota periods. Keep all five frozen prompt configurations ready if six periods are available for the 50-target design. No live inference during preparation.
- **Context and motivation.** Phase 2 natural factored density improved ranking and recall at the validation-targeted operating point relative to natural tuned KNN, with a higher realized FPR. The downstream test asks whether balanced retrieval, a population-rate cue, and actual frozen statistical evidence change LLM results.
- **Alternatives and rationale.** A/C/D preserves the clean fixed-history D−C contrast and a practical A versus C comparison while reducing calls. The full design separates balanced retrieval from prevalence wording and assesses density evidence on ordinary histories. 100 and 200 targets give greater coverage but require many more Free periods under conservative reservation. No disagreement sample is included in the primary design.
- **Safeguards.** Random equal-class sampling within supported types in the previously evaluated same-period cohort, exact reference and score checks, fixed prompts, counterbalanced order, no target labels, IDs, balance values or binary statistical judgment in prompts. [Phase 3 protocol](RESEARCH_PLAN.md#proposed-phase-3-downstream-llm-protocol)
- **Trade-offs.** The 50-target sample gives 25 legitimate cases and cannot resolve fraction-of-a-percent FPR. Conditions are compared at the same sample and threshold, and a stratified evaluation does not estimate deployment precision. Exact account headroom remains a launch gate.

### D-027 · 2026-11-29 · Approved Phase 3 launch and quota gate

- **Decision and status.** Approved the frozen 50-target A/C/D design from D-026. Period one is paused before inference because available organization token headroom has not been confirmed. Preserve the 150 calls, 167-attempt ceiling, and exact quota-period boundaries.
- **Execution.** Pin the approved proposal, prompts, and cohort by SHA-256. Use one checkpointed response store, a separate persistent budget per period, and the frozen target groups. Require a current Free and quota confirmation before accessing the key or sending a request. Preserve and stop on validation or quota failures. Resume skips existing successful checkpoints and halts for review if there was an attempt without a matching response record.
- **Evidence and trade-offs.** The Free Console shows an activity view and limit values rather than an exact remaining daily balance. The previous 34,197-token run finished on the same displayed UTC date. Subtracting it from 200,000 yields at most 165,803 tokens under conservative planning, 4,450 below the first-period reservation. No attempt will be sent based on an assumed reset or cached-token credit. See E-025.

### D-028 · 2026-11-29 · Phase 3 execution budget alternatives

- **Status.** Proposed. Keep D-027 in force until execution-only changes are approved. Preserve the frozen cohort, prompts, model settings, target and condition order, and global 167-attempt ceiling.
- **Evidence.** The [Groq rate-limit documentation](https://console.groq.com/docs/rate-limits) describes daily request and minute token headers. The [API reference](https://console.groq.com/docs/api-reference) defines the completion limit and usage reporting. The [prompt caching guide](https://console.groq.com/docs/prompt-caching) documents post-processing credit for cached input. These sources do not establish refund of unused completion headroom against the daily token limit.
- **Alternatives and trade-offs.** Keep full local charges per attempt. A five-target prefix with two retry slots requires 57,981 tokens and 17 requests. Alternatively, three independently verified quota periods of 17/17/16 contiguous targets with 6/6/5 retry slots require 194,156/194,167/180,625 tokens. This fits the published daily limit but leaves little room for shared traffic in the first two periods. Dynamic daily reconciliation remains contingent on authoritative accounting evidence.

### D-029 · 2026-11-29 · Developer budget and expanded Phase 3 feasibility

- **Approved constraints.** The user reports Developer with a $5 organization limit and authorizes cumulative Phase 3 API charges up to a stricter $4 local ceiling. Earlier Free-only execution rules are superseded for this milestone. The original paused run and all prior findings are preserved.
- **Implementation.** An offline SQLite ledger stores maximum on-demand token charges in integer USD picodollars, reserving atomically before transport when integrated. Unknown charges remain reserved across restarts. Reconciliation uses complete successful reported input and output counts without cache credit or separately charging reasoning. No paid transport is connected.
- **Alternatives.** The 12,700-call design exceeds $4 even if prompt charges and retries are zero and all calls hit the allowed completion cap. Keep the model cap and scientific controls. A reduced design is proposed pending selection and project-limit verification. See E-027.
- **Proposed fallback.** Evaluate 50 primary targets across A/B/C/D/E and a nested 10-target A/C/D comparison at 120B. With 25 and three retries respectively, the public context-size bound reserves $3.5616768. Defer repeatability under that bound.

### D-030 · 2026-11-29 · Frozen staged Developer execution

- **Status.** Approved for offline preparation; live execution awaits approval and project verification. Preserve all earlier files and results. Supersedes D-029's proposed reduced scope and D-027's Free-run boundaries.
- **Basis.** The official [Harmony formatter](https://developers.openai.com/cookbook/articles/openai-harmony) can count the reference-rendered conversation, including system reasoning effort and role delimiters. Groq's exact server template is not published. Use the providers' documented model context as the input bound and full completion allowance, with uncached on-demand rates, rather than relying on a 1,700-token estimate.
- **Execution.** Keep all four nested stages as a maximum. Atomically hold a complete target group with one retry per response. Persist all claims and outcomes in one SQLite ledger across restarts and billing months. Reconcile complete successful usage under public token pricing and retain unmatched, failed or incomplete-usage charges at the maximum. Resume by frozen group identity. Expansion gates depend only on technical completeness, cost and runtime.
- **Trade-offs.** The documented bound is large and the initial series is deliberately paced. The budget can halt the study early, and valid outcomes cannot justify expanding the sample. The official hidden-output switch is documented in [Groq reasoning](https://console.groq.com/docs/reasoning). See E-028.

### D-031 · Simplify active Phase 3 to GPT-OSS-20B and 200 frozen targets

- **Status.** Approved for execution. Supersedes D-030's expanded active plan. Preserve old manifests and documentation. Cancel 120B and repeatability. Preserve all existing prompt, cohort, evidence and statistical analysis controls.
- **Execution.** Begin with the existing 50-target ABCDE schedule and use the first C prompt for the single diagnostic. The earlier proposed E prompt is outside the revised 200 and was never called. If the diagnostic is valid, billed usage reconciles and rate headers support continuation, evaluate the block and then the remaining 150 as technically feasible. Never expand based on predictive results.
- **Rationale and limitations.** The primary scientific question concerns evidence downstream of one model. This design estimates paired effects on a fixed stratified cohort, with reduced breadth across model sizes and seeds. Keep the $4 ledger and $5 organization cap. Use header-driven pacing and serial transport.

### D-032 · 2026-11-29 · IEEE-CIS contrastive retrieval feasibility

- **Status.** Local feasibility approved. Proposed 60/20/20 chronological split and paper-style cosine diagnostic. Final feature policy, pairing method and evaluation protocol remain open.
- **Rationale and alternatives.** PaySim supports only two approved features. IEEE-CIS offers the published ten-feature starting point, but opaque counts, related transactions, and temporal drift can compromise interpretation. Compare with and without time, retain deepest-nonempty filtering and track separate top-20 backoff and pair-support backoff. Defer more complex matching pending evidence.
- **Evidence and limits.** FinFRE-RAG §3.3 and Table 8 motivate the baseline. Authorized acquisition is pending. Kaggle §7 restricts sharing competition data with nonparticipants, so keep transaction-level work local. See E-033 and the feasibility report.

### D-033 · 2026-11-29 · IEEE-CIS contrastive protocol recommendation

- **Status.** Proposed. Keep IEEE-CIS for local development, revise the ten-pair requirement, and retain TransactionDT for chronological splitting in the next validation probe. The evaluation reserve stays sealed.
- **Rationale.** Same-pool support was low in the natural legitimate stratum. Full-history backoff can create apparent cosine gains by changing the comparison pool but weakens categorical matching. Simple rank pairing yielded 109 operationally near pairs out of 5,000 and adding time reduced the number to six under the stricter time-inclusive rule.
- **Alternatives and trade-offs.** Forcing ten produces consistent prompt length and weak coverage of credible comparisons. A small variable number of pairs with an explicit proximity rule and abstention preserves comparability but may reduce eligible coverage. Quantify that coverage by target class on validation before freezing a method. Compare paired and unpaired presentation on identical examples. Data-sharing restrictions remain. See E-034.

### D-034 · 2026-11-30 · IEEE-CIS proximity matching go/no-go

- **Status.** Validation-only comparison completed. Recommend no-go for downstream inference with the current design.
- **Rationale.** Hold access and the original gate fixed. Cross-rank greedy matching increases coverage but supports only 2/16 natural fraud targets at depths 10, 25, and 50. Depth 50 adds supplemental fraud targets with a materially worse relevance tail. A selected-subset pilot would address a narrower question. Consolidate current findings. See E-035 and IEEE_CIS_PROXIMITY.md.

### D-035 · 2026-11-30 · Restore completed PaySim as the primary research direction

- **Status.** Approved by the project owner. Restore the completed D-031/E-031/E-032 checkpoint as the primary direction. The earlier retrieval investigation and completed Phases 1–3 form the presentation narrative.
- **Rationale.** The completed study links the majority-neighborhood failure to a mathematical evidence model, sealed statistical evaluation and controlled downstream prompt comparison. IEEE-CIS and proximity pairing remain exploratory. D-034's limited coverage and relevance trade-off remain valid.
- **Preservation and limitations.** Preserve all prior decisions, logs, code and local artifacts. No new scoring, inference, spending or version-control mutation. The presentation must retain the statistical-only comparator, false-positive counts, temporally characterized holdout limitation, and four Phase 3 C truncations. See E-036 and [research summary](PAYSIM_RESEARCH_SUMMARY.md).

### D-036 · 2026-11-30 · Prepare aggregate-only PaySim publication

- **Status.** Prepared for owner review. Publishing, committing and pushing await authorization.
- **Scope.** Include the completed PaySim phases, methods, public aggregates and figures, tests and chronology. Preserve the exploratory IEEE-CIS code and aggregate findings with no competition records. Keep original run artifacts local. See the [publication review](docs/PUBLICATION_REVIEW.md) and E-037.
- **Trade-offs.** Public aggregates support claim verification. Exact hosted response replay requires the original private ledger. Preserve remote history through a remote-based release branch rather than replacing GitHub main.
