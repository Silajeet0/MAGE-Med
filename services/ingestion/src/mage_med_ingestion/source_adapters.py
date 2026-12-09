"""Offline Synthea dependencies and source-extractive NLM XML adapters.

These adapters produce existing FHIR/reference-package inputs, never new graph
semantics. XML entities are forbidden; external DTDs and HTML links are not fetched.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Literal
from xml.etree import ElementTree as ET

from mage_med_contracts.reference import BiomedicalConcept, CorpusManifest, SourceSpan
from pydantic import HttpUrl

from mage_med_ingestion.clinical_text import LocalTextAttachmentResolver
from mage_med_ingestion.reference_corpus import CorpusError, canonical, checksum, load_package
from mage_med_ingestion.validation import parse_fhir_json

ADAPTER_VERSION = "nlm-xml-1.0.0"
ReferenceKind = Literal["medlineplus", "mesh"]


def file_checksum(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def immutable_write(path: Path, data: bytes) -> None:
    """Finish a previously interrupted publication; refuse mutation of existing data."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise CorpusError("immutable_artifact_conflict")
        return
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(data)
    temporary.replace(path)


class SummaryText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style"}:
            self.hidden += 1
        if tag in {"p", "br", "li", "ul", "ol", "div"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"}:
            self.hidden = max(0, self.hidden - 1)
        if tag in {"p", "li", "div"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.parts.append(data)


def plain_summary(value: str) -> str:
    parser = SummaryText()
    parser.feed(value)
    parser.close()
    return "\n".join(line for raw in "".join(parser.parts).splitlines() if (line := raw.strip()))


@dataclass(frozen=True)
class XmlRecord:
    identifier: str
    text: str
    url: str
    concepts: tuple[BiomedicalConcept, ...]
    raw: bytes
    updated_date: str | None


def _concept(
    identifier: str, label: str, aliases: list[str], code: str | None = None
) -> tuple[str, BiomedicalConcept]:
    if not label or len(label) > 256:
        raise CorpusError("invalid_source_label")
    # Only supplied synonyms are candidates. Preserve all omitted XML in record.xml.
    selected: list[str] = []
    for alias in dict.fromkeys(aliases):
        if alias and alias != label and len(alias) <= 256 and len(selected) < 20:
            if len("\n".join([label, code or "", *selected, alias])) < 4000:
                selected.append(alias)
    span = "\n".join([label, *([code] if code else []), *selected])
    concept = BiomedicalConcept(
        concept_id=identifier,
        label=label,
        category="TerminologyCode" if code else "ClinicalConcept",
        aliases=selected,
        system=HttpUrl("http://id.nlm.nih.gov/mesh") if code else None,
        code=code,
        source=SourceSpan(document_id=identifier, start_offset=0, end_offset=len(span), quote=span),
        curator=ADAPTER_VERSION,
    )
    return span, concept


def xml_record(element: ET.Element, kind: ReferenceKind) -> XmlRecord | None:
    raw = ET.tostring(element, encoding="utf-8")
    if kind == "medlineplus":
        if element.get("language") not in {"English", "Spanish"}:
            raise CorpusError("unsupported_health_topic_language")
        # Preserve the current English retrieval contract; exclusions are reported.
        if element.get("language") != "English":
            return None
        source_id = element.get("id", "")
        if not re.fullmatch(r"[0-9]+", source_id):
            raise CorpusError("invalid_topic_id")
        identifier = "topic-" + source_id
        label = element.get("title", "").strip()
        header, concept = _concept(
            identifier, label, [a.text or "" for a in element.findall("also-called")]
        )
        summary = plain_summary(element.findtext("full-summary", ""))
        text = header + ("\n\n" + summary if summary else "")
        concepts = [concept]
        # Assigned descriptors are terminology mentions, not semantic equivalences.
        for heading in element.findall("mesh-heading/descriptor"):
            code = heading.get("id", "")
            if not re.fullmatch(r"D[0-9]+", code):
                raise CorpusError("invalid_mesh_descriptor_id")
            block, descriptor = _concept(identifier + "-" + code, heading.text or "", [], code)
            start = len(text) + 2
            text += "\n\n" + block
            descriptor = descriptor.model_copy(
                update={
                    "source": descriptor.source.model_copy(
                        update={
                            "document_id": identifier,
                            "start_offset": start,
                            "end_offset": len(text),
                        }
                    )
                }
            )
            concepts.append(descriptor)
        return XmlRecord(identifier, text, element.get("url", ""), tuple(concepts), raw, None)
    code = element.findtext("DescriptorUI", "")
    if not re.fullmatch(r"D[0-9]+", code):
        raise CorpusError("invalid_mesh_descriptor_id")
    identifier = "mesh-" + code
    preferred = element.findall("ConceptList/Concept[@PreferredConceptYN='Y']")
    if len(preferred) != 1:
        raise CorpusError("missing_or_ambiguous_preferred_mesh_concept")
    header, concept = _concept(
        identifier,
        element.findtext("DescriptorName/String", ""),
        [t.text or "" for t in preferred[0].findall("TermList/Term/String")],
        code,
    )
    scope = preferred[0].findtext("ScopeNote", "").strip()
    text = header + ("\n\n" + scope if scope else "")
    updated = element.find("LastUpdated")
    updated_date = None
    if updated is not None:
        updated_date = "-".join(updated.findtext(v, "").zfill(2) for v in ("Year", "Month", "Day"))
    return XmlRecord(
        identifier, text, "https://id.nlm.nih.gov/mesh/" + code, (concept,), raw, updated_date
    )


def read_xml(path: Path, kind: ReferenceKind) -> tuple[list[XmlRecord], int]:
    """Validate the entire XML before canonical writes, with bounded parser memory."""
    tail = b""
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            probe = tail + block
            if b"\x00" in probe or re.search(rb"<!\s*ENTITY", probe, re.IGNORECASE):
                raise CorpusError("xml_entities_or_non_utf8_encoding_forbidden")
            tail = block[-32:]
    records = []
    excluded = 0
    root_name = "health-topics" if kind == "medlineplus" else "DescriptorRecordSet"
    target = "health-topic" if kind == "medlineplus" else "DescriptorRecord"
    try:
        iterator = ET.iterparse(path, events=("start", "end"))
        _, root = next(iterator)
        if root.tag != root_name:
            raise CorpusError("unsupported_xml_root")
        if kind == "mesh" and root.get("LanguageCode", "eng") != "eng":
            raise CorpusError("mesh_translations_not_supported")
        for event, element in iterator:
            if event != "end" or element.tag != target:
                continue
            record = xml_record(element, kind)
            if record is None:
                excluded += 1
            else:
                records.append(record)
            root.clear()
    except (ET.ParseError, StopIteration) as exc:
        raise CorpusError("invalid_source_xml") from exc
    if not records:
        raise CorpusError("empty_supported_xml_records")
    return records, excluded


def publish_packages(
    records: list[XmlRecord], kind: ReferenceKind, output: Path, permission: Path
) -> list[Path]:
    """Shard to the existing <=20-document contract; publish immutable versions."""
    paths = []
    permission_bytes = permission.read_bytes()
    for offset in range(0, len(records), 20):
        group = records[offset : offset + 20]
        corpus_id = f"{kind}-xml-{group[0].identifier}"
        version = checksum(
            canonical(
                {
                    "adapter": ADAPTER_VERSION,
                    "records": [checksum(record.raw) for record in group],
                    "permission": checksum(permission_bytes),
                }
            )
        )
        root = output / corpus_id / version
        manifest_path = root / "manifest.json"
        if manifest_path.exists():
            load_package(manifest_path)
            paths.append(manifest_path)
            continue
        immutable_write(root / "permission.txt", permission_bytes)
        documents: list[dict[str, Any]] = []
        concepts: list[dict[str, Any]] = []
        for record in group:
            data = record.text.encode("utf-8")
            immutable_write(root / (record.identifier + ".txt"), data)
            immutable_write(root / (record.identifier + ".xml"), record.raw)
            documents.append(
                {
                    "path": record.identifier + ".txt",
                    "sha256": checksum(data),
                    "document_id": record.identifier,
                    "title": record.concepts[0].label,
                    "publisher": "National Library of Medicine",
                    "source_url": record.url,
                    "publication_date": None,
                    "source_updated_date": record.updated_date,
                    "version": checksum(record.raw),
                    "version_basis": "retrieved_snapshot",
                    "license": "LicenseRef-NLM-Health-Topics"
                    if kind == "medlineplus"
                    else "LicenseRef-NLM-MeSH",
                    "permission": {"path": "permission.txt", "sha256": checksum(permission_bytes)},
                    "permission_url": "https://medlineplus.gov/about/using/usingcontent/"
                    if kind == "medlineplus"
                    else "https://www.nlm.nih.gov/databases/download/terms_and_conditions_mesh.html",
                    "attribution": "Source: MedlinePlus, National Library of Medicine"
                    if kind == "medlineplus"
                    else "MeSH, National Library of Medicine; snapshot may be outdated",
                    "upstream_sha256": checksum(record.raw),
                    "extraction": ADAPTER_VERSION
                    + "; retained XML record: "
                    + record.identifier
                    + ".xml; source fields only",
                    "synthetic": False,
                }
            )
            concepts.extend(c.model_dump(mode="json") for c in record.concepts)
        concept_data = canonical(concepts)
        immutable_write(root / "concepts.json", concept_data)
        immutable_write(root / "relationships.json", b"[]")
        manifest = CorpusManifest.model_validate(
            {
                "corpus_id": corpus_id,
                "corpus_version": version,
                "title": f"NLM {kind} source snapshot",
                "retrieved_at": datetime.now(UTC),
                "curator": ADAPTER_VERSION,
                "synthetic": False,
                "documents": documents,
                "concepts": {"path": "concepts.json", "sha256": checksum(concept_data)},
                "relationships": {"path": "relationships.json", "sha256": checksum(b"[]")},
                "limitations": [
                    "Extracted reference content; no patient findings or guideline claims.",
                    "All concepts and literal patient mentions remain candidates requiring review.",
                    "No inferred biomedical relationships; hierarchy and links retained in XML.",
                    "English only; at most 20 supplied aliases per concept. Full XML retained.",
                    "Versions identify content snapshots; publisher dates are not inferred.",
                    "Missing summary stays absent; metadata is not clinical evidence.",
                ],
            }
        )
        immutable_write(manifest_path, manifest.model_dump_json(indent=2).encode())
        load_package(manifest_path)
        paths.append(manifest_path)
    return paths


def prepare_synthea(
    path: Path, root: Path, output: Path, max_note_bytes: int
) -> tuple[bytes, list[dict[str, str]]]:
    """Bind linked notes to the replay checksum without changing original sources.

    A derived Bundle links immutable local note snapshots. Existing normalizers
    retain the linked origin; the run receipt maps every original relative URL.
    """
    content = path.read_bytes()
    document = parse_fhir_json(content)
    if document.root_resource_type != "Bundle":
        raise CorpusError("synthea_requires_fhir_bundle")
    invalid = [r for r in document.resources if r.supported and not r.structurally_valid]
    if invalid:
        raise CorpusError("invalid_supported_fhir_resource")
    resolver = LocalTextAttachmentResolver(root, max_bytes=max_note_bytes)
    dependencies = []
    for resource in document.resources:
        if resource.resource_type != "DocumentReference":
            continue
        for item in resource.raw.get("content", []):
            attachment = item.get("attachment", {})
            if attachment.get("url") and not attachment.get("data"):
                resolved = resolver(attachment["url"], attachment.get("contentType"))
                source = root / (resolved.source_label or "")
                data = source.read_bytes()
                digest = checksum(data)
                immutable_write(output / "notes" / (digest + ".txt"), data)
                dependencies.append({"path": resolved.source_label or "", "sha256": digest})
                attachment["url"] = "notes/" + digest + ".txt"
    if dependencies:
        content = canonical(document.raw)
    immutable_write(output / (checksum(content) + ".json"), content)
    return content, dependencies


def revision_bundle(content: bytes, generation: int) -> bytes:
    """Distinguish a reversion from a historical checksum replay.

    Canonical resource IDs stay dataset-scoped. This nonclinical Meta extension
    only gives each changed source transition a distinct import artifact.
    """
    if generation == 0:
        return content
    value = json.loads(content)
    value.setdefault("meta", {}).setdefault("extension", []).append(
        {
            "url": "urn:mage-med:source-import-revision",
            "valueInteger": generation,
        }
    )
    return canonical(value)
