import type {
  ReferenceRetrievalRequest,
  ReferenceRetrievalResponse,
  ReferenceWorkflowOptions,
} from "./reference";
import type { RetrievedEvidence } from "./retrieval";
import type { VerificationClaim, VerificationReport } from "./verification";
import type { McpToolName } from "./mcp";
import type { AgentInput, AgentRole, SpecializedAgentResult } from "./agents";
import type { VerificationRequest } from "./verification";
import type { SynthesisResponse } from "./generation";
import type { ClinicalReviewPacket } from "./intelligence";

export type OperationName =
  "generate_clinical_synthesis" | "compose_clinician_review_packet";

export type ExecutionStatus =
  | "PENDING"
  | "RUNNING"
  | "VERIFYING"
  | "AWAITING_REVIEW"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED";
export type AgentName = AgentRole;
export type ToolName =
  | "read_structured_records"
  | "read_clinical_notes"
  | "retrieve_evidence"
  | "read_reference_evidence"
  | "verify_evidence"
  | McpToolName;

export interface ExecutionPolicy {
  max_steps: number;
  max_tool_calls: number;
  max_tokens: number;
  timeout_seconds: number;
  step_timeout_seconds: number;
  retry_limit: number;
}

export interface WorkflowContext {
  reference_request?: ReferenceRetrievalRequest | null;
  schema_version: "1.0.0";
  workflow_id: string;
  patient_id: string;
  trace_id: string;
  actor_id: string;
  purpose: "research_review";
  synthetic: boolean;
  as_of: string;
  source_snapshot_sha256: string;
  agent_input: AgentInput;
}

export interface ToolPermission {
  tool: ToolName;
  agent: AgentName | null;
  operation: "read";
  purpose: "research_review";
  max_calls: number;
}

export interface AgentTask {
  task_id: string;
  workflow_id: string;
  patient_id: string;
  trace_id: string;
  agent: AgentName;
  step_id: string;
  purpose: "research_review";
  input_evidence_ids: string[];
  remaining_tokens: number;
  as_of: string | null;
  deadline_at: string | null;
  agent_input: AgentInput;
}

export interface StepArtifact {
  reference_retrieval?: ReferenceRetrievalResponse | null;
  review_event?: ReviewHistoryEntry | null;
  evidence: RetrievedEvidence[];
  claims: VerificationClaim[];
  model_generated: boolean;
  assertion_class: "extracted" | "model_inferred" | "hypothesized";
  tokens_used: number;
  review_status: "pending_clinician_review";
  agent_output: SpecializedAgentResult | null;
  verification_report: VerificationReport | null;
  verification_request: VerificationRequest | null;
  synthesis: SynthesisResponse | null;
  review_packet: ClinicalReviewPacket | null;
}

export interface AgentResult extends StepArtifact {
  task_id: string;
  workflow_id: string;
  patient_id: string;
  agent: AgentName;
}

export interface WorkflowState {
  revision_of?: string | null;
  schema_version: "1.0.0";
  context: WorkflowContext;
  workflow_name: string;
  workflow_version: string;
  definition_sha256: string;
  idempotency_key: string;
  request_sha256: string;
  policy: ExecutionPolicy;
  status: ExecutionStatus;
  revision: number;
  next_step: number;
  steps_used: number;
  tool_calls: number;
  tokens_used: number;
  permission_calls: Record<string, number>;
  tokens_reserved: number;
  token_usage_status: "not_used" | "complete" | "incomplete";
  created_at: string;
  updated_at: string;
  deadline_at: string | null;
  error_code: string | null;
}

export interface ExecutionTrace {
  workflow_id: string;
  trace_id: string;
  sequence: number;
  timestamp: string;
  event:
    | "created"
    | "state_changed"
    | "tool_started"
    | "tool_finished"
    | "agent_started"
    | "agent_finished"
    | "operation_started"
    | "operation_finished"
    | "operation_failed"
    | "retry"
    | "checkpoint"
    | "policy_denied"
    | "review_accepted"
    | "review_rejected"
    | "review_revision_requested"
    | "interrupted"
    | "mcp_discovered"
    | "mcp_client_call"
    | "mcp_server_call"
    | "a2a_discovered"
    | "a2a_submitted"
    | "a2a_input_required"
    | "a2a_resumed"
    | "a2a_task_status"
    | "a2a_completed"
    | "a2a_cancelled"
    | "a2a_failed";
  state: ExecutionStatus;
  step_id: string | null;
  agent: AgentName | null;
  tool: ToolName | null;
  operation: OperationName | null;
  attempt: number | null;
  error_code: string | null;
  elapsed_ms: number | null;
  artifact_sha256: string | null;
  actor_sha256: string | null;
  mcp_tool: McpToolName | null;
  protocol_version: string | null;
  transport: "mcp_streamable_http" | "a2a_jsonrpc" | null;
  a2a_task_id: string | null;
  a2a_message_id?: string | null;
  mcp_call_id?: string | null;
  retrieval_elapsed_ms?: number | null;
  retrieval_index_id?: string | null;
  retrieval_mode?: "vector_only" | "graph_only" | "hybrid" | null;
  a2a_state: string | null;
}

export interface ReviewRequest {
  comment?: string;
  review_id: string;
  workflow_id: string;
  patient_id: string;
  report_id: string;
  status: "pending" | "accepted" | "rejected" | "revision_requested";
  requested_at: string;
  decided_at: string | null;
  decided_by: string | null;
  scope: "research_packet_only_no_clinical_record_promotion";
}

export interface WorkflowView {
  state: WorkflowState;
  review: ReviewRequest | null;
  verification: VerificationReport | null;
  review_packet: ClinicalReviewPacket | null;
}

export interface CreateWorkflowRequest {
  reference_options?: ReferenceWorkflowOptions | null;
  revision_of?: string | null;
  workflow_name?:
    | "source_review"
    | "mcp_source_review"
    | "clinical_context"
    | "medical_evidence"
    | "verification"
    | "three_agent_review"
    | "clinical_intelligence"
    | "clinical_intelligence_reference";
  clinician_question?: string | null;
  agent_input?: AgentInput;
  idempotency_key: string;
  as_of: string;
}

export interface ReviewDecision {
  review_id: string;
  decision: "accept" | "reject" | "APPROVE" | "REJECT" | "REQUEST_REVISION";
  comment?: string;
}

export interface ReviewHistoryEntry {
  review_id: string;
  workflow_id: string;
  patient_id: string;
  reviewer_id: string;
  decision: "APPROVE" | "REJECT" | "REQUEST_REVISION";
  comment: string;
  decided_at: string;
  report_id: string;
  artifact_sha256: string;
  revision_of: string | null;
  scope: "research_packet_only_no_clinical_record_promotion";
}

export interface WorkflowPage {
  items: WorkflowState[];
  total: number;
  limit: number;
  offset: number;
}
