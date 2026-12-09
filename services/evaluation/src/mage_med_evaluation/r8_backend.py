"""Isolated evaluation projections over canonical application readers, never operator writes."""

import hashlib
import json
import os
from pathlib import Path
from time import perf_counter
from typing import Any, cast
from urllib.parse import urlsplit
from uuid import UUID

from mage_med_backend.importing import FhirImportService
from mage_med_backend.reference.graph import ReferenceGraphService
from mage_med_backend.reference.retrieval import ReferenceRetrievalService
from mage_med_backend.reference.service import ReferenceCorpusService
from mage_med_backend.retrieval.service import searchable
from mage_med_contracts.embeddings import EmbeddingScope
from mage_med_contracts.reference_evidence import (
    ReferenceRetrievalRequest,
    ReferenceRetrievalResponse,
)
from mage_med_contracts.retrieval import (
    RetrievalLimits,
    RetrievalMethod,
    RetrievalMode,
    RetrievalRequest,
    RetrievedEvidence,
)
from mage_med_knowledge_graph.reference import ReferenceGraphRepository
from mage_med_retrieval.fusion import RankedHit, fuse, lexical_scores, process_query, ranked
from mage_med_verification.sources import digest

from mage_med_evaluation.backend import ResearchBackend, select_ids
from mage_med_evaluation.r8_models import StudyCase, StudyManifest, StudySettings
from mage_med_evaluation.research_models import Settings

ROOT = Path(__file__).resolve().parents[4]
CORPUS = ROOT / "data/reference/medlineplus-diabetes/1.0.0/manifest.json"
DATA = ROOT / "data/synthetic/research_evaluation/v2"


def load_study(root: Path = ROOT) -> StudyManifest:
    directory = root / "data/synthetic/research_evaluation/v2"
    manifest = StudyManifest.model_validate_json((directory / "manifest.json").read_bytes())
    for name, expected in manifest.files.items():
        path = (directory / name if name == "prior_encounter.json" else root / name).resolve()
        if (
            not path.is_relative_to(root.resolve())
            or hashlib.sha256(path.read_bytes()).hexdigest() != expected
        ):
            raise ValueError("r8_manifest_checksum_or_path_invalid")
    if len({c.case_id for c in manifest.cases}) != len(manifest.cases):
        raise ValueError("duplicate_case_id")
    return manifest


