import type { UnifiedEvidencePackage } from "./reference";
import type {
  ClinicalContextResult,
  MedicalEvidenceResult,
  VerificationAgentResult,
} from "./agents";
import type { SynthesisResponse } from "./generation";
import type { RetrievedEvidence } from "./retrieval";
import type { VerificationIssue, VerificationReport } from "./verification";

export interface ClinicalReviewPacket {
  evidence_package?: UnifiedEvidencePackage | null;
  schema_version: "1.0.0";
  workflow_id: string;
  patient_id: string;
  trace_id: string;
  clinician_question: string;
  purpose: "research_review";
  synthetic: boolean;
  as_of: string;
  source_snapshot_sha256: string;
  clinical_context: ClinicalContextResult;
  medical_evidence: MedicalEvidenceResult;
  generation: SynthesisResponse;
  verification_agent: VerificationAgentResult;
  verification: VerificationReport;
  evidence: RetrievedEvidence[];
  missing_information: string[];
  unsupported_claim_ids: string[];
  human_review_claim_ids: string[];
  verification_warnings: VerificationIssue[];
  model_generated: true;
  assertion_class: "model_inferred";
  review_required: true;
  review_status: "pending_clinician_review";
}
