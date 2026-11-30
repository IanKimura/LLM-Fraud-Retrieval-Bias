import unittest

import numpy as np
import pandas as pd

from scripts.audit_ieee_cis import CATS, CLOCK, ID, KEYS, LABEL, NUMS, Retrieval, boundaries, ranked


class IeeeFeasibilityTests(unittest.TestCase):
    def test_time_boundary_does_not_split_a_timestamp(self):
        clock = pd.Series([1, 2, 3, 4, 5, 6, 7, 7, 9, 10])
        self.assertEqual(boundaries(clock), (7, 9))
        self.assertEqual(int((clock < 7).sum()), 6)

    def test_rank_matches_full_sort_including_boundary_ties(self):
        scores = np.array([.1, .9, .2, .9, .9, .7])
        ids = np.array([1, 6, 4, 2, 5, 3])
        candidates = np.array([5, 3, 4, 0, 1])
        expected = sorted(candidates, key=lambda i: (-scores[i], ids[i]))[:2]
        np.testing.assert_array_equal(ranked(candidates, scores, ids, 2), expected)

    def test_backoff_excludes_duplicate_and_preserves_distinct_opposite_classes(self):
        rows = []
        for i in range(25):
            rows.append({**dict.fromkeys(CATS, "common"), **dict.fromkeys(NUMS, float(i)),
                         ID: i, CLOCK: i, LABEL: i % 2})
        history = pd.DataFrame(rows)
        index = Retrieval(history, NUMS)
        target = history.iloc[0].copy()
        target[CLOCK] = 40
        sig = pd.util.hash_pandas_object(target.to_frame().T[KEYS].astype(history[KEYS].dtypes), index=False)
        result, pairs = index.probe(target, sig.iloc[0])
        self.assertEqual((result["strict_pool"], result["pairs"], result["k_found"]), (24, 10, 20))
        flattened = [i for pair in pairs for i in pair]
        self.assertNotIn(0, flattened)
        self.assertEqual(len(set(flattened)), 20)
        self.assertTrue(all(history.at[f,LABEL] == 1 and history.at[l,LABEL] == 0 for f,l in pairs))


    def test_matrix_neighbor_prefix_uses_frozen_historical_preprocessing(self):
        history = pd.DataFrame([{**dict.fromkeys(CATS, "common"), **dict.fromkeys(NUMS, float(i)),
                                 ID: i, CLOCK: i, LABEL: i % 2} for i in range(80)])
        fitted = Retrieval(history, NUMS)
        subset = history.iloc[:63]
        index = Retrieval(subset, NUMS, fitted=fitted)
        pd.testing.assert_series_equal(index.mean, fitted.mean)
        target = history.iloc[-1]
        signature = pd.util.hash_pandas_object(history[KEYS], index=False).iloc[-1]
        actual, scores = index.ordinary_neighbors(target, signature, 50)
        all_scores = index.scores(target, np.arange(len(subset)))
        expected = sorted(range(len(subset)), key=lambda i: (-all_scores[i], i))[:50]
        np.testing.assert_array_equal(actual, expected)
        np.testing.assert_allclose(scores, all_scores[expected])
