# Beyond Majority Voting: Analyzing Retrieval Bias in LLM-Based Fraud Detection

**An Empirical Extension of FinFRE-RAG**

UCLA STAT 425 · LLMs and Agents

## Abstract

In retrieval-augmented fraud detection, a fraudulent transaction can retrieve highly similar historical examples whose labels are mostly legitimate. We study this failure on PaySim, a simulated mobile-money dataset. With a natural-prevalence reference and 20 neighbors, **88.3%** of fraud targets in a class-enriched evaluation panel faced a strictly legitimate majority. Increasing reference fraud prevalence to **2%** lowered that rate to **77.6%**. An adaptive local odds-lift reranker changed neighborhood composition on validation but changed no majority predictions. Validation consequently selected zero boost for both the adaptive and constant-boost methods. In a separate GPT-OSS-20B experiment, scores rose for **7 of 10** prespecified fraud targets that gained fraud neighbors while keeping the same legitimate KNN majority. Enrichment corrected two LLM fraud misses in that stratum and introduced false positives in **3 of 4** legitimate controls that gained fraud neighbors. The results show that retrieved minority examples can influence downstream scores even when the majority vote stays fixed, with costs as well as benefits.

## Motivation and relation to FinFRE-RAG

Tan, Ma, and Zhang use feature reduction and retrieved historical examples to help an LLM classify structured financial transactions. They observe that homogeneous neighborhoods can drive predictions toward the retrieved majority. We isolate this issue on one dataset with two interpretable inputs, a fixed cosine search, and paired comparisons. The original paper's feature-ranking and categorical backoff pipeline is outside the scope of this simplified extension. [FinFRE-RAG paper](https://aclanthology.org/2026.acl-long.1071/)

## Research questions

1. How do fraud shares, homogeneity, and majority labels differ between neighborhoods for fraud and legitimate targets?
2. How does the number of neighbors affect composition, similarity, misleading majorities, and KNN performance?
3. How does reference prevalence change retrieval and classification when database size and targets are held fixed?
4. Can an LLM change its fraud risk score when retrieved minority evidence increases and the KNN majority stays fixed?

The local odds-lift experiment tests an intervention between the neighborhood analysis and the paired LLM study.

## Dataset and chronological protocol

We used **PaySim v2**, which contains 6,362,620 simulated transactions. The source release is CC BY-SA 4.0. The audit found that the amount matched the sender's initial balance for 6,484 of 6,613 fraud records in the development windows and for zero legitimate records. The dataset publisher also warns that canceled fraud transactions can make balance fields leak the label. We exclude all balance fields, the existing fraud flag, and account identifiers from the features. Account identifiers are used locally for eligibility and duplicate checks. [Publisher data card](https://www.kaggle.com/ealaxi/paysim1/metadata) · [Dataset audit](publication/dataset_audit.json)

| Window | Simulation steps | Transactions | Fraud |
|---|---:|---:|---:|
| Reference | 1–500 | 6,061,807 | 5,561 |
| Validation | 501–600 | 197,240 | 1,052 |
| Evaluation | 601–743 | 103,573 | 1,600 |

The reference-only representation is one-hot transaction type plus standardized `log1p(amount)`, followed by row normalization. We exclude self matches and neighbors sharing either account with the target. Across reference conditions we use fixed databases of 100,000 unique rows with **92, 500, 1,000, or 2,000** frauds. We retrieve the exact cosine top 50 in blocks and use its prefixes for `k ∈ {5, 10, 20, 50}`. Stable source-row order breaks similarity ties. A strict opposite-class majority is misleading. A tied vote is reported separately and yields a legitimate classification. Weighted KNN uses nonnegative cosine weights. The robustness check uses exact type matching followed by absolute log-amount distance.

The **natural panel** contains 57 fraud and 2,943 legitimate evaluation targets. The **separate enriched panel** contains 1,000 targets per class. The same target IDs are used across methods. See the [full protocol](RESEARCH_PLAN.md) and [public reproducibility manifest](publication/reproduction_manifest.json).

## Retrieval results

In the enriched panel, the natural reference produced misleading majorities for **85.0%** of fraud targets at `k=5` and **100.0%** at `k=50`. At `k=20`, raising reference prevalence to 2% reduced the rate by **10.7 percentage points** (paired 95% interval **−12.6 to −8.8**). Similarity weighting changed only **23 of 80,000** cosine predictions. At `k=20`, exact-type amount-distance retrieval often selected different rows, while the natural-reference fraud misleading-majority rate rose by just **0.8 points**. [Neighborhood results](publication/retrieval/class_neighborhoods.csv) · [Paired contrasts](publication/retrieval/paired_contrasts.csv) · [Robustness](publication/retrieval/robustness.csv)

