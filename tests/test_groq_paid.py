from concurrent.futures import ThreadPoolExecutor
from email.message import Message
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from fraud_harness.groq_paid import PaidGroqTransport
from fraud_harness.spend import CONTEXT, COMPLETION_CAP, RATES, Phase3Spend, SpendLimitExceeded
from scripts.run_paysim_phase3_developer import run_group

MODEL = "openai/gpt-oss-20b"
IN, OUT = RATES[MODEL]
MAX = CONTEXT * IN + COMPLETION_CAP * OUT
STAGE = dict(stage=1, model=MODEL)
GROUP = dict(target_id=10, runs=[dict(condition=c, seed=42) for c in "ACD"])
PROMPTS = {(10, c): "Frozen prompt" for c in "ACD"}


def response(status=200, usage=True):
    data = {"choices": [{"message": {"content": "Score: 2\nExplanation: Example."},
                         "finish_reason": "stop"}]}
    if usage:
        data["usage"] = dict(prompt_tokens=500, completion_tokens=400, total_tokens=900,
                             completion_tokens_details=dict(reasoning_tokens=350))
    stream = BytesIO(json.dumps(data).encode())
    stream.code = status
    stream.headers = Message()
    if status == 429:
        stream.headers["Retry-After"] = "2"
    return stream


class PaidTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "ledger.sqlite3"
        self.ledger = Phase3Spend(self.path)

    def test_rate_limit_timeout_and_restart(self):
        opener = Mock(side_effect=[response(429), response(), TimeoutError(), response(), response()])
        transport = PaidGroqTransport("mock", self.ledger, opener=opener)
        self.assertTrue(run_group(self.ledger, transport, STAGE, GROUP, PROMPTS, lambda: None))
        self.assertEqual(self.ledger.committed(), 2 * MAX + 3 * (500 * IN + 400 * OUT))
        restored = Phase3Spend(self.path)
        self.assertTrue(run_group(restored, transport, STAGE, GROUP, PROMPTS, lambda: None))
        self.assertEqual(opener.call_count, 5)

    def test_missing_usage_keeps_full_hold_and_group_invalid(self):
        opener = Mock(side_effect=[response(usage=False), response(), response()])
        transport = PaidGroqTransport("mock", self.ledger, opener=opener)
        self.assertFalse(run_group(self.ledger, transport, STAGE, GROUP, PROMPTS, lambda: None))
        self.assertEqual(self.ledger.committed(), MAX + 2 * (500 * IN + 400 * OUT))
        self.assertFalse(run_group(Phase3Spend(self.path), transport, STAGE, GROUP, PROMPTS, lambda: None))
        self.assertEqual(opener.call_count, 3)

    def test_unknown_crash_and_incomplete_group(self):
        ids = ("1-10-42-A-1", "1-10-42-A-2", "1-10-42-C-1",
               "1-10-42-C-2", "1-10-42-D-1", "1-10-42-D-2")
        self.ledger.hold_group("1-10", ids, MODEL)
        self.ledger.claim(ids[0], MODEL)
        with self.assertRaises(ValueError):
            self.ledger.finish_group("1-10", [(ids[0], ids[1])])
        restored = Phase3Spend(self.path)
        opener = Mock()
        transport = PaidGroqTransport("mock", restored, opener=opener)
        with self.assertRaises(SpendLimitExceeded):
            run_group(restored, transport, STAGE, GROUP, PROMPTS, lambda: None)
        opener.assert_not_called()
        self.assertEqual(restored.committed(), 6 * MAX)

    def test_concurrent_duplicate_cannot_send(self):
        self.ledger.hold_group("group", ["id"], MODEL)
        opener = Mock(side_effect=lambda *args, **kwargs: response())
        transport = PaidGroqTransport("mock", self.ledger, opener=opener)

        def run():
            try:
                transport.attempt("id", "prompt", MODEL, 42)
                return 1
            except SpendLimitExceeded:
                return 0

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda n: run(), range(2)))
        self.assertEqual(sum(outcomes), 1)
        opener.assert_called_once()

    def test_budget_exhaustion_blocks_whole_group_and_unheld_attempt(self):
        for i in range(380):
            self.ledger.reserve(f"prior-{i}", MODEL)
        opener = Mock()
        transport = PaidGroqTransport("mock", self.ledger, opener=opener)
        with self.assertRaises(SpendLimitExceeded):
            run_group(self.ledger, transport, STAGE, GROUP, PROMPTS, lambda: None)
        with self.assertRaises(SpendLimitExceeded):
            transport.attempt("unheld", "prompt", MODEL, 42)
        opener.assert_not_called()
        self.assertEqual(self.ledger.committed(), 380 * MAX)
