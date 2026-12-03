"""CLI routing must retain old commands when reference commands are registered."""

from uuid import uuid4

import pytest
from mage_med_backend.cli import _build_parser


@pytest.mark.parametrize(
    "arguments,command",
    [
        (["import-fhir", "synthetic.json"], "import-fhir"),
        (["import-text", "synthetic.txt", "--synthetic"], "import-text"),
        (["import-reference-corpus", "manifest.json"], "import-reference-corpus"),
        (["index-reference-corpus", "corpus", "1"], "index-reference-corpus"),
        (["reference-graph-sync", "corpus", "1"], "reference-graph-sync"),
        (["reference-paths", "corpus", "1", "--patient-id", str(uuid4())], "reference-paths"),
    ],
)
def test_reference_registration_preserves_existing_cli_dispatch(arguments, command):
    assert _build_parser().parse_args(arguments).command == command


def test_reference_paths_requires_explicit_patient_scope():
    with pytest.raises(SystemExit):
        _build_parser().parse_args(["reference-paths", "corpus", "1"])
