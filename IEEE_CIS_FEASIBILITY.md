# IEEE-CIS contrastive retrieval feasibility

## Real-data study completed

**Recommendation: revise the contrastive design before running it.** IEEE-CIS offers more dimensions for comparing cases, and the neighborhoods are less homogeneous. However, forcing ten pairs often erases categorical context and the simple probe rarely produces close opposite-label pairs. First validate a small variable number of pairs, with a quality rule fixed on validation and explicit abstention when no credible pair exists. Test paired versus unpaired presentation of exactly the same examples if the coverage is sufficient. Keep the evaluation reserve sealed and use local processing unless permissions explicitly allow third-party transfer.

### Dataset and chronological integrity

The 652 MiB CSV was already in the intended ignored project path, `data/ieee-cis/train_transaction.csv`. Its SHA-256 matched the CSV inside the Downloads ZIP, which was left intact. The file has **590,540 rows and 394 columns**. The audit loaded 12 columns. The split uses elapsed-second cutoffs 8,745,798 and 12,192,900, assigning whole timestamps to the later period.

| Partition | Rows | Fraud | Fraud rate |
|---|---:|---:|---:|
| History | 354,324 | 11,988 | 3.383% |
| Validation | 118,108 | 4,611 | 3.904% |
| Reserved evaluation | 118,108 | Sealed | Sealed |

Development weekly fraud prevalence ranged from **1.85% to 5.06%**. Median amount was **76.13 for fraud** and **68.50 for legitimate** transactions, and the 75th percentiles were 171 and 122. Median C13 was 1 versus 2, median C1 was 2 versus 1, and median C14 was 1 in both classes. Numeric fields and card1 had no missing development values. Missingness was 15.58% for email domain, 11.38% for addr1, 1.49% for card2 and 0.18% for card6. Address was missing for 36.92% of fraud versus 10.45% of legitimate rows. The five categorical cardinalities were 12,730, 500, 328, 59 and 4 in published field order. See the saved feature audit for full class-conditional summaries.

The non-time feature signature identified **63,845 historical rows** in duplicate groups, **318** historical feature groups with conflicting labels and **7,866** validation rows with an exact historical feature match. Including time left 50 repeated development feature rows. The complete card1/card2/addr1 proxy matched history for **96,998 of 102,337** validation rows. The proxy is common and may collide, so this does not establish shared-account identity. Exact feature matches to the target were excluded before retrieval. The chronological split alone does not establish transaction or entity independence. The count features' temporal construction remains unverified.

### Baseline and candidate geometry

The 400-target natural validation panel had 384 legitimate and 16 fraud targets. A separate 100-fraud supplement tests support without treating it as naturally representative. The deepest nonempty categorical bucket could supply all 20 examples for **54.7% of legitimate**, **81.3% of natural fraud** and **60.0% of supplemental fraud** targets. The k-floor restores top-20 coverage. The ordinary k-floor pool supported ten from each class for **29.7%, 87.5%, and 52.0%**, respectively. Deeper backoff supported ten distinct-row pairs for all 500 targets, but reached nearly the entire history for **50.8% of legitimate targets** and **28.0% of supplemental fraud targets**.

Without time in the cosine vector, **109 of 5,000 pairs (2.18%)** met the prespecified operational proximity rule, and **three** were exact opposite-label non-time feature signatures. Only **50 of 500 targets** had any operationally near pair. This is evidence about rank-zip pairing under the current rule, not an upper bound on better matching. With time, only six pairs met that operational rule and it additionally requires time proximity. Median nearest fraud/legitimate cosine distances were about 0.00019/0.0000000006 for natural legitimate targets and 0.00033/0.00067 for the 16 natural fraud targets. In the 100 extra fraud targets they were 0.00055/0.000077. Nearly collinear standardized vectors can look extremely close even when individual features differ. Retain time for splitting, pending future validation.

Median ordinary-minus-balanced cosine gaps in the natural IEEE-CIS probe were **−0.00145 for legitimate** and **+0.00325 for fraud**, with 90th percentiles **0.095 and 0.189**. A negative gap can arise when backoff opens a larger comparison pool. Restricting the comparison to the same candidate pool gave median gaps of **0.00044 and 0.00325** among supported targets. The saved PaySim A/B comparison had median gaps **0.00776 and 0.00112**, with 90th percentiles **0.031 and 0.037**. Different cohort sampling, feature transforms, and filtering limit direct comparisons of cosine magnitudes. The IEEE-CIS fraud comparison in this natural geometry panel contains only 16 targets.

### Transfer of the PaySim neighborhood experiments

