export interface EmbeddingModelSpec {
  model_id: string;
  revision: string;
  license: string;
  dimensions: number;
  max_sequence_tokens: number;
  device: "cpu";
  normalization: "l2";
  preprocessing: "token-window-weighted-mean-l2-v1";
  task: "semantic_similarity";
}

export interface EmbeddingScope {
  kind: "patient" | "reference";
  patient_id: string | null;
  corpus_id: string | null;
  corpus_version: string | null;
}

export interface EmbeddingSource {
  source_id: string;
  document_id: string;
  source_kind: "clinical_note_chunk" | "document" | "evidence_document";
  sha256: string;
  document_sha256: string | null;
  source_artifact_id: string | null;
  source_locator: string;
  chunker_version: string;
  start_offset: number;
  end_offset: number;
  original_start_offset: number | null;
  original_end_offset: number | null;
  synthetic: boolean;
  section: string | null;
  title: string | null;
  publisher: string | null;
  document_version: string | null;
  publication_date: string | null;
  license: string | null;
}

export interface EmbeddingIndexManifest {
  schema_version: "1.0.0";
  index_id: string;
  scope: EmbeddingScope;
  model: EmbeddingModelSpec;
  source_fingerprint: string;
  created_at: string;
  index_type: "IndexFlatIP";
  score_kind: "cosine_similarity_not_clinical_probability";
  faiss_sha256: string;
  vector_count: number;
  sources: EmbeddingSource[];
  window_counts: number[];
  library_versions: Record<string, string>;
  batch_size: number;
  cpu_threads: number;
  inference_ms: number;
  model_load_ms: number;
}

export interface EmbeddingIndexReport {
  manifest: EmbeddingIndexManifest;
  reused: boolean;
}

export interface EmbeddingSearchRequest {
  index_id: string;
  query: string;
  top_k?: number;
}

export interface EmbeddingMatch {
  rank: number;
  score: number;
  source: EmbeddingSource;
  text: string;
}

export interface EmbeddingSearchResponse {
  index_id: string;
  model: EmbeddingModelSpec;
  review_status: "pending_clinician_review";
  score_kind: "cosine_similarity_not_clinical_probability";
  inference_ms: number;
  matches: EmbeddingMatch[];
}

export interface EmbeddingModelStatus {
  model: EmbeddingModelSpec;
  status: "unavailable" | "cached_not_loaded" | "loaded";
  offline_inference: true;
  training_enabled: false;
}

export interface ReferenceDocumentInput {
  source_id: string;
  kind?: "document" | "evidence_document";
  embedding_granularity?: "document" | "chunks";
  title: string;
  publisher: string;
  source_locator: string;
  version: string;
  publication_date?: string | null;
  license: "CC0-1.0" | "CC-BY-4.0" | "CC-BY-SA-4.0" | "Apache-2.0" | "MIT";
  text: string;
  synthetic?: boolean;
}

export interface ReferenceDocumentsRequest {
  corpus_id: string;
  corpus_version: string;
  documents: ReferenceDocumentInput[];
}

export interface ReferenceDocumentsResponse {
  corpus_id: string;
  corpus_version: string;
  document_ids: string[];
  chunk_count: number;
  reused: boolean;
}
