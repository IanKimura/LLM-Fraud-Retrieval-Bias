# IEEE-CIS proximity-constrained pairing

## Decision

**No-go for a downstream LLM experiment under the current retrieval protocol.** Proximity matching more than doubled natural-cohort coverage at the original depth, but only two natural fraud targets supplied a credible pair. Deeper search did not increase that number and worsened the target-distance tail in the fraud supplement. The existing geometry findings are worth consolidating. They establish better pair construction under a specific rule and do not establish better fraud prediction.

## Comparison

The study reused the 400 random validation targets (384 legitimate, 16 fraudulent) and disjoint 100-fraud supplement from the prior audit. It reused chronological history, historical-only preprocessing, time excluded from cosine, target-signature duplicate exclusion and the historical ten-per-class backoff pool. Each comparison shared the same class-ranked candidate lists. Rank pairing compares equal ranks and keeps passing pairs. The new method considers every opposite-class candidate combination, keeps only pairs with all five observed categories equal and maximum difference across four standardized numeric features at most 0.1, and greedily takes disjoint pairs. It prioritizes the worse target rank, then within-pair distance, then summed ranks and deterministic rank order. Pair count varies, including zero. This greedy heuristic does not optimize global matching. The operational gate is unchanged at every depth.

| Validation stratum | Rank coverage, depth 10 | Proximity coverage, depth 10 | Absolute and relative gain | Credible pairs, rank → proximity |
|---|---:|---:|---:|---:|
| Natural legitimate | 34/384 (8.85%) | 69/384 (17.97%) | +9.11 pp, +102.9% | 70 → 160 (+128.6%) |
| Natural fraud | 1/16 (6.25%) | 2/16 (12.50%) | +6.25 pp, +100% | 1 → 3 (+200%) |
| Natural total | 35/400 (8.75%) | 71/400 (17.75%) | +9.00 pp, +102.9% | 71 → 163 (+129.6%) |
| Fraud supplement | 15/100 (15%) | 22/100 (22%) | +7 pp, +46.7% | 38 → 56 (+47.4%) |

No covered target was lost at the shared depth. Excluding targets whose only matches had exactly identical observed feature signatures leaves **68 natural** and **19 supplemental** targets with a nonidentical comparison. At least two operationally credible pairs were available for 39 natural targets and 11 supplemental fraud targets. Only one natural fraud target had two; the other 14 abstained and one had a single pair. Of 384 natural legitimate targets, 315 abstained, 31 had one, and 38 had at least two. Identical signatures can illustrate ambiguity, but provide no measured feature contrast.

## Search-depth sensitivity

| Stratum | Rank vs proximity, depth 25 | Rank vs proximity, depth 50 | Proximity gain from depth 10 to 50 |
|---|---:|---:|---:|
| Natural legitimate | 38 vs 101 / 384 | 39 vs 151 / 384 | +82 targets |
| Natural fraud | 1 vs 2 / 16 | 1 vs 2 / 16 | 0 targets |
| Fraud supplement | 17 vs 30 / 100 | 17 vs 39 / 100 | +17 targets |

Depth 10 examined ten candidates per class for every target. Depth 50 had median fraud/legitimate candidate counts of 50/50 for natural legitimate targets, 19.5/50 for natural fraud targets, and 48.5/50 in the supplement. No pool was expanded to hit a sensitivity depth. The median shared pool contained 354,322.5, 234, and 1,050.5 rows in those strata respectively. The existing backoff policy already opens broad histories for many legitimate targets, and credible pairing requires the examples to match each other categorically, not necessarily to match all of the target's categories.

## Geometry and trade-off

At depth 10 the median cosine distances to the fraud and legitimate members for proximity matching were respectively **0.00419 / 0.00028** (natural legitimate), **0.00401 / 0.00392** (natural fraud), and **0.00460 / 0.00145** (supplement). Median within-pair maximum standardized differences were **0.0419, 0.0559, and 0.0502**, compared with rank pairing's **0.0380, 0.0420, and 0.0629**. These are summaries of accepted pairs; changing coverage changes which pairs enter the summaries.

For the fraud supplement, the 90th percentile cosine distance of the less relevant member was **0.0350** at depth 10 and **0.2410** at depth 50. At the same depth 50, rank pairing's tail was **0.0411**. This shows a relevance cost for the additional matched set even though all pairs pass the same within-pair rule. For natural legitimate targets the proximity tail rose from **0.0386 to 0.0686**. No proximity threshold was relaxed.

## Feasibility for a later experiment

Two naturally sampled fraud targets are insufficient to support a natural-cohort paired contrast with useful fraud-class coverage. A deliberately selected pilot could draw from the 19 supplemental fraud targets that have a nonidentical pair at depth 10 and eligible legitimate targets, using identical examples in paired and unpaired arms. That pilot would address only behavior on a selected subset, with no evidence for broader coverage or better fraud detection. Given the current constraints and the cost of deeper search in target relevance, consolidate the IEEE-CIS and PaySim results before considering such a pilot.

## Resources and artifacts

Run `OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python -m scripts.probe_ieee_pairs` from the project root. End-to-end runtime was **6.94 s** and peak RSS **460 MiB**. The depth-10 rank counts matched the previously saved audit row-by-row. All 58 tests passed. The aggregate tables, private validation outcome tables and PNG/SVG chart are under `runs/ieee-cis-proximity/`. The final evaluation reserve was unused and no external calls or transfers were made.
