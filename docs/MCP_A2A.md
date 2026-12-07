# MCP and independent Medical Evidence A2A

The implementation uses the existing official Python SDKs, real loopback TCP
communication and one MCP server mounted in FastAPI. This is transport plus
independent authorization, not Python function calls labeled protocols.
Existing pinned packages are `mcp==2.3.0` and `a2a-sdk[http-server]==1.3.1`;
the existing lock/environment was reused without installing a second SDK.
See [ADR 002](ADR_002_A2A_PATIENT_EVIDENCE.md) for preserved patient mode and
[ADR 003](ADR_003_REFERENCE_EVIDENCE.md) for R4/R5 versioning/security decisions.

## Starting and inspecting

`python -m scripts.start_local` consolidates the existing owned API/MCP, A2A and
Vite startup after database/graph/model preparation. It refuses occupied ports
and does not make a complete-workflow claim from readiness. The real Chrome
release profile in FINAL_DEMO.md additionally records SDK protocol events,
source-verified patient/reference packets, an authenticated review and actual
MLflow readback. Exact current run/task/trace references are in the local receipts
named by FINAL_RELEASE_REPORT.md. No new server, role or protocol substitute is
introduced. Existing independent-process failure/scope tests remain applicable.

Use the installed environment and private local `.env` signing keys; never
paste credentials into commands/logs. In separate activated root shells:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
. .\scripts\activate.ps1
.venv\Scripts\python.exe -m uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

```powershell
.venv\Scripts\python.exe -m mage_med_a2a_evidence_agent.main
```

MCP is `/mcp` on the same backend, not a sixth infrastructure service. A2A Card:
`http://127.0.0.1:9001/.well-known/agent-card.json`; official JSON-RPC `/a2a`.
Card discovery alone is not task execution. Anonymous MCP invocation is denied;
capabilities are issued only for an active authorized harness step. Do not copy
bearer capabilities to a generic external inspector or host patient payloads.

## Five approved MCP tools

`get_patient_summary`, `get_patient_observations`, `get_patient_notes`,
`query_patient_knowledge_graph`, `search_clinical_evidence` remain the only names.
The last tool accepts optional `reference_request` only when the signed grant
and current server-owned workflow request authorize the exact corpus/version.
The argument keeps a real patient ID in the authorization envelope; returned
`reference_retrieval.results` contain no patient IDs or patient modality.
Patient results and references are mutually exclusive in that tool output.
No arbitrary SQL/Cypher, URLs, filesystem operations, clinical writes or new
server is exposed. All results remain untrusted source data.

## A2A modes and lifecycle

The same Medical Evidence Agent advertises Card 4.0.0 / protocol 1.0.

| Mode | Request | INPUT_REQUIRED tools | Completion artifact |
| --- | --- | --- | --- |
| Patient | Preserved typed delegation 1.0.0, bounded question/focus | Patient graph and clinical evidence search | `medical-evidence-v2` |
| Reference | Delegation 2.0.0, public catalog query, concept IDs, corpus/version/mode | Clinical evidence search with exact reference request | `medical-reference-v1` |

The harness uses SDK discovery/submission/polling, mediates actual MCP, resumes
the same task and validates artifact schema, trace/task/patient scope and exact
source equality. The remote service consumes selected authentic reference
context, with no clinical chart/notes in reference mode and no independent
database/model/tool client. Opaque scope IDs remain for local signed task-owner
authorization; no formal anonymization claim. Scope/payload hashes and deadlines
are rechecked. Cancellation is best effort and only confirmed SDK cancellation
is traced as such. Failure/unavailability never invokes a local agent fallback.

## Workflow invocation

The authenticated existing `/api/v1/patients/{patient_id}/runs` route accepts:

```json
{
  "workflow_name": "clinical_intelligence_reference",
  "clinician_question": "Summarize HbA1c with reference context.",
  "idempotency_key": "<new UUID>",
  "as_of": "2026-12-03T00:00:00Z",
  "reference_options": {
    "corpus_id": "medlineplus-diabetes",
    "corpus_version": "1.0.0",
    "mode": "hybrid"
  }
}
```

Use actual local login and `X-Patient-Scope`; this example is a shape, not an
executed request or a credential. Start with `POST /runs/{id}/start`, then read
the existing result, artifacts and trace routes. The React assistant offers a
reference checkbox and displays only the actual returned source package.
Default patient-only requests continue to use `clinical_intelligence` without
reference options. The public-corpus setting is an exact allowlist; `[]` denies
all reference reads. A fresh named corpus/version must be explicitly authorized.

Live validation, commands, measured outcomes and skips are in PROGRESS.md and
the ignored `var/reconciliation/r4-r5-20261203/` receipts. Unit inference fixtures
are explicitly labeled and do not count as real Ollama/embedding acceptance.
Runtime-wide MLflow/correlation remains R6; this transport extension preserves
existing content-free trace correlation and durable workflow evidence.

Actual R5 acceptance: Card discovery, submission, INPUT_REQUIRED, real MCP
invocation, same-task continuation and reference artifact exchange completed
across an independent process boundary. Final isolated real-model test passed;
normal operator run recorded six MCP server calls, one A2A completion, three
agent finishes and 74 correlated events, then AWAITING_REVIEW. Tests also exercise
wrong-patient/corpus grants, malformed requests, MCP/A2A outages and model failure;
unit model results are not counted as actual inference. Review remains pending.
