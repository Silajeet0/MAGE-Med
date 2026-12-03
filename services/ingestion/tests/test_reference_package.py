"""Package validation uses real public sources; malformed variants stay local."""

import csv
import hashlib
import json
import shutil
from pathlib import Path

import pytest
from mage_med_ingestion.reference_corpus import CorpusError, load_package

CORPUS = Path(__file__).resolve().parents[3] / "data/reference/medlineplus-diabetes/1.0.0"


def copied(tmp_path):
    root = tmp_path / "reference"
    shutil.copytree(CORPUS, root)
    return root


def save(root, manifest):
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def update_table(root, name, rows):
    path = root / (name + ".json")
    path.write_text(json.dumps(rows), encoding="utf-8")
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    manifest[name]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    save(root, manifest)


def test_real_sources_are_versioned_licensed_and_exact_spans():
    package = load_package(CORPUS / "manifest.json")
    assert len(package.texts) == 5 and len(package.concepts) == 38
    assert len(package.relationships) == 4
    assert package.manifest.synthetic is False
    assert all(
        d.publication_date is None and d.source_updated_date for d in package.manifest.documents
    )
    assert all(c.curation == "candidate" for c in package.concepts)
    assert all(not r.causal for r in package.relationships)


@pytest.mark.parametrize(
    "field,value",
    [
        ("publisher", " "),
        ("source_url", "not-a-url"),
        ("publication_date", "2025-13-50"),
        ("license", "restricted"),
        ("document_id", ""),
        ("version", ""),
        ("path", "../escape.txt"),
        ("source_url", "https://example.org/lab-tests/fake/"),
    ],
)
def test_bad_metadata_and_paths_are_rejected_without_echoing_input(tmp_path, field, value):
    root = copied(tmp_path)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    manifest["documents"][0][field] = value
    save(root, manifest)
    with pytest.raises(CorpusError):
        load_package(root / "manifest.json")


def test_file_tampering_duplicates_unsafe_permission_and_unsupported_pdf(tmp_path):
    root = copied(tmp_path)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    doc = root / manifest["documents"][0]["path"]
    doc.write_bytes(doc.read_bytes() + b"altered")
    with pytest.raises(CorpusError, match="checksum"):
        load_package(root / "manifest.json")
    doc.write_bytes((CORPUS / manifest["documents"][0]["path"]).read_bytes())
    for change in ("duplicate", "permission", "pdf"):
        current = json.loads(json.dumps(manifest))
        if change == "duplicate":
            current["documents"].append(current["documents"][0])
        elif change == "permission":
            current["documents"][0]["permission"]["path"] = "C:/unsafe.txt"
        else:
            current["documents"][0]["path"] = "document.pdf"
        save(root, current)
        with pytest.raises(CorpusError):
            load_package(root / "manifest.json")


@pytest.mark.parametrize(
    "failure",
    ["missing_document", "offset", "alias", "code", "duplicate_concept", "endpoint", "causal"],
)
def test_concepts_and_relationships_require_exact_sources(tmp_path, failure):
    root = copied(tmp_path)
    concepts = json.loads((root / "concepts.json").read_text(encoding="utf-8"))
    relations = json.loads((root / "relationships.json").read_text(encoding="utf-8"))
    if failure == "missing_document":
        concepts[0]["source"]["document_id"] = "missing"
    elif failure == "offset":
        concepts[0]["source"]["end_offset"] += 999999
    elif failure == "alias":
        concepts[0]["aliases"].append("unrelated patient diagnosis")
    elif failure == "code":
        concepts[0].update(system="https://example.org/codes", code="invented-code")
    elif failure == "duplicate_concept":
        concepts.append(concepts[0])
    elif failure == "endpoint":
        relations[0]["target_id"] = "missing"
    else:
        relations[0]["causal"] = True
    update_table(root, "concepts", concepts)
    update_table(root, "relationships", relations)
    with pytest.raises(CorpusError):
        load_package(root / "manifest.json")


def test_csv_and_json_concept_relationship_tables_are_semantically_equal(tmp_path):
    original = load_package(CORPUS / "manifest.json")
    root = copied(tmp_path)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    for name in ("concepts", "relationships"):
        items = json.loads((root / (name + ".json")).read_text(encoding="utf-8"))
        rows = []
        for item in items:
            row = {**item, **item.pop("source")}
            row.pop("source", None)
            if "aliases" in row:
                row["aliases"] = json.dumps(row["aliases"])
            if "causal" in row:
                row["causal"] = "false"
            rows.append(row)
        path = root / (name + ".csv")
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        manifest[name] = {
            "path": path.name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    save(root, manifest)
    loaded = load_package(root / "manifest.json")
    assert loaded.concepts == original.concepts
    assert loaded.relationships == original.relationships


def test_duplicate_json_keys_and_utf8_errors_fail_safely(tmp_path):
    root = copied(tmp_path)
    (root / "manifest.json").write_text('{"corpus_id":"a","corpus_id":"b"}')
    with pytest.raises(CorpusError, match="duplicate_json_key"):
        load_package(root / "manifest.json")
    (root / "manifest.json").write_bytes(b"\xff")
    with pytest.raises(CorpusError, match="invalid_reference_package"):
        load_package(root / "manifest.json")


def test_generic_reference_api_cannot_misapply_nlm_permission():
    from mage_med_contracts.embeddings import ReferenceDocumentInput
    from pydantic import ValidationError

    for locator in ("https://example.org/lab-tests/", "https://medlineplus.gov/ency/article/"):
        with pytest.raises(ValidationError):
            ReferenceDocumentInput(
                source_id="software-test",
                title="Synthetic permission test",
                publisher="Test only",
                source_locator=locator,
                version="1",
                license="LicenseRef-NLM-Public-Domain",
                text="Synthetic software fixture, not medical evidence.",
            )
