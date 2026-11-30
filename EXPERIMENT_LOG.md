# Experiment log

Record meaningful feasibility checks and research runs in chronological order, including unsuccessful attempts that inform the project. Use a stable `E-NNN` ID and local date. Each entry records its objective, configuration, decision IDs, results, unexpected behavior, limitations, saved output paths, conclusion, and proposed next step. Link durable outputs by project-relative path when available. If output was only visible in a tool transcript, say so. Keep secrets and restricted records out of this log.

The entries below document initial setup and feasibility checks from the conversation. No inference or research experiments had been run at this point.

### E-001 · 2026-11-29 · Environment and repository inspection

- **Objective.** Inventory local prerequisites and locate the original paper without installing anything.
- **Configuration.** Inspected project files, macOS and hardware, interpreter paths and versions, and common Ollama locations. Checked for the presence of `GROQ_API_KEY` and `.env` without reading a key value.
- **Decisions.** D-002, D-003 in the [decision log](DECISION_LOG.md).
- **Results and observations.** Apple M4, 16 GB unified memory, macOS 15.7.3. Default Python 3.9.6 and native arm64 Python 3.12.4 from a local Python distribution. No Ollama binary on PATH or app in checked Applications locations. Neither the key environment variable nor the project `.env` was present. The paper was present in `references/`.
- **Unexpected behavior or failures.** `git status` failed because the directory had no Git metadata. A `sysctl` hardware probe was denied, and `system_profiler SPHardwareDataType` supplied the hardware details. `pdftotext` was unavailable. Bundled `pypdf` layout extraction yielded little text, and standard extraction recovered readable text from the 16-page paper.
- **Limitations.** Checks reflect the active shell and the locations inspected. They establish neither authenticated provider access nor inference performance.
- **Saved outputs.** No durable raw inspection output. Findings are recorded in the tool transcript and [README](docs/REPRODUCIBILITY.md#local-setup-and-proposed-layout).
- **Conclusion and next step.** An existing interpreter supports an offline benchmark setup. Groq credential setup and optional Ollama installation remain future steps.

### E-002 · 2026-11-29 · Provider documentation review

- **Objective.** Identify documented candidates, ceilings, and settings for a zero-spend feasibility pilot.
- **Configuration.** Reviewed public Groq and Ollama documentation without authenticated requests or model downloads.
- **Decisions.** D-003, D-006, D-007 in the [decision log](DECISION_LOG.md).
- **Results and observations.** Groq listed `openai/gpt-oss-20b` and Free limits of 30 requests/min, 1,000 requests/day, 8,000 tokens/min, and 200,000 tokens/day. Its docs list low, medium, and high reasoning effort. Ollama's registry listed `gemma3:12b` at approximately 8.2 GB on disk. These are published figures. [Groq model](https://console.groq.com/docs/model/openai/gpt-oss-20b) · [Groq limits](https://console.groq.com/docs/rate-limits) · [Ollama tags](https://registry.ollama.com/library/gemma3/tags)
- **Unexpected behavior or failures.** None recorded during the documentation review. Authenticated checks were outside the setup scope.
- **Limitations.** Published limits can change or differ by organization. Disk size does not measure peak unified memory use. No latency, token consumption, score validity, or repeatability measurements exist.
- **Saved outputs.** No durable raw provider response. Sources and findings are linked in the [README](docs/REPRODUCIBILITY.md#feasibility-benchmark-plan).
- **Conclusion and next step.** Check account tier, model access, and organization quota before an approved Groq smoke request. Assess actual memory pressure if an Ollama trial is approved.

### E-003 · 2026-11-29 · Setup verification

- **Objective.** Verify that the proposed Python environment can be created and that documentation links and ignore rules work on representative paths.
- **Configuration.** Created a temporary virtual environment using `python -m venv`. Used a temporary Git repository with a copy of the project's ignore file and checked README relative links for file existence.
- **Decisions.** D-002 in the [decision log](DECISION_LOG.md).
- **Results and observations.** The isolated interpreter imported `json`, `ssl`, `unittest`, and `urllib.request`. Local README links resolved. `git check-ignore` matched representative credential, data, model, raw-output, and cache paths. README, the paper, a synthetic fixture path, and `.env.example` were eligible for tracking.
- **Unexpected behavior or failures.** None in the final verification checks. The temporary Git repository addressed the workspace status failure recorded in E-001.
- **Limitations.** These were representative setup checks. The inference harness was still a proposal.
- **Saved outputs.** No durable raw verification output. Results are in the tool transcript. The checked artifacts are [README.md](README.md) and [.gitignore](.gitignore).
- **Conclusion and next step.** Initial setup was verified. The proposed implementation milestone begins with synthetic fixtures and mocked inference.

### E-004 · 2026-11-29 · Offline synthetic harness verification

- **Objective.** Verify parser, backend contract, metadata persistence, failure classification, resume, and repeat isolation without a model.
- **Configuration.** Python 3.12.4, standard-library unittest and SQLite, one hand-authored synthetic target, 20 labeled historical examples, and seven fixed mock scenarios per repeat. Ran `python -m unittest discover -s tests -v`. Ran `python -m scripts.benchmark_inference --output runs/offline-harness-v1.sqlite3` twice, then repeated it with `--repeat-id repeat-1`.
- **Decisions.** D-009 and D-010 in the [decision log](DECISION_LOG.md).
- **Results and observations.** All 10 tests passed. Fresh, resumed, and intentional-repeat CLI runs invoked the mock 7, 0, and 7 times respectively. SQLite integrity returned `ok`. The file contains 14 records, including four parsed mock outputs and two records for each of the five error categories.
- **Unexpected behavior or failures.** No verification failures. Malformed score, missing output, truncation, timeout, and HTTP 429 were injected and recorded as expected.
- **Limitations.** Mock values and timings provide no empirical evidence about model accuracy, runtime, or throughput. No network traffic, rate-limit pacing, or provider-specific behavior was tested.
- **Saved outputs.** `runs/offline-harness-v1.sqlite3` is an ignored local file. Scenario inputs are under [tests/fixtures](tests/fixtures).
- **Conclusion and next step.** The offline harness passed its technical checks. The next proposed milestone is Groq Free account verification and adapter preparation, with a separate approval gate before any live synthetic inference.

### E-005 · 2026-11-29 · Groq documentation and paper comparison

- **Objective.** Verify documented model availability, limits, and settings for the candidate and compare them with FinFRE-RAG.
- **Configuration.** Reviewed public Groq model, API, rate-limit, reasoning, billing, and structured-output documentation and the local paper's Appendices B–D. Checked only whether a local credential source was present. No authenticated request was made.
- **Decisions.** D-011 and D-012 in the [decision log](DECISION_LOG.md).
- **Results and observations.** Groq publishes a 131,072-token context, 65,536-token maximum completion, and Free limits of 30 RPM, 1,000 RPD, 8,000 TPM, and 200,000 TPD for `openai/gpt-oss-20b`. The API documents the sampling values and medium reasoning setting used in the paper. The paper's 16,384 maximum length and vLLM environment are distinct from the proposed Groq cap and serving setup. A local `.env` was present, with its contents uninspected.
- **Unexpected behavior or failures.** No account-level result was obtained.
- **Limitations.** These are provider documentation and paper findings. The project's access, account tier, quota headroom, settings compatibility, and actual token use are still unknown.
- **Saved outputs.** Findings and citations are recorded in the [README](docs/REPRODUCIBILITY.md#official-settings-and-paper-comparison). No live response was collected.
- **Conclusion and next step.** Confirm Free tier, project model access, and quota in the Console before any approved smoke test.

### E-006 · 2026-11-29 · Groq adapter mocked HTTP verification

- **Objective.** Verify payload construction, secure credential loading, response normalization, retries, pacing, and cap enforcement without sending requests.
- **Configuration.** Python 3.12.4, mocked opener and HTTP responses, fake clock, and temporary SQLite stores. Ran `python -m unittest discover -s tests -v`.
- **Decisions.** D-011 and D-012 in the [decision log](DECISION_LOG.md).
- **Results and observations.** All 25 tests passed, including 15 Groq-specific tests. Checks covered success and usage persistence, resume, credential precedence and redaction, Free confirmation, 429/timeout/server retry, daily exhaustion, auth and cooldown stops, rolling RPM and TPM, provider token reset pacing, request and token caps, invalid settings, missing text, and truncation.
- **Unexpected behavior or failures.** No failed verification checks. HTTP and transport failures were injected deliberately.
- **Limitations.** The tested bodies and timings were synthetic. Live behavior, runtime costs, and token estimates were not measured.
- **Saved outputs.** [Mock tests](tests/test_groq.py) reproduce the checks. Temporary databases were cleaned up by the test suite. Test output was recorded in the milestone tool transcript.
- **Conclusion and next step.** The adapter passes offline checks. Review and approve the six-trial live proposal only after confirming the account is on Free and has quota headroom.

### E-007 · 2026-11-29 · Groq Free account and model preflight

- **Objective.** Confirm the Free tier, organization limits, project headroom, and access to the exact model before sending a synthetic prompt.
- **Configuration.** Read the authenticated Groq Console and queried the model metadata endpoint using the existing local credential. The requests carried no inference prompt.
- **Decisions.** D-011, D-012, D-013.
- **Results and observations.** The Console showed Free as the current $0 plan, no custom Default Project rate limits, and organization limits of 30 RPM, 1,000 RPD, 8,000 TPM, and 200,000 TPD for `openai/gpt-oss-20b`. November activity displayed no usage. An authenticated HTTP 200 model list included the active candidate.
- **Unexpected behavior or failures.** The sandboxed model request could not resolve the host. With network permission, Groq's edge returned HTTP 403 (error 1010) for Python's default client identifier. A curl metadata check and then Python with an explicit project User-Agent both returned HTTP 200. The adapter now uses that identifier.
- **Limitations.** The Console notes activity can lag by up to 15 minutes. The read-only check establishes model listing and account configuration. The smoke response provides the live quota snapshot.
- **Saved outputs.** Redacted metadata status and Console observations are in the milestone tool transcript. No credential or raw account data was saved.
- **Conclusion and next step.** The preflight gates were satisfied. Started the approved short synthetic smoke test.

### E-008 · 2026-11-29 · Live Groq synthetic pilot, stopped at truncation

- **Objective.** Check score parsing, token usage, latency, and quota enforcement with short and 20-example long prompts at the approved 512-token cap.
- **Configuration.** `openai/gpt-oss-20b`, temperature 0.6, top-p 0.95, medium effort, seed 42, non-streaming on-demand text with hidden reasoning. Ran `python -m scripts.groq_synthetic_pilot smoke --confirm-free`, reviewed the smoke gate, then ran the same module with `rest --confirm-free`. The runner resumed the smoke record before calling the long trial. Local caps were 10 attempts and 30,000 reserved tokens.
- **Decisions.** D-012 and D-013.
- **Results and observations.** Both calls returned HTTP 200 and neither retried. `short-1` was valid with score 5, 138 input, 147 completion, and 115 reasoning tokens, 400.6 ms wall time, and finish reason `stop`. Remaining daily requests/minute tokens were 999/7,623. `long-1` had no score or explanation, 1,007 input, 512 completion, and 510 reasoning tokens, 813.4 ms wall time, and finish reason `length`. Remaining quota was 998/6,804. Reported total usage was 1,804 tokens. The ledger reserved 4,639 across two attempts, and both SQLite integrity checks returned `ok`.
- **Unexpected behavior or failures.** The first long response exhausted the completion cap and returned empty final content. The runner stopped with four trials unrun. The cap was unchanged.
- **Limitations.** Among two attempted predictions, one was valid and one truncated. One observation per length supports a descriptive comparison only. Repeat consistency was not measured. Dividing the 200,000-token daily quota by the observed total tokens per attempt gives illustrative ceilings of 701 short, 131 long, or 221 for an equal mix, before other use or retry costs. The long estimate counts truncated attempts.
- **Saved outputs.** Ignored local files `runs/groq-synthetic-2026-11-29/results.sqlite3` and `runs/groq-synthetic-2026-11-29/quota.sqlite3` preserve the full trials and budget reservations.
- **Conclusion and next step.** Review the long-prompt truncation. A separately approved synthetic follow-up can hold prompt and reasoning effort fixed while testing a revised completion cap with recalculated quota reservations.

### E-009 · 2026-11-29 · Isolated 2,048-token long-prompt diagnostic

- **Objective.** Test whether a larger completion budget lets the same long prompt produce a parseable final answer.
- **Configuration.** D-014. Reloaded the exact prompt and trial metadata from the original SQLite file in read-only mode. Kept GPT-OSS-20B, temperature 0.6, top-p 0.95, medium reasoning, seed 42, and the same request format. Changed only the completion cap to 2,048 and the trial ID to `long-cap-2048-1`. The Console still showed Free. The preceding response reported 998 daily requests and 6,804 minute tokens remaining, above the 5,145-token reservation for one attempt. Allowed two attempts and 10,290 reserved tokens total, paced by the rolling 8,000-token window. Only rate-limit and retryable transport errors could trigger a retry.
- **Results and observations.** HTTP 200 on one attempt, no retry. Score 5, finish `stop`, 1,047.1 ms wall time, 1,007 input and 657 completion tokens, including 601 reasoning tokens, for 1,664 total. Groq reported 999 daily requests and 6,793 minute tokens remaining after the call. The prior trial had 1,007 input and 512 completion tokens, including 510 reasoning tokens, 813.4 ms latency, finish `length`, and empty final text. Both result files passed integrity checks, the original remained truncated, and the separate diagnostic ledger contained one 5,145-token reservation. All 25 existing tests passed.
- **Unexpected behavior or failures.** None in the diagnostic. No remaining pilot trials resumed.
- **Limitations.** One successful run at the larger cap. Full long-prompt capacity is about 120 attempts per day at observed usage, before other traffic and retries, using the 200,000-token Free daily ceiling. This is technical validation with synthetic fixtures.
- **Saved outputs.** `runs/groq-long-cap-2048-2026-11-29/results.sqlite3` and `runs/groq-long-cap-2048-2026-11-29/quota.sqlite3`. Original outputs remain in `runs/groq-synthetic-2026-11-29/`.
- **Conclusion and next step.** Use 2,048 tokens and medium reasoning as the proposed one-day configuration, pending approval and a calibration check on the final research format.

### E-010 · 2026-11-29 · PaySim acquisition and data audit

- **Objective.** Verify access and provenance, confirm chronological fraud support, and audit leakage before freezing predictors.
- **Configuration.** Downloaded the Kaggle publisher's PaySim archive using the version-2 request. Streamed the single CSV in 200,000-row chunks using installed pandas 2.2.2 and NumPy 1.26.4. Profiled leakage in steps 1–600 and used later rows for split/type/label counts and schema checks only. Reproduce with `python -m scripts.audit_paysim data/paysim-v2.zip`.
- **Decisions.** D-016 and D-017.
- **Results and observations.** The archive contained a 493,534,783-byte CSV with 6,362,620 rows, 11 columns, no missing values, and steps 1–743. The proposed splits held 6,061,807 reference rows with 5,561 frauds (0.092%), 197,240 validation rows with 1,052 frauds (0.533%), and 103,573 evaluation rows with 1,600 frauds (1.545%). Positives occurred only in CASH_OUT and TRANSFER. On the development windows, amount exactly equaled the sender's old balance for 6,484 of 6,613 frauds and 0 of 6,252,434 legitimate rows. The existing flag was positive on eight frauds and zero legitimate rows. Published license is CC BY-SA 4.0. [Publisher data card](https://www.kaggle.com/ealaxi/paysim1/metadata)
- **Unexpected behavior or failures.** The actual maximum step was 743. macOS denied an auxiliary `time -l` sysctl, but the audit finished and a plain rerun reproduced the JSON byte for byte. The audit also showed temporal prevalence drift and strong type concentration.
- **Limitations.** Counts precede account exclusion and deduplication. This is simulated data with designed fraud patterns. The feature audit establishes associations and checks operational leakage risks.
- **Saved outputs.** `data/paysim-v2.zip`, SHA-256 `f7eef9ffad5cfa64a034143a5c9b30491d189420b273d5ad5723ca40b596613d`, and `runs/paysim-audit-v2.json`; both are ignored local files.
- **Conclusion and next step.** Review the candidate type and amount features and temporal sampling plan. Exclude balances and the existing fraud flag.

### E-011 · 2026-11-29 · Validation geometry and retrieval sizing checks

- **Objective.** Check cosine geometry and account masking on a small validation-only subset, and size a bounded local computation.
- **Configuration.** Seed 42, 25,247 approximately proportional reference rows sampled by chunk, 24 validation cases split evenly by fraud label from CASH_OUT and TRANSFER, one-hot type and reference-standardized log amount. Used exact stable sorting with endpoint masking for this check. Separately timed three NumPy dot-product and partition blocks on synthetic float32 arrays of shape 128 by 100,000 and six input features.
- **Decisions.** D-016 and D-017.
- **Results and observations.** All 1,200 top-50 neighbors matched target type, and no returned neighbor shared an account. Minimum rank-50 cosine was 0.99998 for legitimate and 0.98799 for fraud validation cases. The synthetic score block used 48.8 MiB and took 0.086–0.093 seconds per block for scoring and partition. All 25 existing inference tests passed.
- **Unexpected behavior or failures.** Near-unity similarities motivate reporting cutoff ties and checking whether weighting materially changes votes. The run did not measure evaluation metrics.
- **Limitations.** The geometry check covered two types, 24 validation targets, and one natural reference subsample. Synthetic timing excludes account masks, tie handling, output writes, and end-to-end memory pressure.
- **Saved outputs.** `runs/paysim-geometry-check.json`; sizing check output is in the tool transcript.
- **Conclusion and next step.** The evidence supports testing 100,000-row reference conditions and up to 5,000 targets with blocked exact cosine. Verify correctness against brute force on a subset before launching the reviewed matrix.

### E-012 · 2026-11-29 · Pre-run exact retrieval verification

- **Objective.** Verify the blocked implementation before evaluating the frozen targets.
- **Configuration.** Used the fixed natural reference with 100,000 rows and 12 validation targets, six per class. Compared both methods against independent scalar endpoint eligibility, direct distance or float64 dot-product checks, and a full stable sort of eligible scores. Also tested exact cutoffs with tied scores and fewer than k candidates.
- **Decisions.** D-017 and D-018.
- **Results and observations.** Both methods matched the full-sort top 50 for all 12 validation targets. Eligibility vectors matched exactly, and blocked cosine scores matched the direct dot product to numerical tolerance. Verification took 5.45 seconds.
- **Unexpected behavior or failures.** None. Float32 boundary ties are resolved by stable source row ID.
- **Limitations.** Validation sampled twelve cases and one reference condition. Scores are exact selections under the stored float32 cosine values, which can tie even when underlying angles differ slightly.
- **Saved outputs.** Validation row IDs and timing are in `runs/paysim-retrieval/run_metadata.json`. Reproduce with the [run script](scripts/run_paysim_retrieval.py).
- **Conclusion and next step.** Proceeded with the frozen full matrix after checks passed.

### E-013 · 2026-11-29 · Full local PaySim retrieval matrix

- **Objective.** Answer RQ1–RQ3 and quantify whether changing the retrieval geometry changes the majority-based conclusions.
- **Configuration.** PaySim archive from E-010, chronological splits and approved type/log amount inputs. Reference seed 42, target seed 43, and 2,000 paired bootstrap replicates at seed 44. Retrieved 50 unique eligible neighbors and used prefixes for 5, 10, and 20. Ran cosine and exact-type amount distance across all reference prevalences. [Configuration](configs/paysim_retrieval.json)
- **Decisions.** D-016 through D-018.
- **Results and observations.** All 5,000 targets had 50 neighbors under both methods and all four prevalence conditions. The natural target panel had 57 frauds and 2,943 legitimate transactions. The separate enriched panel had 1,000 of each. The natural, 0.5%, 1%, and 2% reference conditions contained 92, 500, 1,000, and 2,000 frauds out of 100,000 each. No duplicate source events were removed under the stated event identity. At natural prevalence, enriched fraud targets' misleading-majority rate increased from 85.0% at k=5 to 100.0% at k=50 (+15.0 percentage points, paired 95% interval +12.9 to +17.2). At k=20, increasing the reference prevalence from natural to 2% reduced that rate from 88.3% to 77.6% (−10.7 points, paired interval −12.6 to −8.8). The endpoint-disjoint sensitivity retained 1,999 enriched targets and gave the same point estimates. Weighting changed 23 of 80,000 cosine predictions. At k=20, amount distance shared 83.4–83.7% of neighbors for enriched legitimate targets and 92.8–93.8% for fraud targets; the latter's misleading rate increased 0.8 points under natural prevalence and was unchanged at the three enriched reference levels.
- **Unexpected behavior or failures.** Some 53.39% of cosine top-50 searches had additional eligible scores tied at the selection boundary. The k=20 natural-reference fraud misleading rate was 76.4% for CASH_OUT and 100.0% for TRANSFER. No rate, runtime, or data errors occurred in the full run.
- **Limitations.** The positive support of the natural panel is 57. Rate changes are exploratory, conditional on the reference seed and simulation window. PaySim uses simulator-defined fraud and time-dependent prevalence. Both retrieval methods use the same two underlying features. Core data do not establish how an LLM responds.
- **Saved outputs.** `runs/paysim-retrieval/` contains the frozen IDs, exact neighbor arrays, 160,000 target-condition rows, aggregate CSV tables, timings, and six figures in PNG and SVG. Use the [retrieval script](scripts/run_paysim_retrieval.py) and [report script](scripts/report_paysim_retrieval.py).
- **Conclusion and next step.** Completed the local matrix in 63.31 seconds and final report generation in 2.82 seconds. All 25 existing tests passed. Independent file checks verified that the target order was identical across conditions, every neighbor belonged to its frozen reference, and all neighborhoods contained unique rows. If separately approved, run a small paired RQ4 diagnostic stratified by transaction type and whether the frozen neighborhood has a correct or misleading strict majority. No LLM requests were made.

### E-014 · 2026-11-29 · Odds-lift correctness checks

- **Objective.** Verify the shared per-target boost, deterministic candidate construction, eligibility, fallback, and selection rule before accessing extension evaluation outcomes.
- **Configuration.** Synthetic candidate pools, a hand-calculated Beta-smoothed odds comparison, a seeded tied-distance pool checked against exhaustive search, and a mock validation grid. Ran `python -m unittest discover -s tests -q`.
- **Decisions.** D-019 and D-020.
- **Results and observations.** All 31 tests passed, including six new checks for the adaptive method. An identical positive boost preserves the order of fraud candidates by cosine. In the test pool, some boost values retained the ordinary neighbors, some promoted one fraud record, and one promoted two. Candidate caps matched brute force with tied amounts and account exclusions. The odds computation used eligible same-type reference rows, excluded both endpoint roles, returned zero with no positive enrichment or no prior class support, and never received a target label. Validation selection broke ties by fewer false positives and then smaller lambda.
- **Unexpected behavior or failures.** None in the completed test suite.
- **Limitations.** Synthetic checks establish arithmetic and code behavior. They do not measure detection outcomes.
- **Saved outputs.** [Correctness tests](tests/test_odds_lift.py) and [configuration](configs/paysim_odds_lift.json).
- **Conclusion and next step.** Run the approved chronological validation grid before accessing the held-out extension outcomes.

### E-015 · 2026-11-29 · Chronological odds-lift validation and freeze

- **Objective.** Select adaptive and constant boost strengths under the fixed validation FPR guard, and measure whether boost strength affects neighborhood composition.
- **Configuration.** Full steps 501–600, 197,240 targets, of which 1,052 were fraud and 196,188 legitimate. The natural 100,000-row reference had 92 fraud records. Used D-020 and the saved preprocessing. Tested λ = 0, 0.25, 0.5, 1 and 2. Reproduce using `python -m scripts.run_paysim_odds_lift validate`.
- **Decisions.** D-019 and D-020.
- **Results and observations.** Ordinary cosine had 104 TP and 0 FP. The 0.10 percentage-point allowance admits up to 196 FP on these validation negatives. Every setting of both methods had the exact same majority predictions, 104 TP and 0 FP, so the tie-break selected λ=0 for both. Positive adaptive lift was present for 11,320 targets (339 fraud, 10,981 legitimate). At λ=2 the adaptive method changed fraud counts for 4,945 targets (145 fraud, 4,800 legitimate); constant boost changed 4,912 (124 fraud, 4,788 legitimate). Maximum increases were three and two fraud neighbors respectively. Neither method flipped a validation vote. Of 948 missed frauds at baseline, 548 had no fraud record in the bounded local window. Validation took 193.20 seconds; the extra window and joint reranking stages took 12.03 seconds.
- **Unexpected behavior or failures.** A positive per-target signal was present and changed the distribution, yet no tested setting improved classification. This was retained as a null result.
- **Limitations.** The shared boost and capped candidate window cannot add rare examples absent from the window. The 20-neighbor majority rule may absorb small count changes. The validation FPR allowance is an operating choice and not a guarantee for later transactions.
- **Saved outputs.** `runs/paysim-odds-lift/validation_selection.csv`, `validation_votes.npz`, `validation_mechanism.csv`, `validation_lift_support.csv`, and `frozen_selection.json`.
- **Conclusion and next step.** Freeze both strengths at zero and evaluate the agreed comparisons without further tuning.

### E-016 · 2026-11-29 · Frozen odds-lift evaluation

- **Objective.** Compare the validation-selected variants with ordinary cosine at natural and 2% reference prevalence on the same frozen evaluation panels.
- **Configuration.** Natural panel 57 fraud and 2,943 legitimate targets; separate enriched panel 1,000 per class. Fixed k=20, majority threshold 11, legitimate prediction on a tie. Selected strengths were read from the pre-evaluation freeze. Bootstrapped paired target differences with 2,000 replicates and seed 45. [Run script](scripts/run_paysim_odds_lift.py) · [Report script](scripts/report_paysim_odds_lift.py)
- **Decisions.** D-019 and D-020.
- **Results and observations.** Selected adaptive and constant variants reproduced all 20 natural cosine neighbor IDs for every target, with zero corrections, new errors, or measured relevance changes against that baseline or one another. Natural cosine and both selected rerankers had 9 TP, 0 FP, recall 15.79%, precision 100%, F1 0.273 and MCC 0.394. The 2% ordinary comparison had 14 TP and 1 FP, recall 24.56%, precision 93.33%, F1 0.389 and MCC 0.475. It corrected five fraud misses and introduced one legitimate error on the natural panel. The paired recall increase was 8.77 points (95% percentile interval 1.75 to 17.54), and the FPR increase was 0.034 points (interval 0 to 0.102). On the enriched fraud panel, misleading-majority rates were 88.3% for natural cosine and both selected variants and 77.6% for the 2% comparison. Evaluation took 15.82 seconds, including 4.68 seconds for ordinary cosine scoring and selection and 0.34 seconds for the adaptive window and both selected reranks. The latter is overhead with both strengths zero.
- **Unexpected behavior or failures.** None in saved evaluation. File checks verified the freeze preceded evaluation, validation/evaluation IDs were disjoint, and both existing baseline neighbor sets matched the saved originals. All 31 tests passed. No LLM calls occurred.
- **Limitations.** Held-out equality follows from the frozen zero strengths. Nonzero settings were examined only on validation. The exploratory reuse of previously characterized panels, one reference draw, synthetic population, and 57 natural-panel positives limit generalization. Zero observed false positives does not establish a zero underlying rate.
- **Saved outputs.** `runs/paysim-odds-lift/` contains baseline-matched neighbor IDs, per-target and aggregate tables, paired transitions and intervals, runtimes, and four PNG/SVG figures. Previous RQ1–RQ3 files remain in their original directory.
- **Conclusion and next step.** The approved adaptive rule did not improve on ordinary cosine or a constant boost. A useful subsequent diagnostic could isolate whether loss comes from scarce candidate support or from the strict majority decision threshold. Any such experiment should use a separate approved protocol. A paired LLM comparison is only informative for neighborhoods that differ.

### E-017 · 2026-11-29 · Local paired-LLM sample and budget preflight

- **Objective.** Determine a feasible, predefined paired sample and validate privacy and quota assumptions without requesting inference.
- **Configuration.** Seed 46; frozen enriched target panel and exact saved natural/2% top-20 cosine IDs; SHA-checked PaySim archive; fixed type/amount/history-label template and 2,048 proposed completion cap. Checked the Groq Console plan and usage read-only. Reproduce with `python -m scripts.plan_paysim_llm_pairs`.
- **Decisions.** D-021.
- **Results and observations.** Selected 26 unique targets and rendered 52 proposed prompts. All sampled historical label counts matched saved counts, and prompt schema checks confirmed that only simulated type, amount, and genuine historical labels were present. Three pairs rendered identical text. Prompts were 667–788 bytes, reserving 158,671 tokens for planned calls and 24,736 for eight worst-case retries, or 183,407 total. The Console showed the current Free plan and historical GPT-OSS activity. Known local usage from E-008 and E-009 was 3,468 reported tokens across three completed requests, leaving an estimated 196,532 tokens if all count in the same daily window and there is no other usage.
- **Unexpected behavior or failures.** The 28-target variant left too little buffer above recorded prior usage, so a 26-target allocation was chosen before any LLM outputs. Three pairs have identical prompts and will be marked as repeatability observations.
- **Limitations.** The Console notes usage can lag and does not provide an exact day-token counter in the inspected view. Token framing is conservatively estimated. The prior long diagnostic does not measure tokens on these prompts.
- **Saved outputs.** `runs/paysim-llm-pair-proposal/sample_proposal.json` and `rendered_prompts.jsonl`. SHA-256 digests respectively `0901ac99677d1180de09b050318d61ae2a4cffe1df521daad88bfa80cc553e32` and `7fcb48edc8ed340ea5015817272f4f17f59d7d98f1013dc207f2a9ec8bacb5a9`.
- **Conclusion and next step.** Await approval. Confirm account headroom at launch, pin the proposal hashes, and configure the existing pilot ledger for this approved batch size before any send.

### E-018 · 2026-11-29 · Frozen paired GPT-OSS-20B behavior experiment

- **Objective.** Test whether downstream ordinal risk scores respond to additional fraud examples while KNN votes stay strictly legitimate. The primary stratum has 10 fraud targets, with four other reported strata or control subsets.
- **Configuration.** Verified Free billing and organization limits in the Console. The displayed activity was consistent with the 3,468 previously reported project tokens; exact live daily-token balance was not exposed. Ran the approved 26 hash-pinned pairs, counterbalanced condition order, frozen cosine top-20 natural-versus-2% neighborhoods, GPT-OSS-20B on-demand text, temperature 0.6, top-p 0.95, medium reasoning, hidden reasoning output, seed 42, and 2,048 completion cap. Score ≥4 determines LLM classification. No target labels, IDs, or balances were sent. [Execution command and reporting instructions](docs/REPRODUCIBILITY.md#optional-live-llm-replication)
- **Decisions.** D-021 and D-022.
- **Results and observations.** All 52 trials returned valid final responses, with no retries, invalid responses, truncations, or incomplete pairs. The primary stratum had seven increases, one decrease, two unchanged scores, mean +1.30, median +1, and a paired percentile bootstrap 95% interval of +0.40 to +2.20 (5,000 resamples, seed 47). Two upward threshold crossings corrected fraud misses and no new errors occurred in the primary stratum. LLM–KNN agreement dropped from 8/10 to 6/10. Legitimate controls who gained fraud evidence had three new false positives out of four; all four controls without a fraud-count change retained the same score. The three identical-prompt pairs had identical scores and explanations in this run.
- **Explanation audit.** Natural/2% counts out of 26 were 4/20 for explicit historical fraud references, 13/11 for explicit use of class frequencies, 4/16 for comparisons to similar fraud examples, and 0/3 for unsupported checkable claims. Eight primary pairs newly referenced historical fraud and five newly compared the target to a fraud example. The examples were selected by the fixed D-022 criteria. Pair 04 rose 1→5 and correctly cited a fraud amount less than 30 units away. Pair 08 fell 5→4 while referring to the same nearest fraud. Pair 03 stayed at 1 and contrasted a legitimately typical amount with the fraud amounts. A legitimate control, pair 17, incorrectly claimed that two fraud amounts were within 300 units; the second fraud amount was more than 1,700 units away.
- **Quota and runtime.** 52 HTTP attempts, 158,671 reserved tokens, and 34,197 reported tokens (18,467 input and 15,730 completion, including 13,955 reasoning). Wall time 1,505.33 seconds (25 min 5 s) including conservative pacing. Median HTTP duration 0.515 s overall, 0.443 s natural, and 0.591 s at 2%. Last response reported 948 daily requests and 6,253 minute tokens remaining. Both SQLite files returned integrity `ok`. All 33 tests passed.
- **Unexpected behavior or failures.** No execution failures. Some valid explanations made unsupported claims, and upward score shifts also occurred for legitimate controls. No changes to the method, settings, prompts, or sample after launch.
- **Limitations.** Small selected strata, one call per condition and target, descriptive bootstrap intervals conditional on the sample, one model and one simulated dataset. The example sets and their ordering can change with the reference mixture, so the contrast does not isolate fraud-label prevalence. Scores are ordinal. Explanation flags are a single-reviewer description of observable text and do not identify the model's internal reasoning.
- **Saved outputs.** `runs/paysim-llm-pairs/` contains hash-pinned input copies, full attempt-level SQLite records and quota reservations, trial and pair CSVs, stratum summaries, explanation codes, examples, timestamps, and four PNG/SVG figures. Prior retrieval and odds-lift results remain in their separate directories.
- **Conclusion.** Additional minority evidence was associated with score changes under unchanged strict KNN majorities in this exploratory sample. Some fraud misses were corrected and legitimate controls could also be incorrectly escalated. This completes the approved milestone.

### E-019 · 2026-11-29 · Publication package verification

- **Objective.** Verify the public submission and its offline reproduction workflow without starting new research.
- **Configuration.** Audited the local tree and proposed tracked set. Verified pinned direct dependency versions against the installed research environment. Copied only publication candidates to a temporary clean directory with no dataset, credentials, or private run outputs. Ran the unit suite and published LLM plotting entry point there.
- **Decisions.** D-023.
- **Results and observations.** All 33 tests passed. The four public LLM PNGs regenerated with pixel-for-pixel equality. README result counts, effect sizes, intervals, classification metrics, settings, and runtimes matched saved outputs. Local links and anchors resolved. The prepared files passed scans for actual local credential values, common token and private-key patterns, account IDs in public tables, and machine-specific paths. Raw inputs, credentials, the publisher PDF, and private run outputs are ignored.
- **Unexpected behavior or failures.** The project had no local Git history or remote. Local Git metadata was initialized for review. No package installation, data download, experiment rerun, API call, or external publication occurred during verification.
- **Limitations.** Clean-copy verification used the existing Python environment, without installing dependencies from scratch. The full raw-data reproduction is documented and its historical measurements are retained in earlier entries.
- **Saved outputs.** [Academic README](README.md), [publication copies](publication), [reproduction guide](docs/REPRODUCIBILITY.md) and [artifact boundaries](docs/ARTIFACTS.md).
- **Conclusion.** The reviewed package is ready for local Git content review. Publication awaits the user's approval and remote URL.
