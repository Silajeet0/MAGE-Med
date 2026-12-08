"""Read-only Synthea inventory and population concept counts; no network or imports."""

from __future__ import annotations

import base64
import csv
import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


@dataclass
class PatientFile:
    path: Path
    sha256: str
    patient_id: str
    features: set[str]
    resource_count: int


@dataclass
class Inventory:
    root: Path
    files: list[dict[str, Any]] = field(default_factory=list)
    patients: list[PatientFile] = field(default_factory=list)
    errors: list[dict[str, str]] = field(default_factory=list)
    resource_counts: Counter[str] = field(default_factory=Counter)
    concepts: dict[str, dict[tuple[str, str], dict[str, Any]]] = field(
        default_factory=lambda: defaultdict(dict)
    )
    note_hashes: set[tuple[str, str]] = field(default_factory=set)
    csv_validation: dict[str, Any] = field(default_factory=dict)
    quality: dict[str, Any] = field(
        default_factory=lambda: {
            "bundle_types": Counter(),
            "references": Counter(),
            "attachments": Counter(),
            "missing_resources": Counter(),
            "duplicate_resource_aliases": 0,
            "duplicate_business_identifiers": 0,
            "standalone_notes": Counter(),
        }
    )

    def population(self) -> dict[str, Any]:
        return {
            "synthetic": True,
            "patient_count": len(self.patients),
            "resource_counts": dict(self.resource_counts),
            "ranking": "distinct patients descending; resource occurrences break ties",
            "laboratory_filter": "Observation.category coding code= laboratory",
            "concepts": {
                kind: sorted(
                    (
                        {
                            **{k: v for k, v in value.items() if k != "patients"},
                            "patient_count": len(value["patients"]),
                            "patient_fraction": len(value["patients"]) / len(self.patients),
                        }
                        for value in values.values()
                    ),
                    key=lambda item: (
                        -item["patient_count"],
                        -item["occurrences"],
                        item["system"],
                        item["code"],
                    ),
                )
                for kind, values in self.concepts.items()
            },
            "csv_validation": self.csv_validation,
            "quality": self.quality,
            "errors": self.errors,
        }


def _resources(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, dict) or payload.get("resourceType") != "Bundle":
        raise ValueError("expected_fhir_bundle")
    entries = payload.get("entry", [])
    if not isinstance(entries, list):
        raise ValueError("invalid_bundle_entries")
    if any(not isinstance(e, dict) or not isinstance(e.get("resource"), dict) for e in entries):
        raise ValueError("invalid_bundle_entry_resource")
    return [
        e["resource"]
        for e in entries
        if isinstance(e, dict) and isinstance(e.get("resource"), dict)
    ]


def _concepts(inventory: Inventory, resources: list[dict[str, Any]], patient_id: str) -> None:
    aliases: dict[str, dict[str, Any]] = {}
    for resource in resources:
        aliases[f"{resource.get('resourceType')}/{resource.get('id')}"] = resource
        aliases[f"urn:uuid:{resource.get('id')}"] = resource
    for resource in resources:
        kind = resource.get("resourceType")
        concept = None
        if kind == "Condition":
            group, concept = "conditions", resource.get("code")
        elif kind == "MedicationRequest":
            group = "medications"
            concept = resource.get("medicationCodeableConcept")
            if concept is None:
                target = aliases.get(
                    resource.get("medicationReference", {}).get("reference", ""), {}
                )
                if target.get("resourceType") == "Medication":
                    concept = target.get("code")
        elif kind == "Observation" and any(
            code.get("code") == "laboratory"
            for category in resource.get("category", [])
            for code in category.get("coding", [])
        ):
            group, concept = "laboratories", resource.get("code")
        else:
            continue
        seen = set()
        for coding in (concept or {}).get("coding", []):
            system, code = coding.get("system"), coding.get("code")
            if not isinstance(system, str) or not isinstance(code, str) or (system, code) in seen:
                continue
            seen.add((system, code))
            value = inventory.concepts[group].setdefault(
                (system, code),
                {
                    "system": system,
                    "code": code,
                    "display": coding.get("display") or (concept or {}).get("text") or code,
                    "occurrences": 0,
                    "patients": set(),
                },
            )
            value["occurrences"] += 1
            value["patients"].add(patient_id)


