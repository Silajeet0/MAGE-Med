"""MCP adapters call established real read services; they expose no database writes."""

import asyncio
from typing import Any
from uuid import UUID

from mage_med_agent_harness.state import HarnessError
from mage_med_contracts.harness import ExecutionStatus
from mage_med_contracts.mcp import (
    EvidenceToolInput,
    McpGrant,
    McpToolName,
    McpToolOutput,
    PatientToolInput,
)
from mage_med_contracts.retrieval import RetrievalLimits, RetrievalRequest
from mage_med_mcp.security import McpBoundaryError

from mage_med_backend.clinical_data.service import ClinicalDataService
from mage_med_backend.harness.service import HarnessService
from mage_med_backend.retrieval.service import RetrievalService


class ApplicationMcpReads:
    def __init__(
        self, harness: HarnessService, clinical: ClinicalDataService, retrieval: RetrievalService
    ) -> None:
        self.harness, self.clinical, self.retrieval = harness, clinical, retrieval

    def authorize(
        self, grant: McpGrant, tool: McpToolName | None, patient_id: UUID | None = None
    ) -> None:
        if patient_id not in {None, grant.patient_id}:
            raise McpBoundaryError("mcp_scope_denied")
        try:
            state = self.harness.store.get(grant.patient_id, grant.workflow_id)
            definition = self.harness.registry.definition(
                state.workflow_name, state.workflow_version
            )
        except HarnessError:
            raise McpBoundaryError("mcp_scope_denied") from None
        if (
            state.status != ExecutionStatus.RUNNING
            or state.context.trace_id != grant.trace_id
            or state.context.purpose != grant.purpose
            or state.deadline_at is None
        ):
            raise McpBoundaryError("mcp_execution_inactive")
        if grant.corpus_scope is not None:
            requested = state.context.reference_request
            reference = self.harness.reference_retrieval
            if (
                requested is None
                or reference is None
                or (requested.corpus_id, requested.corpus_version)
                != (grant.corpus_scope.corpus_id, grant.corpus_scope.corpus_version)
            ):
                raise McpBoundaryError("mcp_scope_denied")
            try:
                reference.authorize(grant.corpus_scope)
            except ValueError:
                raise McpBoundaryError("mcp_scope_denied") from None
        from datetime import UTC, datetime

        if datetime.now(UTC) >= state.deadline_at:
            raise McpBoundaryError("mcp_execution_inactive")
        # Protocol capabilities also recheck the originating account's current grant.
        try:
            actor_id = UUID(state.context.actor_id)
        except ValueError:
            if not state.context.synthetic:
                raise McpBoundaryError("mcp_scope_denied") from None
        else:
            from fastapi import HTTPException
            from mage_med_contracts.auth import Principal
            from sqlalchemy.orm import Session

            from mage_med_backend.auth import principal_context, require_patient
            from mage_med_backend.persistence.models import LocalUserRecord

            with Session(self.harness.engine) as session:
                account = session.get(LocalUserRecord, str(actor_id))
                if account is None or account.disabled:
                    raise McpBoundaryError("mcp_scope_denied")
                principal = Principal.model_validate(
                    dict(
                        user_id=actor_id,
                        username=account.username,
                        role=account.role,
                        patient_ids=account.patient_ids,
                    )
                )
            marker = principal_context.set(principal)
            try:
                require_patient(grant.patient_id, self.harness.engine)
            except HTTPException:
                raise McpBoundaryError("mcp_scope_denied") from None
            finally:
                principal_context.reset(marker)
        if state.next_step >= len(definition.steps):
            raise McpBoundaryError("mcp_execution_inactive")
        owner = definition.steps[state.next_step].agent
        permitted = {
            p.tool.value
            for p in definition.permissions
            if p.agent == owner and p.purpose == grant.purpose
        }
        if any(name.value not in permitted for name in grant.tools) or (
            tool is not None and tool not in grant.tools
        ):
            raise McpBoundaryError("mcp_tool_denied")
        if definition.fingerprint() != state.definition_sha256:
            raise McpBoundaryError("mcp_scope_denied")

    async def execute(
        self, grant: McpGrant, tool: McpToolName, arguments: PatientToolInput
    ) -> McpToolOutput:
        try:
            return await asyncio.to_thread(self._execute, grant, tool, arguments)
        except HarnessError as exc:
            raise McpBoundaryError(
                "mcp_source_changed" if exc.code == "sources_changed" else "mcp_source_unavailable"
            ) from None

    def _execute(
        self, grant: McpGrant, tool: McpToolName, arguments: PatientToolInput
    ) -> McpToolOutput:
        self.authorize(grant, tool, arguments.patient_id)
        context = self.harness.store.get(grant.patient_id, grant.workflow_id).context
        snapshot = self.harness._snapshot(context)
        reference_request = getattr(arguments, "reference_request", None)
        if reference_request is not None:
            service = self.harness.reference_retrieval
            if (
                tool != McpToolName.EVIDENCE
                or grant.corpus_scope is None
                or service is None
                or reference_request != context.reference_request
            ):
                raise McpBoundaryError("mcp_scope_denied")
            response = service.retrieve(reference_request)
            if response.status != "available" or not response.results:
                raise McpBoundaryError("mcp_source_unavailable")
            self.harness._snapshot(context)
            return McpToolOutput(
                tool=tool,
                workflow_id=grant.workflow_id,
                patient_id=grant.patient_id,
                trace_id=grant.trace_id,
                synthetic=context.synthetic,
                source_snapshot_sha256=snapshot.fingerprint,
                evidence=[],
                reference_retrieval=response,
            )
        items = [
            item for _, item in sorted(snapshot.evidence.items(), key=lambda pair: str(pair[0]))
        ]
        payload: dict[str, Any] = {}
        if tool == McpToolName.SUMMARY:
            payload["summary"] = self.clinical.get_patient(grant.patient_id)
            selected = [item for item in items if item.structured_fact is not None][
                : arguments.limit
            ]
        elif tool == McpToolName.OBSERVATIONS:
            observations = self.clinical.get_observations(
                grant.patient_id, page=1, page_size=arguments.limit
            )
            payload["observations"] = observations
            selected = [
                item
                for item in items
                if item.source.record_id in {row.observation_id for row in observations.items}
            ][: arguments.limit]
        elif tool == McpToolName.NOTES:
            notes = self.clinical.get_notes(grant.patient_id, page=1, page_size=arguments.limit)
            payload["notes"] = notes
            selected = [
                item
                for item in items
                if item.content is not None
                and item.source.document_id in {row.note_id for row in notes.items}
            ][: arguments.limit]
        else:
            if not isinstance(arguments, EvidenceToolInput):
                raise McpBoundaryError("mcp_invalid_arguments")
            retrieval = self.retrieval.retrieve(
                grant.patient_id,
                RetrievalRequest(
                    query=arguments.query,
                    mode="graph_only" if tool == McpToolName.GRAPH else "hybrid",
                    date_from=arguments.date_from,
                    date_to=arguments.date_to,
                    limits=RetrievalLimits(
                        top_k=arguments.limit,
                        structured=8,
                        keyword=8,
                        vector=8,
                        graph=32,
                        graph_seeds=8,
                    ),
                ),
            )
            required = {"graph"} if tool == McpToolName.GRAPH else {"graph", "vector"}
            if not required.issubset(
                {method.method for method in retrieval.methods if method.status == "available"}
            ):
                raise McpBoundaryError("mcp_source_unavailable")
            payload["retrieval"] = retrieval
            selected = retrieval.results[: arguments.limit]
        self.harness._snapshot(context)
        return McpToolOutput(
            tool=tool,
            workflow_id=grant.workflow_id,
            patient_id=grant.patient_id,
            trace_id=grant.trace_id,
            synthetic=context.synthetic,
            source_snapshot_sha256=snapshot.fingerprint,
            evidence=selected,
            **payload,
        )

    def trace(
        self,
        grant: McpGrant,
        tool: McpToolName | None,
        *,
        protocol: str,
        error_code: str | None = None,
        elapsed_ms: float | None = None,
        mcp_call_id: UUID | None = None,
        retrieval_elapsed_ms: float | None = None,
        retrieval_index_id: UUID | None = None,
        retrieval_mode: str | None = None,
    ) -> None:
        try:
            state = self.harness.store.get(grant.patient_id, grant.workflow_id)
            self.harness.harness.record_protocol_event(
                state.context,
                "mcp_server_call",
                {
                    "mcp_call_id": mcp_call_id,
                    "retrieval_elapsed_ms": retrieval_elapsed_ms,
                    "retrieval_index_id": retrieval_index_id,
                    "retrieval_mode": retrieval_mode,
                    "mcp_tool": tool,
                    "transport": "mcp_streamable_http",
                    "protocol_version": protocol,
                    "error_code": error_code,
                    "elapsed_ms": elapsed_ms,
                },
            )
        except HarnessError:
            pass  # Terminal/cancelled workflows cannot be resurrected by late SDK replies.
