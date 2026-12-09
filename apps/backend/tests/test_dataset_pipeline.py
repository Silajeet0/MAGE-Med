"""Dataset administration regressions; unit graph/model doubles are explicit."""

import json
import shutil
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from embedding_helpers import UnitProvider
from mage_med_backend.config import Settings
from mage_med_backend.database import create_sqlite_engine
from mage_med_backend.dataset_pipeline import ROOT, DatasetOptions, output_lock, run_datasets
from mage_med_backend.persistence.models import (
    ClinicalNoteRecord,
    EmbeddingIndexRecord,
    ImportManifestRecord,
    PatientRecord,
    ReferenceCorpusRecord,
    ReferenceDocumentRecord,
)
from mage_med_ingestion.reference_corpus import CorpusError, load_package
from mage_med_ingestion.source_adapters import (
    file_checksum,
    prepare_synthea,
    publish_packages,
    read_xml,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session


def sources(tmp_path):
    root = tmp_path / "raw"
    (root / "synthea/fhir").mkdir(parents=True)
    (root / "reference/medlineplus").mkdir(parents=True)
    (root / "reference/mesh").mkdir(parents=True)
    payload = json.loads(
        (ROOT / "data/synthetic/fhir/r4/synthetic_patient_bundle.json").read_bytes()
    )
    for entry in payload["entry"]:
        resource = entry["resource"]
        if resource["resourceType"] == "DocumentReference":
            resource["content"][0]["attachment"] = {"contentType": "text/plain", "url": "note.txt"}
    bundle = root / "synthea/fhir/synthetic.json"
    bundle.write_text(json.dumps(payload), encoding="utf-8")
    (root / "synthea/note.txt").write_text(
        "SYNTHETIC Concept test note, no clinical meaning.", encoding="utf-8"
    )
    (root / "reference/medlineplus/topics.xml").write_text(
        """<health-topics>
<health-topic id="1" language="English" title="SYNTHETIC Concept" url="https://medlineplus.gov/synthetic.html">
<full-summary>&lt;p&gt;SYNTHETIC unit test summary. No medical meaning.&lt;/p&gt;</full-summary>
<mesh-heading><descriptor id="D999999">SYNTHETIC Concept</descriptor></mesh-heading>
<site title="must not retrieve" url="https://example.org/vendor"/>
</health-topic>
<health-topic id="2" language="Spanish" title="SYNTHETIC"/>
</health-topics>""",
        encoding="utf-8",
    )
    (root / "reference/mesh/desc.xml").write_text(
        """<DescriptorRecordSet LanguageCode="eng">
<DescriptorRecord><DescriptorUI>D999999</DescriptorUI>
<DescriptorName><String>SYNTHETIC Concept</String></DescriptorName>
<ConceptList><Concept PreferredConceptYN="Y">
<ScopeNote>SYNTHETIC definition, no medical meaning.</ScopeNote>
<TermList><Term><String>SYNTHETIC Alias</String></Term></TermList></Concept></ConceptList>
<TreeNumberList><TreeNumber>A01.999</TreeNumber></TreeNumberList>
</DescriptorRecord></DescriptorRecordSet>""",
        encoding="utf-8",
    )
    return root, bundle


def unit_services(monkeypatch):
    monkeypatch.setattr(
        "mage_med_backend.dataset_pipeline.create_embedding_provider", lambda _: UnitProvider()
    )
    driver = Mock()
    driver.execute_query.return_value = SimpleNamespace(records=[{"count": 0}])
    monkeypatch.setattr("mage_med_backend.dataset_pipeline.create_neo4j_driver", lambda **_: driver)
    repository = Mock()
    repository.initialize_schema.return_value = []
    monkeypatch.setattr(
        "mage_med_backend.dataset_pipeline.ReferenceGraphRepository", lambda *_, **__: repository
    )
    return repository


def counts(output):
    engine = create_sqlite_engine("sqlite:///" + (output / "canonical.sqlite").as_posix())
    with Session(engine) as session:
        result = tuple(
            session.scalar(select(func.count()).select_from(model))
            for model in (
                PatientRecord,
                ClinicalNoteRecord,
                ReferenceCorpusRecord,
                ReferenceDocumentRecord,
                ImportManifestRecord,
                EmbeddingIndexRecord,
            )
        )
    engine.dispose()
    return result


def test_source_packages_exact_spans_license_and_no_inferred_relations(tmp_path):
    root, _ = sources(tmp_path)
    for kind, filename in (("medlineplus", "topics.xml"), ("mesh", "desc.xml")):
        path = root / "reference" / kind / filename
        records, excluded = read_xml(path, kind)
        assert excluded == (1 if kind == "medlineplus" else 0)
        paths = publish_packages(
            records,
            kind,
            tmp_path / "packages",
            ROOT
            / "data/reference/permissions"
            / ("mesh.txt" if kind == "mesh" else "medlineplus-health-topics.txt"),
        )
        package = load_package(paths[0])
        assert package.relationships == ()
        assert all(c.curation == "candidate" for c in package.concepts)
        assert all(
            package.texts[c.source.document_id][c.source.start_offset : c.source.end_offset]
            == c.source.quote
            for c in package.concepts
        )
        assert "vendor" not in "".join(package.texts.values())
        assert paths == publish_packages(
            records,
            kind,
            tmp_path / "packages",
            ROOT
            / "data/reference/permissions"
            / ("mesh.txt" if kind == "mesh" else "medlineplus-health-topics.txt"),
        )


def test_linked_note_snapshot_changes_replay_key_and_preserves_original(tmp_path):
    root, bundle = sources(tmp_path)
    original = bundle.read_bytes()
    first, dependencies = prepare_synthea(bundle, root / "synthea", tmp_path / "snapshots", 262144)
    assert dependencies[0]["sha256"] == file_checksum(root / "synthea/note.txt")
    (root / "synthea/note.txt").write_text("SYNTHETIC changed note", encoding="utf-8")
    second, _ = prepare_synthea(bundle, root / "synthea", tmp_path / "snapshots", 262144)
    assert first != second and bundle.read_bytes() == original
    assert len(list((tmp_path / "snapshots/notes").glob("*.txt"))) == 2


def test_resume_after_graph_failure_idempotency_changes_and_version_retention(
    tmp_path, monkeypatch
):
    root, bundle = sources(tmp_path)
    unit_services(monkeypatch)
    options = DatasetOptions(root, tmp_path / "output", "bolt://unit-only", synthetic_seed=43)

    def unavailable(**_):
        raise ConnectionError("private error must not appear in receipt")

    monkeypatch.setattr("mage_med_backend.dataset_pipeline.create_neo4j_driver", unavailable)
    failed = run_datasets(options, Settings())
    assert failed["status"] == "failed"
    assert "private error" not in json.dumps(failed)
    initial = counts(options.output)
    repository = unit_services(monkeypatch)
    replay = run_datasets(options, Settings())
    assert replay["status"] == "passed"
    assert counts(options.output) == initial
    assert repository.replace_reference_projection.call_count == 4
    assert all(
        r["result"]["reused"]
        for r in replay["results"]
        if r["stage"] in {"patient_index", "reference_index", "canonical_reference"}
    )
    assert any(
        r["result"]["idempotent_replay"]
        for r in replay["results"]
        if r["stage"] == "canonical_patient"
    )
    assert all(s["change"] == "unchanged" for s in replay["sources"])
    (root / "synthea/note.txt").write_text("SYNTHETIC Concept changed note", encoding="utf-8")
    xml = root / "reference/mesh/desc.xml"
    xml.write_text(
        xml.read_text().replace("SYNTHETIC definition", "SYNTHETIC changed definition"),
        encoding="utf-8",
    )
    changed = run_datasets(options, Settings())
    assert changed["status"] == "passed"
    after = counts(options.output)
    assert after[:2] == initial[:2]
    assert after[2] == initial[2] + 1 and after[3] == initial[3] + 1
    assert after[4] == initial[4] + 1 and after[5] == initial[5] + 2
    assert any(s["change"] == "changed" for s in changed["sources"])
    assert run_datasets(options, Settings())["status"] == "passed"
    assert counts(options.output) == after
    # Reverting a prior dependency must restore its text, not reuse a stale historical report.
    (root / "synthea/note.txt").write_text(
        "SYNTHETIC Concept test note, no clinical meaning.", encoding="utf-8"
    )
    reverted = run_datasets(options, Settings())
    assert reverted["status"] == "passed"
    engine = create_sqlite_engine("sqlite:///" + (options.output / "canonical.sqlite").as_posix())
    with Session(engine) as session:
        assert (
            session.scalar(select(ClinicalNoteRecord.original_text))
            == "SYNTHETIC Concept test note, no clinical meaning."
        )
    engine.dispose()
    after = counts(options.output)
    # Same Bundle under another filename never adds a patient, note, or import.
    shutil.copyfile(bundle, bundle.with_name("duplicate.json"))
    assert run_datasets(options, Settings())["status"] == "passed"
    assert counts(options.output) == after


def test_malformed_inputs_do_not_write_canonical(tmp_path, monkeypatch):
    root, _ = sources(tmp_path)
    unit_services(monkeypatch)
    xml = root / "reference/mesh/desc.xml"
    xml.write_text(xml.read_text() + "<broken", encoding="utf-8")
    options = DatasetOptions(root, tmp_path / "output", "bolt://unit-only", synthetic_seed=43)
    report = run_datasets(options, Settings())
    assert report["status"] == "failed"
    assert not (options.output / "canonical.sqlite").exists()
    assert any(
        r["stage"] == "preprocess_mesh" and r["status"] == "failed" for r in report["results"]
    )


@pytest.mark.parametrize("url", ["../outside.txt", "https://example.org/note.txt", "missing.txt"])
def test_unsafe_or_unavailable_link_fails_before_canonical(tmp_path, url):
    root, bundle = sources(tmp_path)
    bundle.write_text(bundle.read_text().replace('"note.txt"', json.dumps(url)), encoding="utf-8")
    report = run_datasets(
        DatasetOptions(root, tmp_path / "output", "bolt://unit-only", synthetic_seed=43), Settings()
    )
    assert report["status"] == "failed"
    assert not (tmp_path / "output/canonical.sqlite").exists()


def test_xml_entities_and_translation_license_scope_are_rejected(tmp_path):
    path = tmp_path / "hostile.xml"
    path.write_text(
        '<!DOCTYPE health-topics [<!ENTITY secret SYSTEM "file:///etc/passwd">]><health-topics/>'
    )
    with pytest.raises(CorpusError, match="entities"):
        read_xml(path, "medlineplus")
    path.write_text('<DescriptorRecordSet LanguageCode="spa"/>')
    with pytest.raises(CorpusError, match="translations"):
        read_xml(path, "mesh")


def test_output_binding_and_concurrent_invocation_preserve_existing_data(tmp_path):
    root, _ = sources(tmp_path)
    output = tmp_path / "output"
    output.mkdir()
    existing = output / "canonical.sqlite"
    existing.write_bytes(b"preserve")
    with pytest.raises(ValueError, match="unbound"):
        run_datasets(DatasetOptions(root, output, "bolt://unit-only"))
    assert existing.read_bytes() == b"preserve"
    with output_lock(tmp_path / "lock"), pytest.raises(OSError), output_lock(tmp_path / "lock"):
        pass
    with pytest.raises(ValueError, match="protected"):
        run_datasets(DatasetOptions(root, root / "output", "bolt://unit-only"))


def test_conflicting_patient_inputs_fail_before_canonical(tmp_path):
    root, bundle = sources(tmp_path)
    payload = json.loads(bundle.read_bytes())
    next(e["resource"] for e in payload["entry"] if e["resource"]["resourceType"] == "Patient")[
        "gender"
    ] = "other"
    bundle.with_name("conflict.json").write_text(json.dumps(payload), encoding="utf-8")
    output = tmp_path / "output"
    result = run_datasets(
        DatasetOptions(root, output, "bolt://unit-only", synthetic_seed=43), Settings()
    )
    assert result["status"] == "failed"
    assert any(r.get("error_code") == "conflicting_source_identity" for r in result["results"])
    assert not (output / "canonical.sqlite").exists()


def test_canonical_resource_failures_retain_details_and_prevent_projection(tmp_path, monkeypatch):
    root, bundle = sources(tmp_path)
    repository = unit_services(monkeypatch)
    payload = json.loads(bundle.read_bytes())
    note = next(
        e["resource"]
        for e in payload["entry"]
        if e["resource"]["resourceType"] == "DocumentReference"
    )
    note["subject"]["reference"] = "Patient/missing-synthetic-patient"
    bundle.write_text(json.dumps(payload), encoding="utf-8")
    result = run_datasets(
        DatasetOptions(root, tmp_path / "output", "bolt://unit-only", synthetic_seed=43), Settings()
    )
    assert result["status"] == "failed"
    failure = next(r for r in result["results"] if r["stage"] == "canonical_patient")
    assert failure["status"] == "failed"
    assert failure["result"]["import_id"]
    assert any(r["status"] in {"unavailable", "unusable"} for r in failure["result"]["resources"])
    repository.replace_patient_projection.assert_not_called()


@pytest.mark.parametrize(
    "license,url",
    [
        ("LicenseRef-NLM-Public-Domain", "https://medlineplus.gov/synthetic.html"),
        ("LicenseRef-NLM-Health-Topics", "https://medlineplus.gov/ency/article/1.htm"),
        ("LicenseRef-NLM-Health-Topics", "https://evil.example/synthetic.html"),
        ("LicenseRef-NLM-MeSH", "https://id.nlm.nih.gov/mesh/Q000001"),
        ("LicenseRef-NLM-MeSH", "https://id.nlm.nih.gov/mesh/D000001?redirect=evil"),
    ],
)
def test_source_specific_permission_does_not_license_other_content(license, url):
    from mage_med_contracts.embeddings import validate_reference_permission

    with pytest.raises(ValueError):
        validate_reference_permission(license, url)


def test_interrupted_projection_resumes_without_duplicate_imports(tmp_path, monkeypatch):
    root, _ = sources(tmp_path)
    unit_services(monkeypatch)
    options = DatasetOptions(root, tmp_path / "output", "bolt://unit-only", synthetic_seed=43)

    def interrupt(*_):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr("mage_med_backend.dataset_pipeline._patient_graph", interrupt)
        interrupted = run_datasets(options, Settings())
    assert interrupted["status"] == "interrupted"
    before = counts(options.output)
    resumed = run_datasets(options, Settings())
    assert resumed["status"] == "passed"
    assert counts(options.output)[:5] == before[:5]
    assert all(
        r["result"]["reused"] for r in resumed["results"] if r["stage"] == "canonical_reference"
    )


def test_linked_source_mutation_during_preprocessing_is_detected(tmp_path, monkeypatch):
    root, _ = sources(tmp_path)
    original_prepare = prepare_synthea

    def changing(*args):
        result = original_prepare(*args)
        (root / "synthea/note.txt").write_text("SYNTHETIC concurrent change", encoding="utf-8")
        return result

    monkeypatch.setattr("mage_med_backend.dataset_pipeline.prepare_synthea", changing)
    result = run_datasets(
        DatasetOptions(root, tmp_path / "output", "bolt://unit-only", synthetic_seed=43), Settings()
    )
    assert result["status"] == "failed"
    assert any(r.get("error_code") == "source_changed_during_import" for r in result["results"])
    assert not (tmp_path / "output/canonical.sqlite").exists()
