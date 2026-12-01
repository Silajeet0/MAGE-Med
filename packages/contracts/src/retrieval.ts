import type { AssertionType, DataModality, VerificationStatus } from "./index";

export type RetrievalMode = "vector_only" | "graph_only" | "hybrid";
export type RetrievalMethod = "structured" | "keyword" | "vector" | "graph";

export interface RetrievalLimits {
  top_k: number;
  structured: number;
  keyword: number;
  vector: number;
  graph: number;
  graph_seeds: number;
  graph_hops: 1 | 2;
}

export interface RetrievalWeights {
  structured: number;
  keyword: number;
  vector: number;
  graph: number;
}

export interface RetrievalRequest {
  query: string;
  mode?: RetrievalMode;
  index_id?: string | null;
  encounter_id?: string | null;
  date_from?: string | null;
  date_to?: string | null;
  include_unknown_time?: boolean;
  limits?: Partial<RetrievalLimits>;
  weights?: Partial<RetrievalWeights>;
  rrf_k?: number;
}

export interface RetrievalSource {
  record_id: string;
  record_type: string;
  document_id: string | null;
  chunk_id: string | null;
  source_artifact_id: string;
  source_locator: string;
  artifact_sha256: string;
  content_sha256: string;
  resource_type: string | null;
  resource_id: string | null;
  import_manifest_id: string;
  dataset_id: string;
  dataset_version: string;
  provenance_href: string;
  content_href: string;
  start_offset: number | null;
  end_offset: number | null;
  original_start_offset: number | null;
  original_end_offset: number | null;
  chunker_version: string | null;
  section: string | null;
  source_verified: true;
}

export interface RetrievedRelationship {
  relationship_id: string;
  relationship_type: string;
  source_id: string;
  target_id: string;
  patient_id: string;
  source_artifact_id: string;
  provenance_id: string;
  assertion_type: AssertionType;
  verification_status: VerificationStatus;
  causal: false;
}

export interface RetrievalContribution {
  method: RetrievalMethod;
  rank: number;
  raw_score: number;
  normalized_score: number;
  fusion_contribution: number;
}

export interface RetrievedEvidence {
  evidence_id: string;
  patient_id: string;
  encounter_id: string | null;
  content: string | null;
  structured_fact: Record<string, unknown> | null;
  source: RetrievalSource;
  modality: DataModality;
  timestamp: string | null;
  timestamp_basis: "clinical_event_time" | "unknown";
  recorded_time: string | null;
  imported_at: string;
  assertion_type: AssertionType;
  synthetic: boolean;
  retrieval_methods: RetrievalMethod[];
  retrieval_score: number;
  contributions: RetrievalContribution[];
  graph_relationships: RetrievedRelationship[];
  stance: "unassessed";
}

export interface RetrievalMethodStatus {
  method: RetrievalMethod;
  status: "available" | "degraded" | "unavailable" | "not_run";
  candidate_count: number;
  latency_ms: number;
  reason: string | null;
}

export interface RetrievalResponse {
  schema_version: "1.0.0";
  pipeline_version: "patient-graphrag-1.0.0";
  patient_id: string;
  mode: RetrievalMode;
  status: "available" | "degraded" | "unavailable";
  normalized_query: string;
  query_terms: string[];
  query_processing_version: "unicode-lexical-1.0.0";
  filters: Record<string, unknown>;
  limits: RetrievalLimits;
  weights: RetrievalWeights;
  rrf_k: number;
  index_id: string | null;
  source_fingerprint: string;
  score_kind: "weighted_rrf_normalized_not_clinical_probability";
  results: RetrievedEvidence[];
  methods: RetrievalMethodStatus[];
  supporting: string[];
  contradicting: string[];
  stance_assessment: "not_performed";
  stale: string[];
  missing: string[];
  rejected_graph_paths: number;
  elapsed_ms: number;
  review_status: "pending_clinician_review";
}
