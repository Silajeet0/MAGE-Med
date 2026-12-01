"""Run the versioned deterministic suite; report actual failures without fabricated metrics."""

import argparse
import json
from pathlib import Path

from mage_med_evaluation.runner import evaluate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fixtures", type=Path, default=Path("data/synthetic/evidence_verification/v1")
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = evaluate(args.fixtures)
    except (ValueError, OSError):
        print(json.dumps({"status": "blocked", "code": "invalid_or_unavailable_fixture_bundle"}))
        raise SystemExit(2) from None
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                key: report[key]
                for key in (
                    "status",
                    "case_count",
                    "matched_expected_outcomes",
                    "failed_cases",
                    "elapsed_ms",
                )
            }
        )
    )
    raise SystemExit(0 if report["status"] == "run" else 1)


if __name__ == "__main__":
    main()
