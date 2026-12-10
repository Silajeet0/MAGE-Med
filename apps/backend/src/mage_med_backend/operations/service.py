"""Bounded local MLflow delivery and persisted projections of the existing ledger."""

import asyncio
import json
import math
import re
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from mage_med_contracts.embeddings import EmbeddingIndexManifest
from mage_med_contracts.harness import WorkflowState
from mage_med_contracts.mcp import INPUT_MODELS, McpToolOutput
from mage_med_contracts.operations import ExecutionSpan, OperationsSummary, WorkflowObservation
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mage_med_backend.auth import require_patient
from mage_med_backend.config import Settings
from mage_med_backend.harness.service import HarnessService
from mage_med_backend.operations.mlflow import local_client, require_local_artifacts
from mage_med_backend.operations.projection import PARAMETERS, PUBLIC_MODELS, digest, project
from mage_med_backend.persistence.models import (
    EmbeddingIndexRecord,
    ImportManifestRecord,
    ReferenceCorpusRecord,
    WorkflowRecord,
    WorkflowRequestRecord,
    WorkflowTrackingRecord,
)

SETTLED = {"AWAITING_REVIEW", "COMPLETED", "FAILED", "CANCELLED"}


class OperationsService:
    def __init__(self, harness: HarnessService, settings: Settings) -> None:
        self.harness, self.engine, self.settings = harness, harness.engine, settings
        self.task: asyncio.Task[None] | None = None
        self.projection_error = False
        self.stopping = False

    def checkpoint(self, session: Session, state: WorkflowState) -> None:
        """Atomically mark delivery with the clinical checkpoint; no MLflow I/O here."""
        row = session.get(WorkflowTrackingRecord, str(state.context.workflow_id))
        if row is None:
            row = WorkflowTrackingRecord(
                workflow_id=str(state.context.workflow_id),
                revision=state.revision,
                exported_revision=-1,
                attempted_revision=-1,
                status="pending" if self.settings.runtime_tracking_enabled else "disabled",
                snapshot_json={},
                runs_json={},
            )
            session.add(row)
        row.revision = state.revision
        if not self.settings.runtime_tracking_enabled:
            row.status = "disabled"
        if self.settings.runtime_tracking_enabled and state.status in SETTLED:
            row.status = "pending"

    async def start(self) -> None:
        self.task = asyncio.create_task(self._worker())

    async def _worker(self) -> None:
        while not self.stopping:
            await asyncio.to_thread(self.flush)
            await asyncio.sleep(0.25)

    async def close(self) -> None:
        self.stopping = True
        if self.task:
            await self.task

    def record_request(
        self, request: Any, response: Any, started: datetime, duration_ms: float
    ) -> None:
        if request.method != "POST" and response.status_code not in {401, 403}:
            return
        if not request.url.path.startswith("/api/v1/"):
            return
        workflow_id = getattr(request.state, "workflow_id", None) or request.path_params.get(
            "workflow_id"
        )
        if response.status_code >= 400:
            workflow_id = None  # An unauthorized guessed path is never linked to another chart.
        stage = request.url.path.rsplit("/", 1)[-1]
        stage = (
            stage
            if stage in {"start", "execute", "review", "cancel"}
            else "create"
            if workflow_id
            else "policy_denial"
            if response.status_code in {401, 403}
            else "api"
        )
        try:
            with Session(self.engine) as session, session.begin():
                if workflow_id and session.get(WorkflowRecord, str(workflow_id)) is None:
                    workflow_id = None
                session.add(
                    WorkflowRequestRecord(
                        request_id=request.state.execution_request_id,
                        workflow_id=str(workflow_id) if workflow_id else None,
                        request_sha256=digest(request.state.request_id),
                        stage=stage,
                        started_at=started,
                        ended_at=datetime.now(UTC),
                        duration_ms=duration_ms,
                        http_status=response.status_code,
                    )
                )
                if workflow_id:
                    row = session.get(WorkflowTrackingRecord, str(workflow_id))
                    if row and self.settings.runtime_tracking_enabled:
                        row.attempted_revision = -1
                        row.status = "pending"
        except Exception:
            self.projection_error = True

    def observation(self, patient_id: UUID, workflow_id: UUID) -> WorkflowObservation:
        require_patient(patient_id, self.engine)
        view = self.harness.store.view(patient_id, workflow_id)
        events = self.harness.store.traces(patient_id, workflow_id)
        params = {
            "workflow_version": view.state.workflow_version,
            "definition_sha256": view.state.definition_sha256,
            "policy_sha256": digest(view.state.policy.model_dump(mode="json")),
            "capabilities_sha256": digest(
                [c.model_dump(mode="json") for c in self.harness.agent_capabilities]
            ),
            "tool_contract_sha256": digest(
                {
                    **{k.value: v.model_json_schema() for k, v in INPUT_MODELS.items()},
                    "output": McpToolOutput.model_json_schema(),
                }
            ),
        }
        params["agent_capability_versions"] = json.dumps(
            {c.agent.value: c.schema_version for c in self.harness.agent_capabilities},
            sort_keys=True,
        )
        if view.verification:
            params["verifier_version"] = view.verification.verifier_version
        from mage_med_knowledge_graph.schema import GRAPH_SCHEMA_MIGRATIONS

        params["graph_schema_sha256"] = digest([m.version for m in GRAPH_SCHEMA_MIGRATIONS])
        with Session(self.engine) as session:
            requests = list(
                session.scalars(
                    select(WorkflowRequestRecord)
                    .where(WorkflowRequestRecord.workflow_id == str(workflow_id))
                    .order_by(WorkflowRequestRecord.started_at)
                )
            )
            source_ids = {
                str(i.source.source_artifact_id)
                for i in self.harness.sources.snapshot(patient_id).evidence.values()
            }
            manifests = [
                m
                for m in session.scalars(select(ImportManifestRecord))
                if source_ids.intersection(m.source_artifact_ids)
            ]
            params["dataset_manifests_sha256"] = digest(
                [
                    {
                        "id_hash": digest(m.internal_id),
                        "version": m.dataset_version,
                        "sources_hash": digest(m.source_artifact_ids),
                    }
                    for m in manifests
                ]
            )
            params["dataset_versions_sha256"] = digest(sorted(m.dataset_version for m in manifests))
            params["dataset_versions"] = ",".join(
                sorted(
                    {
                        m.dataset_version
                        if re.fullmatch(r"[0-9]+(?:[.][0-9]+){0,3}", m.dataset_version)
                        else digest(m.dataset_version)
                        for m in manifests
                    }
                )
            )
            used_indexes = {str(e.retrieval_index_id) for e in events if e.retrieval_index_id}
            indexes = (
                list(
                    session.scalars(
                        select(EmbeddingIndexRecord).where(
                            EmbeddingIndexRecord.internal_id.in_(used_indexes)
                        )
                    )
                )
                if used_indexes
                else []
            )
            specs = []
            for index in indexes:
                manifest = EmbeddingIndexManifest.model_validate(index.manifest_json)
                params["index_type"] = manifest.index_type
                params["index_schema_version"] = manifest.schema_version
                params["embedding_normalization"] = manifest.model.normalization
                specs.append(
                    {
                        "index_id": str(manifest.index_id),
                        "schema_version": manifest.schema_version,
                        "model": manifest.model.model_dump(mode="json"),
                        "index_type": manifest.index_type,
                        "batch_size": manifest.batch_size,
                        "cpu_threads": manifest.cpu_threads,
                        "checksum": manifest.faiss_sha256,
                    }
                )
                params.update(
                    embedding_model=manifest.model.model_id
                    if manifest.model.model_id in PUBLIC_MODELS
                    else digest(manifest.model.model_id),
                    embedding_revision=manifest.model.revision,
                    embedding_dimensions=str(manifest.model.dimensions),
                    preprocessing=manifest.model.preprocessing,
                )
            if specs:
                params["index_configuration_sha256"] = digest(specs)
            reference = view.state.context.reference_request
            if reference:
                params["reference_corpus"] = (
                    reference.corpus_id
                    if reference.corpus_id == "medlineplus-diabetes"
                    else digest(reference.corpus_id)
                )
                params["reference_version_sha256"] = digest(reference.corpus_version)
                params["reference_version"] = (
                    reference.corpus_version
                    if re.fullmatch(r"[0-9]+(?:[.][0-9]+){0,3}", reference.corpus_version)
                    else digest(reference.corpus_version)
                )
                params["retrieval_mode"] = reference.mode
                params["retrieval_configuration_sha256"] = digest(reference.model_dump(mode="json"))
                corpus = session.scalar(
                    select(ReferenceCorpusRecord).where(
                        ReferenceCorpusRecord.corpus_id == reference.corpus_id,
                        ReferenceCorpusRecord.corpus_version == reference.corpus_version,
                    )
                )
                if corpus:
                    params["reference_manifest_sha256"] = corpus.manifest_sha256
            else:
                params["retrieval_configuration_sha256"] = digest(
                    {"modes": [e.retrieval_mode for e in events if e.retrieval_mode]}
                )
            row = session.get(WorkflowTrackingRecord, str(workflow_id))
            observation = project(view, events, requests, params)
            if row:
                observation = WorkflowObservation.model_validate(
                    {
                        **observation.model_dump(),
                        "tracking_status": "pending"
                        if row.status != "disabled" and row.revision > row.attempted_revision
                        else row.status,
                        "tracking_error": row.error_category,
                        "mlflow_runs": dict(row.runs_json),
                    }
                )
        artifacts = self.harness.store.artifacts(patient_id, workflow_id)
        retrieval_configs = []
        for artifact in artifacts:
            if artifact.mcp_output and artifact.mcp_output.retrieval:
                retrieved = artifact.mcp_output.retrieval
                retrieval_configs.append(
                    {
                        "mode": retrieved.mode,
                        "pipeline_version": retrieved.pipeline_version,
                        "limits": retrieved.limits.model_dump(mode="json"),
                        "weights": retrieved.weights.model_dump(mode="json"),
                        "rrf_k": retrieved.rrf_k,
                    }
                )
            if artifact.reference_retrieval:
                request = artifact.reference_retrieval.request
                retrieval_configs.append(
                    request.model_dump(
                        mode="json", exclude={"query", "concept_ids", "corpus_id", "corpus_version"}
                    )
                )
        if retrieval_configs:
            params["retrieval_configuration"] = json.dumps(retrieval_configs, sort_keys=True)
            params["retrieval_configuration_sha256"] = digest(retrieval_configs)
        generations = [
            a.synthesis
            for a in self.harness.store.artifacts(patient_id, workflow_id)
            if a.synthesis
        ]
        if generations:
            generation = generations[-1]
            info = generation.model_info
            params.update(
                llm_model=info.model if info.model in PUBLIC_MODELS else digest(info.model),
                llm_identity_sha256=digest(info.model),
                provider="ollama" if info.provider == "ollama" else digest(info.provider),
                llm_digest=info.digest
                if info.digest and re.fullmatch(r"[0-9a-f]{64}", info.digest)
                else "unavailable",
                prompt_version=generation.prompt_version
                if generation.prompt_version
                in {
                    "clinical-reference-synthesis-1.1.0",
                    "clinical-reference-synthesis-1.2.0",
                    "clinical-synthesis-excerpts-1.0.0",
                    "clinical-synthesis-excerpts-1.1.0",
                }
                else digest(generation.prompt_version),
                prompt_sha256=generation.prompt_sha256,
                output_schema_version=generation.output_schema_version,
                output_schema_sha256=generation.output_schema_sha256,
                context_configuration_sha256=digest(
                    {
                        "parameters": generation.parameters,
                        "context_bytes": generation.context_bytes,
                        "context_items": len(generation.context_evidence_ids),
                        "references": len(generation.reference_context_evidence_ids),
                    }
                ),
            )
            params["context_configuration"] = json.dumps(
                {
                    "parameters": generation.parameters,
                    "context_bytes": generation.context_bytes,
                    "patient_items": len(generation.context_evidence_ids),
                    "reference_items": len(generation.reference_context_evidence_ids),
                },
                sort_keys=True,
            )
            observation.metrics["artifact_generated"] = 1
            observation.metrics["inference_duration_ms"] = generation.metrics.elapsed_ms
            observation.metrics["generation_attempts"] = generation.metrics.attempts
            if generation.metrics.prompt_tokens is not None:
                observation.metrics["prompt_tokens"] = generation.metrics.prompt_tokens
            if generation.metrics.completion_tokens is not None:
                observation.metrics["completion_tokens"] = generation.metrics.completion_tokens
            parent = next(
                (s.span_id for s in observation.spans if s.stage == "generation"), workflow_id
            )
            observation.spans.append(
                ExecutionSpan(
                    span_id=generation.run_id,
                    parent_id=parent,
                    stage="generation",
                    started_at=generation.generated_at
                    - timedelta(milliseconds=generation.metrics.elapsed_ms),
                    ended_at=generation.generated_at,
                    duration_ms=generation.metrics.elapsed_ms,
                    outcome="succeeded",
                    inference_id=generation.run_id,
                )
            )
        params["graph_schema_versions"] = ",".join(m.version for m in GRAPH_SCHEMA_MIGRATIONS)
        params["tool_contract_version"] = "1.0.0"
        observation.parameters.update(params)
        if self.projection_error:
            observation.tracking_status = "degraded"
            observation.tracking_error = "tracking_projection_unavailable"
        return observation

    def flush(self) -> None:
        """One attempt per settled ledger revision; no network endpoint or retry loop."""
        if not self.settings.runtime_tracking_enabled:
            return
        try:
            with Session(self.engine) as session:
                rows = list(
                    session.execute(
                        select(WorkflowTrackingRecord.workflow_id, WorkflowRecord.patient_id)
                        .join(
                            WorkflowRecord,
                            WorkflowTrackingRecord.workflow_id == WorkflowRecord.internal_id,
                        )
                        .where(
                            WorkflowRecord.status.in_(SETTLED),
                            WorkflowTrackingRecord.revision
                            > WorkflowTrackingRecord.attempted_revision,
                        )
                        .limit(16)
                    )
                )
            for workflow, patient in rows:
                self._export(UUID(patient), UUID(workflow))
        except Exception:
            self.projection_error = True

    def _export(self, patient_id: UUID, workflow_id: UUID) -> None:
        with Session(self.engine) as session, session.begin():
            row = session.get(WorkflowTrackingRecord, str(workflow_id))
            assert row
            row.attempted_revision = row.revision
        try:
            observation = self.observation(patient_id, workflow_id)
        except Exception:
            with Session(self.engine) as session, session.begin():
                row = session.get(WorkflowTrackingRecord, str(workflow_id))
                assert row
                row.status = "degraded"
                row.error_category = "tracking_projection_unavailable"
            return
        revision = observation.revision
        phase = (
            "review"
            if any(s.stage == "review" for s in observation.spans)
            or observation.metrics.get("review_gate_failures")
            else "execution"
        )
        with Session(self.engine) as session, session.begin():
            row = session.get(WorkflowTrackingRecord, str(workflow_id))
            assert row
            row.snapshot_json = observation.model_dump(mode="json")
        try:
            assert set(observation.parameters) <= PARAMETERS
            assert all(math.isfinite(v) for v in observation.metrics.values())
            client = local_client(
                self.settings.runtime_mlflow_database, self.settings.runtime_mlflow_artifacts
            )
            name = "mage-med-runtime-workflows"
            experiment = client.get_experiment_by_name(name)
            experiment_id = (
                experiment.experiment_id
                if experiment
                else client.create_experiment(
                    name,
                    artifact_location=self.settings.runtime_mlflow_artifacts.resolve().as_uri(),
                )
            )
            run_id = observation.mlflow_runs.get(phase)
            if not run_id:
                run = client.create_run(
                    experiment_id,
                    tags={
                        "phase": phase,
                        "workflow_id": str(workflow_id),
                        "trace_id": str(observation.trace_id),
                        "synthetic": str(observation.synthetic).lower(),
                        "scope": "research_pending_human_review",
                    },
                )
                run_id = run.info.run_id
                # Persist before uploads, so a partial write has a retrievable run ID.
                with Session(self.engine) as session, session.begin():
                    row = session.get(WorkflowTrackingRecord, str(workflow_id))
                    assert row
                    row.runs_json = {**row.runs_json, phase: run_id}
            existing = client.get_run(run_id)
            require_local_artifacts(existing.info.artifact_uri)
            if existing.data.tags.get("workflow_id") != str(workflow_id) or existing.data.tags.get(
                "trace_id"
            ) != str(observation.trace_id):
                raise ValueError("tracking_run_scope_mismatch")
            for key, value in observation.parameters.items():
                client.log_param(run_id, key, value)
            for key, metric_value in observation.metrics.items():
                client.log_metric(run_id, key, metric_value)
            client.set_tag(run_id, "workflow_state", observation.state)
            review_state = (
                "approved"
                if any(s.outcome == "approved" for s in observation.spans)
                else "rejected"
                if any(s.outcome == "rejected" for s in observation.spans)
                else "revision_requested"
                if any(s.outcome == "revision_requested" for s in observation.spans)
                else "failed"
                if observation.metrics.get("review_gate_failures")
                else "pending"
                if observation.state == "AWAITING_REVIEW"
                else "not_requested"
            )
            client.set_tag(run_id, "review_state", review_state)
            if phase == "review" and observation.mlflow_runs.get("execution"):
                client.set_tag(run_id, "execution_run_id", observation.mlflow_runs["execution"])
            client.log_dict(
                run_id,
                observation.model_dump(
                    mode="json", exclude={"tracking_status", "tracking_error", "mlflow_runs"}
                ),
                "lineage.json",
            )
            client.set_terminated(
                run_id,
                status="FAILED"
                if observation.state == "FAILED"
                and (phase == "execution" or observation.metrics.get("review_gate_failures"))
                else "KILLED"
                if observation.state == "CANCELLED"
                else "FINISHED",
            )
            assert client.get_run(run_id).data.tags["workflow_state"] == observation.state
            status, error = "recorded", None
        except Exception:
            status, error = "degraded", "mlflow_unavailable_or_write_failed"
        with Session(self.engine) as session, session.begin():
            row = session.get(WorkflowTrackingRecord, str(workflow_id))
            assert row
            row.status = status
            row.error_category = error
            if status == "recorded":
                row.exported_revision = revision

    def summary(self, patient_id: UUID, hours: int) -> OperationsSummary:
        require_patient(patient_id, self.engine)
        end = datetime.now(UTC)
        start = end - timedelta(hours=hours)
        with Session(self.engine) as session:
            rows = list(
                session.scalars(
                    select(WorkflowRecord)
                    .where(
                        WorkflowRecord.patient_id == str(patient_id),
                        func.julianday(WorkflowRecord.state_json["created_at"].as_string())
                        >= func.julianday(start.isoformat()),
                        func.julianday(WorkflowRecord.state_json["created_at"].as_string())
                        <= func.julianday(end.isoformat()),
                    )
                    .order_by(WorkflowRecord.internal_id)
                    .limit(1001)
                )
            )
            rows = [
                r
                for r in rows
                if start <= WorkflowState.model_validate(r.state_json).created_at <= end
            ]
            ids = [UUID(r.internal_id) for r in rows[:1000]]
        observations = [self.observation(patient_id, key) for key in ids]
        outcomes: dict[str, int] = {}
        tracking: dict[str, int] = {}
        counts: dict[str, int] = {}
        latency = []
        for obs in observations:
            outcomes[obs.state] = outcomes.get(obs.state, 0) + 1
            tracking[obs.tracking_status] = tracking.get(obs.tracking_status, 0) + 1
            for key in (
                "mcp_calls",
                "a2a_tasks",
                "agent_executions",
                "agent_failures",
                "tool_failures",
                "retries",
                "timeouts",
                "policy_denials",
                "blocked_dependencies",
                "approved_artifacts",
                "rejected_artifacts",
                "pending_review_artifacts",
                "verification_passed",
                "review_gate_failures",
                "available_citation_sources",
                "unavailable_citation_sources",
            ):
                counts[key] = counts.get(key, 0) + int(obs.metrics.get(key, 0))
            value = obs.metrics.get("execution_duration_ms")
            if value is not None:
                latency.append(value)
        latency.sort()

        def percentile(q: float) -> float | None:
            return latency[math.ceil(q * len(latency)) - 1] if len(latency) >= 5 else None

        return OperationsSummary(
            window_start=start,
            window_end=end,
            sample_count=len(observations),
            legacy_untracked_count=sum(o.tracking_status == "not_recorded" for o in observations),
            truncated=len(rows) > 1000,
            outcomes=outcomes,
            counts=counts,
            latency_sample_count=len(latency),
            mean_latency_ms=sum(latency) / len(latency) if latency else None,
            p50_latency_ms=percentile(0.5),
            p95_latency_ms=percentile(0.95),
            tracking=tracking,
        )
