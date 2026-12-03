import type { ReferenceVerificationReport } from "./reference";
export interface EvidenceReference {
  evidence_id: string;
  record_id: string;
  record_type:
    | "encounter"
    | "condition"
    | "observation"
    | "medication_request"
    | "allergy"
    | "clinical_note_chunk";
  patient_id?: string | null;
  source_artifact_id?: string | null;
  content_sha256?: string | null;
  artifact_sha256?: string | null;
}

export interface VerificationClaim {
  claim_id: string;
  kind?: "source_quote" | "structured_fact" | "interpretation" | "hypothesis";
  text: string;
  citations?: string[];
  patient_id?: string | null;
  timestamp?: string | null;
  temporality?: "current" | "historical" | "unspecified";
  structured_fact?: Record<string, unknown> | null;
  is_diagnosis?: boolean;
}

export interface VerificationOptions {
  as_of: string;
  window_start?: string | null;
  window_end?: string | null;
  max_observation_age_days?: number | null;
  allow_historical_conditions?: boolean;
  coverage?: "complete_supplied_dataset" | "partial" | "unknown";
}

export interface VerificationRequest {
  options: VerificationOptions;
  evidence: EvidenceReference[];
  claims: VerificationClaim[];
}

export interface VerificationIssue {
  code: string;
  severity: "error" | "warning";
  claim_id: string | null;
  evidence_ids: string[];
  rule_id: string | null;
}

export interface VerificationReport {
  reference_report?: ReferenceVerificationReport | null;
  schema_version: "1.0.0";
  verifier_version: "deterministic-evidence-1.0.0";
  report_id: string;
  patient_id: string;
  options: VerificationOptions;
  context_origin:
    | "caller_declared_selection"
    | "server_retrieval_selection"
    | "versioned_synthetic_fixture";
  outcome: "rejected" | "requires_human_review";
  reference_integrity: "passed" | "failed";
  factual_entailment: "requires_human_review";
  human_review_required: true;
  review_status: "pending_clinician_review";
  input_sha256: string;
  source_snapshot_sha256: string;
  sources: {
    evidence_id: string;
    status:
      | "available"
      | "not_found"
      | "wrong_patient"
      | "identity_mismatch"
      | "version_mismatch"
      | "unavailable";
    source_href: string | null;
    content_sha256: string | null;
  }[];
  claims: {
    claim_id: string;
    outcome: "rejected" | "requires_human_review";
    reference_integrity: "passed" | "failed";
    source_correspondence: "matched" | "not_matched" | "not_determined";
    factual_entailment: "requires_human_review";
    duplicate_of: string | null;
    issue_codes: string[];
  }[];
  issues: VerificationIssue[];
  rules: {
    rule_id: string;
    version: string;
    status: "run" | "failed";
    finding_count: number;
  }[];
}