![Misleading majorities by neighborhood size, target class, and reference prevalence](publication/retrieval/figures/02_misleading_by_k.png)

## Local odds-lift reranking

Let $B$ denote the natural-reference cosine top 20 and $W$ the closest 100 eligible same-type rows within 0.25 units of $\log(1+\text{amount})$. Let $n=|W|$, let $f$ be its fraud count, and let $\pi$ be the fraud rate among eligible natural-reference rows of that type. We shrink the local rate toward the eligible type prior and compute the positive log-odds lift.

```math
\widehat p = \frac{f + 20\pi}{n+20},\qquad
L = \max\{0,\operatorname{logit}(\widehat p)-\operatorname{logit}(\pi)\}.
```

For each candidate in $B\cup W$, with ordinary cosine $s_i$, boundary cosine $s_{20}$, and historical fraud label $y_i$, the score is

```math
\operatorname{score}_i =
\frac{s_i-s_{20}}{\max(1-s_{20},10^{-6})}+\lambda L\,\mathbf{1}[y_i=1].
```

The same lift applies to every fraud candidate for that target, with no required class quota. The method returns ordinary cosine when lift is zero, the window has fewer than 20 records, or the prior lacks either class. The constant-boost ablation replaces the adaptive lift with 1 on supported windows. Target labels are used for scoring the experiment.

We tested $\lambda\in\{0,0.25,0.5,1,2\}$ on validation. The rule maximized recall subject to FPR at most 0.10 percentage points above ordinary cosine, then preferred lower FPR and smaller $\lambda$. The guard would have admitted 196 false positives. All tested settings yielded 104 true positives and zero false positives. At $\lambda=2$, adaptive reranking changed the fraud counts for 4,945 validation targets, with zero majority flips. **Both methods froze at $\lambda=0$** and reproduced ordinary natural-reference neighborhoods and predictions on evaluation. [Validation grid](publication/odds-lift/validation_mechanism.csv) · [Frozen settings](publication/odds-lift/frozen_selection.json)

| Method at k=20 on the natural panel | TP | FP | Recall | Precision | F1 | MCC |
|---|---:|---:|---:|---:|---:|---:|
| Ordinary cosine, natural reference | 9 | 0 | 15.79% | 100.00% | 0.273 | 0.394 |
| Ordinary cosine, 2% reference | 14 | 1 | 24.56% | 93.33% | 0.389 | 0.475 |
| Constant boost, selected λ=0 | 9 | 0 | 15.79% | 100.00% | 0.273 | 0.394 |
| Adaptive odds lift, selected λ=0 | 9 | 0 | 15.79% | 100.00% | 0.273 | 0.394 |

![Validation reranking changes neighborhood composition while recall stays flat](publication/odds-lift/figures/04_validation_mechanism.png)

## Paired LLM behavior

We evaluated **26 stratified targets** under their exact frozen natural and 2% cosine neighborhoods at `k=20`. The prompts use only simulated transaction type and amount, with genuine labels on historical examples. Target labels and identifiers stay local. Condition order is counterbalanced. GPT-OSS-20B ran on Groq Free with medium reasoning, temperature 0.6, top-p 0.95, seed 42, and a 2,048-token completion cap. It returned a 1–5 ordinal score and short explanation. A score of 4 or 5 predicts fraud.

| Stratum | Pairs | Mean score change | ↑ / ↓ / unchanged | Corrections / new errors |
|---|---:|---:|---:|---:|
| Fraud, KNN corrected | 4 | +2.25 | 4 / 0 / 0 | 2 / 0 |
| Fraud, more evidence and same KNN | 10 | +1.30 | 7 / 1 / 2 | 2 / 0 |
| Fraud, little change and same KNN | 4 | +1.50 | 2 / 0 / 2 | 1 / 0 |
| Legitimate, more fraud evidence | 4 | +2.75 | 4 / 0 / 0 | 0 / 3 |
| Legitimate, no fraud-count change | 4 | 0 | 0 / 0 / 4 | 0 / 0 |

