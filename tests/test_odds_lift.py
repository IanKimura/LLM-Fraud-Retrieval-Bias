import json
from pathlib import Path
import unittest

import numpy as np
import pandas as pd

from scripts.run_paysim_odds_lift import local_window, odds_lift, rerank, run_windows, select_lambda


class OddsLiftTests(unittest.TestCase):
    def test_beta_odds_and_target_adaptation(self):
        lift = odds_lift(4, 20, 10, 1000, 20)
        prior = .01
        local = (4 + 20 * prior) / 40
        self.assertAlmostEqual(np.exp(lift), (local / (1 - local)) / (prior / (1 - prior)))
        self.assertGreater(lift, odds_lift(1, 20, 10, 1000, 20))
        self.assertGreater(lift, odds_lift(4, 20, 100, 1000, 20))
        for f, n, prior_f, prior_n in ((0, 20, 1, 100), (1, 20, 5, 100), (1, 20, 0, 100),
                                      (5, 20, 100, 100), (0, 0, 0, 0)):
            self.assertEqual(odds_lift(f, n, prior_f, prior_n, 20), 0)

    def test_window_matches_brute_force_with_ties_and_exclusions(self):
        rng = np.random.default_rng(123)
        amounts = rng.choice(np.arange(10) / 10, 250)
        ids = np.arange(len(amounts))
        order = np.lexsort((ids, amounts))
        denied = rng.choice(ids, 30, replace=False)
        for target in (0, .33, .5, .9, 8):
            for cap in (1, 10, 100):
                d = abs(amounts - target)
                eligible = ids[(d <= .25) & ~np.isin(ids, denied)]
                expected = eligible[np.lexsort((eligible, d[eligible]))[:cap]]
                np.testing.assert_array_equal(
                    local_window(order, amounts[order], target, denied, cap, .25), expected)

    def test_boost_is_shared_and_has_no_quota(self):
        base, pool = np.array([0, 1]), np.arange(4)
        similarity = np.array([.99, .98, .97, .96])
        labels = np.array([0, 0, 1, 1])
        np.testing.assert_array_equal(rerank(base, pool, similarity, labels, 0, 1e-6), base)
        np.testing.assert_array_equal(rerank(base, pool, similarity, labels, .25, 1e-6), base)
        np.testing.assert_array_equal(rerank(base, pool, similarity, labels, .75, 1e-6), [0, 2])
        np.testing.assert_array_equal(rerank(base, pool[::-1], similarity, labels, 2, 1e-6), [2, 3])

    def test_ties_use_stable_row_id(self):
        indices = np.arange(4)
        np.testing.assert_array_equal(
            rerank(indices[:2], indices[::-1], np.ones(4), np.array([0, 0, 1, 1]), 1, 1e-6),
            [2, 3],
        )

    def test_eligible_prior_and_window_exclude_both_endpoints(self):
        reference = pd.DataFrame({
            "type": ["PAYMENT"] * 5 + ["TRANSFER"],
            "amount": [100, 101, 102, 103, 104, 105],
            "nameOrig": ["blocked", "b", "c", "d", "e", "f"],
            "nameDest": ["z", "z", "blacklist", "z", "z", "z"],
            "isFraud": [1, 0, 1, 0, 1, 1],
        })
        target = pd.DataFrame({
            "type": ["PAYMENT", "TRANSFER"], "amount": [102, 105],
            "nameOrig": ["blacklist", "target"], "nameDest": ["blocked", "new"],
        }, index=[20, 21])
        config = json.loads(Path("configs/paysim_odds_lift.json").read_text())
        config.update(k=2, minimum_window_support=2)
        counts, diag, _, chosen, ordinary = run_windows(
            reference, target, (["PAYMENT", "TRANSFER"], 4.6, 1), config,
            settings={"constant": 1, "adaptive": 1},
        )
        np.testing.assert_array_equal(diag[0, :4], [3, 1, 3, 1])
        self.assertEqual(diag[0, 4], 0)
        self.assertEqual(diag[1, 4], 0)
        for selected, baseline in zip(chosen["adaptive"], ordinary):
            np.testing.assert_array_equal(selected, baseline)
        self.assertFalse({0, 2}.intersection(chosen["constant"][0]))
        self.assertEqual(counts.shape, (2, 2, 1))

    def test_selection_counts_false_positives_and_breaks_ties(self):
        frame = pd.DataFrame({
            "lambda": [0, .25, .5, 1, 2],
            "tp": [1, 3, 3, 3, 5],
            "fp": [3, 5, 4, 4, 6],
            "negatives": [2000] * 5,
        })
        self.assertEqual(select_lambda(frame, .001), (.5, 5))
        self.assertEqual(select_lambda(frame.iloc[[0, 4]], .001), (0, 5))


if __name__ == "__main__":
    unittest.main()
