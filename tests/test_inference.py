import concurrent.futures
from dataclasses import replace
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from fraud_harness.inference import ModelConfig, Reply, TrialStore, parse_response
from fraud_harness.synthetic import MockBackend, load_trials


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures"
CONFIG = ROOT / "configs/offline.json"


class ParserTests(unittest.TestCase):
    def test_accepts_all_integer_scores_and_multiline_explanation(self):
        for score in range(1, 6):
            with self.subTest(score=score):
                self.assertEqual(
                    parse_response(f"Score: {score}\r\nExplanation: First line.\nSecond line."),
                    (score, "First line.\nSecond line."),
                )

    def test_rejects_invalid_or_ambiguous_outputs(self):
        for text in (
            "", "Score: 4", "Score: 4\nExplanation: ",
            "Score: 4\nExplanation: One\nScore: 2",
            "Score: 4\nExplanation: One\nExplanation: Two",
            *[f"Score: {score}\nExplanation: Text" for score in ("0", "6", "4.0", "4/5", "high")],
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_response(text)


class HarnessTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.output = Path(temporary.name) / "runs" / "validation.sqlite3"
        self.store = TrialStore(self.output)
        self.backend = MockBackend(FIXTURES / "responses.json")
        self.trials = load_trials(FIXTURES, CONFIG, "initial")

    def test_prompt_shapes_and_label_provenance(self):
        short, long = self.trials[:2]
        self.assertEqual(short.target_id, long.target_id)
        self.assertEqual(short.actual_label, long.actual_label)
        self.assertEqual(short.retrieved_ids, ())
        self.assertEqual(len(set(long.retrieved_ids)), 20)
        self.assertEqual(long.prompt.count("| historical fraud label:"), 20)
        self.assertEqual(set(long.genuine_labels), {0, 1})
        self.assertEqual(long.genuine_labels, long.displayed_labels)
        for trial in (short, long):
            target_line = next(line for line in trial.prompt.splitlines() if line.startswith("Target transaction:"))
            target = json.loads(target_line.removeprefix("Target transaction: "))
            self.assertEqual(set(target), {"amount_usd", "channel", "new_device", "prior_purchases_30d"})
            self.assertNotIn(trial.target_id, trial.retrieved_ids)

    def test_outcomes_and_saved_metadata(self):
        records = [self.store.run(trial, self.backend)[0] for trial in self.trials]
        self.assertEqual(self.backend.calls, 7)
        self.assertEqual(
            [record["error_code"] for record in records],
            [None, None, "malformed_output", "missing_output", "truncated", "timeout", "rate_limit"],
        )
        self.assertEqual([record["score"] for record in records], [4, 5, None, None, None, None, None])
        self.assertTrue(records[0]["explanation"])
        self.assertEqual(records[1]["prompt"], self.trials[1].prompt)
        self.assertEqual(records[1]["raw_response"], {"mock_id": "long-success"})
        self.assertEqual(records[1]["token_usage"]["total_tokens"], 862)
        self.assertEqual(records[1]["config"]["model"], "fixture-v1")
        self.assertEqual(records[1]["actual_label"], 1)
        self.assertEqual(len(records[1]["genuine_labels"]), 20)
        self.assertEqual(records[4]["finish_reason"], "length")
        self.assertIn("Partial text", records[4]["text"])
        self.assertIsNone(records[5]["raw_response"])
        self.assertEqual(records[6]["http_status"], 429)
        self.assertEqual(records[6]["retry_after_seconds"], 10)
        self.assertTrue(all(record["latency_ms"] >= 0 for record in records))
        connection = sqlite3.connect(self.output)
        try:
            self.assertEqual(connection.execute("SELECT count(*) FROM results").fetchone(), (7,))
        finally:
            connection.close()

    def test_resumes_partial_run_and_preserves_failures(self):
        first, failure = self.trials[0], self.trials[-1]
        saved, _ = self.store.run(first, self.backend)
        failed, _ = self.store.run(failure, self.backend)
        backend = MockBackend(FIXTURES / "responses.json")
        restarted = TrialStore(self.output)
        self.assertEqual(restarted.run(first, backend), (saved, True))
        self.assertEqual(restarted.run(failure, backend), (failed, True))
        self.assertEqual(backend.calls, 0)
        self.assertFalse(restarted.run(self.trials[1], backend)[1])
        self.assertEqual(backend.calls, 1)

    def test_prompt_config_and_repeat_changes_miss_cache(self):
        trial = self.trials[0]
        changed_config = replace(trial.config, parameters={**trial.config.parameters, "seed": 42})
        repeat = load_trials(FIXTURES, CONFIG, "second")[0]
        variations = [
            trial,
            replace(trial, prompt=trial.prompt + "\n"),
            replace(trial, config=changed_config),
            repeat,
        ]
        self.assertEqual(repeat.prompt, trial.prompt)
        self.assertEqual(repeat.config, trial.config)
        keys = []
        for variation in variations:
            record, resumed = self.store.run(variation, self.backend)
            self.assertFalse(resumed)
            keys.append(record["trial_key"])
        self.assertEqual(len(set(keys)), len(variations))

    def test_concurrent_resume_only_invokes_once(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(
                lambda trial: self.store.run(trial, self.backend),
                [self.trials[0], self.trials[0]],
            ))
        self.assertEqual(sorted(resumed for _, resumed in results), [False, True])
        self.assertEqual(self.backend.calls, 1)

    def test_backend_mismatch_fails_before_call(self):
        trial = replace(self.trials[0], config=ModelConfig("other", "model"))
        with self.assertRaises(ValueError):
            self.store.run(trial, self.backend)
        self.assertEqual(self.backend.calls, 0)

    def test_backends_receive_prompt_and_config_only(self):
        class AlternateBackend:
            name = "alternate"

            def infer(self, prompt, config):
                self.received = (prompt, config)
                return Reply(text="Score: 1\nExplanation: Alternate offline adapter.")

        backend = AlternateBackend()
        trial = replace(self.trials[0], config=ModelConfig("alternate", "fixture"))
        record, resumed = self.store.run(trial, backend)
        self.assertEqual(backend.received, (trial.prompt, trial.config))
        self.assertEqual(record["score"], 1)
        self.assertFalse(resumed)

    def test_cli_smoke_resume_and_repeat(self):
        command = [sys.executable, "-m", "scripts.benchmark_inference", "--output", str(self.output)]
        for extra, calls in (([], 7), ([], 0), (["--repeat-id", "second"], 7)):
            output = subprocess.check_output(command + extra, cwd=ROOT, text=True)
            self.assertIn(f"Synthetic technical validation: {calls} mock calls.", output)


if __name__ == "__main__":
    unittest.main()
