import unittest
from types import SimpleNamespace

import numpy as np
import pandas as pd

from scripts.audit_ieee_cis import CATS
from scripts.probe_ieee_pairs import greedy, proximity


class ProximityPairingTests(unittest.TestCase):
    def test_original_gate_requires_observed_categories_and_all_numeric_dimensions(self):
        index = SimpleNamespace(
            categories=pd.DataFrame({c:["x","x","x",None] for c in CATS}),
            standardized=np.array([[0,0], [.1,.1], [.10001,0], [0,0]]),
        )
        mask,distance = proximity(index,np.array([0]),np.array([1,2,3]))
        np.testing.assert_array_equal(mask,[[True,False,False]])
        np.testing.assert_allclose(distance,[[.1,.10001,0]])

    def test_cross_rank_matches_once_per_member(self):
        eligible=np.array([[False,True,True],[True,False,True],[True,True,False]])
        self.assertEqual(greedy(eligible,np.zeros((3,3))),[(0,1),(1,0)])
        self.assertEqual(greedy(np.zeros((3,3),bool),np.zeros((3,3))),[])

    def test_relevance_precedes_within_pair_distance(self):
        eligible=np.ones((2,2),bool)
        self.assertEqual(greedy(eligible,np.array([[.09,0],[0,.09]])),[(0,0),(1,1)])
