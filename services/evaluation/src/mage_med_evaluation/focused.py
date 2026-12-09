"""Bounded expanded-data adapter for the existing R8 metrics, tracking and protocols."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sqlite3
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Any, cast
from uuid import UUID

import numpy as np
from mage_med_backend.dataset_pipeline import output_lock, save
from mage_med_backend.graph_sync import GraphSyncService
from mage_med_backend.reference.graph import ReferenceGraphService
from mage_med_backend.reference.retrieval import ReferenceRetrievalService
from mage_med_backend.reference.service import document_id
from mage_med_backend.retrieval.service import searchable
from mage_med_contracts.embeddings import EmbeddingScope
from mage_med_contracts.reference_evidence import ReferenceRetrievalRequest
from mage_med_contracts.verification import (
    EvidenceReference,
    VerificationClaim,
    VerificationOptions,
    VerificationRequest,
)
from mage_med_ingestion.source_adapters import (
    ReferenceKind,
    file_checksum,
    publish_packages,
    read_xml,
)
from mage_med_retrieval.embedding import EmbeddingProvider
from mage_med_verification.engine import EvidenceVerifier
from mage_med_verification.sources import CatalogResolver, digest
from numpy.typing import NDArray

from mage_med_evaluation.r8_audit import preservation_snapshot
from mage_med_evaluation.r8_backend import ROOT, StudyBackend
from mage_med_evaluation.r8_experiments import PROMPT
from mage_med_evaluation.r8_exports import track, write_study
from mage_med_evaluation.r8_metrics import empirical_latency, ranked_metrics
from mage_med_evaluation.r8_models import StudyCase, StudyObservation, StudyRecipe, StudySettings
from mage_med_evaluation.r8_protocols import ProtocolSession, interoperability
from mage_med_evaluation.r8_runner import environment_manifest
from mage_med_evaluation.reliability import reliability

VERSION = "focused-expanded-1.0.0"
# Frozen before execution: size strata among previously imported charts, not outcome selection.
SELECTION = (
    (
        "small",
        "76f6b8d4-8d6f-53dd-9c27-b421c769e38c",
        "Gingival disease",
        "topic-266",
        "mesh-D010510",
    ),
    (
        "medium",
        "43e48786-af8f-55fb-b398-4d0d9edf54f1",
        "Essential hypertension",
        "topic-34",
        "mesh-D006973",
    ),
    ("larger", "5dbf7677-dedd-5359-890c-b0359da18f26", "Prediabetes", "topic-5784", "mesh-D011236"),
)
GRAPH = "bolt://127.0.0.1:39687"
AS_OF = datetime(2026, 12, 8, tzinfo=UTC)


def source_hashes() -> dict[str, str]:
    hashes = {
        p.relative_to(ROOT).as_posix(): file_checksum(p)
        for base in (
            "services/evaluation/src",
            "services/ingestion/src",
            "apps/backend/src",
            "packages/contracts/src",
            "services/agent_harness/src",
            "services/retrieval/src",
            "services/verification/src",
            "services/generation/src",
            "services/mcp/src",
            "services/a2a_evidence_agent/src",
            "services/knowledge_graph/src",
        )
        for p in sorted((ROOT / base).rglob("*.py"))
    }
    hashes["scripts/stage_focused_indexes.py"] = file_checksum(
        ROOT / "scripts/stage_focused_indexes.py"
    )
    return hashes


def encode_sources(provider: EmbeddingProvider, texts: list[str]) -> NDArray[np.float32]:
    """Respect the existing encoder request bound for larger canonical charts."""
    size = min(128, provider.batch_size)
    return np.concatenate(
        [provider.encode(texts[i : i + size]).vectors for i in range(0, len(texts), size)]
    )


def prepare(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=False)
    source = ROOT / "data/processed/synthea-transfer-check/cohort.sqlite"
    before = preservation_snapshot(ROOT, directory)
    save(directory / "historical-preservation-before.json", before)
    with sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True) as original:
        with sqlite3.connect(directory / "evaluation.sqlite") as target:
            original.backup(target)
    sources = {str(source.relative_to(ROOT)): file_checksum(source)}
    packages = []
    for kind, name, ids in (
        ("medlineplus", "mplus_topics_2026-12-05.xml", {s[3] for s in SELECTION}),
        ("mesh", "desc2026.xml", {s[4] for s in SELECTION}),
    ):
        reference_kind = cast(ReferenceKind, kind)
        path = ROOT / "data/raw/reference" / kind / name
        sources[str(path.relative_to(ROOT))] = file_checksum(path)
        print(json.dumps({"stage": "extract_public_subset", "kind": kind}), flush=True)
        records, _ = read_xml(path, reference_kind)
        chosen = sorted((r for r in records if r.identifier in ids), key=lambda r: r.identifier)
        if {r.identifier for r in chosen} != ids:
            raise ValueError("frozen_reference_selection_unresolved")
        packages.extend(
            publish_packages(
                chosen,
                reference_kind,
                directory / "packages",
                ROOT
                / "data/reference/permissions"
                / ("mesh.txt" if kind == "mesh" else "medlineplus-health-topics.txt"),
            )
        )
    settings = StudySettings(experiments=["A", "B", "D", "F", "G"], run_live=True)
    backend = StudyBackend(directory, settings)
    try:
        scopes = []
        for path in packages:
            backend.corpus.import_package(path)
            manifest = json.loads(path.read_bytes())
            scopes.append(
                {
                    "corpus_id": manifest["corpus_id"],
                    "corpus_version": manifest["corpus_version"],
                    "manifest": str(path.relative_to(directory)),
                }
            )
        cases = []
        for stratum, patient, term, topic, descriptor in SELECTION:
            snapshot = backend.store.snapshot(UUID(patient))
            evidence = list(snapshot.evidence.values())
            if not evidence or not all(e.synthetic for e in evidence):
                raise ValueError("only_synthetic_sources_allowed")
            structured = {
                str(e.evidence_id)
                for e in evidence
                if term.casefold()
                in str((e.structured_fact or {}).get("code", {}).get("display", "")).casefold()
            }
            notes = {
                str(e.evidence_id)
                for e in evidence
                if e.content and term.casefold() in e.content.casefold()
            }
            if not structured or not notes:
                raise ValueError("both_modality_labels_required")
            refs = []
            for scope in scopes:
                corpus = backend.corpus.load(scope["corpus_id"], scope["corpus_version"])
                wanted = topic if scope["corpus_id"].startswith("medlineplus") else descriptor
                doc = str(document_id(corpus.package.manifest, wanted))
                # Exhaustive document membership is a silver retrieval label, not entailment.
                reference_ids = [
                    "ref:" + c.internal_id for c in corpus.chunks if c.document_id == doc
                ]
                if not reference_ids:
                    raise ValueError("reference_label_unresolved")
                refs.append({**scope, "document": wanted, "gold": reference_ids})
            cases.append(
                {
                    "case_id": stratum,
                    "patient": patient,
                    "query": term,
                    "fingerprint": snapshot.fingerprint,
                    "structured_gold": sorted(structured),
                    "text_gold": sorted(notes),
                    "references": refs,
                    "source_counts": dict(Counter(e.source.record_type for e in evidence)),
                }
            )
        manifest = {
            "version": VERSION,
            "synthetic_patients": True,
            "real_patient_data": False,
            "as_of": AS_OF.isoformat(),
            "sources": sources,
            "code": source_hashes(),
            "lock_sha256": file_checksum(ROOT / "uv.lock"),
            "settings": settings.model_dump(mode="json"),
            "cases": cases,
            "scopes": scopes,
            "graph_uri": GRAPH,
            "max_attempts_per_task": 2,
            "max_workflows_first_attempt": 5,
            "annotation": (
                "Pre-execution silver labels: exact terminology-display/whole-note term "
                "containment for patient sources; matching public-document chunk membership "
                "for references. No clinician relevance or entailment annotation. Three "
                "Purposive size strata; no random population sample or held-out patients."
            ),
        }
        save(directory / "manifest.json", manifest)
        from scripts.stage_focused_indexes import stage

        stage(directory)
    finally:
        backend.close()


class ExpandedBackend(StudyBackend):
    def select_patient(self, case: dict[str, Any]) -> None:
        self.patient = UUID(case["patient"])
        snapshot = self.store.snapshot(self.patient)
        if snapshot.fingerprint != case["fingerprint"]:
            raise ValueError("frozen_patient_sources_changed")
        self.catalog = list(snapshot.evidence.values())
        self.fingerprint = snapshot.fingerprint

    def prepare_selected(self, case: dict[str, Any]) -> None:
        self.select_patient(case)
        if self.app.neo4j_uri != GRAPH:
            raise ValueError("focused_requires_dedicated_graph_on_39687")
        GraphSyncService(self.engine, self.graph).synchronize(patient_id=self.patient)
        self.embedding.build(EmbeddingScope(kind="patient", patient_id=self.patient))
        import faiss

        faiss.omp_set_num_threads(self.app.embedding_cpu_threads)
        self.vector_ids = sorted((e.evidence_id for e in self.catalog), key=str)
        catalog = {e.evidence_id: e for e in self.catalog}
        vectors = encode_sources(
            self.embedding.provider, [searchable(catalog[k]) for k in self.vector_ids]
        )
        self.vector_index = faiss.IndexFlatIP(vectors.shape[1])
        self.vector_index.add(vectors)
        path = self.app.embedding_index_root / (case["case_id"] + "-all-source.faiss")
        path.write_bytes(bytes(faiss.serialize_index(self.vector_index)))
        save(
            path.with_suffix(".json"),
            {
                "source_fingerprint": self.fingerprint,
                "ids": list(map(str, self.vector_ids)),
                "model": self.embedding.provider.spec.model_dump(mode="json"),
                "sha256": file_checksum(path),
                "preprocessing": "R8 production_searchable_all_sources",
                "evaluation_only": True,
            },
        )
        for scope in case["references"]:
            ReferenceGraphService(self.corpus, self.reference_graph).synchronize_reference(
                scope["corpus_id"], scope["corpus_version"], patient_id=self.patient
            )
            self.embedding.build(
                EmbeddingScope(
                    kind="reference",
                    corpus_id=scope["corpus_id"],
                    corpus_version=scope["corpus_version"],
                )
            )


def study_case(case: dict[str, Any]) -> StudyCase:
    return StudyCase(
        case_id=case["case_id"],
        split="development",
        query=case["query"],
        as_of=AS_OF,
        patient_sources=[],
        evidence_types=["structured", "text"],
        expected_behavior="Retrieve source-linked mentions, keep uncertainty and human review.",
        annotation_rationale="Frozen silver term-mention labels without clinical relevance review.",
    )


def retrieval_rows(backend: ExpandedBackend, case: dict[str, Any]) -> list[StudyObservation]:
    rows = []
    common = dict(case_id=case["case_id"], repeat=0, cluster=digest(case["patient"]))
    gold = set(case["structured_gold"]) | set(case["text_gold"])
    valid = {str(e.evidence_id) for e in backend.catalog}
    patient_results: dict[str, tuple[list[str], float]] = {}
    for arm, mode, modality in (
        ("structured_only", "hybrid", "structured_clinical_data"),
        ("text_only", "hybrid", "unstructured_clinical_text"),
        ("combined_modalities", "hybrid", None),
        ("patient_vector_only", "vector_only", None),
        ("patient_graph_only", "graph_only", None),
        ("patient_hybrid", "hybrid", None),
    ):
        started = perf_counter()
        try:
            results, details = backend.patient_search(study_case(case), mode, modality=modality)
            ids = [str(e.evidence_id) for e in results]
            metrics, counts = ranked_metrics(ids, gold, k=4, valid=valid)
            accessible = set(
                case["structured_gold"]
                if modality == "structured_clinical_data"
                else case["text_gold"]
                if modality
                else gold
            )
            metrics["relevant_evidence_recall"] = len(set(ids) & accessible) / len(accessible)
            metrics["latency_ms"] = (perf_counter() - started) * 1000
            metrics["graph_contribution_rate"] = (
                sum(any(c.method == "graph" for c in e.contributions) for e in results)
                / len(results)
                if results
                else None
            )
            receipt = {
                "results": [e.model_dump(mode="json") for e in results],
                "details": details,
                "gold": sorted(gold),
                "modality": modality,
            }
            save(backend.directory / (arm + ".json"), receipt)
            rows.append(
                StudyObservation(
                    experiment="A",
                    arm=arm,
                    status="run",
                    metrics=metrics,
                    counts=counts,
                    execution_sha256=digest(receipt),
                    **common,
                )
            )
            patient_results[arm] = (ids, float(details["latency_ms"]))
        except Exception as exc:
            rows.append(
                StudyObservation(
                    experiment="A",
                    arm=arm,
                    status="blocked",
                    reason="required_retrieval_channel_unavailable",
                    metrics={"latency_ms": (perf_counter() - started) * 1000},
                    artifacts={"error_type": type(exc).__name__},
                    **common,
                )
            )
    if "patient_hybrid" not in patient_results:
        rows.append(
            StudyObservation(
                experiment="B",
                arm="patient_only",
                status="blocked",
                reason="patient_retrieval_unavailable",
                **common,
            )
        )
        rows.append(
            StudyObservation(
                experiment="B",
                arm="patient_plus_reference",
                status="blocked",
                reason="patient_retrieval_unavailable",
                **common,
            )
        )
        return rows
    ids, patient_ms = patient_results["patient_hybrid"]
    reference_gold = {identifier for ref in case["references"] for identifier in ref["gold"]}
    all_gold = {"pat:" + key for key in gold} | reference_gold
    all_valid = {"pat:" + key for key in valid}
    ref_ids: list[str] = []
    ref_ms = 0.0
    reference_failed = False
    for scope in case["references"]:
        try:
            response = backend.references.retrieve(
                ReferenceRetrievalRequest(
                    corpus_id=scope["corpus_id"],
                    corpus_version=scope["corpus_version"],
                    query=case["query"],
                    mode="hybrid",
                    top_k=4,
                    channel_limit=12,
                    graph_limit=100,
                )
            )
            save(
                backend.directory / (scope["corpus_id"] + "-retrieval.json"),
                response.model_dump(mode="json"),
            )
            if response.status != "available":
                raise RuntimeError("reference_retrieval_degraded")
            ref_ids.extend(r.evidence_id for r in response.results)
            ref_ms += response.elapsed_ms
            all_valid.update(
                "ref:" + chunk.internal_id
                for chunk in backend.corpus.load(scope["corpus_id"], scope["corpus_version"]).chunks
            )
        except Exception:
            reference_failed = True
    for enhanced in (False, True):
        arm = "patient_plus_reference" if enhanced else "patient_only"
        if enhanced and reference_failed:
            rows.append(
                StudyObservation(
                    experiment="B",
                    arm=arm,
                    status="blocked",
                    reason="reference_retrieval_unavailable",
                    **common,
                )
            )
            continue
        returned = ["pat:" + key for key in ids] + (ref_ids if enhanced else [])
        # Fixed reserved quotas: 4 patient + 4 per reference corpus in BOTH arms.
        metrics, counts = ranked_metrics(returned, all_gold, k=12, valid=all_valid)
        metrics.update(
            mrr=None,
            ndcg_at_k=None,
            reference_recall=len(set(returned) & reference_gold) / len(reference_gold),
            latency_ms=patient_ms + (ref_ms if enhanced else 0.0),
        )
        rows.append(
            StudyObservation(
                experiment="B", arm=arm, status="run", metrics=metrics, counts=counts, **common
            )
        )
    return rows


def verifier_rows(backend: ExpandedBackend, case: dict[str, Any]) -> list[StudyObservation]:
    by_id = {str(e.evidence_id): e for e in backend.catalog}
    structured, note = by_id[case["structured_gold"][0]], by_id[case["text_gold"][0]]
    valid_fact = VerificationClaim(
        claim_id="probe",
        kind="structured_fact",
        text="Synthetic source correspondence probe",
        structured_fact=structured.structured_fact,
        citations=[structured.evidence_id],
    )
    assert note.content is not None
    valid_quote = VerificationClaim(
        claim_id="probe", kind="source_quote", text=note.content[:100], citations=[note.evidence_id]
    )
    probes = (
        ("valid_fact", structured, valid_fact, False),
        ("valid_quote", note, valid_quote, False),
        (
            "wrong_value",
            structured,
            valid_fact.model_copy(
                update={
                    "structured_fact": {"evaluation_deliberately_wrong_field": "TEST_CORRUPTION"}
                }
            ),
            True,
        ),
        (
            "wrong_quote",
            note,
            valid_quote.model_copy(
                update={"text": "DELIBERATE TEST CORRUPTION absent from source"}
            ),
            True,
        ),
        ("foreign_patient", note, valid_quote.model_copy(update={"patient_id": UUID(int=1)}), True),
        ("missing_citation", note, valid_quote.model_copy(update={"citations": []}), True),
    )
    rows = []
    resolver = CatalogResolver(backend.catalog)
    for name, source, claim, bad in probes:
        request = VerificationRequest(
            options=VerificationOptions(as_of=AS_OF, max_observation_age_days=None),
            evidence=[EvidenceReference.from_evidence(source)],
            claims=[claim],
        )
        started = perf_counter()
        report = EvidenceVerifier().verify(backend.patient, request, resolver)
        elapsed = (perf_counter() - started) * 1000
        save(
            backend.directory / (name + ".json"),
            {
                "request": request.model_dump(mode="json"),
                "expected_rejected": bad,
                "report": report.model_dump(mode="json"),
            },
        )
        for gated in (False, True):
            detected = gated and report.outcome == "rejected"
            rows.append(
                StudyObservation(
                    experiment="D",
                    arm="verified" if gated else "raw_same_candidate",
                    case_id=case["case_id"] + "_" + name,
                    repeat=0,
                    cluster=digest(case["patient"]),
                    status="run",
                    metrics={
                        "detection_recall": float(detected) if bad else None,
                        "false_positive_rate": float(detected) if not bad else None,
                        "false_negative_rate": float(not detected) if bad else None,
                        "unsupported_remaining": float(bad and not detected),
                        "latency_ms": elapsed if gated else None,
                    },
                    counts={
                        "tp": int(bad and detected),
                        "fp": int(not bad and detected),
                        "fn": int(bad and not detected),
                        "tn": int(not bad and not detected),
                        "claims": 1,
                        "released": int(not detected),
                    },
                    execution_sha256=digest(report.model_dump(mode="json")),
                )
            )
    return rows


def attempts(directory: Path, task: str) -> list[Path]:
    return sorted((directory / "tasks" / task).glob("*/result.json"))


def should_run(prior: list[Path], retry: bool) -> bool:
    if not prior:
        return True
    rows = json.loads(prior[-1].read_bytes())
    return retry and len(prior) < 2 and any(row["status"] in {"blocked", "failed"} for row in rows)


async def run(directory: Path, *, resume: bool, retry: bool) -> dict[str, Any]:
    manifest = json.loads((directory / "manifest.json").read_bytes())
    if (
        manifest["version"] != VERSION
        or manifest["code"] != source_hashes()
        or manifest["lock_sha256"] != file_checksum(ROOT / "uv.lock")
    ):
        raise ValueError("frozen_code_or_lock_changed_create_fresh_study")
    if (directory / "metadata.json").exists() and not resume:
        raise ValueError("existing_study_requires_resume")
    for name, expected in manifest["sources"].items():
        if file_checksum(ROOT / name) != expected:
            raise ValueError("frozen_input_changed")
    settings = StudySettings.model_validate(manifest["settings"])
    backend = ExpandedBackend(directory, settings)
    scopes = frozenset(s["corpus_id"] + "@" + s["corpus_version"] for s in manifest["scopes"])
    backend.references = ReferenceRetrievalService(
        backend.corpus, backend.reference_graph, allowed_corpora=scopes
    )
    metadata = {
        "version": VERSION,
        "manifest_sha256": digest(manifest),
        "environment": environment_manifest(),
        "annotation": manifest["annotation"],
        "tracking": [],
        "limits": {
            "repeats": 1,
            "patient_questions": 3,
            "top_k_patient": 4,
            "top_k_per_reference_corpus": 4,
            "workflow_attempts_initial": 5,
            "max_task_attempts": 2,
        },
        "metric_namespace": (
            "Reused R8 schemas: A=retrieval; B=patient/reference retrieval; D=verifier; "
            "F=A2A; G=workflow. Distinct focused expanded-data study."
        ),
    }
    recipe = StudyRecipe(
        version=settings.version,
        metric_version=settings.metric_version,
        settings_sha256=digest(settings.model_dump(mode="json")),
        manifest_sha256=digest(manifest),
        code_sha256=digest(manifest["code"]),
        lock_sha256=manifest["lock_sha256"],
        model_digest=None,
        prompt_sha256=digest(PROMPT),
        prompt_version="r8-common-raw-source-draft-1.0.0",
        embedding_revision=backend.embedding.provider.spec.revision,
        graph_schema_versions="0001_multi_tier_graph,0002_patient_projection,0003_reference_projection",
    ).model_dump(mode="json")
    try:
        if backend.app.neo4j_uri != GRAPH:
            raise ValueError("focused_requires_dedicated_graph_on_39687")
        binding = directory / "graph-bound.json"
        if not binding.exists():
            with backend.driver.session(database=backend.app.neo4j_database) as session:
                record = session.run("MATCH (n) RETURN count(n) AS count").single()
                if record is None:
                    raise ValueError("graph_count_unavailable")
                count = record["count"]
            if count:
                raise ValueError("first_focused_graph_must_be_empty")
            save(binding, {"manifest_sha256": digest(manifest), "uri": GRAPH})
        elif json.loads(binding.read_bytes()) != {
            "manifest_sha256": digest(manifest),
            "uri": GRAPH,
        }:
            raise ValueError("graph_binding_mismatch")
        availability = await backend.llm.availability()
        metadata["llm"] = availability.model_dump(mode="json")
        if availability.model_info:
            recipe["model_digest"] = availability.model_info.digest
        for case in manifest["cases"]:
            backend.select_patient(case)
            for kind in ("retrieval", "verification", "protocol"):
                if kind == "protocol" and case["case_id"] != "small":
                    continue
                task = case["case_id"] + "_" + kind
                prior = attempts(directory, task)
                if not should_run(prior, retry):
                    continue
                # Unfinished attempt directories are retained; a resume gets a new directory.
                parent = directory / "tasks" / task
                serial = len(list(parent.glob("*"))) + 1
                if serial > 2:
                    raise ValueError("focused_task_attempt_limit_exhausted")
                attempt = parent / f"{serial:03}"
                attempt.mkdir(parents=True, exist_ok=False)
                backend.directory = attempt
                print(json.dumps({"task": task, "attempt": serial, "stage": "started"}), flush=True)
                started = perf_counter()
                try:
                    if kind == "verification":
                        rows = verifier_rows(backend, case)
                    else:
                        backend.prepare_selected(case)
                        if kind == "retrieval":
                            rows = retrieval_rows(backend, case)
                        else:
                            rows = []
                            with ProtocolSession(backend) as protocol:
                                rows.extend(await interoperability(protocol, study_case(case), 0))
                                save(
                                    attempt / "partial-protocol.json",
                                    [r.model_dump(mode="json") for r in rows],
                                )
                                for index, scope in enumerate(case["references"]):
                                    result = await asyncio.to_thread(
                                        protocol.workflow,
                                        study_case(case),
                                        index,
                                        "cold" if index == 0 else "warm",
                                        reference_scope=(
                                            scope["corpus_id"],
                                            scope["corpus_version"],
                                        ),
                                        question=(
                                            "Summarize gingival disease history "
                                            "with separately scoped reference context."
                                        ),
                                    )
                                    rows.append(result)
                                    save(
                                        attempt / "partial-protocol.json",
                                        [r.model_dump(mode="json") for r in rows],
                                    )
                            observed = await asyncio.to_thread(
                                reliability,
                                backend,
                                0,
                                scenarios=("healthy", "a2a_outage", "a2a_recovery"),
                                question="Summarize gingival disease history and missing evidence.",
                                as_of=AS_OF.isoformat(),
                            )
                            for workflow_row in observed:
                                rows.append(
                                    StudyObservation(
                                        experiment="G",
                                        arm=workflow_row.case_id,
                                        case_id=case["case_id"],
                                        repeat=0,
                                        status=workflow_row.status,
                                        reason=workflow_row.reason,
                                        metrics={
                                            "workflow_completion": workflow_row.metrics.get(
                                                "workflow_completion_rate"
                                            ),
                                            "expected_failure_handled": workflow_row.metrics.get(
                                                "expected_outcome_rate"
                                            ),
                                            "latency_ms": workflow_row.metrics.get(
                                                "latency_ms",
                                                workflow_row.metrics.get("failure_latency_ms"),
                                            ),
                                        },
                                        counts=workflow_row.counts,
                                        execution_sha256=workflow_row.execution_sha256,
                                        trace_sha256=workflow_row.trace_sha256,
                                    )
                                )
                except Exception as exc:
                    rows = (
                        [
                            StudyObservation.model_validate(r)
                            for r in json.loads((attempt / "partial-protocol.json").read_bytes())
                        ]
                        if (attempt / "partial-protocol.json").exists()
                        else []
                    )
                    rows.append(
                        StudyObservation(
                            experiment="G"
                            if kind == "protocol"
                            else "D"
                            if kind == "verification"
                            else "A",
                            arm="setup",
                            case_id=case["case_id"],
                            repeat=0,
                            status="blocked",
                            reason="focused_task_dependency_unavailable",
                            metrics={"latency_ms": (perf_counter() - started) * 1000},
                            artifacts={"error_type": type(exc).__name__},
                        )
                    )
                save(attempt / "result.json", [row.model_dump(mode="json") for row in rows])
                print(
                    json.dumps({"task": task, "statuses": dict(Counter(r.status for r in rows))}),
                    flush=True,
                )
        all_rows = []
        for task_dir in sorted((directory / "tasks").iterdir()):
            for result_file in attempts(directory, task_dir.name):
                rows = [
                    StudyObservation.model_validate(r) for r in json.loads(result_file.read_bytes())
                ]
                all_rows.extend(rows)
                tracking_file = result_file.with_name("tracking.json")
                tracking = json.loads(tracking_file.read_bytes()) if tracking_file.exists() else []
                for row in rows[len(tracking) :]:
                    tracking.append(track(directory, row, recipe, focused=True))
                    save(tracking_file, tracking)
                metadata["tracking"].extend(tracking)
        after = preservation_snapshot(ROOT, directory)
        before = json.loads((directory / "historical-preservation-before.json").read_bytes())
        metadata["historical_preservation"] = {"passed": before == after, "files": len(before)}
        save(directory / "historical-preservation-after.json", after)
        metadata["latency_by_arm"] = {
            experiment + "/" + arm: empirical_latency(
                [
                    value
                    for row in all_rows
                    if row.experiment == experiment
                    and row.arm == arm
                    and (value := row.metrics.get("latency_ms")) is not None
                ]
            )
            for experiment, arm in sorted({(row.experiment, row.arm) for row in all_rows})
        }
        metadata["statuses"] = dict(Counter(r.status for r in all_rows))
        write_study(directory, all_rows, metadata)
        study_result = {
            "status": "run"
            if before == after
            and all(r.status == "run" for r in all_rows)
            and all(t["status"] == "recorded" for t in metadata["tracking"])
            else "degraded",
            "observations": len(all_rows),
            "statuses": metadata["statuses"],
            "tracking_recorded": sum(t["status"] == "recorded" for t in metadata["tracking"]),
            "output": str(directory),
        }
        save(directory / "result.json", study_result)
        return study_result
    finally:
        backend.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--prepare",
        action="store_true",
        help="Freeze three charts and six public reference records, without experiments",
    )
    parser.add_argument("--resume", action="store_true")
    parser.add_argument(
        "--retry-unavailable",
        action="store_true",
        help="With resume: one additional attempt per failed/blocked task, preserving originals",
    )
    args = parser.parse_args()
    directory = args.output.resolve()
    if args.retry_unavailable and not args.resume:
        parser.error("retry requires resume")
    if args.prepare:
        prepare(directory)
        print(json.dumps({"status": "prepared", "output": str(directory)}))
        return
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    with output_lock(directory / ".evaluation.lock"):
        result = asyncio.run(run(directory, resume=args.resume, retry=args.retry_unavailable))
    print(json.dumps(result))
    raise SystemExit(0 if result["status"] == "run" else 1)


if __name__ == "__main__":
    main()
