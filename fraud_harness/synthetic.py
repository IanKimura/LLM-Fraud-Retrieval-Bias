"""Synthetic technical fixtures and an offline backend."""

import hashlib
import json
from pathlib import Path

from .inference import ModelConfig, Reply, Trial


class MockBackend:
    name = "mock"

    def __init__(self, fixture_path: Path):
        self.responses = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.calls = 0

    def infer(self, prompt: str, config: ModelConfig) -> Reply:
        self.calls += 1
        scenario = self.responses[config.parameters["scenario"]]
        if scenario.get("error_code") == "timeout":
            raise TimeoutError
        return Reply(**scenario)


def load_trials(fixture_dir: Path, config_path: Path, repeat_id: str) -> list[Trial]:
    transactions = json.loads((fixture_dir / "transactions.json").read_text(encoding="utf-8"))
    definitions = json.loads(config_path.read_text(encoding="utf-8"))
    response_digest = hashlib.sha256((fixture_dir / "responses.json").read_bytes()).hexdigest()
    target = transactions["target"]
    trials = []
    for case in definitions["cases"]:
        examples = transactions["historical"] if case["prompt"] == "long" else []
        lines = [
            f'{example["id"]}: {json.dumps(example["features"], sort_keys=True)} '
            f'| historical fraud label: {example["fraud"]}'
            for example in examples
        ]
        template = (fixture_dir / f'{case["prompt"]}_prompt.txt').read_text(encoding="utf-8")
        prompt = template.format(
            target=json.dumps(target["features"], sort_keys=True),
            examples="\n".join(lines),
        )
        labels = tuple(example["fraud"] for example in examples)
        trials.append(Trial(
            prompt=prompt,
            config=ModelConfig("mock", definitions["model"], {
                "scenario": case["scenario"],
                "response_fixture_sha256": response_digest,
            }),
            trial_id=f'{case["scenario"]}/{repeat_id}',
            target_id=target["id"],
            split="synthetic_technical_validation",
            condition=case["prompt"],
            actual_label=target["fraud"],
            retrieved_ids=tuple(example["id"] for example in examples),
            genuine_labels=labels,
            displayed_labels=labels,
        ))
    return trials
