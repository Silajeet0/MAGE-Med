import type { ReferenceAnalysis, UnifiedEvidencePackage } from "./reference";
import type { RetrievedEvidence, RetrievalRequest } from "./retrieval";
import type { VerificationReport } from "./verification";

export interface GroundedFinding {
  evidence_id: string;
  quote: string;
}

export interface CandidateExplanation {
  candidate: GroundedFinding;
  basis: GroundedFinding[];
  status: "unverified_hypothesis";
  is_diagnosis: false;
}

export interface PotentialConflict {
  first: GroundedFinding;
  second: GroundedFinding;
  status: "potential_conflict_requires_review";
}

export interface ClinicalSynthesis {
  patient_summary: GroundedFinding[];
  relevant_observations: GroundedFinding[];
  candidate_explanations: CandidateExplanation[];
  supporting_evidence_ids: string[];
  contradictory_evidence: PotentialConflict[];
  missing_information: string[];
  uncertainty: (
    | "source_content_unverified"
    | "limited_retrieval_context"
    | "potential_conflicts_unverified"
    | "clinical_review_required"
  )[];
  review_required: true;
  review_status: "pending_clinician_review";
}

export interface SynthesisRequest {
  retrieval: RetrievalRequest;
}

export interface LLMModelInfo {
  provider: string;
  endpoint: string;
  model: string;
  digest: string;
  runtime_version: string;
  family: string;
  parameter_size: string;
  quantization: string;
  context_length: number;
  license: string;
  license_sha256: string;
}

export interface LLMAvailability {
  status: "available" | "unavailable";
  configured_model: string;
  provider: string;
  model_info: LLMModelInfo | null;
  error_code: string | null;
}

export interface GenerationMetrics {
  attempts: number;
  elapsed_ms: number;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  provider_total_duration_ns: number | null;
  provider_load_duration_ns: number | null;
}

export interface SynthesisResponse {
  reference_analysis?: ReferenceAnalysis | null;
  evidence_package?: UnifiedEvidencePackage | null;
  reference_context_evidence_ids?: string[];
  schema_version: "1.0.0";
  run_id: string;
  patient_id: string;
  generated_at: string;
  synthetic: boolean;
  synthesis: ClinicalSynthesis;
  model_info: LLMModelInfo;
  parameters: Record<string, number>;
  prompt_version: string;
  prompt_sha256: string;
  output_schema_version: "1.0.0";
  output_schema_sha256: string;
  context_sha256: string;
  context_bytes: number;
  context_evidence_ids: string[];
  omitted_evidence_count: number;
  retrieval_status: "available" | "degraded";
  context_origin: "server_retrieval" | "authorized_workflow_artifacts";
  retrieval_source_fingerprint: string;
  evidence: RetrievedEvidence[];
  metrics: GenerationMetrics;
  verification_report?: VerificationReport | null;
  grounding_policy: "exact-source-excerpts-1.0.0";
  review_status: "pending_clinician_review";
}