The IEEE-CIS matrix used 100,000 unique reference rows per condition, one seeded permutation per historical class, and a preprocessing fit frozen on all history. It uses 3,000 random validation targets (140 fraud) and a disjoint 2,000-target balanced panel, with the same targets within each panel across conditions. The balanced-panel comparisons below use 1,000 targets per class per dataset. Retrieve the deepest categorical pool supporting 50, rank once and measure nested prefixes at k=5/10/20/50. This holds the candidate pool fixed across k and differs from the standalone top-20 audit. PaySim values are from the completed original cosine experiment. Ties are separate from strict opposite majorities.

| Natural reference, fraud targets | k=5 | k=10 | k=20 | k=50 |
|---|---:|---:|---:|---:|
| PaySim misleading majority | 85.0% | 84.9% | 88.3% | 100.0% |
| IEEE-CIS misleading majority | 83.0% | 83.9% | 88.6% | 94.0% |

At k=20, IEEE-CIS fraud targets averaged **17.27% fraud neighbors** and **31.7% homogeneous neighborhoods**, versus **12.64%** and **70.8%** on PaySim. Legitimate targets had **2.47%** and **0.05%** fraud neighbors respectively, with **zero strict misleading majorities** at k=20 in either balanced-panel legitimate stratum under natural prevalence. The natural IEEE-CIS panel separately gave misleading rates of **87.14% for fraud (122/140)** and **0.070% for legitimate (2/2,860)**. Natural-panel PaySim rates were **84.21% (48/57)** and zero.

| Reference fraud prevalence | PaySim fraud target misleading, k=20 | IEEE-CIS fraud target misleading, k=20 |
|---|---:|---:|
| 0.5% | 82.9% | 96.5% |
| 1% | 79.1% | 96.2% |
| 2% | 77.6% | 91.9% |
| Natural | 88.3% at 0.092% | 88.6% at 3.383% |
| 5% | — | 84.2% |
| 10% | — | 75.1% |

At IEEE-CIS 10%, fraudulent targets averaged 31.89% fraud neighbors and legitimate targets acquired 0.8% strict misleading majorities. The 0.5%–2% conditions reduce prevalence relative to IEEE-CIS history. Replication of the failure at natural prevalence supports the conclusion that low-dimensional PaySim geometry is insufficient to explain the phenomenon. Between-dataset comparisons also change prevalence, cohort, cohort chronology, and retrieval filters. They cannot quantify the causal effect of adding features. Strong performance at equal input prevalence does not follow from richer features.

Measured runtime and peak RSS were **16.22 s / 580 MiB** for the audit, **73.78 s / 477 MiB** for the neighborhood matrix, and **4.67 s / 490 MiB** for the saved-neighborhood geometry comparison. All 55 tests passed. Matrix checks confirmed 120,000 unique condition/k/target records, 100,000 reference IDs per condition, and no reference-target ID intersection.

Outputs are in `runs/ieee-cis-feasibility/` and `runs/ieee-cis-comparison/`. The audit includes feature and temporal tables, private example IDs, and diagnostics. The comparison includes per-target and aggregate results, reference IDs, metadata, and figures in PNG/SVG. Reproduce the transfer and geometry comparison from the project root:

```bash
OPENBLAS_NUM_THREADS=1 /opt/anaconda3/bin/python -m scripts.compare_ieee_paysim data/ieee-cis/train_transaction.csv
OPENBLAS_NUM_THREADS=1 /opt/anaconda3/bin/python -m scripts.compare_contrast_geometry
```

## Archived pre-access feasibility notes

## Recommendation

