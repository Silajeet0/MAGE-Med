"""A genuine deterministic two-modality source-review workflow, without fake agents."""

import asyncio
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4, uuid5

from mage_med_agent_harness.a2a_client import HarnessA2AClient
from mage_med_agent_harness.agents import (
    capabilities,
    clinical_context,
)
from mage_med_agent_harness.agents import (
    verification as verification_agent,
)
from mage_med_agent_harness.engine import AgentHarness, checksum
from mage_med_agent_harness.mcp_client import HarnessMcpClient
from mage_med_agent_harness.registry import (
    AgentAccess,
    Registry,
    ToolHandler,
    WorkflowDefinition,
    WorkflowOperation,
    WorkflowStep,
)
from mage_med_agent_harness.state import HarnessError
from mage_med_contracts.agents import AgentInput
from mage_med_contracts.harness import (
    AgentName,
    AgentResult,
    AgentTask,
    CreateWorkflowRequest,
    ExecutionPolicy,
    OperationName,
    StepArtifact,
    ToolName,
    ToolPermission,
    WorkflowContext,
    WorkflowState,
)
from mage_med_contracts.mcp import EvidenceToolInput, McpToolName, PatientToolInput
from mage_med_contracts.reference_evidence import ReferenceRetrievalRequest
from mage_med_contracts.retrieval import RetrievedEvidence, boundary
from mage_med_contracts.verification import (
    EvidenceReference,
    VerificationClaim,
    VerificationOptions,
    VerificationReport,
    VerificationRequest,
)
from mage_med_ingestion.reference_corpus import CorpusError
from mage_med_mcp.security import CapabilitySigner, McpBoundaryError
from pydantic import SecretStr
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from mage_med_backend.auth import secured_service
from mage_med_backend.generation.service import SynthesisService
from mage_med_backend.harness.intelligence import IntelligenceOperations
from mage_med_backend.harness.store import SqliteWorkflowStore
from mage_med_backend.persistence.models import PatientRecord
from mage_med_backend.reference.graph import literal_match
from mage_med_backend.reference.retrieval import ReferenceAccessDenied, ReferenceRetrievalService
from mage_med_backend.reference.service import corpus_key, entity_id
from mage_med_backend.reference.verification import ReferenceVerifier
from mage_med_backend.retrieval.service import searchable
from mage_med_backend.retrieval.store import PatientSnapshot, RetrievalStore
from mage_med_backend.verification.service import VerificationService

NAMESPACE = UUID("1180fcea-71b2-47ed-9495-4f6528f109a4")
CLINICAL_INTELLIGENCE_VERSION = "1.1.0"