The primary stratum's median increase was **+1** and its 95% paired bootstrap interval for the mean was **+0.40 to +2.20**. KNN agreement fell from 8/10 to 6/10. The legitimate-control false positives show the cost of greater sensitivity. All 52 calls returned valid responses without retries or truncation. Three identical-input pairs returned the same scores and explanations in this run. In the explanation audit, explicit references to historical fraud increased from 4 to 20 of 26 responses. Three checkable unsupported claims were flagged, all under 2% reference prevalence. [Paired scores](publication/llm-pairs/paired_scores.csv) · [Uncertainty and stratum counts](publication/llm-pairs/strata_summary.csv) · [Sanitized examples](publication/llm-pairs/example_paraphrases.csv)

![Paired LLM risk scores for natural and enriched retrieval, by stratum](publication/llm-pairs/figures/01_paired_scores.png)

## Limitations

PaySim is a simulator and its fraud rate changes across the chronological windows. The results depend on two features, one reference draw, and frozen evaluation samples. The natural panel has 57 positive targets. The reranker's zero boost is the result of validation selection, so the held-out comparison evaluates the selected pipeline. Reference enrichment changes neighbor identities, features, order, and class composition together. The LLM sample is exploratory and stratified. The scores are ordinal, and the explanations are observable outputs. Neither provides population-level calibration or evidence about internal reasoning.

## Reproducibility and cost

The recorded environment was Python 3.12.4 on an Apple M4 Mac with 16 GB of unified memory. The RQ1–RQ3 run took 63.3 seconds, odds-lift validation 193.2 seconds, and its evaluation 15.8 seconds. The paired LLM run took 25 minutes 5 seconds including pacing and used 34,197 reported tokens. Additional monetary spending was **$0**. Runtime is hardware- and service-dependent. [Retrieval timing](publication/retrieval/run_summary.json) · [Validation timing](publication/odds-lift/frozen_selection.json) · [Evaluation timing](publication/odds-lift/evaluation_runtime.json) · [LLM usage](publication/llm-pairs/usage_by_condition.csv)

From the repository root with Python 3.12 available:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m scripts.report_paysim_llm_pairs --published
```

The last command regenerates the four LLM figures from the sanitized public tables. No dataset or API key is required. See [reproduction instructions](docs/REPRODUCIBILITY.md) for acquiring PaySim, running the local experiments, validating manifests, and explicitly opting in to a new live LLM replication.

## Repository structure

| Path | Contents |
|---|---|
| [`configs/`](configs) | Offline fixtures, retrieval settings and seeds, and odds-lift validation grid |
| [`fraud_harness/`](fraud_harness) | Shared inference interface, parser, SQLite checkpointing, offline mock and opt-in Groq adapter |
| [`scripts/`](scripts) | PaySim audit, preprocessing and retrieval, reranking, paired inference, and reports |
| [`tests/`](tests) | Automated checks and hand-authored synthetic fixtures |
| [`publication/`](publication) | Reviewed aggregate tables, anonymized paired scores, figures, and manifest |
| [`docs/`](docs) | Reproduction, artifact boundaries, and third-party notices |
| [Research plan](RESEARCH_PLAN.md) and [prior plan](RESEARCH_PLAN_PRE_PIVOT.md) | Current protocol and preserved earlier direction |
| [Decision log](DECISION_LOG.md) and [experiment log](EXPERIMENT_LOG.md) | Chronological rationale, outcomes, and negative results |

## References

- Tan, Xuwei, Yao Ma, and Xueru Zhang. 2026. “Understanding Structured Financial Data with LLMs: A Case Study on Fraud Detection.” *Proceedings of the 64th Annual Meeting of the Association for Computational Linguistics*, 23375–23390. [ACL Anthology and DOI](https://aclanthology.org/2026.acl-long.1071/)
- López-Rojas, Edgar A., Ahmad Elmir, and Stefan Axelsson. 2016. “PaySim: A Financial Mobile Money Simulator for Fraud Detection.” *European Modeling and Simulation Symposium*. [Author's simulator repository](https://github.com/EdgarLopezPhD/PaySim) · [Kaggle dataset](https://www.kaggle.com/datasets/ealaxi/paysim1)
- For related methods and research design, see [class-conditional kNN](https://peerj.com/articles/cs-194/), [SimPO](https://arxiv.org/abs/2405.14734), and the [AdaptiveSimPO student extension](https://github.com/benzeng03/AdaptiveSimPO).

See [third-party notices](docs/THIRD_PARTY.md) for data terms and attribution. No repository-wide license has been assigned.
