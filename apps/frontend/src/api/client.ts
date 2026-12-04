import type {
  GraphExploreRequest,
  GraphExploreResponse,
} from "@mage-med/contracts";
import type {
  WorkflowObservation,
  OperationsSummary,
} from "@mage-med/contracts";
import type { ReferenceWorkflowOptions } from "@mage-med/contracts";
import type {
  Principal,
  TokenResponse,
  WorkflowView,
  WorkflowState,
  WorkflowPage,
  ClinicalNoteResponse,
  ExecutionTrace,
  ReviewHistoryEntry,
  ReviewDecision,
  AgentStatus,
  HealthResponse,
  LLMAvailability,
  GraphView,
} from "@mage-med/contracts";
import type {
  PatientPage,
  PatientDetail,
  TimelinePage,
  NotePage,
  SourceProvenance,
  ImportPage,
} from "./schema";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public requestId: string | null = null,
  ) {
    super(message);
  }
}
export const apiBase = import.meta.env.VITE_API_BASE_URL ?? "";
export class ApiClient {
  constructor(
    private token: string | null,
    private expired: () => void = () => {},
    private transport: typeof fetch = fetch,
  ) {}
  async read<T>(
    path: string,
    options: RequestInit = {},
    patient?: string,
    acceptedStatus?: number,
  ): Promise<T> {
    if (!path.startsWith("/api/v1/"))
      throw new Error("Only local application API paths are permitted");
    const headers = new Headers(options.headers);
    headers.set("Accept", "application/json");
    if (this.token) headers.set("Authorization", `Bearer ${this.token}`);
    if (patient) headers.set("X-Patient-Scope", patient);
    if (options.body) headers.set("Content-Type", "application/json");
    // Browser fetch requires the Window receiver; injected transports also receive it.
    const response = await this.transport.call(globalThis, apiBase + path, {
      ...options,
      headers,
    });
    let payload: unknown;
    try {
      payload = await response.json();
    } catch {
      throw new ApiError(
        502,
        "Backend returned invalid JSON",
        response.headers.get("X-Request-ID"),
      );
    }
    if (!response.ok && response.status !== acceptedStatus) {
      if (response.status === 401 && this.token) this.expired();
      const error =
        payload && typeof payload === "object" && "error" in payload
          ? payload.error
          : null;
      const message =
        error &&
        typeof error === "object" &&
        "message" in error &&
        typeof error.message === "string"
          ? error.message
          : `Request failed (${response.status})`;
      throw new ApiError(
        response.status,
        message,
        response.headers.get("X-Request-ID"),
      );
    }
    if (!payload || typeof payload !== "object")
      throw new ApiError(502, "Invalid API response");
    // Isolated JSON boundary: DTOs follow OpenAPI; all content renders as escaped text.
    return payload as T;
  }
  login(username: string, password: string) {
    return this.read<TokenResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
  }
  me() {
    return this.read<Principal>("/api/v1/auth/me");
  }
  logout() {
    return this.read("/api/v1/auth/logout", { method: "POST" });
  }
  patients(page = 1, signal?: AbortSignal) {
    return this.read<PatientPage>(
      `/api/v1/patients?page=${page}&page_size=25`,
      signal ? { signal } : {},
    );
  }
  patient(id: string, signal: AbortSignal) {
    return this.read<PatientDetail>(`/api/v1/patients/${id}`, { signal }, id);
  }
  timeline(id: string, query: string, signal: AbortSignal) {
    return this.read<TimelinePage>(
      `/api/v1/patients/${id}/timeline?${query}`,
      { signal },
      id,
    );
  }
  notes(id: string, page: number, signal: AbortSignal, encounter = "") {
    const filter = encounter
      ? `&encounter_id=${encodeURIComponent(encounter)}`
      : "";
    return this.read<NotePage>(
      `/api/v1/patients/${id}/notes?page=${page}&page_size=25${filter}`,
      { signal },
      id,
    );
  }
  note(id: string, note: string, signal: AbortSignal) {
    return this.read<ClinicalNoteResponse>(
      `/api/v1/patients/${id}/notes/${note}`,
      { signal },
      id,
    );
  }
  source(
    id: string,
    source: string,
    signal: AbortSignal,
    includeContent = false,
  ) {
    return this.read<SourceProvenance>(
      `/api/v1/sources/${source}?patient_id=${id}${includeContent ? "&include_content=true" : ""}`,
      { signal },
      id,
    );
  }
  imports(signal: AbortSignal) {
    return this.read<ImportPage>("/api/v1/imports?limit=10", { signal });
  }
  health(signal: AbortSignal) {
    return this.read<HealthResponse>(
      "/api/v1/operations/health",
      { signal },
      undefined,
      503,
    );
  }
  agents(signal: AbortSignal) {
    return this.read<AgentStatus>("/api/v1/agents/status", { signal });
  }
  llm(signal: AbortSignal) {
    return this.read<LLMAvailability>("/api/v1/llm/status", { signal });
  }
  explore(id: string, request: GraphExploreRequest, signal: AbortSignal) {
    return this.read<GraphExploreResponse>(
      `/api/v1/patients/${id}/graph/explore`,
      { method: "POST", body: JSON.stringify(request), signal },
      id,
    );
  }
  graph(id: string, signal: AbortSignal) {
    return this.read<GraphView>(
      `/api/v1/patients/${id}/graph?limit=100`,
      { signal },
      id,
    );
  }
  runs(id: string, signal: AbortSignal) {
    return this.read<WorkflowPage>(
      `/api/v1/patients/${id}/runs?limit=20`,
      { signal },
      id,
    );
  }
  run(id: string, run: string, signal?: AbortSignal) {
    return this.read<WorkflowView>(
      `/api/v1/patients/${id}/runs/${run}`,
      signal ? { signal } : {},
      id,
    );
  }
  trace(id: string, run: string, signal: AbortSignal) {
    return this.read<ExecutionTrace[]>(
      `/api/v1/patients/${id}/runs/${run}/trace`,
      { signal },
      id,
    );
  }
  operations(id: string, signal: AbortSignal) {
    return this.read<OperationsSummary>(
      `/api/v1/patients/${id}/operations?hours=24`,
      { signal },
      id,
    );
  }
  lineage(id: string, run: string, signal: AbortSignal) {
    return this.read<WorkflowObservation>(
      `/api/v1/patients/${id}/runs/${run}/lineage`,
      { signal },
      id,
    );
  }
  history(id: string, run: string, signal: AbortSignal) {
    return this.read<ReviewHistoryEntry[]>(
      `/api/v1/patients/${id}/runs/${run}/review-history`,
      { signal },
      id,
    );
  }
  create(
    id: string,
    question: string,
    revision?: string,
    reference?: ReferenceWorkflowOptions,
  ) {
    return this.read<WorkflowState>(
      `/api/v1/patients/${id}/runs`,
      {
        method: "POST",
        body: JSON.stringify({
          workflow_name: reference
            ? "clinical_intelligence_reference"
            : "clinical_intelligence",
          ...(reference ? { reference_options: reference } : {}),
          clinician_question: question,
          idempotency_key: crypto.randomUUID(),
          as_of: new Date().toISOString(),
          ...(revision ? { revision_of: revision } : {}),
        }),
      },
      id,
    );
  }
  start(id: string, run: string) {
    return this.read<WorkflowState>(
      `/api/v1/patients/${id}/runs/${run}/start`,
      { method: "POST" },
      id,
    );
  }
  cancel(id: string, run: string) {
    return this.read<WorkflowState>(
      `/api/v1/patients/${id}/runs/${run}/cancel`,
      { method: "POST" },
      id,
    );
  }
  review(id: string, run: string, decision: ReviewDecision) {
    return this.read<WorkflowState>(
      `/api/v1/patients/${id}/runs/${run}/review`,
      { method: "POST", body: JSON.stringify(decision) },
      id,
    );
  }
}
