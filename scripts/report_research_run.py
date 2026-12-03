"""Re-render saved research measurements without rerunning or replacing experiments."""

import argparse
import hashlib
import json
from pathlib import Path

from mage_med_evaluation import reporting
from mage_med_evaluation.research_models import Observation, Summary


def render(source: Path, output: Path) -> None:
    source, output = source.resolve(), output.resolve()
    rows = [
        Observation.model_validate(r)
        for r in json.loads((source / "observations.json").read_text())
    ]
    summaries = [
        Summary.model_validate(s) for s in json.loads((source / "summary.json").read_text())
    ]
    metadata = json.loads((source / "metadata.json").read_text())
    metadata["report_postprocessing"] = {
        "source_export_sha256": {
            name: hashlib.sha256((source / name).read_bytes()).hexdigest()
            for name in ("observations.json", "summary.json", "metadata.json")
        },
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "renderer_sha256": hashlib.sha256(Path(reporting.__file__).read_bytes()).hexdigest(),
        "execution": "saved_measurements_only_no_new_inference_or_tracking",
    }
    output.mkdir(parents=True, exist_ok=False)
    reporting.write_report(output, rows, summaries, metadata)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    render(args.source, args.output)


if __name__ == "__main__":
    main()
