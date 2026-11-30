# AGENTS.md — Research coding guide

## Project and authority
This is a UCLA STAT 425 LLMs and Agents research project inspired by FinFRE-RAG. Read `RESEARCH_PLAN.md` before implementing anything. Consult the original paper in `references/` when available. This is a simplified behavioral extension, not an exact replication. The research plan is the source of truth; proposed settings are not final decisions.

## Working style
- Work incrementally, one milestone at a time. Explain the intended changes and report tests, results, blockers and assumptions after each milestone.
- Implement and debug routine code autonomously within the approved scope. Ask before changing research questions, datasets, models, splits, prompts, thresholds, sample sizes or experimental conditions.
- Prefer simple, readable Python, small reusable functions, explicit configuration and lightweight dependencies. Use scripts for repeatable experiments and notebooks for exploratory analysis and visualization.
- Do not build the entire pipeline at once. Do not invent results, citations, provider capabilities or paper implementation details.

## Resource and security constraints
- Strictly $0 additional spending. Never enable billing, purchase credits or use paid compute. Stop when free quota is exhausted.
- Target hardware: Apple M4 Mac, 16 GB unified memory. Avoid memory-heavy workloads; measure memory pressure and latency before scaling.
- Primary candidate: GPT-OSS-20B via Groq free inference. Optional secondary candidate: Gemma 3-12B via Ollama. Verify availability, settings and quotas; do not silently switch models.
- Ask before installing system software, downloading large models or datasets, sending real dataset records to an external API, or launching large inference batches.
- Store credentials in `.env` or environment variables; provide `.env.example` with placeholders. Never print or commit secrets. Ignore local datasets, model weights, caches and sensitive raw outputs in Git. Check dataset license and provider data-use terms before external inference.

## Research safeguards
- Keep reference, pilot/validation and held-out test sets separate. Fit feature selection and preprocessing only on reference data. Prevent target-label leakage, self retrieval and duplicate leakage.
- Use identical target records and fixed neighborhoods for paired comparisons. Keep genuine labels separate from manipulated displayed labels; artificial label changes are diagnostic only.
- Record random seeds and label assignment permutations. Keep prompt differences limited to the intended experimental factor. Freeze final settings before held-out evaluation.
- Implement KNN baselines and information ablations as specified in the research plan. Document tie handling, similarity weighting and threshold choices.
- Distinguish naturally imbalanced performance evaluation from fraud-enriched behavioral samples. Do not compare enriched precision/F1 directly with published natural-prevalence results.
- Treat explanations as generated text, not proof of internal reasoning. Report uncertainty and failures, including invalid responses and truncation; never silently discard them.

## Engineering and reproducibility
- Use a shared inference interface with explicit backend/model configuration. Preserve model identifier, supported inference parameters, quantization and reasoning settings when known.
- Save each completed prediction with target ID, split, condition, retrieved IDs, genuine/displayed labels, prompt, raw response, parsed score, actual label (outside prompt), seed, latency, token counts and error status. Never include API keys in logs.
- Support checkpoint/resume, configuration-aware caching, bounded retries, rate-limit handling and explicit maximum call/token budgets. Do not retry indefinitely or silently use another backend.
- Test preprocessing, retrieval, prompt construction, score parsing and caching using small synthetic fixtures and mocked inference before large runs.
- Generate plots only from real recorded experiment outputs; clearly label synthetic pilot data. Keep documentation and run instructions current.

## Research documentation
- Maintain `DECISION_LOG.md` and `EXPERIMENT_LOG.md` throughout the project. Record significant decisions when they are made and log meaningful feasibility checks and experiments, including informative failures.
- Give each entry a stable ID and date. Cross-reference decision and experiment IDs, preserve previous entries, and link superseding decisions. Explain why alternatives were rejected when relevant.
- Distinguish measured findings from literature or provider documentation, practical constraints, assumptions, and expected outcomes. Cite relevant literature, documentation, or saved outputs. Ask for user approval before finalizing unresolved methodological decisions.
- Keep entries concise and sufficiently detailed to support an academic presentation or report. Log routine coding choices individually only when they affect validity, reproducibility, resource constraints, or outcomes.

## First milestone: feasibility only
1. Inspect existing files and local Python environment. Propose a minimal repository scaffold, README, .gitignore and dependency setup.
2. Verify free Groq access, exact candidate model identifier, supported inference settings and quota. Request user setup of credentials if needed.
3. Build a small configurable inference benchmark using synthetic transaction prompts with representative historical examples. Start with mocked tests, then a tiny live pilot after user approval.
4. Report latency, token usage, valid-score rate, errors and estimated experiment throughput. Optionally benchmark Ollama after approval of installation/model download.
5. Stop and present findings. Do not select the final dataset or run full research experiments until the user approves the final protocol.

## Definition of done for each milestone
Provide changed files, commands to reproduce, tests actually run and their outcomes, measured results if available, unresolved issues, and the next proposed step. Include documentation updates and the relevant decision and experiment IDs in the milestone summary. Never claim a test passed if it was not run.
