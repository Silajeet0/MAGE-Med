/** Local prototype account wire contracts. Keep bearer tokens in memory. */
export type Role = "Clinician" | "Researcher" | "Admin";
export interface Principal {
  user_id: string;
  username: string;
  role: Role;
  patient_ids: string[];
}
export interface LoginRequest {
  username: string;
  password: string;
}
export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
}
export interface PermissionUpdate {
  role: Role;
  patient_ids: string[];
  disabled?: boolean;
}
export interface AccessAudit {
  event_id: string;
  timestamp: string;
  request_id: string;
  actor_sha256: string | null;
  patient_sha256: string | null;
  event:
    | "access_granted"
    | "access_denied"
    | "login_success"
    | "login_failed"
    | "permissions_changed"
    | "logout";
}
export interface AuditPage {
  items: AccessAudit[];
  limit: number;
  offset: number;
}
export interface AgentStatus {
  clinical_context: "registered";
  verification: "registered";
  medical_evidence: "available" | "unavailable";
  mcp: "requires_scoped_workflow_invocation";
}
export interface GraphNodeSummary {
  id: string;
  kind: string;
  tier: string;
  event_time: string | null;
  assertion_type: string;
  source_artifact_id: string | null;
}
export interface GraphLinkSummary {
  id: string;
  source: string;
  target: string;
  type: string;
  assertion_type: string;
}
export interface GraphView {
  patient_id: string;
  nodes: GraphNodeSummary[];
  links: GraphLinkSummary[];
  limit: number;
  coverage: "bounded_projection";
}
