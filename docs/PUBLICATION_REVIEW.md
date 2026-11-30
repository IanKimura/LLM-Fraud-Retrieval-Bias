# Pre-publication review

## Proposed release

- **Project documentation:** README, consolidated PaySim summary, research plan, full decision and experiment logs, licensing notices, artifact inventory and reproduction guide. The two IEEE-CIS reports identify their analysis as exploratory.
- **Study source:** Phase 1 audit, Phase 2 density code, sealed-cohort runner and reports, Phase 3 prompt planning, spend controls, frozen execution and analysis entry points, plus their configurations and tests. The archived execution planners remain for historical reproduction. Moving their private input loading into execution fixed a fresh-checkout import failure.
- **Curated artifacts:** 50 verified files under the three `publication/phase-*/` directories plus `publication/phases_manifest.json`. They include aggregate results, settings, validation and holdout intervals, runtime metadata and 13 figures in PNG and SVG. Existing tracked publication files remain.
- **Exploratory source:** IEEE-CIS audit, comparison and pairing scripts plus tests. The release contains the published explanatory reports and code, with raw competition data and private IEEE-CIS outputs kept outside the supplied files.

The Phase 3 files include no per-target predictions, attempt records, raw prompts, raw responses, transaction identifiers or local ledgers. The aggregate source allowlist and checksums are in `scripts/export_paysim_phases.py` and `publication/phases_manifest.json`. The earlier tracked LLM behavior supplement retains study-local ordinal scores and paraphrases that were previously reviewed, without source row identifiers. The official source notices cover PaySim's CC BY-SA 4.0 terms and IEEE-CIS's competition restrictions. The repository has no owner-selected code license.

## Checks performed

- Compared every new aggregate or figure byte-for-byte with its completed local source. Checked new CSV headers for row-level and credential fields and checked headline claims against saved tables. Checked entry-point documentation links and scanned the proposed file set for private paths, common credential signatures and restricted file extensions.
- Ran all 58 tests and the 50-file artifact checker in a temporary copy containing only candidate Git files. The copy had no datasets, private runs, or credentials. The Phase 3 exact replay remains conditional on the original private ledger. A local rebuild of completed data-dependent experiments was outside this review.
- Checked the public main branch read-only. GitHub `main` is at `5c071cb57713e6dfbc69cf9061f58b7b32f04b48`; local `HEAD` is `daf79e5a9d7efdfd2a0c8d86e1bc563ed4b66922`. The histories are separate. The remote base has no remote-only paths, the local base adds the ignore file and credential template, and README is the only differing shared base file.

## Approval gate

Publish only after owner approval. To preserve the remote history, use a branch based on current GitHub `main` and apply the reviewed candidate changes there, retaining any concurrent remote edits. Keep the working directory and its private artifacts in place. Recheck the remote tip and run clean checks before integrating. The release review did not stage, commit, push, run inference or rerun completed experiments.
