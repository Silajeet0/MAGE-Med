import type { McpToolName } from "./mcp";
import type {
  EvidenceReference,
  VerificationClaim,
  VerificationReport,
} from "./verification";

export type AgentRole =
  "clinical_context_agent" | "medical_evidence_agent" | "verification_agent";
export interface AgentInput {
  query?: string;
  focus?: VerificationClaim | null;
  references?: EvidenceReference[];
  claims?: VerificationClaim[];
}
export interface AgentRequest {
  schema_version: "2.0.0";
  task_id: string;
  workflow_id: string;
  patient_id: string;
  trace_id: string;
  as_of: string;
}
export interface ClinicalContextRequest extends AgentRequest {
  agent: "clinical_context_agent";
}
export interface MedicalEvidenceRequest extends AgentRequest {
  agent: "medical_evidence_agent";
  query: string;
  focus: VerificationClaim | null;
}
export interface VerificationAgentRequest extends AgentRequest {
  agent: "verification_agent";
  references: EvidenceReference[];
  claims: VerificationClaim[];
}
export interface AgentOutput extends AgentRequest {
  status: "completed" | "abstained" | "rejected";
  evidence_ids: string[];
  claim_ids: string[];
  missing_information: string[];
  limitations: string[];
  review_status: "pending_clinician_review";
}
export interface ClinicalContextResult extends AgentOutput {
  agent: "clinical_context_agent";
  summary_kind: "chronological_source_index";
  timeline: Array<{
    evidence_id: string;
    claim_id: string;
    timestamp: string | null;
    record_type: string;
    source_locator: string;
    interpretation: "exact_source_content_no_diagnosis";
  }>;
}
export interface MedicalEvidenceResult extends AgentOutput {
  reference_scope?: { corpus_id: string; corpus_version: string } | null;
  reference_evidence_ids?: string[];
  agent: "medical_evidence_agent";
  query: string;
  focus: VerificationClaim | null;
  corpus: "patient_clinical_records_and_notes" | "external_reference";
  supporting: string[];
  potentially_contradictory: string[];
  unassessed: string[];
  contradiction_rule_ids: string[];
  stance_basis: "exact_correspondence_and_conservative_rules";
}
export interface VerificationAgentResult extends AgentOutput {
  agent: "verification_agent";
  report: VerificationReport;
}
export type SpecializedAgentResult =
  ClinicalContextResult | MedicalEvidenceResult | VerificationAgentResult;
export interface AgentCapability {
  schema_version: "2.0.0" | "3.0.0";
  agent: AgentRole;
  request_schema: string;
  result_schema: string;
  allowed_mcp_tools: McpToolName[];
  allowed_local_tools: Array<"verify_evidence">;
  max_tool_calls: number;
  max_output_evidence: number;
  timeout_seconds: number;
  retry_limit: 0;
  model_required: false;
  failure_states: string[];
  review_required: true;
  execution_transport: "local" | "a2a_jsonrpc";
}
