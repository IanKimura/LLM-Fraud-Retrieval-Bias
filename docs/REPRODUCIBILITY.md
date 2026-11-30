# Reproducing the study

Run the commands from the repository root. The recorded computations used CPython 3.12.4, NumPy 1.26.4, pandas 2.2.2, and Matplotlib 3.8.4. The commands below use a POSIX shell on macOS or Linux. The optional paired live runner uses POSIX file locking. Windows users can run that step under WSL.

## Completed three-phase workflow

From a clean checkout, the tests and `python -m scripts.export_paysim_phases --check` require only code and curated files. All published aggregate tables and plots are already rendered at [publication](../publication/).

For an independent local reconstruction, acquire the exact publisher archive and rebuild the initial retrieval results using the instructions below. Use a fresh clone or output tree. Then run:

```bash
python -m scripts.audit_paysim_class_conditional
python -m scripts.seal_paysim_class_conditional
python -m scripts.run_paysim_class_conditional validate
python -m scripts.run_paysim_class_conditional score
python -m scripts.report_paysim_class_conditional
```

Phase 2's freeze and score receipts preserve configuration, cohort and model-source hashes. Recreated compressed files can differ in container metadata. Compare provenance and numerical results before assuming byte-level portability.

The historical Phase 3 replay uses the pinned local cohort and prompt manifest in `runs/paysim-phase3-proposal/` plus the original `runs/paysim-phase3-developer/spend.sqlite3`. With those private inputs, `python -m scripts.report_paysim_phase3_final --targets 200` reads the ledger and rebuilds reports locally without credentials or network access. Use a separate copy if preserving the original report directory. The [public aggregate Phase 3 release](../publication/phase-3/) verifies the reported results without this private ledger. A fresh clone cannot reproduce the exact hosted generations or row-level audit. The archived Developer planner is included for provenance; the 12,700-call design was superseded and is not a reproduction step.

## Local setup

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-phase2.txt
python -m unittest discover -s tests -v
```

The Python standard library supplies SQLite, archive access, HTTP, and the test runner. The direct statistical and plotting dependencies are pinned. Their transitive dependencies are resolved by pip. No CLI package, model weights, or paid hardware is needed. The source layout and paths are relative to the repository root.

## Reproduce figures from saved LLM outputs

```bash
python -m scripts.report_paysim_llm_pairs --published
```

This reads two sanitized tables in `publication/llm-pairs/` and writes four PNG/SVG pairs under `runs/published-llm-figures/`. It does not read the raw dataset, open a private database, load a credential, or call an API. The other published figures are ready to view. Rebuilding them from their original per-target inputs uses the local steps below.

## Acquire and audit PaySim

The study used version 2 of the publisher's Kaggle archive. See the [data card](https://www.kaggle.com/datasets/ealaxi/paysim1) and [data license](THIRD_PARTY.md#dataset-and-derived-material). If Kaggle prompts for a login or terms, use its official dataset page and save the zip at `data/paysim-v2.zip`.

```bash
mkdir -p data runs
curl --fail --location --output data/paysim-v2.zip \
  'https://www.kaggle.com/api/v1/datasets/download/ealaxi/paysim1?datasetVersionNumber=2'
python - <<'PY'
import hashlib
import json
from pathlib import Path

expected = json.loads(Path("configs/paysim_retrieval.json").read_text())["archive_sha256"]
with Path("data/paysim-v2.zip").open("rb") as archive:
    actual = hashlib.file_digest(archive, "sha256").hexdigest()
if actual != expected:
    raise SystemExit(f"PaySim archive hash mismatch: {actual}")
