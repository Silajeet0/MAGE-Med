"""Bounded offline TXT/Markdown + CSV/JSON reference package validation."""

import csv
import hashlib
import io
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from mage_med_contracts.embeddings import validate_reference_permission
from mage_med_contracts.reference import (
    BiomedicalConcept,
    BiomedicalRelationship,
    CorpusFile,
    CorpusManifest,
    SourceSpan,
)
from pydantic import ValidationError


class CorpusError(ValueError):
    """Safe reference package error; never echo untrusted text or a file body."""


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def checksum(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def strict_json(value: str) -> Any:
    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, item in items:
            if key in result:
                raise CorpusError("duplicate_json_key")
            result[key] = item
        return result

    return json.loads(value, object_pairs_hook=pairs)


@dataclass(frozen=True)
class ReferencePackage:
    manifest: CorpusManifest
    texts: dict[str, str]
    concepts: tuple[BiomedicalConcept, ...]
    relationships: tuple[BiomedicalRelationship, ...]
    fingerprint: str


def read_file(root: Path, entry: CorpusFile, limit: int) -> bytes:
    relative = Path(entry.path)
    if relative.is_absolute() or ":" in entry.path or "\\" in entry.path:
        raise CorpusError("unsafe_corpus_path")
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise CorpusError("unsafe_or_missing_corpus_file")
    if path.stat().st_size > limit:
        raise CorpusError("corpus_file_too_large")
    data = path.read_bytes()
    if len(data) > limit or checksum(data) != entry.sha256:
        raise CorpusError("corpus_file_checksum_mismatch")
    return data


def _table(root: Path, entry: CorpusFile) -> list[dict[str, Any]]:
    data = read_file(root, entry, 2 * 1024 * 1024).decode("utf-8")
    if Path(entry.path).suffix.lower() == ".json":
        rows = strict_json(data)
    elif Path(entry.path).suffix.lower() == ".csv":
        reader = csv.DictReader(io.StringIO(data))
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise CorpusError("invalid_csv_headers")
        rows = []
        for raw in reader:
            if None in raw or any(value is None for value in raw.values()):
                raise CorpusError("invalid_csv_row")
            row: dict[str, Any] = dict(raw)
            source = {
                key: row.pop(key) for key in ("document_id", "start_offset", "end_offset", "quote")
            }
            source["start_offset"] = int(source["start_offset"])
            source["end_offset"] = int(source["end_offset"])
            row["source"] = source
            if "aliases" in row:
                row["aliases"] = strict_json(row["aliases"] or "[]")
            for optional in ("system", "code", "terminology_version"):
                if optional in row and row[optional] == "":
                    row[optional] = None
            if "causal" in row:
                if row["causal"] != "false":
                    raise CorpusError("causal_reference_relationship_not_allowed")
                row["causal"] = False
            rows.append(row)
    else:
        raise CorpusError("concept_tables_require_csv_or_json")
    if not isinstance(rows, list) or len(rows) > 1000 or any(not isinstance(r, dict) for r in rows):
        raise CorpusError("invalid_or_oversized_reference_table")
    return rows


def verify_span(source: SourceSpan, texts: dict[str, str]) -> None:
    text = texts.get(source.document_id)
    if (
        text is None
        or source.end_offset > len(text)
        or text[source.start_offset : source.end_offset] != source.quote
    ):
        raise CorpusError("reference_source_span_mismatch")


def contains_term(text: str, term: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text, re.IGNORECASE) is not None


def load_package(manifest_path: Path) -> ReferencePackage:
    """Read only local allowlisted package files; never fetch referenced URLs."""
    try:
        if manifest_path.stat().st_size > 128 * 1024:
            raise CorpusError("corpus_manifest_too_large")
        manifest = CorpusManifest.model_validate(
            strict_json(manifest_path.read_text(encoding="utf-8"))
        )
        root = manifest_path.resolve().parent
        texts: dict[str, str] = {}
        for doc in manifest.documents:
            if any(not v.strip() for v in (doc.title, doc.publisher, doc.version, doc.attribution)):
                raise CorpusError("empty_reference_metadata")
            if doc.document_id in texts or doc.synthetic != manifest.synthetic:
                raise CorpusError("duplicate_document_or_synthetic_scope_mismatch")
            if Path(doc.path).suffix.lower() not in {".txt", ".md"}:
                raise CorpusError("reference_documents_require_txt_or_markdown")
            text = read_file(root, doc, 256 * 1024).decode("utf-8")
            if not text.strip() or "\x00" in text or len(text) > 65536:
                raise CorpusError("invalid_reference_text")
            permission = read_file(root, doc.permission, 65536).decode("utf-8")
            if not permission.strip():
                raise CorpusError("empty_reference_permission_evidence")
            validate_reference_permission(doc.license, str(doc.source_url))
            expected_permissions = {
                "LicenseRef-NLM-Health-Topics": "https://medlineplus.gov/about/using/usingcontent/",
                "LicenseRef-NLM-MeSH": (
                    "https://www.nlm.nih.gov/databases/download/terms_and_conditions_mesh.html"
                ),
            }
            if (
                doc.license in expected_permissions
                and str(doc.permission_url) != (expected_permissions[doc.license])
            ):
                raise CorpusError("nlm_permission_scope_mismatch")
            if doc.license == "LicenseRef-NLM-Public-Domain" and (
                urlsplit(str(doc.source_url)).hostname != "medlineplus.gov"
                or not urlsplit(str(doc.source_url)).path.startswith("/lab-tests/")
                or str(doc.permission_url) != "https://medlineplus.gov/about/using/usingcontent/"
            ):
                raise CorpusError("nlm_permission_scope_mismatch")
            texts[doc.document_id] = text
        concepts = tuple(
            BiomedicalConcept.model_validate(r) for r in _table(root, manifest.concepts)
        )
        relations = tuple(
            BiomedicalRelationship.model_validate(r) for r in _table(root, manifest.relationships)
        )
        by_id = {c.concept_id: c for c in concepts}
        if len(by_id) != len(concepts) or not concepts:
            raise CorpusError("duplicate_or_empty_concepts")
        if len({r.relationship_id for r in relations}) != len(relations):
            raise CorpusError("duplicate_reference_relationships")
        for concept in concepts:
            verify_span(concept.source, texts)
            if not all(
                contains_term(concept.source.quote, a) for a in [concept.label, *concept.aliases]
            ):
                raise CorpusError("concept_missing_from_source_span")
            if concept.code and not contains_term(concept.source.quote, concept.code):
                raise CorpusError("terminology_code_missing_from_source_span")
        for relation in relations:
            verify_span(relation.source, texts)
            if relation.source_id == relation.target_id:
                raise CorpusError("self_reference_relationship")
            for endpoint in (relation.source_id, relation.target_id):
                if endpoint not in by_id or not any(
                    contains_term(relation.source.quote, a)
                    for a in [by_id[endpoint].label, *by_id[endpoint].aliases]
                ):
                    raise CorpusError("relationship_endpoint_not_supported")
        return ReferencePackage(
            manifest,
            texts,
            concepts,
            relations,
            checksum(canonical(manifest.model_dump(mode="json"))),
        )
    except CorpusError:
        raise
    except (OSError, UnicodeError, ValueError, KeyError, TypeError, ValidationError) as exc:
        raise CorpusError("invalid_reference_package") from exc
