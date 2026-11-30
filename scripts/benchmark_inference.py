"""Run the synthetic technical benchmark without network access."""

import argparse
from pathlib import Path

from fraud_harness.inference import TrialStore
from fraud_harness.synthetic import MockBackend, load_trials


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "runs/offline.sqlite3")
    parser.add_argument("--repeat-id", default="initial", help="Use a new ID for an intentional repeat")
    args = parser.parse_args()

    fixtures = ROOT / "tests/fixtures"
    trials = load_trials(fixtures, ROOT / "configs/offline.json", args.repeat_id)
    store = TrialStore(args.output)
    backend = MockBackend(fixtures / "responses.json")
    for trial in trials:
        record, resumed = store.run(trial, backend)
        status = record["error_code"] or f'score={record["score"]}'
        source = "resumed" if resumed else "mock"
        print(f"{trial.trial_id}: {source}, {status}")
    print(f"Synthetic technical validation: {backend.calls} mock calls. Records: {args.output}")


if __name__ == "__main__":
    main()