@secured_service
class HarnessService:
    def __init__(
        self,
        engine: Engine,
        sources: RetrievalStore,
        verification: VerificationService,
        *,
        policy: ExecutionPolicy,
        mcp_endpoint: str = "http://127.0.0.1:8000/mcp",
        mcp_signing_key: SecretStr | None = None,
        mcp_timeout_seconds: float = 30,
        a2a_endpoint: str = "http://127.0.0.1:9001",
        a2a_signing_key: SecretStr | None = None,
        a2a_timeout_seconds: float = 60,
        synthesis: SynthesisService | None = None,
        clinical_policy: ExecutionPolicy | None = None,
        reference_retrieval: ReferenceRetrievalService | None = None,
    ) -> None:
        self.engine, self.sources, self.verification = engine, sources, verification
        self.reference_retrieval = reference_retrieval
        self.reference_verifier = (
            ReferenceVerifier(reference_retrieval, sources) if reference_retrieval else None
        )
        self.store = SqliteWorkflowStore(engine, self._snapshot)
        self.registry = Registry()

        async def structured(context: WorkflowContext) -> StepArtifact:
            return await asyncio.to_thread(self._read, context, False)

        async def notes(context: WorkflowContext) -> StepArtifact:
            return await asyncio.to_thread(self._read, context, True)

        self.registry.register_tool(ToolName.STRUCTURED, structured)
        self.registry.register_tool(ToolName.TEXT, notes)
        self.registry.register_workflow(
            WorkflowDefinition(
                name="source_review",
                version="1.0.0",
                steps=(
                    WorkflowStep("structured-context", tool=ToolName.STRUCTURED),
                    WorkflowStep("note-context", tool=ToolName.TEXT),
                ),
                permissions=(
                    ToolPermission(tool=ToolName.STRUCTURED),
                    ToolPermission(tool=ToolName.TEXT),
                ),
                policy=policy,
            )
        )
        self.harness = AgentHarness(self.registry, self.store, self.checkpoint)
        self.mcp_signer = CapabilitySigner(mcp_signing_key)
        self.mcp_client = HarnessMcpClient(
            self.registry,
            self.store,
            self.mcp_signer,
            mcp_endpoint,
            timeout_seconds=mcp_timeout_seconds,
            trace=self.harness.record_protocol_event,
        )
        for name in McpToolName:
            self.registry.register_tool(ToolName(name.value), self._mcp_adapter(name))
        self.registry.register_workflow(
            WorkflowDefinition(
                name="mcp_source_review",
                version="1.0.0",
                steps=tuple(
                    WorkflowStep(name.value, tool=ToolName(name.value)) for name in McpToolName
                ),
                permissions=tuple(
                    ToolPermission(tool=ToolName(name.value)) for name in McpToolName
                ),
                policy=policy,
            )
        )

        async def verify_read(context: WorkflowContext) -> StepArtifact:
            return await asyncio.to_thread(self._verify_agent_input, context)

        self.registry.register_tool(ToolName.VERIFY, verify_read)
        self.agent_capabilities = capabilities(policy.step_timeout_seconds)

        def a2a_trace(task: AgentTask, event: str, fields: dict[str, Any]) -> None:
            context = self.store.get(task.patient_id, task.workflow_id).context
            if context.trace_id != task.trace_id:
                raise HarnessError("agent_result_scope_violation")
            self.harness.record_protocol_event(context, event, fields)

        self.a2a_client = HarnessA2AClient(
            a2a_endpoint, a2a_signing_key, timeout_seconds=a2a_timeout_seconds, trace=a2a_trace
        )

        async def remote_evidence(task: AgentTask, access: AgentAccess) -> AgentResult:
            context = self.store.get(task.patient_id, task.workflow_id).context
            return await self.a2a_client.delegate(
                task, access, reference_request=context.reference_request
            )

        for role, handler in (
            (AgentName.CONTEXT, clinical_context),
            (AgentName.MEDICAL_EVIDENCE, remote_evidence),
            (AgentName.VERIFICATION, verification_agent),
        ):
            self.registry.register_agent(
                role,
                handler,
                capability=next(cap for cap in self.agent_capabilities if cap.agent == role),
            )
        # One bounded invocation per agent; the harness still owns the outer deadline.
        agent_policy = policy.model_copy(update={"retry_limit": 0})
        roles = (
            (
                "clinical_context",
                AgentName.CONTEXT,
                (ToolName.MCP_SUMMARY, ToolName.MCP_OBSERVATIONS, ToolName.MCP_NOTES),
            ),
            (
                "medical_evidence",
                AgentName.MEDICAL_EVIDENCE,
                (ToolName.MCP_GRAPH, ToolName.MCP_EVIDENCE),
            ),
            ("verification", AgentName.VERIFICATION, (ToolName.VERIFY,)),
        )
        permissions: list[ToolPermission] = []
        steps: list[WorkflowStep] = []
        for workflow_name, role, tools in roles:
            grants = tuple(ToolPermission(tool=tool, agent=role, max_calls=1) for tool in tools)
            step = WorkflowStep(workflow_name, agent=role)
            self.registry.register_workflow(
                WorkflowDefinition(
                    name=workflow_name,
                    version="3.0.0" if role == AgentName.MEDICAL_EVIDENCE else "2.0.0",
                    steps=(step,),
                    permissions=grants,
                    policy=agent_policy,
                )
            )
            permissions.extend(grants)
            steps.append(step)
        self.registry.register_workflow(
            WorkflowDefinition(
                name="three_agent_review",
                version="3.0.0",
                steps=tuple(steps),
                permissions=tuple(permissions),
                policy=agent_policy,
            )
        )
        operations = IntelligenceOperations(
            self.store, self._snapshot, synthesis, self.reference_verifier
        )
        self.registry.register_operation(
            OperationName.SYNTHESIZE, WorkflowOperation(operations.generate, uses_model=True)
        )
        self.registry.register_operation(
            OperationName.COMPOSE, WorkflowOperation(operations.compose)
        )
        self.registry.register_workflow(
            WorkflowDefinition(
                name="clinical_intelligence",
                version=CLINICAL_INTELLIGENCE_VERSION,
                steps=(
                    WorkflowStep("clinical-context", agent=AgentName.CONTEXT),
                    WorkflowStep("patient-graph", tool=ToolName.MCP_GRAPH),
                    WorkflowStep("medical-evidence", agent=AgentName.MEDICAL_EVIDENCE),
                    WorkflowStep("clinical-synthesis", operation=OperationName.SYNTHESIZE),
                    WorkflowStep("verification", agent=AgentName.VERIFICATION),
                    WorkflowStep("review-packet", operation=OperationName.COMPOSE),
                ),
                permissions=(*permissions, ToolPermission(tool=ToolName.MCP_GRAPH, max_calls=1)),
                policy=clinical_policy
                or ExecutionPolicy(
                    max_steps=24,
                    max_tokens=16384,
                    timeout_seconds=600,
                    step_timeout_seconds=180,
                    retry_limit=0,
                ),
            )
        )

        original = self.registry.workflows["clinical_intelligence"]
        self.registry.register_workflow(
            WorkflowDefinition(
                name="clinical_intelligence_reference",
                version="1.0.0",
                steps=(
                    WorkflowStep("clinical-context", agent=AgentName.CONTEXT),
                    WorkflowStep("patient-graph", tool=ToolName.MCP_GRAPH),
                    WorkflowStep("patient-hybrid", tool=ToolName.MCP_EVIDENCE),
                    WorkflowStep("reference-evidence", agent=AgentName.MEDICAL_EVIDENCE),
                    WorkflowStep("clinical-synthesis", operation=OperationName.SYNTHESIZE),
                    WorkflowStep("verification", agent=AgentName.VERIFICATION),
                    WorkflowStep("review-packet", operation=OperationName.COMPOSE),
                ),
                permissions=(
                    *(
                        p
                        for p in original.permissions
                        if not (
                            p.agent == AgentName.MEDICAL_EVIDENCE and p.tool == ToolName.MCP_GRAPH
                        )
                    ),
                    ToolPermission(tool=ToolName.MCP_EVIDENCE, max_calls=1),
                ),
                policy=original.policy,
            )
        )

    def _mcp_adapter(self, tool: McpToolName) -> ToolHandler:
        async def read(context: WorkflowContext) -> StepArtifact:
            state = self.store.get(context.patient_id, context.workflow_id)
            intelligence = state.workflow_name in {
                "clinical_intelligence",
                "clinical_intelligence_reference",
            }
            definition = self.registry.definition(state.workflow_name, state.workflow_version)
            reference_step = (
                context.reference_request is not None
                and definition.steps[state.next_step].step_id == "reference-evidence"
            )
            if intelligence and state.next_step == 1:
                prior = self.store.artifacts(context.patient_id, context.workflow_id)
                if not any(item.content for artifact in prior for item in artifact.evidence):
                    raise HarnessError("missing_notes")
                if not any(
                    item.structured_fact for artifact in prior for item in artifact.evidence
                ):
                    raise HarnessError("missing_structured_history")
            arguments = (
                EvidenceToolInput(
                    patient_id=context.patient_id,
                    query=context.reference_request.query,
                    reference_request=context.reference_request,
                )
                if reference_step and context.reference_request is not None
                else EvidenceToolInput(
                    patient_id=context.patient_id,
                    query=context.agent_input.query,
                    date_to=context.as_of,
                )
                if tool in {McpToolName.GRAPH, McpToolName.EVIDENCE}
                else PatientToolInput(patient_id=context.patient_id)
            )
            try:
                output = await self.mcp_client.invoke(context, tool, arguments)
            except McpBoundaryError as exc:
                raise HarnessError(exc.code) from None
            if (
                intelligence
                and not reference_step
                and tool
                in {
                    McpToolName.GRAPH,
                    McpToolName.EVIDENCE,
                }
            ):
                if not any(item.graph_relationships for item in output.evidence):
                    raise HarnessError("empty_patient_graph")
                if tool == McpToolName.EVIDENCE and not any(
                    "vector" in item.retrieval_methods for item in output.evidence
                ):
                    raise HarnessError("no_vector_evidence")
            prefix = (
                "clinical-patient-graph" if intelligence and state.next_step == 1 else tool.value
            )
            artifact = self._artifact(output.evidence, prefix=prefix)
            return StepArtifact(
                **artifact.model_dump(exclude={"mcp_output", "reference_retrieval"}),
                mcp_output=output,
                reference_retrieval=output.reference_retrieval,
            )

        return read

    def _snapshot(self, context: WorkflowContext) -> PatientSnapshot:
        snapshot = self.sources.snapshot(context.patient_id)
        if snapshot.fingerprint != context.source_snapshot_sha256:
            raise HarnessError("sources_changed")
        return snapshot

    def patient_access_metadata(self, patient_id: UUID) -> bool | None:
        """Read the synthetic flag for authorization without retrieving a chart."""
        with Session(self.engine) as session:
            patient = session.get(PatientRecord, str(patient_id))
            return None if patient is None else patient.provenance.get("synthetic") is True

    def _read(self, context: WorkflowContext, text: bool) -> StepArtifact:
        snapshot = self._snapshot(context)
        selected = [
            item
            for _, item in sorted(snapshot.evidence.items(), key=lambda pair: str(pair[0]))
            if (item.content is not None) == text
        ][:32]
        return self._artifact(selected)

    def _verify_agent_input(self, context: WorkflowContext) -> StepArtifact:
        snapshot = self._snapshot(context)
        previous = self.store.artifacts(context.patient_id, context.workflow_id)
        refs = {ref.evidence_id: ref for ref in context.agent_input.references}
        claims = {claim.claim_id: claim for claim in context.agent_input.claims}
        if len(refs) != len(context.agent_input.references) or len(claims) != len(
            context.agent_input.claims
        ):
            raise HarnessError("inconsistent_evidence")
        for artifact in previous:
            for item in artifact.evidence:
                ref = EvidenceReference.from_evidence(item)
                if ref.evidence_id in refs and refs[ref.evidence_id] != ref:
                    raise HarnessError("inconsistent_evidence")
                refs[ref.evidence_id] = ref
            for claim in artifact.claims:
                if claim.claim_id in claims and claims[claim.claim_id] != claim:
                    raise HarnessError("inconsistent_evidence")
                claims[claim.claim_id] = claim
        request = VerificationRequest(
            options=VerificationOptions(as_of=context.as_of, coverage="partial"),
            evidence=list(refs.values()),
            claims=list(claims.values()),
        )
        report = self.verification.verify(context.patient_id, request)
        report = self._with_reference_report(context, previous, report)
        available = {
            source.evidence_id for source in report.sources if source.status == "available"
        }
        selected = [snapshot.evidence[item] for item in sorted(available, key=str)]
        if len(selected) > 64:
            raise HarnessError("artifact_limit_exceeded")
        self._snapshot(context)
        artifact = self._artifact(selected, prefix="verified")
        return StepArtifact(
            **artifact.model_dump(exclude={"verification_report", "verification_request"}),
            verification_report=report,
            verification_request=request,
        )

    @staticmethod
    def _artifact(selected: list[RetrievedEvidence], prefix: str = "source") -> StepArtifact:
        claims = []
        for item in selected:
            text = item.content is not None
            claims.append(
                VerificationClaim(
                    claim_id=f"{prefix}:{item.evidence_id}",
                    kind="source_quote" if text else "structured_fact",
                    text=(item.content or "")
                    if text
                    else "Exact fields from a stored synthetic or authorized record.",
                    structured_fact=None if text else item.structured_fact,
                    citations=[item.evidence_id],
                    patient_id=item.patient_id,
                    timestamp=item.timestamp,
                )
            )
        return StepArtifact(evidence=selected, claims=claims)

    def create(
        self, patient_id: UUID, request: CreateWorkflowRequest, *, actor_id: str
    ) -> WorkflowState:
        definition = self.registry.workflows[request.workflow_name]
        identity = f"{patient_id}:{actor_id}:{request.idempotency_key}"
        workflow_id = uuid5(NAMESPACE, identity)
        request_payload = request.model_dump(mode="json")
        if request.reference_options is None:
            request_payload.pop("reference_options")
        if request.revision_of is None:
            request_payload.pop("revision_of")
        if request.clinician_question is None:
            request_payload.pop("clinician_question")  # Preserve pre-intelligence request hashes.
        if (
            request.workflow_name in {"source_review", "mcp_source_review"}
            and request.agent_input == AgentInput()
        ):
            request_payload.pop("agent_input")  # Preserve v1 persisted idempotency hashes.
        request_sha = checksum(
            {
                "patient": str(patient_id),
                "actor": actor_id,
                "request": request_payload,
                "policy": definition.policy.model_dump(mode="json"),
                "definition_sha256": definition.fingerprint(),
                "workflow_version": definition.version,
            }
        )
        try:
            previous = self.store.get(patient_id, workflow_id)
        except HarnessError as exc:
            if exc.code != "workflow_not_found":
                raise
        else:
            if previous.request_sha256 != request_sha:
                raise HarnessError("idempotency_conflict")
            return previous
        if request.revision_of is not None:
            parent = self.store.view(patient_id, request.revision_of)
            if (
                parent.review is None
                or parent.review.status != "revision_requested"
                or parent.state.workflow_name != request.workflow_name
            ):
                raise HarnessError("invalid_transition")
        snapshot = self.sources.snapshot(patient_id)
        with Session(self.engine) as session:
            patient = session.get(PatientRecord, str(patient_id))
            assert patient is not None
            synthetic = patient.provenance.get("synthetic") is True and all(
                item.synthetic for item in snapshot.evidence.values()
            )
        now = datetime.now(UTC)
        reference_request = None
        if request.reference_options is not None:
            reference = self.reference_retrieval
            if reference is None:
                raise HarnessError("reference_unavailable")
            try:
                reference.authorize(request.reference_options)
                corpus = reference.corpus.load(
                    request.reference_options.corpus_id, request.reference_options.corpus_version
                )
            except ReferenceAccessDenied:
                raise HarnessError("reference_scope_denied") from None
            except CorpusError:
                raise HarnessError("reference_unavailable") from None
            key = corpus_key(
                corpus.package.manifest.corpus_id, corpus.package.manifest.corpus_version
            )
            # Only published catalog labels cross A2A; no raw question or private chart text.
            query_concepts = [
                c
                for c in corpus.package.concepts
                if literal_match(request.agent_input.query, [c.label, *c.aliases])
            ]
            patient_text = " ".join(
                searchable(i)
                for i in snapshot.evidence.values()
                if i.timestamp is None or boundary(i.timestamp) <= request.as_of
            )
            matching = query_concepts or [
                c
                for c in corpus.package.concepts
                if literal_match(patient_text, [c.label, *c.aliases])
            ]
            matching = matching[:8]
            if not matching:
                raise HarnessError("no_reference_concepts")
            reference_request = ReferenceRetrievalRequest(
                corpus_id=request.reference_options.corpus_id,
                corpus_version=request.reference_options.corpus_version,
                mode=request.reference_options.mode,
                query=" ".join(c.label for c in matching)[:512],
                concept_ids=[entity_id(key, "concept", c.concept_id) for c in matching],
            )
        return self.store.create(
            WorkflowState(
                context=WorkflowContext(
                    reference_request=reference_request,
                    workflow_id=workflow_id,
                    patient_id=patient_id,
                    trace_id=uuid4(),
                    actor_id=actor_id,
                    synthetic=synthetic,
                    as_of=request.as_of,
                    source_snapshot_sha256=snapshot.fingerprint,
                    agent_input=request.agent_input,
                ),
                revision_of=request.revision_of,
                workflow_name=definition.name,
                workflow_version=definition.version,
                definition_sha256=definition.fingerprint(),
                idempotency_key=request.idempotency_key,
                request_sha256=request_sha,
                policy=definition.policy,
                created_at=now,
                updated_at=now,
            )
        )

    async def checkpoint(
        self, context: WorkflowContext, artifacts: list[StepArtifact]
    ) -> VerificationReport:
        def verify() -> VerificationReport:
            self._snapshot(context)
            evidence: dict[UUID, RetrievedEvidence] = {}
            claims: list[VerificationClaim] = []
            for artifact in artifacts:
                if artifact.verification_request is not None:
                    if artifact.verification_request.options.as_of != context.as_of:
                        raise HarnessError("inconsistent_evidence")
                    actual = self.verification.verify(
                        context.patient_id, artifact.verification_request
                    )
                    actual = self._with_reference_report(context, artifacts, actual)
                    if actual != artifact.verification_report:
                        raise HarnessError("inconsistent_evidence")
                    if actual.reference_integrity != "passed":
                        self._snapshot(context)
                        return actual
                claims.extend(artifact.claims)
                for item in artifact.evidence:
                    if item.evidence_id in evidence:
                        derived = {
                            "retrieval_methods",
                            "retrieval_score",
                            "contributions",
                            "graph_relationships",
                        }
                        if item.model_dump(exclude=derived) != evidence[
                            item.evidence_id
                        ].model_dump(exclude=derived):
                            raise HarnessError("inconsistent_evidence")
                    evidence[item.evidence_id] = item
            request = VerificationRequest(
                options=VerificationOptions(as_of=context.as_of, coverage="partial"),
                evidence=[
                    EvidenceReference.from_evidence(item)
                    for _, item in sorted(evidence.items(), key=lambda pair: str(pair[0]))
                ],
                claims=claims,
            )
            report = self.verification.verify(context.patient_id, request)
            report = self._with_reference_report(context, artifacts, report)
            self._snapshot(context)
            return report

        return await asyncio.to_thread(verify)

    def _with_reference_report(
        self, context: WorkflowContext, artifacts: list[StepArtifact], report: VerificationReport
    ) -> VerificationReport:
        responses = [a.reference_retrieval for a in artifacts if a.reference_retrieval is not None]
        if not responses:
            return report
        if (
            context.reference_request is None
            or self.reference_verifier is None
            or any(r.request != context.reference_request for r in responses)
        ):
            raise HarnessError("inconsistent_evidence")
        if any(r != responses[0] for r in responses[1:]):
            raise HarnessError("inconsistent_evidence")
        patients = {i.evidence_id: i for a in artifacts for i in a.evidence}
        analysis = next(
            (
                a.synthesis.reference_analysis
                for a in artifacts
                if a.synthesis is not None and a.synthesis.reference_analysis is not None
            ),
            None,
        )
        reference_report = self.reference_verifier.verify(
            context.patient_id, list(patients.values()), responses[0], analysis, as_of=context.as_of
        )
        return report.model_copy(
            update={
                "reference_report": reference_report,
                "report_id": uuid5(report.report_id, str(reference_report.report_id)),
                "reference_integrity": "failed"
                if reference_report.reference_integrity == "failed"
                else report.reference_integrity,
                "outcome": "rejected"
                if reference_report.reference_integrity == "failed"
                else report.outcome,
            }
        )
