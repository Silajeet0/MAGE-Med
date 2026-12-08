import json
from pathlib import Path

import pytest

from scripts.audit_reference_coverage import candidates, catalog


def test_catalog_matching_preserves_ids_and_has_no_inferred_relationships(tmp_path: Path) -> None:
    path = tmp_path / "synthetic-catalog.xml"
    path.write_text(
        '<health-topics><health-topic id="test" language="English" '
        'title="Synthetic Topic" url="https://example.org/synthetic">'
        "<also-called>Fictional topic</also-called></health-topic></health-topics>",
        encoding="utf-8",
    )
    rows = catalog(path, "medlineplus")
    match = candidates("Synthetic Topic (finding)", rows)
    assert match[0]["id"] == "test" and match[0]["lexical_score"] == 1
    assert "aliases" not in match[0] and "_terms" not in json.dumps(match)
    assert candidates("Unrelated", rows) == []


def test_entity_declarations_are_rejected_before_xml_parse(tmp_path: Path) -> None:
    path = tmp_path / "unsafe.xml"
    path.write_text('<!DOCTYPE x [<!ENTITY x SYSTEM "file:///secret">]><x>&x;</x>')
    with pytest.raises(ValueError, match="entity_declarations_forbidden"):
        catalog(path, "mesh")
