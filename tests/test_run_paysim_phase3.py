import tempfile
import unittest
from argparse import Namespace
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

from scripts.run_paysim_phase3 import PeriodBudget, run_period


class Phase3ExecutionTests(unittest.TestCase):
    def test_quota_shortfall_never_loads_key(self):
        frozen = [({"calls":45, "retry_slots":5, "ceiling":170253},
                   [(SimpleNamespace(trial_id=str(i)), 3300) for i in range(45)])]
        with tempfile.TemporaryDirectory() as tmp, patch("scripts.run_paysim_phase3.OUT", Path(tmp)), \
             patch("scripts.run_paysim_phase3.load_api_key") as key:
            args = Namespace(period=1, confirm_free=True, available_tokens=165803,
                             available_requests=900, quota_evidence="test")
            with self.assertRaisesRegex(SystemExit, "Quota gate closed"):
                run_period(frozen,args)
            key.assert_not_called()

    def test_retry_slots_do_not_spend_first_attempt_slots(self):
        with tempfile.TemporaryDirectory() as tmp:
            budget=PeriodBudget(Path(tmp)/"test.sqlite3",max_requests=50,max_tokens=170253)
            budget.begin_trial(5,5)
            self.assertIsNone(budget.reserve(3200))
            self.assertEqual(budget.reserve(3200),"retry_allowance_exhausted")
            budget.begin_trial(5,5)
            self.assertIsNone(budget.reserve(3200))
            self.assertEqual(budget.count()[:2],(2,6400))


if __name__=="__main__":
    unittest.main()
