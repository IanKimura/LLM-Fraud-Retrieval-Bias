# PaySim research summary

**UCLA STAT 425 · FinFRE-RAG empirical extension · Completed primary study**

Fraud examples often remained a minority even in highly similar retrieved neighborhoods. Factored class-conditional density improved recall and ranking over natural-reference tuned KNN, with additional false positives. Supplying its evidence improved GPT-OSS-20B over an otherwise identical prompt. The statistical classifier alone matched that LLM condition's balanced accuracy and ranked transactions better.

## Reconstructed checkpoint

D-031 authorized the completed one-model, five-configuration, 200-target Phase 3. E-031 records its diagnostic and first 50 targets. E-032 records the completed 200-target experiment. D-035 restores that completed PaySim direction for the final presentation. It retains earlier PaySim results and treats later IEEE-CIS and contrastive pairing work (D-032–D-034, E-033–E-035) as exploratory. The proposed 12,700-call Developer design remains a historical alternative. No further experiments are part of the active plan.

### Initial investigation · Why majority voting fails

E-013 used type and log amount, chronological windows 1–500 (reference), 501–600 (validation), and 601–743 (evaluation), 100,000 reference rows per condition, and neighborhoods of 5, 10, 20, and 50. The natural evaluation panel had 57 frauds and 2,943 legitimate targets. The distinct enriched panel had 1,000 per class. Natural, 0.5%, 1% and 2% reference conditions had 92, 500, 1,000 and 2,000 fraud examples. A strict misleading majority means more than half of neighbors have the label opposite the target's. Ties were reported separately. A tied KNN vote predicts legitimate.

