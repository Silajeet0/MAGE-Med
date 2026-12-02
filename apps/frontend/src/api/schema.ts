// Generated from the local FastAPI OpenAPI schema. See scripts/generate_ui_contracts.py.
export interface ImportPage {
  items: ImportSummary[];
  total: number;
  limit: number;
  offset: number;
}
export interface NotePage {
  patient_id: string;
  items: NoteReference[];
  page: PageInfo;
}
export interface PatientDetail {
  patient_id: string;
  identifiers?: Identifier[];
  family_name?: string | null;
  given_names?: string[];
  birth_date?: string | null;
  administrative_gender?: string | null;
  active?: boolean | null;
  imported_at: string;
  source: SourceLink;
  encounter_count: number;
  condition_count: number;
  observation_count: number;
  medication_request_count: number;
  allergy_count: number;
  note_count: number;
}
export interface PatientPage {
  items: PatientSummary[];
  page: PageInfo;
}
export interface SourceProvenance {
  source_artifact_id: string;
  source_format: SourceFormat;
  source_locator: string;
  original_filename?: string | null;
  media_type: string;
  sha256: string;
  imported_at: string;
  synthetic: boolean;
  raw_content?: Record<string, unknown> | unknown[] | string | null;
  import_diagnostic?: ImportDiagnostic | null;
  mappings?: SourceMappingView[];
  normalized_records?: SourceRecordReference[];
}
export interface TimelinePage {
  patient_id: string;
  items: TimelineEntry[];
  page: PageInfo;
}
export interface ImportSummary {
  import_id: string;
  dataset_id: string;
  dataset_version: string;
  source_format: SourceFormat;
  status: ImportStatus;
  synthetic: boolean;
}
export interface NoteReference {
  note_id: string;
  patient_id: string;
  encounter_id?: string | null;
  note_type: NoteType;
  title?: string | null;
  authored_at?: string | null;
  recorded_time?: string | null;
  imported_at: string;
  author_reference?: string | null;
  source_label?: string | null;
  content_origin: NoteContentOrigin;
  chunk_count: number;
  source: SourceLink;
  synthetic?: boolean | null;
  dataset_id?: string | null;
  source_note_id?: string | null;
}
export interface PageInfo {
  page: number;
  page_size: number;
  total: number;
}
export interface Identifier {
  system?: string | null;
  value: string;
}
export interface SourceLink {
  source_artifact_id: string;
  source_locator: string;
  resource_type?: string | null;
  resource_id?: string | null;
  provenance_href: string;
}
export interface PatientSummary {
  patient_id: string;
  identifiers?: Identifier[];
  family_name?: string | null;
  given_names?: string[];
  birth_date?: string | null;
  administrative_gender?: string | null;
  active?: boolean | null;
  imported_at: string;
  source: SourceLink;
}
export interface ImportDiagnostic {
  manifest_id: string;
  dataset_id: string;
  dataset_version: string;
  status: ImportStatus;
  importer_name: string;
  importer_version: string;
  record_counts: Record<string, unknown>;
  idempotency_key: string;
  duplicate_normalized_mappings?: number;
  replay_attempts_persisted?: boolean;
}
export type SourceFormat = "fhir_r4_json" | "json" | "csv" | "txt";
export interface SourceMappingView {
  source_key: string;
  resource_type?: string | null;
  resource_id?: string | null;
  normalized_type?: string | null;
  normalized_id?: string | null;
  outcome_status: string;
  issues: string[];
}
export interface SourceRecordReference {
  record_type: string;
  record_id: string;
  patient_id?: string | null;
  encounter_id?: string | null;
}
export interface TimelineEntry {
  record_id: string;
  record_type: TimelineRecordType;
  patient_id: string;
  encounter_id?: string | null;
  event_time?: string | string | null;
  recorded_time?: string | null;
  imported_at: string;
  sort_time_basis: string;
  assertion_type: AssertionType;
  value_state: ValueState;
  missing_fields?: string[];
  details: TimelineDetails;
  source: SourceLink;
}
export type ImportStatus = "pending" | "succeeded" | "failed";
export type NoteContentOrigin =
  "direct_file" | "fhir_embedded" | "fhir_local_file";
export type NoteType =
  "consultation" | "clinical_history" | "progress" | "clinical_narrative";
export type AssertionType =
  | "observed"
  | "extracted"
  | "model_inferred"
  | "hypothesized"
  | "clinician_confirmed"
  | "clinician_rejected";
export interface TimelineDetails {
  code?: CodeableConcept | null;
  status?: string | null;
  secondary_status?: CodeableConcept | null;
  value_quantity?: string | null;
  value_unit?: string | null;
  value_unit_system?: string | null;
  value_unit_code?: string | null;
  value_text?: string | null;
  data_absent_reason?: CodeableConcept | null;
  reference_range?: ReferenceRange[];
  period_start?: string | null;
  period_end?: string | null;
  authored_on?: string | null;
  dosage_text?: string | null;
  title?: string | null;
  note_type?: NoteType | null;
  content_origin?: NoteContentOrigin | null;
  chunk_count?: number | null;
}
export type TimelineRecordType =
  | "encounter"
  | "condition"
  | "observation"
  | "medication_request"
  | "allergy"
  | "clinical_note";
export type ValueState = "observed" | "observed_negative" | "missing";
export interface CodeableConcept {
  system?: string | null;
  code?: string | null;
  display?: string | null;
  version?: string | null;
  text?: string | null;
}
export interface ReferenceRange {
  low?: string | null;
  high?: string | null;
  unit?: string | null;
  unit_system?: string | null;
  unit_code?: string | null;
  text?: string | null;
}
