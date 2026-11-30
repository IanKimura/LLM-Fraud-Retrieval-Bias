import unittest

import numpy as np

from fraud_harness.class_conditional import (
    ConditionalIndex, CosineIndex, calibrate, kth_distances, operating_threshold, probability, volume,
)


class ClassConditionalTests(unittest.TestCase):
    def test_radii_match_brute_force_with_zero_and_insufficient_support(self):
        values = np.array([0., 1., 1., 2., 4.])
        queries = np.array([0., 1., 1.5, 4.])
        actual = kth_distances(values, queries, [1, 2, 5, 6])
        expected = np.sort(abs(queries[:, None]-values), axis=1)[:, [0,1,4]]
        np.testing.assert_array_equal(actual[:, :3], expected)
        self.assertTrue(np.isinf(actual[:, 3]).all())
        self.assertTrue(np.isinf(kth_distances(np.array([]), queries, [1])).all())

    def test_even_neighborhood_cross_type_candidates_match_brute_force(self):
        rng = np.random.default_rng(17)
        a = np.round(rng.uniform(0, 15, 100), 1)
        t = rng.integers(0, 5, 100)
        index = CosineIndex(t, a, rng.integers(0,2,100), 20)
        queries = np.r_[a[:10],index.mean,[-100,100]]
        kinds = np.r_[t[:10],[4,0,3]]
        ids, _ = index.neighbors(kinds, queries)
        for i, (kind, amount) in enumerate(zip(kinds, queries)):
            theta = np.arctan((amount-index.mean)/index.scale)
            loss = np.where(t == kind, 2*np.sin((theta-index.angle)/2)**2,
                            1-np.sin(theta)*index.axis)
            expected = np.lexsort((np.arange(len(a)),loss))[:20]
            np.testing.assert_array_equal(ids[i], expected)

    def test_boundary_floor_and_missing_class(self):
        np.testing.assert_allclose(volume(np.array([0,.5,2]),np.ones(3)),[1,1.5,2])
        idx = ConditionalIndex(np.array([0,0,1,1,1,1]),np.array([1,2,1,2,2,3]),
                               np.array([0,0,0,0,1,1]),.5,.0025)
        t,a = np.array([0,1]),np.array([1,2])
        r = idx.radii(t,a,[1])[:,:,0]
        relative,amount,combined = idx.distance_scores(t,a,r,1e-4)
        self.assertTrue(np.isfinite(combined).all())
        self.assertEqual(relative[0],0)
        self.assertEqual(amount[0],0)
        self.assertEqual(combined[0],idx.type_evidence[0])
        self.assertTrue(np.isfinite(idx.kde(t,a,.1)).all())

    def test_threshold_never_breaks_a_tied_negative_budget(self):
        y = np.array([0,0,0,0,1],dtype=bool)
        scores = np.array([0,0,1,1,2])
        threshold, budget = operating_threshold(y,scores,.25)
        self.assertEqual((threshold,budget),(1,1))
        self.assertEqual(((scores>threshold)&~y).sum(),0)

    def test_unsmoothed_interior_factorization_cancels_type_counts(self):
        class_0, class_1 = 1000, 30
        type_0, type_1 = np.array([700, 300]), np.array([10, 20])
        r0, r1 = np.array([.1,.5]), np.array([2.,.2])
        type_score = np.log((type_1/class_1)/(type_0/class_0))
        likelihood = np.log((5/(2*type_1*r1))/(5/(2*type_0*r0)))
        relative = np.log(r0/r1)
        np.testing.assert_allclose(type_score+likelihood, relative+np.log(class_0/class_1))
        np.testing.assert_array_equal(np.argsort(relative), np.argsort(relative-8.))

    def test_calibration_does_not_reverse_ranking(self):
        x = np.arange(5.)
        p = probability(x,calibrate(x,np.array([0,0,0,1,1])))
        self.assertTrue((np.diff(p)>=0).all())
        self.assertTrue(((p>0)&(p<1)).all())


if __name__ == "__main__":
    unittest.main()