def scan_dataset(root: Path) -> Inventory:
    """Hash original artifacts, deduplicate patient files, and inspect FHIR before notes."""
    root = root.resolve(strict=True)
    fhir = root / "fhir"
    if not fhir.is_dir():
        raise ValueError("dataset_requires_fhir_directory")
    inventory = Inventory(root)
    seen: dict[str, str] = {}
    business_identifiers: set[tuple[str, str, str]] = set()
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if not path.resolve().is_relative_to(root):
            raise ValueError("dataset_symlink_escapes_root")
        relative = path.relative_to(root).as_posix()
        checksum = file_hash(path)
        row: dict[str, Any] = {"path": relative, "sha256": checksum, "bytes": path.stat().st_size}
        inventory.files.append(row)
        if path.parent != fhir or path.suffix.lower() != ".json":
            row["disposition"] = "validation_or_supplement_only"
            continue
        try:
            payload = json.loads(path.read_bytes())
            resources = _resources(payload)
            row["resource_counts"] = dict(Counter(str(r.get("resourceType")) for r in resources))
            inventory.quality["bundle_types"][str(payload.get("type"))] += 1
            patients = [r for r in resources if r.get("resourceType") == "Patient"]
            if not patients:
                row["disposition"] = "non_patient_bundle_not_imported"
                continue
            if len(patients) != 1 or not isinstance(patients[0].get("id"), str):
                raise ValueError("requires_exactly_one_explicit_patient_id_per_bundle")
            patient = patients[0]
            patient_id = patient["id"]
            if patient_id in seen:
                if seen[patient_id] != checksum:
                    raise ValueError("conflicting_duplicate_patient_bundle")
                row["disposition"] = "duplicate_bundle_not_imported"
                continue
            seen[patient_id] = checksum
            kinds = Counter(str(r.get("resourceType")) for r in resources)
            features = set(kinds)
            features.add("gender:" + str(patient.get("gender", "unknown")))
            birth = str(patient.get("birthDate", ""))[:4]
            features.add("birth_decade:" + (birth[:3] if birth.isdigit() else "unknown"))
            features.add("size:" + str(len(resources) // 1000))
            inventory.patients.append(
                PatientFile(path, checksum, patient_id, features, len(resources))
            )
            inventory.resource_counts.update(kinds)
            _quality(inventory, payload, resources, patient_id, business_identifiers)
            _concepts(inventory, resources, patient_id)
            row["disposition"] = "patient_bundle"
        except (ValueError, KeyError, TypeError, AttributeError):
            row["disposition"] = "invalid_or_conflicting_bundle"
            inventory.errors.append({"path": relative, "code": "invalid_or_conflicting_bundle"})
    csv_path = root / "csv" / "patients.csv"
    if csv_path.is_file():
        with csv_path.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        ids = {row.get("Id") or row.get("ID") or row.get("id") for row in rows}
        ids.discard(None)
        inventory.csv_validation = {
            "status": "matched" if ids == set(seen) and len(rows) == len(ids) else "mismatch",
            "rows": len(rows),
            "unique_patient_ids": len(ids),
            "fhir_only": len(set(seen) - ids),
            "csv_only": len(ids - set(seen)),
            "imported_from_csv": 0,
        }
    else:
        inventory.csv_validation = {"status": "unavailable_optional", "imported_from_csv": 0}
    inventory.csv_validation["supplementary_tables"] = {}
    for name, kind in {
        "encounters": "Encounter",
        "conditions": "Condition",
        "medications": "MedicationRequest",
        "observations": "Observation",
        "allergies": "AllergyIntolerance",
    }.items():
        table = root / "csv" / f"{name}.csv"
        if not table.is_file():
            continue
        count = 0
        missing = 0
        with table.open(encoding="utf-8-sig", newline="") as stream:
            for record in csv.DictReader(stream):
                count += 1
                csv_patient = record.get("PATIENT") or record.get("patient")
                if csv_patient and csv_patient not in seen:
                    missing += 1
        inventory.csv_validation["supplementary_tables"][name] = {
            "csv_rows": count,
            "fhir_resources": inventory.resource_counts[kind],
            "unmatched_patient_rows": missing,
            "imported_from_csv": 0,
            "interpretation": "counts_only; export_granularity_can_differ; FHIR_authoritative",
        }
    if not inventory.patients:
        raise ValueError("no_patient_bundles_found")
    embedded_hashes = {digest for _, digest in inventory.note_hashes}
    for row in inventory.files:
        path = root / row["path"]
        if path.suffix.lower() == ".txt":
            inventory.quality["standalone_notes"]["files"] += 1
            if row["sha256"] in embedded_hashes:
                inventory.quality["standalone_notes"]["exact_embedded_matches"] += 1
            row["disposition"] = "standalone_text_not_imported_no_explicit_identity_mapping"
    return inventory


def _quality(
    inventory: Inventory,
    payload: dict[str, Any],
    resources: list[dict[str, Any]],
    patient_id: str,
    identifiers: set[tuple[str, str, str]],
) -> None:
    aliases: dict[str, dict[str, Any]] = {}
    for entry in payload.get("entry", []):
        resource = entry.get("resource", {})
        keys = {f"{resource.get('resourceType')}/{resource.get('id')}"}
        if entry.get("fullUrl"):
            keys.add(entry["fullUrl"])
        for key in keys:
            if key in aliases:
                inventory.quality["duplicate_resource_aliases"] += 1
            aliases[key] = resource
    for kind in (
        "Encounter",
        "Condition",
        "Observation",
        "MedicationRequest",
        "AllergyIntolerance",
        "DocumentReference",
    ):
        if not any(r.get("resourceType") == kind for r in resources):
            inventory.quality["missing_resources"][kind] += 1

    def references(value: Any) -> None:
        if isinstance(value, dict):
            ref = value.get("reference")
            if isinstance(ref, str):
                state = "resolved_local" if ref in aliases else "unresolved_local_or_external"
                inventory.quality["references"][state] += 1
            for child in value.values():
                references(child)
        elif isinstance(value, list):
            for child in value:
                references(child)

    references(resources)
    for resource in resources:
        for identifier in resource.get("identifier", []):
            identifier_key = (
                resource.get("resourceType", ""),
                identifier.get("system", ""),
                identifier.get("value", ""),
            )
            if identifier_key in identifiers:
                inventory.quality["duplicate_business_identifiers"] += 1
            identifiers.add(identifier_key)
        subject = (
            resource.get("patient")
            if resource.get("resourceType") == "AllergyIntolerance"
            else resource.get("subject")
        )
        if isinstance(subject, dict):
            target = aliases.get(str(subject.get("reference", "")), {})
            if target.get("resourceType") == "Patient":
                inventory.quality["references"]["patient_link_verified"] += 1
                if target.get("id") != patient_id:
                    inventory.quality["references"]["cross_patient_link"] += 1
            else:
                inventory.quality["references"]["patient_link_unresolved"] += 1
        encounter = resource.get("encounter")
        if resource.get("resourceType") == "DocumentReference":
            encounters = resource.get("context", {}).get("encounter", [])
            encounter = encounters[0] if encounters else None
        if isinstance(encounter, dict):
            target = aliases.get(str(encounter.get("reference", "")), {})
            owner = aliases.get(target.get("subject", {}).get("reference"), {})
            state = (
                "encounter_link_verified"
                if target.get("resourceType") == "Encounter" and owner.get("id") == patient_id
                else "encounter_link_unresolved_or_cross_patient"
            )
            inventory.quality["references"][state] += 1
        if resource.get("resourceType") != "DocumentReference":
            continue
        for content in resource.get("content", []):
            attachment = content.get("attachment", {})
            inventory.quality["attachments"][
                "content_type:" + str(attachment.get("contentType"))
            ] += 1
            if attachment.get("data"):
                try:
                    decoded = base64.b64decode(attachment["data"], validate=True)
                    decoded.decode("utf-8")
                    digest = hashlib.sha256(decoded).hexdigest()
                    note_key = (patient_id, digest)
                    if note_key in inventory.note_hashes:
                        inventory.quality["attachments"]["repeated_patient_text"] += 1
                    inventory.note_hashes.add(note_key)
                    inventory.quality["attachments"]["embedded_base64_utf8"] += 1
                except (ValueError, UnicodeDecodeError):
                    inventory.quality["attachments"]["invalid_embedded_text"] += 1
            elif attachment.get("url"):
                inventory.quality["attachments"]["url"] += 1


def representative_patients(patients: list[PatientFile], limit: int | None) -> list[PatientFile]:
    """Deterministic greedy coverage of source resource types, sex, decade and bundle size."""
    remaining = sorted(patients, key=lambda p: p.patient_id)
    if limit is None:
        return remaining
    if limit < 1:
        raise ValueError("patient_limit_must_be_positive")
    selected: list[PatientFile] = []
    covered: set[str] = set()
    while remaining and len(selected) < limit:
        best = max(remaining, key=lambda p: (len(p.features - covered), p.resource_count))
        selected.append(best)
        covered.update(best.features)
        remaining.remove(best)
    return selected


def acquisition_report(population: dict[str, Any], reference_files: list[dict[str, Any]]) -> str:
    lines = [
        "# Biomedical reference acquisition priorities",
        "",
        f"Based on {population['patient_count']} supplied synthetic "
        f"patients, across the entire FHIR cohort.",
        "Ranked by distinct patients with a source-coded concept, then "
        "occurrences. Historical and resolved",
        "records are included; these are cohort frequencies, not active "
        "disease rates or clinical recommendations.",
        "No synonym merging, cross-ontology mapping or "
        "patient-to-guideline inference is performed.",
        "",
        "## Supplied reference artifacts",
        "",
    ]
    lines.extend(
        f"- `{r['path']}` ({r['bytes']} bytes; SHA-256 `{r['sha256']}`)" for r in reference_files
    )
    if not reference_files:
        lines.append("No reference datasets supplied; reference ingestion is not run.")
    lines.extend(
        [
            "",
            "MedlinePlus/MeSH XML are source catalogs, not the application's "
            "licensed reference-package schema.",
            "No reference import, embedding, full-text download or external "
            "patient query is performed by this workflow.",
            "Literature acquisition remains pending when its directory is empty.",
            "",
        ]
    )
    for kind, values in population["concepts"].items():
        lines.extend(
            [
                f"## {kind.title()}: first 20 acquisition candidates",
                "",
                "| Priority | Concept | System / code | Patients | Occurrences |",
                "| --- | --- | --- | ---: | ---: |",
            ]
        )
        for rank, value in enumerate(values[:20], 1):
            label = str(value["display"]).replace("|", "/").replace("\n", " ")
            lines.append(
                f"| {rank} | {label} | {value['system']} / {value['code']} | "
                f"{value['patient_count']} | {value['occurrences']} |"
            )
        lines.append("")
    lines.extend(
        [
            "## Acquisition order and acceptance",
            "",
            "1. Match leading condition and laboratory labels against the "
            "supplied English MedlinePlus topics;",
            "   manually review ambiguous matches. Preserve topic ID, URL, "
            "date, exact summary and checksum.",
            "2. Use the supplied MeSH descriptors for curated terminology "
            "links, retaining descriptor ID/year",
            "   and source span. MeSH is terminology, not clinical guidance or patient evidence.",
            "3. For leading medications, acquire authoritative labeling with "
            "explicit reuse terms and version/date;",
            "   retain RxNorm identifiers without inferring ingredient equivalence.",
            "4. Fill the highest-frequency gaps with explicitly reusable "
            "public guidelines or open-access articles.",
            "   PubMed discovery metadata does not grant full-text "
            "redistribution rights. Literature is optional here.",
            "5. Package a small curated subset using "
            "docs/REFERENCE_CORPUS_INPUTS.md, verify licenses/spans, then",
            "   use existing import-reference-corpus / index-reference-corpus "
            "/ reference-graph-sync commands.",
            "   Full-scale reference ingestion is a separate reviewed step; "
            "no clinical validity is implied.",
            "",
            "Official sources: https://medlineplus.gov/xml.html ; "
            "https://www.nlm.nih.gov/databases/download/mesh.html ;",
            "https://www.nlm.nih.gov/mesh/termsconditions.html . Source "
            "license/version metadata must be verified per artifact.",
        ]
    )
    return "\n".join(lines) + "\n"
