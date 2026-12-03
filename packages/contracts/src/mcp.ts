import type { ReferenceRetrievalRequest } from "./reference";

export type McpToolName =
  | "get_patient_summary"
  | "get_patient_observations"
  | "get_patient_notes"
  | "query_patient_knowledge_graph"
  | "search_clinical_evidence";

export interface McpPatientToolInput {
  patient_id: string;
  limit?: number;
}

export interface McpEvidenceToolInput extends McpPatientToolInput {
  reference_request?: ReferenceRetrievalRequest | null;
  query: string;
  date_from?: string | null;
  date_to?: string | null;
}

export interface McpDiscoveredTool {
  name: McpToolName;
  inputSchema: Record<string, unknown>;
  outputSchema: Record<string, unknown>;
  annotations: {
    readOnlyHint: true;
    destructiveHint: false;
    idempotentHint: true;
    openWorldHint: false;
  };
}
