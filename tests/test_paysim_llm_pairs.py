import tempfile
import unittest
from pathlib import Path

import pandas as pd

from scripts.report_paysim_llm_pairs import pair_results
from scripts.run_paysim_llm_pairs import PairedBudget


class PairStudyTests(unittest.TestCase):
    def test_eight_retries_preserve_later_first_attempts(self):
        with tempfile.TemporaryDirectory() as temp:
            budget = PairedBudget(Path(temp) / "quota.sqlite3", max_requests=60, max_tokens=183407)
            for first_attempts in range(8):
                budget.start_trial(first_attempts)
                self.assertIsNone(budget.reserve(300))
                self.assertIsNone(budget.reserve(300))
            budget.start_trial(8)
            self.assertIsNone(budget.reserve(300))
            self.assertEqual(budget.reserve(300), "retry_allowance_exhausted")
            budget.start_trial(9)
            self.assertIsNone(budget.reserve(300))
            self.assertEqual(budget.totals(), (18, 5400, None))

    def test_pairs_use_condition_order_and_keep_missing_results(self):
        rows = []
        for pair, scores in enumerate([(3, 4), (None, 2)], 1):
            for condition, score in zip(("natural", "2%"), scores):
                rows.append(dict(
                    pair=pair, target_id=pair, stratum="fraud_more_evidence_same_vote", type="CASH_OUT",
                    truth=1, first="2%", condition=condition, score=score,
                    fraud_neighbors=0 if condition == "natural" else 3, knn=0,
                    prompt=condition, prediction=None if score is None else int(score >= 4),
                    error="unexecuted" if score is None else None, explanation=None,
                ))
        result = pair_results(pd.DataFrame(rows[::-1]))
        up, incomplete = (result.iloc[i] for i in range(2))
        self.assertEqual(up.delta_score, 1)
        self.assertTrue(up.threshold_up)
        self.assertTrue(up.corrected)
        self.assertFalse(up.enriched_knn_agreement)
        self.assertFalse(incomplete.complete_valid)
        self.assertTrue(pd.isna(incomplete.delta_score))
        self.assertFalse(incomplete.corrected)


if __name__ == "__main__":
    unittest.main()
