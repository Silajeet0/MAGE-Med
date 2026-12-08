"""Offline reference-catalog audit; lexical candidates are not clinical mappings or evidence."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from mage_med_backend.dataset_inventory import file_hash

from scripts.ingest_synthea import ROOT, _output_path, write_json


def words(label: str) -> set[str]:
    label = re.sub(r"\([^)]*\)", "", label.casefold())
    return set(re.findall(r"[a-z0-9]+", label)) - {"of", "the", "and", "with", "in", "a"}


def catalog(path: Path, kind: str) -> list[dict[str, Any]]:
    """Ignore external DTDs and refuse entity declarations before parsing untrusted XML."""
    tail = b""
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            if b"<!ENTITY" in (tail + block).upper():
                raise ValueError("xml_entity_declarations_forbidden")
            tail = block[-16:]
    rows = []
    target = "health-topic" if kind == "medlineplus" else "DescriptorRecord"
    for _, element in ET.iterparse(path, events=("end",)):
        if element.tag != target:
            continue
        if kind == "medlineplus":
            if element.get("language") == "English":
                rows.append(
                    {
                        "id": element.get("id"),
                        "title": element.get("title", ""),
                        "url": element.get("url"),
                        "aliases": [a.text or "" for a in element.findall("also-called")],
                    }
                )
        else:
            rows.append(
                {
                    "id": element.findtext("DescriptorUI"),
                    "title": element.findtext("DescriptorName/String", ""),
                    "aliases": [
                        t.text or ""
                        for t in element.findall("ConceptList/Concept/TermList/Term/String")
                    ],
                }
            )
        element.clear()
    return rows


def candidates(label: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    wanted = words(label)
    matches = []
    for row in rows:
        if "_terms" not in row:
            row["_terms"] = [words(t) for t in [row["title"], *row["aliases"]]]
        best = max(
            (
                len(wanted & term) / len(wanted | term) if wanted | term else 0
                for term in row["_terms"]
            ),
            default=0,
        )
        if best >= 0.5:
            matches.append(
                {k: v for k, v in row.items() if not k.startswith("_") and k != "aliases"}
                | {"lexical_score": best}
            )
    return sorted(matches, key=lambda m: (-m["lexical_score"], m["id"] or ""))[:3]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--population", type=Path, required=True)
    parser.add_argument("--reference-dir", type=Path, default=ROOT / "data/raw/reference")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    output = _output_path(args.output_dir, [args.reference_dir])
    output.mkdir(parents=True, exist_ok=False)
    population = json.loads(args.population.read_bytes())
    tables: dict[str, list[dict[str, Any]]] = {}
    artifacts = []
    for kind in ("medlineplus", "mesh"):
        tables[kind] = []
        for path in sorted((args.reference_dir / kind).glob("*.xml")):
            rows = catalog(path, kind)
            tables[kind].extend(rows)
            artifacts.append(
                {
                    "path": str(path.resolve()),
                    "sha256": file_hash(path),
                    "catalog_records": len(rows),
                    "kind": kind,
                }
            )
    corpus = ROOT / "data/reference/medlineplus-diabetes/1.0.0"
    existing = json.loads((corpus / "concepts.json").read_bytes())
    existing_rows = [
        {"id": c["concept_id"], "title": c["label"], "aliases": c["aliases"]} for c in existing
    ]
    results = []
    for kind, concepts in population["concepts"].items():
        for rank, concept in enumerate(concepts[:20], 1):
            results.append(
                {
                    "category": kind,
                    "priority": rank,
                    **concept,
                    "existing_corpus_candidates": candidates(concept["display"], existing_rows),
                    "medlineplus_candidates": candidates(concept["display"], tables["medlineplus"]),
                    "mesh_candidates": candidates(concept["display"], tables["mesh"]),
                }
            )
    write_json(
        output / "coverage.json",
        {
            "schema_version": "1.0.0",
            "patient_count": population["patient_count"],
            "patient_data_transmitted": False,
            "reference_ingestion": "not_run",
            "method": "label_token_Jaccard_at_least_0.5; no_ontology_or_clinical_equivalence",
            "artifacts": artifacts,
            "priorities": results,
            "literature_files": sum(
                p.is_file() for p in (args.reference_dir / "literature").rglob("*")
            ),
        },
    )
    lines = [
        "# Supplied reference coverage and acquisition priorities",
        "",
        "Offline lexical matches are acquisition candidates requiring manual review.",
        "No new reference source, concept mapping or relationship was ingested.",
        "",
        "| Group/rank | Cohort concept | Patients | Existing corpus | MedlinePlus | MeSH |",
        "| --- | --- | ---: | --- | --- | --- |",
    ]
    for result in results:
        titles = [
            "; ".join(c["title"] for c in result[k]) or "No lexical candidate"
            for k in ("existing_corpus_candidates", "medlineplus_candidates", "mesh_candidates")
        ]
        values = [
            f"{result['category']}/{result['priority']}",
            result["display"],
            str(result["patient_count"]),
            *titles,
        ]
        lines.append("| " + " | ".join(str(v).replace("|", "/") for v in values) + " |")
    lines.extend(
        [
            "",
            "Preserve exact summary/descriptor spans, XML checksum and source IDs when curating.",
            "Raw XML is not an import-ready licensed corpus package. Existing contracts require",
            "TXT/Markdown, permission evidence, versioned metadata and exact curated spans.",
            "The current NLM license identifier is restricted to medical-test pages; health-topic",
            "and MeSH packages need an explicitly scoped license adapter before import.",
            "Literature is absent when its catalog count is zero; no full-text acquisition is run.",
            "No fabricated relationship, cross-terminology equivalence or clinical coverage claim.",
        ]
    )
    (output / "acquisition.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "audited",
                "output": str(output),
                "artifacts": len(artifacts),
                "priorities": len(results),
                "reference_ingestion": "not_run",
            }
        )
    )


if __name__ == "__main__":
    main()
