from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from fraud_harness.spend import CEILING, Phase3Spend, SpendLimitExceeded

MODEL = "openai/gpt-oss-20b"


class SpendTests(unittest.TestCase):
    def test_restarts_duplicates_and_reconciliation(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "spend.sqlite3"
            ledger = Phase3Spend(path)
            first = ledger.reserve("first", MODEL, input_bound=1700)
            ledger = Phase3Spend(path)
            self.assertEqual(ledger.committed(), first)
            with self.assertRaises(sqlite3.IntegrityError):
                ledger.reserve("first", MODEL)
            with self.assertRaises(ValueError):
                ledger.reconcile("first", prompt_tokens=1701, completion_tokens=200, total_tokens=1901)
            self.assertEqual(ledger.committed(), first)
            cost = ledger.reconcile("first", prompt_tokens=500, completion_tokens=300, total_tokens=800)
            self.assertEqual(cost, 127_500_000)
            self.assertEqual(ledger.committed(), cost)

    def test_concurrent_attempts_cannot_exceed_ceiling(self):
        with TemporaryDirectory() as directory:
            ledger = Phase3Spend(Path(directory) / "spend.sqlite3")

            def attempt(index):
                try:
                    return ledger.reserve(str(index), MODEL)
                except SpendLimitExceeded:
                    return 0

            with ThreadPoolExecutor(max_workers=8) as pool:
                amounts = list(pool.map(attempt, range(400)))
            self.assertIn(0, amounts)
            self.assertEqual(ledger.committed(), sum(amounts))
            self.assertLessEqual(sum(amounts), CEILING)
            self.assertGreater(sum(amounts) + max(amounts), CEILING)