- In the enriched fraud stratum at natural reference prevalence, strict misleading majorities rose from **85.0% at k=5 to 100% at k=50**, a paired increase of 15.0 percentage points (95% interval 12.9–17.2). At k=20, moving from natural to 2% reference prevalence reduced the rate **88.3% → 77.6%**, a paired change of −10.7 points (−12.6 to −8.8). These comparisons condition on the saved panels and references.
- Cosine operated on one-hot type and standardized log amount. The exact-type amount-distance check yielded broadly similar majority results. Similarity weighting changed 23 of 80,000 cosine predictions. Boundary ties were frequent.
- The odds-lift mechanism used a window of up to 100 eligible same-type rows within 0.25 log-amount units. With local fraud count f, window size n, and eligible same-type prior π, the smoothed share was (f + 20π)/(n + 20). It added λ times the positive log-odds lift to fraud candidates in the union of the window and the original top 20. The base term was (cosine − 20th-neighbor cosine) divided by max(1 − 20th-neighbor cosine, 10⁻⁶). The constant-boost control used a unit lift on supported windows. Scores at λ=0 reproduce the original order. See the [archived formula and guard](RESEARCH_PLAN.md#candidate-a--local-odds-lift-reranking).
- The adaptive odds-lift reranker and its constant-boost ablation each froze at **zero boost** because all tested settings gave identical validation majority decisions (E-015–E-016). On the natural evaluation panel, 2% ordinary enrichment yielded 14 TP and 1 FP versus 9 TP and 0 FP for natural cosine and both frozen rerankers. The earlier behavioral LLM study (E-018) was separate from Phase 3. Scores increased for 7/10 prespecified fraud targets gaining fraud neighbors without a KNN label flip, correcting two misses. Enrichment also introduced false positives in three of four legitimate controls that gained fraud neighbors.

### Phase 1 · Formulation and feasibility

Let \(T\) be transaction type, \(x=\log(1+\mathrm{amount})\), and \(c\in\{0,1\}\) the historical label. Factor the conditional distribution as \(p(t,x\mid c)=P(t\mid c)p(x\mid t,c)\). For reference counts \(n_{ct}\), \(n_c\), and \(J=5\) types, use

```text
P̂(t | c) = (n_ct + 0.5)/(n_c + 0.5 J)
r_ct(x)  = max(ε, m-th smallest |x - x_i| among eligible class c, type t)
V(x,r)   = r + min(x,r)
p̂(x | t,c) = m/(n_ct V(x,r_ct(x)))
L_type   = log P̂(t | 1) - log P̂(t | 0)
L_amount = log(n_0t V(x,r_0t)) - log(n_1t V(x,r_1t))
S        = L_type + L_amount
```

The support correction clips the interval at zero. If either class has fewer than the required neighbors, use neutral amount evidence and retain the type term. Counts and radii are from the endpoint-purged history. Natural density selected m=10 and ε=0.0001. Interior, equal-m raw log radius ratios agree with the amount evidence only up to the type-specific population offset when floors are inactive. Boundary correction and flooring can further change rankings. The theoretical prior-adjusted log odds are S plus logit(prior). A constant prior offset leaves ranking unchanged. The implementation separately fits a monotone logistic calibration map on standardized S from the calibration segment. Natural density used center −2.221718, scale 2.269859, intercept −6.885612, and slope 2.037881.

E-020/E-021 found overlap coefficients **0.535 CASH_OUT** and **0.761 TRANSFER** using 80 shared bins, and 19 zero radii in 8,000 historical probe lookups. All 64 brute-force checks matched. At amount 10 million, historical TRANSFER had 2,900 legitimate and 83 fraud rows. Residual row-level evaluation was feasible, but previous experiments had already sampled all 143 late steps, so the period was already characterized.

### Phase 2 · Statistical evaluation

D-025 and E-022/E-023 used **98,245 previously unscored rows** (543 frauds), sealed by feature hash before model scoring. A global endpoint purge against validation and residual target memberships left 4,857,839 eligible historical rows with 4,142 frauds. Natural and 2% nested reference samples held 85 and 2,000 frauds in 100,000 rows. Steps 501–550 selected parameters by most true positives within the primary validation FPR budget, then fewer false positives and fixed grid order. Steps 551–575 calibrated scores; 576–600 established thresholds. A negative order statistic defines a strict score cutoff, retaining ties below it. The primary target FPR was 0.1%, with 0.01%, 0.05%, and 0.5% analyzed separately. Evaluation FPR is measured independently. The frozen natural density cutoff was S > 3.98163267.

| Reference and method | TP | FP | Recall | Realized FPR | AP | ROC-AUC |
|---|---:|---:|---:|---:|---:|---:|
| Natural · KNN majority | 63 | 0 | 11.60% | 0.000% | .181 | .622 |
| Natural · tuned KNN | 93 | 45 | 17.13% | 0.046% | .181 | .622 |
| Natural · weighted KNN | 100 | 95 | 18.42% | 0.097% | .196 | .622 |
| Natural · relative distance | 78 | 0 | 14.36% | 0.000% | .147 | .393 |
| Natural · factored density | 106 | 88 | 19.52% | 0.090% | .247 | .901 |
| Natural · KDE | 104 | 109 | 19.15% | 0.112% | .257 | .894 |
| Natural · logistic | 29 | 129 | 5.34% | 0.132% | .076 | .859 |
| Natural · boosting | 90 | 80 | 16.57% | 0.082% | .219 | .902 |
| 2% · tuned KNN | 119 | 88 | 21.92% | 0.090% | .254 | .834 |
| 2% · factored density | 118 | 110 | 21.73% | 0.113% | .263 | .914 |
| Full · tuned KNN | 106 | 28 | 19.52% | 0.029% | .177 | .641 |
| Full · factored density | 123 | 115 | 22.65% | 0.118% | .253 | .881 |
| Full · KDE | 129 | 144 | 23.76% | 0.147% | .273 | .911 |

At the primary validation target, natural density versus natural tuned KNN gained **2.39 pp recall (paired 95% interval 0.92–3.87)** and **0.044 pp FPR (0.021–0.067)**. At 88 realized false positives, enriched tuned KNN caught 119 frauds versus 106 for natural density. No universal advantage or equal-FPR superiority follows. Natural density had within-type ROC-AUC **0.758 CASH_OUT and 0.561 TRANSFER** versus .500 for a type-only score within each type. The recall interaction interval crossed zero (−1.14 to +4.77 pp). Calibration improved natural-density log loss **.02642 → .02501** versus raw validation-prior odds. Amount-only evidence, prior offsets, and the 10-million-amount sensitivity are retained in the original tables. The 2,000 bootstrap replicates sample targets within true class, conditional on fitted models and references.

### Phase 3 · Downstream LLM evaluation

D-031 and E-031/E-032 used 100 fraud and 100 legitimate targets drawn without replacement from the Phase 2 residual cohort, restricted to CASH_OUT and TRANSFER, and excluding previously submitted targets. The first 50 were nested in 200 and the condition order was counterbalanced. Each prompt used 20 genuine-label history examples. GPT-OSS-20B on demand used medium reasoning, temperature .6, top-p .95, seed 42, 2,048 completion tokens, and no returned reasoning text. Score ≥4 was fixed as positive. History and example ordering are shared within A/E and B/C/D. B–A changes retrieval; C–B adds prevalence context; **D–C adds only frozen type, amount, combined evidence and calibrated risk**; E–A changes ordinary context and evidence together. No target label, account ID, or binary statistical judgment entered the prompt.

| Condition | Valid | TP | FP | Recall | FPR | Balanced accuracy | ROC-AUC |
|---|---:|---:|---:|---:|---:|---:|---:|
| A · Ordinary cosine | 200 | 22 | 2 | 22.0% | 2.0% | 60.0% | .634 |
| B · Class-balanced history | 200 | 17 | 0 | 17.0% | 0.0% | 58.5% | .652 |
| C · B plus prevalence context | 196 | 17 | 0 | 17.5% | 0.0% | 58.8% | .651 |
| D · C plus statistical evidence | 200 | 30 | 1 | 30.0% | 1.0% | 64.5% | .720 |
| E · Ordinary history plus context and evidence | 200 | 30 | 1 | 30.0% | 1.0% | 64.5% | .729 |
| Frozen statistical classifier | 200 | 29 | 0 | 29.0% | 0.0% | 64.5% | .827 |

D–C used 196 complete pairs (97 fraud, 99 legitimate). D recovered 11 fraud misses, added one fraud miss and one false positive. Scores increased/decreased/stayed fixed for 68/20/108 targets. Mean ordinal change +0.362 (95% paired interval +0.240 to +0.485), median zero. Recall changed **+10.31 pp (+4.12 to +17.53)**, FPR **+1.01 pp (0 to +3.03)**, balanced accuracy **+4.65 pp (+1.08 to +8.25)**, and ROC-AUC **+.0622 (−.0069 to +.1321)**. Intervals use 5,000 target-paired replicates stratified by class. Four C responses truncated (three fraud, one legitimate) and were left missing. Compared with the statistical baseline, D corrected four fraud cases, newly missed three and added one false positive. Both were correct on 125 and wrong on 67. D’s ROC-AUC was .107 lower (95% interval .052–.165 lower). Evidence improved the LLM comparator, with no net balanced-accuracy gain over the statistical classifier.

All 1,000 planned slots returned a response over 1,001 attempts. There were 996 valid scores, one timeout followed by a successful retry, 812,823 reported tokens, 30m 25s elapsed, $0.148725 in usage-derived charges, and one $0.010445 unresolved timeout reservation. These are historical usage records. No inference occurred during this audit.

## Presentation inventory · eight minutes

| Time | Slide and takeaway | Existing figure and numbers |
|---|---|---|
| 0:00–1:30 | Majority neighborhoods miss fraud | [Misleading majority by k](publication/retrieval/figures/02_misleading_by_k.png) · [reference prevalence](publication/retrieval/figures/03_misleading_by_prevalence.png) · [class table](publication/retrieval/class_neighborhoods.csv) |
| 1:30–2:45 | Class-conditioned evidence uses both labels | [Historical amount distributions](publication/phase-1/class_conditional_amount_density.svg) · [overlap table](publication/phase-1/distribution_overlap.csv) · formula above |
| 2:45–4:45 | Improved natural-reference ranking, with a threshold trade-off | [Low-FPR ROC](publication/phase-2/figures/02_low_fpr_roc.svg) · [operating points](publication/phase-2/holdout_operating_points.csv) · [paired intervals](publication/phase-2/paired_intervals.csv) |
| 4:45–7:15 | Evidence helps the LLM; the statistical score ranks better | [D−C paired effects](publication/phase-3/primary_paired_effects.svg) · [classification comparison](publication/phase-3/classification.svg) · [full paired table](publication/phase-3/paired_summary.csv) |
| 7:15–8:00 | What transfers and what remains open | Summarize temporal reuse, false positives, and the difference between assistance to the LLM and added predictive value |

Backup visuals: [odds-lift mechanism](publication/odds-lift/figures/04_validation_mechanism.png), [earlier paired LLM scores](publication/llm-pairs/figures/01_paired_scores.png), [Phase 2 calibration](publication/phase-2/figures/07_calibration.svg), [Phase 3 score transitions](publication/phase-3/primary_risk_transitions.svg), and [classification changes](publication/phase-3/paired_classification_changes.svg). The figure directories also contain PNGs.

## Artifact integrity and boundaries

| Scope | Saved evidence | Implementation |
|---|---|---|
| Initial investigation | [Retrieval outputs](publication/retrieval/), [odds-lift outputs](publication/odds-lift/), [paired behavior outputs](publication/llm-pairs/) | [Retrieval](scripts/run_paysim_retrieval.py), [odds lift](scripts/run_paysim_odds_lift.py), [paired LLM](scripts/run_paysim_llm_pairs.py) |
| Phase 1 | [Split, count, overlap, search, and density files](publication/phase-1/) | [Audit](scripts/audit_paysim_class_conditional.py) |
| Phase 2 | [Seal, frozen models, scores, validation, holdout, and figures](publication/phase-2/) | [Estimator](fraud_harness/class_conditional.py), [seal](scripts/seal_paysim_class_conditional.py), [runner](scripts/run_paysim_class_conditional.py), [report](scripts/report_paysim_class_conditional.py) |
| Phase 3 | Frozen cohort/prompts (`runs/paysim-phase3-proposal/`), Developer ledger and archived manifest (`runs/paysim-phase3-developer/`), 50-target checkpoint (`runs/paysim-phase3-developer/final-report-50/`), [final report files](publication/phase-3/) | [Frozen prompt planner](scripts/plan_paysim_phase3.py), [runner](scripts/run_paysim_phase3_final.py), [report](scripts/report_paysim_phase3_final.py) |
| Exploratory branch | [IEEE-CIS feasibility](IEEE_CIS_FEASIBILITY.md), [proximity investigation](IEEE_CIS_PROXIMITY.md), audit outputs (`runs/ieee-cis-feasibility/`), comparison outputs (`runs/ieee-cis-comparison/`), matching outputs (`runs/ieee-cis-proximity/`) | [Audit](scripts/audit_ieee_cis.py), [matrix](scripts/compare_ieee_paysim.py), [geometry](scripts/compare_contrast_geometry.py), [pair probe](scripts/probe_ieee_pairs.py) |

The audit found the required local artifacts. Ten Phase 2 hashes passed, covering archive, prior panels, protocol, seal, feature seal, frozen models, reference IDs, scores, model code and runner code. The Phase 3 loader passed its frozen artifact and template checks. A read-only ledger comparison found 1,001 attempts, 1,000 final slots, 996 valid scores and four truncations, all matching the saved prediction export. Not every report and figure has a historical checksum. The working tree is dirty and key Phase 1–3 implementations are untracked; local availability does not imply they are already in Git. The tracked publication package predates the later phases, and ignored data and run directories will not accompany a normal clone. Within the Developer directory the expanded manifest and its prompt files are archived artifacts. The executed 200-target design uses the separately pinned Phase 3 proposal. No artifact was regenerated.

## Limitations and presentation recommendation

The data are simulated, with type support confined to CASH_OUT and TRANSFER for fraud and amount spikes at simulator-specific values. Phase 2 seals unseen rows from a previously studied period. The statistical study used a fixed history, and validation-targeted FPR does not equal realized FPR. The single-model Phase 3 uses an enriched balance of classes, a fixed threshold and four complete-case exclusions. It cannot estimate deployment precision or resolve very low FPR. The bootstrap conditions on the study design and does not capture temporal shocks or reference resampling. Generated explanations provide observable text rather than access to internal reasoning. Later IEEE-CIS validation reproduced the broad majority problem but did not justify a downstream paired-prompt experiment under the tested proximity rule.

**The completed results are sufficient for the eight-minute presentation.** Use the statistical baseline as a central result, show false-positive counts along with recall, and keep the odds-lift null and IEEE-CIS no-go as backup evidence. The highest-value future validation would use genuinely new temporal data, with operating points compared at comparable realized FPR and the statistical-only comparator retained.
