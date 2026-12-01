# Genuine independent Medical Evidence A2A service

The main backend keeps Clinical Context and Verification local. Medical Evidence
runs in a separate process under the official A2A SDK. Read [ADR 002](ADR_002_A2A_PATIENT_EVIDENCE.md)
for the explicit patient-mode scope revision and version compatibility.

## Verified SDK

Verified on **2026-11-27** against official documentation and installed source:

- [Official Python SDK](https://github.com/a2aproject/a2a-python),
  [API reference](https://a2a-protocol.org/latest/sdk/python/api/), and
  [v1 migration/API guide](https://github.com/a2aproject/a2a-python/blob/main/docs/migrations/v1_0/README.md).
- [`a2a-sdk==1.3.1`](https://pypi.org/project/a2a-sdk/1.3.1/), released November 17,
  Apache-2.0, Python 3.10+; the project runs Python 3.11. The HTTP-server extra is
  pinned, and `uv.lock` fixes all transitives, including Protobuf and HTTP support.
- Protocol **1.0 JSON-RPC**: `create_agent_card_routes`, `create_jsonrpc_routes`,
  `DefaultRequestHandler`, `AgentExecutor`, `TaskUpdater`, `InMemoryTaskStore`,
  `A2ACardResolver`, `ClientFactory` and `ClientConfig`. The old v0.3 application
  wrappers are not used. Request headers are retained in the SDK context so its
  real `A2A-Version` checks execute correctly.

The SDK serves `GET /.well-known/agent-card.json` and dispatches actual JSON-RPC
`SendMessage`, `GetTask` and `CancelTask` at `/a2a`. Other operations, push
notifications, arbitrary tools and streaming are not exposed in this slice.
The Card advertises one read-only skill, protocol/interface, input/output MIME
type and private bearer capability requirement. It contains no patient content.

## Exchange and permissions

The main harness first sends a minimal prepare task, with no chart or prior
artifacts. The service emits SUBMITTED → WORKING → INPUT_REQUIRED, requesting
exactly `query_patient_knowledge_graph` and `search_clinical_evidence`. The harness
checks that fixed set and invokes its existing approved MCP adapters, preserving
call/time/patient budgets and real MCP trace correlation. It resumes the **same**
A2A task with those bounded, authentic read results. The service validates all
scope fields, performs deterministic evidence analysis and exchanges a typed
artifact, then enters COMPLETED. The client retrieves status through real SDK
GetTask polling; no local function fallback supplies the remote result.

The independent process consumes supplied, authorized evidence through a narrow
adapter. It does not independently call MCP, receive the MCP key or directly read
SQLite/Neo4j/FAISS/Ollama. This preserves the harness as the only orchestrator.
Default request sizes are bounded: 512 KiB typed payload, 1 MiB HTTP body, two
tool results with at most eight evidence items/claims each. Selected patient
facts/notes are labeled patient evidence; **external guidelines/reference-corpus
research are not implemented or claimed**.

Typed models are `EvidenceDelegation`, `DelegationGrant` and the existing
`AgentTask`/`AgentResult` with `MedicalEvidenceResult`. Genuine SDK DataParts carry
a versioned `payload_json` envelope to preserve exact integer/float/bool source
types through Protobuf. This prevents clinically meaningful source mismatches.
Unknown schemas/roles/tools, foreign evidence, changed task identity, forged or
expired credentials and malformed parts are rejected, with sanitized errors.

A separate private HMAC key authenticates the local service capability. The
signature binds payload hash, patient, workflow, task, trace, purpose and expiry,
bounded by the actual workflow deadline. SDK user ownership hashes this scope
for task retrieval/cancellation. It does not rely on UI filtering, patient headers
alone or MCP transport as authorization. This is out-of-band local service
authorization, not a simulated OAuth flow or remote enterprise identity system.
Only literal `http://127.0.0.1:<port>` is supported; proxies/redirects are disabled
and the discovered interface URL must exactly match the configured endpoint.

The client validates returned IDs, source facts/claims and task status, then the
harness independently re-resolves canonical sources. All artifacts remain
pending clinician review. A2A COMPLETED means analysis completed, not clinically
verified, clinician accepted, diagnosed or actionable.

## Start and inspect

Install the frozen workspace, use existing migrations/import/index setup, and
start Neo4j for graph evidence. See [MCP](MCP.md), [embeddings](EMBEDDINGS.md) and
[retrieval](RETRIEVAL.md). No runtime download or index rebuild is hidden in a
tool call. Ollama is optional for this deterministic agent exchange.

Configure private local environment values (never command-line secrets):

```text
MAGE_MED_HARNESS_API_TOKEN=<private harness API token>
MAGE_MED_MCP_SIGNING_KEY=<different private MCP key>
MAGE_MED_A2A_SIGNING_KEY=<different private A2A key, at least 32 characters>
MAGE_MED_A2A_ENDPOINT=http://127.0.0.1:9001
MAGE_MED_A2A_TIMEOUT_SECONDS=60
MAGE_MED_MCP_ENDPOINT=http://127.0.0.1:8000/mcp
MAGE_MED_MCP_TIMEOUT_SECONDS=60
MAGE_MED_HARNESS_STEP_TIMEOUT_SECONDS=60
MAGE_MED_HARNESS_TIMEOUT_SECONDS=180
```

The independent service needs only its A2A key/endpoint/deadline settings, not the
backend API/MCP keys. Start two separate terminals/processes:

```bash
uv sync --all-packages --frozen
uv run uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

```bash
uv run mage-med-evidence-agent
```

Discover the real Card at `http://127.0.0.1:9001/.well-known/agent-card.json`.
Create and execute the existing authenticated `medical_evidence` or
`three_agent_review` workflow using the API in [SPECIALIZED_AGENTS.md](SPECIALIZED_AGENTS.md).
Those workflows now use version **3.0.0** and always delegate over A2A. Context
and Verification remain version 2.0.0/local. A stopped/missing service returns
`a2a_unavailable`, without local Medical Evidence execution or MCP reads.
Missing signing configuration also fails before network reads.

Inspect `/workflows/{workflow_id}/artifacts`, the workflow view and `/trace`.
The trace includes A2A discovery, submitted/input-required/resumed/status/completed
or failure/cancellation events, actual remote task UUID, protocol, role and the
same trace UUID used by MCP. No query, note, claim, patient ID or key is logged.
SDK client/server diagnostics are suppressed to prevent payload debug logging;
no telemetry extra/exporter or global application plugins are configured.

## Lifecycle, outages and limitations

The client has an enclosing timeout and bounded status polling; the server bounds
its analysis. On timeout or harness cancellation the client attempts the genuine
CancelTask operation, with one-second cleanup bound. Only an actual CANCELED
reply is traced as confirmed; an unavailable/expired service can leave remote
cancellation unconfirmed. The harness discards all late results and cannot
revive a failed/cancelled workflow. FAILED/REJECTED/malformed results are explicit
errors, never mock evidence. Task scope prevents another owner from retrieving
or cancelling a task.

The independent SDK task cache is in memory, capped at 128 accepted delegations
until restart. It is not a durable/distributed recovery store. Main workflow
metadata, pending result artifacts and traces remain in SQLite. Restarted service
tasks are unavailable; workflows are not silently replayed. This PoC introduces
no broker, queue service, container cluster or additional database infrastructure.
Reference-only research still requires the curated corpus and a distinct
minimized, non-identifying question contract.

## Tests

```bash
uv run pytest services/a2a_evidence_agent/tests -q
```

Protocol tests start a real separate Python service process. Versioned synthetic
spans test wire preservation, discovery, submit/resume/artifacts/get/cancel,
ownership, bad arguments/signatures, and content-free traces. These fixture
serialization tests do not claim genuine hybrid inference. Explicit faulty
executors behind official SDK/TCP routes test timeouts, cancellation, malformed
artifacts, extra tool requests and malicious cards.

The real inference gate uses actual SQLite/MCP/Neo4j/cached MiniLM/FAISS, with
`MAGE_MED_RUN_NEO4J_SMOKE=1` and `MAGE_MED_RUN_EMBEDDING_MODEL=1`:

```bash
uv run pytest apps/backend/tests/test_specialized_agents.py -q
```

It invokes the independent service through the actual main harness and verifies
patient source integrity, both modalities, real graph/vector contributions,
all three roles, approved tool budgets, trace correlation and pending review.
Exact measured commands/results and unrun gates are in [PROGRESS.md](PROGRESS.md).