print("PaySim archive verified")
PY
python -m scripts.audit_paysim data/paysim-v2.zip > runs/paysim-audit-v2.json
```

The recorded archive is 186,385,561 bytes. Keep it zipped for these scripts. Allow space for ignored outputs under `runs/`. The archive digest is pinned in the retrieval configuration. A different archive fails the exact reproduction check.

## Local retrieval, robustness, and odds lift

```bash
python -m scripts.run_paysim_retrieval
python -m scripts.report_paysim_retrieval
python -m scripts.run_paysim_odds_lift validate
python -m scripts.run_paysim_odds_lift evaluate
python -m scripts.report_paysim_odds_lift
```

The retrieval run verifies both algorithms against brute force on a subset, then writes `runs/paysim-retrieval/` with the exact row assignments, neighbors, measurements and reports. The configuration controls splits and sampling. The odds-lift validation step freezes both strengths before the evaluation step opens the saved evaluation panels. It writes a separate tree under `runs/paysim-odds-lift/`.

These local computations use fixed random seeds and stable tie-breaking. The tested NumPy build represents cosine scores in float32. Different CPU or BLAS implementations can alter near ties. Compare regenerated artifacts against the public manifest and results before interpreting discrepancies. On a workspace with completed data, run the full recomputation in a separate checkout if you need to preserve the existing local output directories.

## Optional live LLM replication

The existing result figures and tables require no API. A new live replication transmits the approved research prompt fields to Groq and can produce different responses even with the same seed. Use a separate checkout or preserve the existing results first. Verify the Free plan, exact model access, current account limits, and enough headroom. The documented run uses GPT-OSS-20B and a hard cap of 60 attempts and 183,407 reserved tokens. Stop if the Free conditions change. [Groq rate limits](https://console.groq.com/docs/rate-limits) · [Groq data controls](https://console.groq.com/docs/your-data)

After regenerating the retrieval outputs, prepare and check the locally rendered prompts:

```bash
python -m scripts.plan_paysim_llm_pairs
python -m scripts.run_paysim_llm_pairs --verify-only
```

The second command verifies pinned hashes, pair order, historical labels, and the feature-only prompt schema without sending requests. If the hashes differ, retain the published results and investigate before running anything live. Compare decompressed CSV digests and exact JSON/JSONL digests with the [reproducibility manifest](../publication/reproduction_manifest.json).

Only when explicitly opting into live inference, provide `GROQ_API_KEY` via the environment or copy the empty [.env.example](../.env.example) and enter the key into the ignored `.env` using a local editor. The following command transmits the 52 planned prompts once, with a shared retry allowance. Run it only after confirming plan and quota.

```bash
python -m scripts.run_paysim_llm_pairs --confirm-free
python -m scripts.report_paysim_llm_pairs
```

The runner checkpoints pairs and attempts locally and skips completed trials on resume. The report reproduces the numerical analysis and figures from the new responses. The published historical explanation audit was a manual single-reviewer step. A new set of responses needs its own review. Data sent in the completed experiment consisted of type and amount for the target and type, amount, and genuine labels for historical examples.

## Feasibility benchmark plan

The earlier feasibility harness remains available for local tests. It uses fabricated transactions and a mocked backend.

```bash
python -m scripts.benchmark_inference --output runs/offline.sqlite3
```

See E-004 through E-009 in the [experiment log](../EXPERIMENT_LOG.md) for the mock benchmark and the historical 512- and 2,048-token synthetic pilots. The old pilot is outside the default reproduction workflow.

### Official settings and paper comparison

Historically documented settings and measured outcomes are in E-005 through E-009. The paper's vLLM settings motivated temperature 0.6, top-p 0.95, and medium reasoning for GPT-OSS, and the Groq pilot tested its own completion cap. [Paper](https://aclanthology.org/2026.acl-long.1071/) · [Groq model documentation](https://console.groq.com/docs/model/openai/gpt-oss-20b)

### Approval-gated benchmark proposal

The initial 512-token synthetic pilot and isolated 2,048-token diagnostic are historical milestones. D-012–D-014 and E-007–E-009 preserve their caps, reasoning settings, and stopping decisions. [Decision log](../DECISION_LOG.md) · [Experiment log](../EXPERIMENT_LOG.md)
