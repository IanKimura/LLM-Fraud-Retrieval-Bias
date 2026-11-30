# Publication artifacts

The source tree preserves the original scripts and historical decisions. Reviewed publication copies live under `publication/`. Original research outputs stay under the ignored `runs/` tree.

| Public path | Contents |
|---|---|
| `publication/dataset_audit.json` | Aggregate schema, chronology and leakage checks with archive checksum |
| `publication/retrieval/` | Class, type, reference and vote summaries, paired uncertainty, robustness, runtimes and six figures |
| `publication/odds-lift/` | Validation grid, selected parameters, natural/enriched results, paired uncertainty and four figures |
| `publication/llm-pairs/` | Anonymous scheduled pair numbers, strata, scores, transitions, usage, summarized explanation codes, selected paraphrases and four figures |
| `publication/reproduction_manifest.json` | Settings, seeds and SHA-256 digests of private frozen tables and prompt manifests |

LLM pair numbers are study-local sequence numbers. Public tables omit source row IDs, account identifiers, exact transaction amounts, provider response IDs, and raw prompts and explanations. The example table uses labeled paraphrases and general descriptions of checked claims. Frozen IDs and exact prompts can be regenerated locally from the publisher archive and saved settings. They remain private outputs. [Reproduction instructions](REPRODUCIBILITY.md)

The ignored local materials include the PaySim archive, publisher PDF, full neighbor matrices, source ID manifests, raw response and quota SQLite files, exact prompts, original explanation audit, virtual environments, and caches. The release neither embeds credentials nor rehosts datasets, model files, or third-party source. [Third-party notices](THIRD_PARTY.md)

The curated files were generated from the recorded outputs rather than from new experiments. For maintainers with the complete private output tree, `python -m scripts.export_public_results` rebuilds the allowlisted tables, figure copies, and manifest. The reviewed example paraphrases are maintained separately.

## Completed PaySim phases

| Public path | Contents |
|---|---|
| [Phase 1](../publication/phase-1/) | Aggregate overlap and density bins, split and performance checks, density plot |
| [Phase 2](../publication/phase-2/) | Protocol, fitted settings, aggregate validation and holdout tables, paired intervals, reference counts, eight figures in PNG/SVG |
| [Phase 3](../publication/phase-3/) | Aggregate classification and paired results, usage/runtime, four figures in PNG/SVG |
| [Phase manifest](../publication/phases_manifest.json) | Phase 3 headline settings and SHA-256 for the 50 curated artifacts |

The Phase 3 release excludes outputs by target, prompt manifests, explanations, per-attempt files, provider response identifiers and the spending ledger. The earlier published behavioral tables contain study-local ordinal scores and reviewed paraphrases, as described above. The IEEE-CIS branch includes code and aggregate narrative only. No restricted dataset record or private output directory is included.

Maintainers can run `python -m scripts.export_paysim_phases` with the original private output tree to copy the explicit allowlist. Add `--check` to verify the committed publication files without the private tree. The exporter reads completed outputs and does not regenerate experiments.