class StudyBackend(ResearchBackend):
    def __init__(self, directory: Path, settings: StudySettings) -> None:
        super().__init__(
            directory,
            Settings(
                seed=settings.seed,
                top_k=settings.top_k,
                llm_output_tokens=min(1024, settings.generation_tokens),
            ),
        )
        self.study = settings
        self.reference_graph = ReferenceGraphRepository(
            self.driver, database=self.app.neo4j_database
        )
        self.graph = self.reference_graph
        self.retrieval.graph = self.graph
        self.corpus = ReferenceCorpusService(self.engine, self.embedding)
        self.references = ReferenceRetrievalService(
            self.corpus,
            self.reference_graph,
            allowed_corpora=frozenset({"medlineplus-diabetes@1.0.0"}),
        )
        self.channels: dict[str, str] = {}
        self.vector_index: Any = None
        self.vector_ids: list[UUID] = []

    def prepare(self) -> None:
        super().prepare()
        FhirImportService(self.engine, max_bytes=1048576).import_bytes(
            (DATA / "prior_encounter.json").read_bytes(),
            original_filename="prior_encounter.json",
            source_locator="synthetic://research_evaluation/v2/prior_encounter.json",
            dataset_id="mage-med-synthetic-core-demo-v1",
            dataset_version="2.0.0",
            synthetic_seed=20261204,
        )
        self.catalog = list(self.store.snapshot(self.patient).evidence.values())
        self.fingerprint = self.store.snapshot(self.patient).fingerprint
        self.corpus.import_package(CORPUS)

    def prepare_live(self) -> dict[str, str]:
        # Explicit disposable graph opt-in is mandatory before any projection write.
        if (
            os.getenv("MAGE_MED_R8_ISOLATED_GRAPH") != "1"
            or urlsplit(self.app.neo4j_uri).port != 27687
        ):
            raise ValueError("r8_requires_explicit_disposable_graph_on_27687")
        self.channels = self.prepare_retrieval()
        try:
            ReferenceGraphService(self.corpus, self.reference_graph).synchronize_reference(
                "medlineplus-diabetes", "1.0.0", patient_id=self.patient
            )
            self.channels["reference_graph"] = "available"
        except Exception:
            self.channels["reference_graph"] = "unavailable"
        try:
            index = self.embedding.build(
                EmbeddingScope(
                    kind="reference", corpus_id="medlineplus-diabetes", corpus_version="1.0.0"
                )
            )
            self.reference_index_sha256 = index.manifest.faiss_sha256
            # Evaluation-only all-source baseline fixes the old patient-note-only
            # candidate restriction. No production index format or reader changes.
            import faiss

            faiss.omp_set_num_threads(self.app.embedding_cpu_threads)
            self.vector_ids = sorted((e.evidence_id for e in self.catalog), key=str)
            catalog = {e.evidence_id: e for e in self.catalog}
            vectors = self.embedding.provider.encode(
                [searchable(catalog[k]) for k in self.vector_ids]
            ).vectors
            self.vector_index = faiss.IndexFlatIP(vectors.shape[1])
            self.vector_index.add(vectors)
            data = bytes(faiss.serialize_index(self.vector_index))
            (self.directory / "all-patient-sources.faiss").write_bytes(data)
            self.all_source_vector_manifest = {
                "schema_version": "r8-all-canonical-sources-1.0.0",
                "synthetic": True,
                "model": self.embedding.provider.spec.model_dump(mode="json"),
                "source_snapshot_sha256": self.fingerprint,
                "ids": [str(k) for k in self.vector_ids],
                "text_sha256": [digest(searchable(catalog[k])) for k in self.vector_ids],
                "faiss_sha256": hashlib.sha256(data).hexdigest(),
                "preprocessing": "production_searchable_text_then_pinned_encoder",
                "index_type": "IndexFlatIP",
                "patient_scope": str(self.patient),
            }
            (self.directory / "all-patient-sources.manifest.json").write_text(
                json.dumps(self.all_source_vector_manifest, indent=2), encoding="utf-8"
            )
            self.channels["all_source_vector"] = "available"
        except Exception:
            self.channels["all_source_vector"] = "unavailable"
        return self.channels

    def patient_search(
        self, case: StudyCase, mode: str, *, temporal: bool = True, modality: str | None = None
    ) -> tuple[list[RetrievedEvidence], dict[str, Any]]:
        started = perf_counter()
        request = RetrievalRequest(
            query=case.query,
            mode=cast(RetrievalMode, mode),
            date_from=case.date_from if temporal else None,
            date_to=case.as_of if temporal else None,
            limits=RetrievalLimits(
                top_k=self.study.top_k,
                structured=self.study.channel_limit,
                keyword=self.study.channel_limit,
                vector=self.study.channel_limit,
                graph=self.study.channel_limit,
                graph_seeds=8,
            ),
        )
        eligible = self.store.snapshot(self.patient).eligible(request)
        if modality not in {None, "structured_clinical_data", "unstructured_clinical_text"}:
            raise ValueError("invalid_evaluation_modality")
        if modality is not None:
            eligible = {key: item for key, item in eligible.items() if item.modality == modality}
        channels: dict[RetrievalMethod, list[RankedHit]] = {}
        graph_response = None
        if mode != "vector_only":
            graph_response = self.retrieval.retrieve(
                self.patient,
                request.model_copy(
                    update={
                        "mode": "graph_only",
                        "limits": request.limits.model_copy(
                            update={"top_k": self.study.channel_limit}
                        ),
                    }
                ),
            )
            if next(m.status for m in graph_response.methods if m.method == "graph") != "available":
                raise RuntimeError("graph_required_unavailable")
            channels["graph"] = [
                RankedHit(e, e.retrieval_score, tuple(e.graph_relationships))
                for e in graph_response.results
                if e.evidence_id in eligible
            ]
        if mode != "graph_only":
            if self.vector_index is None:
                raise RuntimeError("all_source_vector_unavailable")
            scores, indexes = self.vector_index.search(
                self.embedding.provider.encode([case.query]).vectors, len(self.vector_ids)
            )
            hits = [
                RankedHit(eligible[self.vector_ids[int(i)]], float(score))
                for score, i in zip(scores[0], indexes[0], strict=True)
                if i >= 0 and self.vector_ids[int(i)] in eligible
            ]
            channels["vector"] = ranked(hits, self.study.channel_limit)
        if mode == "hybrid":
            _, terms = process_query(case.query)
            texts = {key: searchable(e) for key, e in eligible.items()}
            lex = lexical_scores(texts, terms)
            channels["keyword"] = ranked(
                [RankedHit(eligible[k], v) for k, v in lex.items()], self.study.channel_limit
            )
            channels["structured"] = ranked(
                [
                    RankedHit(eligible[k], v)
                    for k, v in lex.items()
                    if eligible[k].structured_fact is not None
                ],
                self.study.channel_limit,
            )
        results = fuse(channels, request)
        if self.store.snapshot(self.patient).fingerprint != self.fingerprint:
            raise RuntimeError("evaluation_sources_changed")
        return results, {
            "latency_ms": (perf_counter() - started) * 1000,
            "eligible_ids": [str(k) for k in sorted(eligible, key=str)],
            "graph_seed_policy": "production_lexical_seed_no_keyword_result_fallback",
            "active_channels": sorted(channels),
            "graph_paths": sum(len(e.graph_relationships) for e in results),
        }

    def reference_search(self, case: StudyCase, mode: str) -> ReferenceRetrievalResponse:
        response = self.references.retrieve(
            ReferenceRetrievalRequest(
                corpus_id="medlineplus-diabetes",
                corpus_version="1.0.0",
                query=case.query,
                mode=cast(RetrievalMode, mode),
                top_k=self.study.top_k,
                channel_limit=self.study.channel_limit,
                graph_limit=self.study.graph_limit,
            )
        )
        if response.status != "available":
            raise RuntimeError("reference_channel_unavailable")
        return response

    def labels(self, case: StudyCase) -> tuple[set[str], set[str], dict[str, str]]:
        patient = select_ids(self.catalog, case.patient_sources)
        snapshot = self.corpus.load("medlineplus-diabetes", "1.0.0")
        manifest = snapshot.package.manifest
        references: set[str] = set()
        rationales: dict[str, str] = {}
        from mage_med_backend.reference.service import document_id

        for label in case.reference_sources:
            matched_label = False
            text = snapshot.package.texts[label.document]
            low = text.index(label.quote)
            high = low + len(label.quote)
            doc_id = str(document_id(manifest, label.document))
            for chunk in snapshot.chunks:
                if (
                    chunk.document_id == doc_id
                    and chunk.original_start_offset <= low
                    and chunk.original_end_offset >= high
                ):
                    references.add("ref:" + chunk.internal_id)
                    matched_label = True
                    rationales["ref:" + chunk.internal_id] = label.rationale
            if not matched_label:
                raise ValueError("reference_annotation_no_containing_chunk")
        return {"pat:" + key for key in patient}, references, rationales