Proceed with the **local dataset audit once authorized access is restored**. Keep the contrastive method and any external inference conditional on those findings and the data-use terms. Kaggle identifies this as competition data. The paper reports 590,540 transactions, 20,663 fraud cases, 569,877 legitimate cases, and 3.50% fraud overall. Those are published counts. Local missingness, class-conditional distributions, drift, duplicate leakage, candidate support, and real-data runtime remain unmeasured. [FinFRE-RAG paper, Appendix A](https://arxiv.org/html/2512.13040)

## Acquisition and permitted use

No IEEE-CIS file was found in the workspace, Documents, or Downloads. No standard Kaggle token, legacy key, dotenv credential field, cache, or CLI was found. The official Data tab requires sign-in and acceptance. Sign in to Kaggle, review and accept the competition rules if you agree, and download **train_transaction.csv** from the Data tab. Save the CSV or its Kaggle ZIP under `data/ieee-cis/`. If Kaggle offers only the full competition archive, the audit selectively opens the training transaction member. With an already configured official Kaggle CLI and rules accepted, use the following command. [Competition data](https://www.kaggle.com/competitions/ieee-fraud-detection/data) · [Official Kaggle CLI](https://github.com/Kaggle/kaggle-cli/blob/main/docs/competitions.md)

```bash
kaggle competitions download -c ieee-fraud-detection -f train_transaction.csv -p data/ieee-cis
```

The rules allow noncommercial academic research and restrict making competition data available to nonparticipants. Sending selected rows, including pseudonymized transaction fields, to Groq would transmit competition data. Keep row-level work local unless explicit permission covers that transfer and the approved disclosure scope. Raw and private audit artifacts belong under the ignored `data/` and `runs/` directories. [Competition rules, §7](https://www.kaggle.com/c/ieee-fraud-detection/rules)

## Proposed chronological design and leakage checks

- Split at the timestamps at 60% and 80% of chronological rank, assigning a whole timestamp to its later partition. Use the earliest block as historical reference, the middle for feasibility and method selection, and the latest as a sealed evaluation reserve. The script reports the reserve size using timestamps and uses no reserve labels in diagnostics. Validate the class counts in reference and validation. Confirm reserve class support once the final protocol is frozen.
- Use the ten Table 8 input fields for the initial audit and `isFraud` as the outcome. Treat card and address codes, email domain, and card funding type as categorical. Use `TransactionID` for integrity checks and tie-breaking only. Check complete matching feature signatures with and without time, conflicting labels on identical non-time signatures, and overlap on the card1/card2/addr1 key. The latter is a proxy for related transactions with unknown collision rates. Assess a future group-exclusion sensitivity on validation before making a claim about entity independence.
- Treat `TransactionDT` as split-only in the main diagnostic. Run a validation comparison with it included numerically to see how time changes geometry and candidate support. Raw time can favor recent examples and encode drift. Keep any eventual use conditional on validation and temporal stability. C1, C13, and C14 are opaque counts here. Their availability at inference and upstream leakage need provenance checks. Table 8 reflects feature selection by the original authors on their study protocol. It does not validate this feature set for our split. [FinFRE-RAG methods and Table 8](https://arxiv.org/html/2512.13040)

## Baseline and contrast probe

Fit numeric medians, means, and scales on history. Skip missing target categories and back off at the first empty intersection. Exclude exact matches on the non-time feature signature before ranking. Report both the deepest nonempty categorical bucket, as in the paper, and a practical backoff to the deepest bucket supporting 20 neighbors. Use standardized cosine similarity and deterministic ID ties. This differs from the paper’s random evaluation split. The categorical order follows the order of those fields in Table 8, with no claim that this reproduces the authors’ exact implementation. [FinFRE-RAG retrieval, §3.3](https://arxiv.org/html/2512.13040#S3.SS3)

Probe 400 random validation targets and up to 100 additional validation fraud targets, reported separately. Compare class-balanced and ordinary retrieval in the same pool wherever there are ten historical examples per class. Separately assess whether support improves by backing off farther. Compare target similarities and nearest opposite-class distances, count candidate support, and inspect ten distinct opposite-label pairs when available. Pair by target-similarity rank for this probe. Count exact feature-signature matches and operational near matches with jointly observed matching categories and standardized numeric differences of at most 0.1 per dimension. Missing numeric values are median-imputed for the operational near-match check. Treat these summaries as geometry diagnostics and avoid interpreting anonymous fields as causal explanations. Private illustrations contain only local transaction IDs.

If similar pairs are routinely available **without material target-similarity loss**, the next phase should compare paired versus unpaired presentation of the exact same 20 historical examples, retaining ordinary retrieval as a separate baseline. That comparison isolates presentation from changes in the selected examples. If pair availability requires frequent broad backoff or matching gives weak distinctions, revise the feature policy or scope before designing any LLM run.

## Reproduction and measured status

```bash
OPENBLAS_NUM_THREADS=1 /opt/anaconda3/bin/python -m scripts.audit_ieee_cis \
  data/ieee-cis/train_transaction.csv
/opt/anaconda3/bin/python -m unittest discover -s tests -q
```

The audit uses column-selective loading and per-query candidate scoring, with no target-by-reference matrix. The synthetic 12,000-row smoke run took **0.80 seconds with 143 MiB peak RSS**, including figures. That is a code-path measurement only. On the real file, parsing the wide CSV and scoring the historical pool are likely to dominate. Budget roughly **30–60 minutes of hands-on work** after download to run, inspect, and document the first audit, subject to actual runtime and leakage findings. If the validation audit supports the method, estimate **half a working day** for a frozen pairing-and-presentation prototype and offline tests. Provider permission and any subsequent inference are separate dependencies.
