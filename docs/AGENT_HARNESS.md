# Bounded Agent Harness

Current release profile: `clinical_intelligence`1.1.0 preserves patient-only
behavior; `clinical_intelligence_reference`1.0.0 adds distinct authorized public
evidence and mixed local synthesis. Exactly three role invocations remain:
Context, independent A2A Medical Evidence, Verification. Generation and packet
composition are approved harness operations. The mixed workflow exercises six
genuine MCP server calls and one A2A task, retains canonical checks and pauses
at AWAITING_REVIEW. Registry/definitions are composed in backend
`harness/service.py`; the control plane is in `services/agent_harness`.
MCP_A2A.md/ADR003 define the reference boundary. Dated milestone descriptions
below remain historical, not the current version ledger.

Local account sessions/current grants now authenticate HTTP; retired static
harness bearer settings do not bypass accounts. Explicit authorized acceptance
rechecks fresh canonical sources, persists audit/review and records separate
operational lineage. Reference correspondence/applicability can be indeterminate;
the Verification Agent cannot approve itself. Current actual release checks and
limits are in FINAL_RELEASE_REPORT.md. Context minimization, registry, scopes,
permissions and execution limits described below remain enforced.

Milestone 16 adds a small custom Python control plane with no autonomous-agent
framework or new third-party runtime dependency. `services/agent_harness` owns
registration, execution, budgets and transitions. Backend adapters own SQLite,
canonical patient reads and the existing evidence verifier. The harness is an
orchestrator, not a fourth clinical agent.

## Current runnable workflow

Milestone 21 adds `clinical_intelligence` v1.0.0, with exactly three agent
invocations, an explicit workflow-owned graph read, local synthesis and final
packet composition. Generation/composition are trusted harness operations, not
additional agents or read tools. This profile uses a separate CPU policy and
requires both patient modalities and retrieved evidence. It performs 18 bounded
steps and seven tool calls on success, including six genuine MCP calls and one
local verification call. See [CLINICAL_WORKFLOW.md](CLINICAL_WORKFLOW.md).

Milestone 20 now delegates Medical Evidence over genuine A2A to an independently
started service. Clinical Context and Verification remain local. The main
harness still owns all MCP calls and budgets, resuming the remote task with
bounded authorized results; there is no local Medical Evidence fallback. See
[A2A.md](A2A.md) and [ADR 002](ADR_002_A2A_PATIENT_EVIDENCE.md). Medical Evidence
and combined workflows are v3.0.0; existing local workflows/artifacts remain
readable. Curated reference retrieval is still pending.

Milestone 18 adds exactly the three user-revised agents: Clinical Context,
Medical Evidence and Verification. Their independent workflows and
`three_agent_review` return typed version-2 artifacts through the same persisted
harness. MCP reads, deterministic verification, scope, budgets, cancellation and
human review are enforced. See [SPECIALIZED_AGENTS.md](SPECIALIZED_AGENTS.md)
and [ADR 001](ADR_001_THREE_AGENT_REVISION.md) for current capabilities and
legacy-name compatibility. The following paragraphs describe the original
Milestone 16/17 workflows, which remain available.

The server registers `source_review`, version `1.0.0`:

1. Read a bounded selection of this patient's structured records.
2. Verify their exact source fields against canonical SQLite.
3. Read a bounded selection of this patient's stored note chunks.
4. Verify the combined packet and persist a request for human review.

These are deterministic source selections, not LLM-generated summaries or clinical
agent outputs. No clinical agent, MCP server, A2A service, clinical inference or
protocol exchange is simulated. The three specialized agents and genuine
protocol adapters remain their own milestones. The registry accepts exactly the
three designated agent roles for future trusted adapters; unit agents are
explicit test doubles. Milestone 16 registered two direct read tools.

Milestone 17 additionally registers five MCP adapters and `mcp_source_review`.
This new workflow discovers/invokes the genuine MCP server over official SDK
Streamable HTTP; each call is independently authorized and verified. The
original `source_review` above still uses its two direct approved read adapters.
It is not a fallback for MCP failure. See [MCP setup and protocol evidence](MCP.md).

Each modality selects at most 32 canonical sources in stable ID order. Reports
declare partial coverage; they do not claim to have read a complete chart. Source
fields, negative findings, historical times and original note wording remain
unchanged. Unknown/old/contradictory evidence retains verifier warnings.
Artifacts are capped at 512 KiB, 128 evidence items and 64 claims; exact quotes
retain the verifier's 8,192-character bound. Oversized results fail explicitly.

## Contracts and states

Python and TypeScript contracts include `WorkflowContext`, `AgentTask`,
`AgentResult`, `ToolPermission`, `WorkflowState`, `ExecutionTrace`, `ReviewRequest`,
budgets, artifacts and API requests. Wire schema version is `1.0.0`.

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING: execute
    RUNNING --> VERIFYING: persist step artifact
    VERIFYING --> RUNNING: checkpoint passed, more steps
    VERIFYING --> AWAITING_REVIEW: final checkpoint passed
    AWAITING_REVIEW --> COMPLETED: authenticated accept + fresh source check
    AWAITING_REVIEW --> FAILED: reject or source check fails
    PENDING --> FAILED: interrupted/failed control
    RUNNING --> FAILED: policy, budget, timeout or adapter failure
    VERIFYING --> FAILED: invalid/unavailable evidence
    PENDING --> CANCELLED
    RUNNING --> CANCELLED
    VERIFYING --> CANCELLED
    AWAITING_REVIEW --> CANCELLED
```

`COMPLETED`, `FAILED` and `CANCELLED` are terminal. Completion means a human
accepted this research packet. It does not confirm a diagnosis, approve an
intervention or promote any artifact into a clinical table. Evidence factual
entailment remains `requires_human_review`, including after packet acceptance.
Empty evidence abstains with `FAILED/insufficient_evidence`.

## Policies and permissions

The server owns workflow definitions and grants. Clients cannot submit agent
code, SQL, prompts, workflow steps, arbitrary tools, clinical actions, budgets or
permission overrides. Tool names are an allowlist of scoped reads; unknown names,
write operations, prescriptions, medication orders and interventions fail before
invocation. No such clinical action handler exists.

Permissions bind tool, agent/workflow owner, purpose and per-permission call
count. Patient identity comes from the immutable authenticated context. Every
call rechecks execution state, patient scope and budgets before entering an
adapter. Foreign patient outputs are rejected before artifact persistence.
Under the current role revision, Context is limited to summary/observations/notes
MCP reads, Medical Evidence to graph/hybrid MCP reads, and Verification to the
local deterministic verification capability. The future reference-only A2A mode
must not receive these patient-chart capabilities. See ADR 001.

Agent tasks expose scoped task/correlation IDs, selected evidence IDs,
purpose, as-of time, minimized typed role inputs and the remaining token budget.
They do not expose the store or full
workflow state as part of their public interface. Tool capabilities expire after
the step and are denied after cancellation/failure. An agent cannot register
agents, approve its result or change grants through that interface.

| Setting | Default | Meaning |
| --- | --- | --- |
| `MAGE_MED_HARNESS_MAX_STEPS` | 16 | Count each agent dispatch, tool call and verification checkpoint; retries consume steps. |
| `MAGE_MED_HARNESS_MAX_TOOL_CALLS` | 8 | All attempted permitted tool calls, including retries. |
| `MAGE_MED_HARNESS_MAX_TOKENS` | 4096 | Allowances reserved before agent invocation; known usage and unresolved reservations share this total budget. |
| `MAGE_MED_HARNESS_TIMEOUT_SECONDS` | 30 | Total execution deadline, including checkpoints and retries; review pause excluded. |
| `MAGE_MED_HARNESS_STEP_TIMEOUT_SECONDS` | 5 | Per-dispatch/checkpoint deadline and separate review source-check deadline. |
| `MAGE_MED_HARNESS_RETRY_LIMIT` | 1 | Additional attempts for explicitly transient adapter failures or step timeouts. |

Retries never reset call/step budgets or the execution deadline. Schema failures,
scope denials, unsupported evidence and ordinary exceptions are not retried.
Before dispatch, remaining tokens are divided among the remaining registered
agent steps and reserved atomically. Successful results release unused allowance;
unknown outcomes retain it, so retries cannot reuse a possibly spent budget.
`tokens_used` counts returned usage; `tokens_reserved` counts known usage plus
held/unknown allowances. `token_usage_status` distinguishes `not_used`, `complete`
and `incomplete`; zero returned usage does not claim a failed provider used zero
tokens. Reported overruns remain recorded and fail. No model runs in the built-in
workflow, so its actual token count is zero. Future model adapters must cap prompt
and completion usage to `remaining_tokens` and report actual usage; the harness
does not invent provider metrics.

Trusted async adapters must yield and enforce their own I/O/model deadlines.
The control plane bounds its wait, cancels children and discards late results,
including adapters that suppress cancellation. A Python event loop cannot
preempt blocking CPU code, and cancelling `to_thread` cannot kill an already
running read. Such reads may finish without publishing a result. Registered
Python code is trusted application code, not a sandbox for hostile plugins.

## Verification and storage

Migration `0007_agent_harness` adds only:

- `harness_workflows`: patient-linked metadata, immutable context/definition
  fingerprint, state/revision, latest verification and review request;
- `harness_artifacts`: separate, immutable pending source/extraction/model
  artifacts; model artifacts require an explicit nonconfirmed inference class;
- `harness_traces`: append-only event sequence, correlation ID, timings, safe
  error codes, artifact hashes and hashed review actor.

All transitions/events/artifacts in a checkpoint commit atomically. A revision
predicate rejects stale writes, so another worker's cancellation or review wins.
Publication of passed verification and final acceptance rechecks the patient
fingerprint inside `BEGIN IMMEDIATE`, preventing clinical writers from changing
sources between the final check and commit. A change after the outside verifier
returns still fails acceptance.
SQLite triggers reject artifact/trace updates and deletes. Clinical source tables
are never mutated by the harness. API traces/logs contain no source text, raw
claims, prompts, secrets or patient IDs. Sensitive artifacts remain patient-scoped
in the operational SQLite store, not general traces.

Each step checkpoint resolves source IDs/hashes/ownership through the existing
canonical verifier, never client source text. Workflow creation pins the complete
patient snapshot fingerprint. Reads/checkpoints/review acceptance fail if that
snapshot changes. Unsupported citations or facts cannot enter review as a passed
packet. Reports preserve missing-data/contradiction warnings and human-review
entailment. Completion also requires an explicit persisted review event; an
ordinary state update cannot bypass it.

Create is idempotent for patient + authenticated actor + client UUID, with a
hash of request/config/definition. A conflicting replay returns 409. Repeating
execute for a paused or terminal workflow returns the saved state without new
tool access. After restart, pending runs can execute and paused runs can be
reviewed from persisted artifacts. Active runs are not automatically replayed:
before their saved deadline they return 409; after expiry they fail with
`interrupted_execution`. Start a new idempotency key to retry a failed run.
Workflow definitions/permissions/policy are fingerprinted; changed definitions
cannot silently execute under an old version.

Explicit cancellation persists first and interrupts the active local task. A
waiting execute request receives the saved `CANCELLED` state. Caller/shutdown
cancellation also persists cancellation. Cancellation in another process is
observed at the next boundary; revision checks prevent late publication. This
local PoC has no distributed scheduler or automatic crash recovery worker.

## Local authentication and API

Apply migrations and configure a private random credential before starting:

```bash
uv sync --all-packages --frozen
uv run alembic -c apps/backend/alembic.ini upgrade head
# Set MAGE_MED_HARNESS_API_TOKEN to a private random value of at least 32 characters.
# Optional: set MAGE_MED_HARNESS_ACTOR_ID to the local authorized reviewer identity.
uv run uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Every harness endpoint requires `Authorization: Bearer <private-token>` and an
explicit matching `X-Patient-Scope: <patient-UUID>`. No configured token yields
503, wrong/missing credentials 401, missing/mismatched scope 403, unknown or
foreign-scope workflows 404, conflicting state/idempotency 409, malformed/extra
fields 422. A valid execution request that fails a policy/timeout/checkpoint
returns its persisted `FAILED` state. Credentials are never accepted from notes
or model output. This is one local research-reviewer role, not enterprise identity
or comprehensive application-wide authentication; older clinical APIs retain
their previously documented boundary.

Under `/api/v1/patients/{patient_id}/workflows`:

| Method/path | Behavior |
| --- | --- |
| `POST /` (without trailing slash) | Create `source_review`; body below. |
| `GET /{workflow_id}` | State, latest report and pending/decided review. |
| `POST /{workflow_id}/execute` | Bounded execution; never auto-accepts. |
| `POST /{workflow_id}/cancel` | Idempotent terminal cancellation. |
| `GET /{workflow_id}/trace` | Content-free ordered event ledger. |
| `GET /{workflow_id}/artifacts` | Authorized source/extraction/model packet. |
| `POST /{workflow_id}/review` | Explicit authenticated accept/reject. |

Create body:

```json
{"workflow_name":"source_review","idempotency_key":"<client UUID>","as_of":"2026-11-24T00:00:00Z"}
```

Review body, only after inspecting the actual packet:

```json
{"review_id":"<saved review UUID>","decision":"accept"}
```

Review decisions are immutable/idempotent for the same decision. Opposite or
stale decisions fail. Acceptance rechecks sources with a separate bounded
deadline. Failure leaves the packet unaccepted and fails the workflow. Rejection
records `FAILED/review_rejected`. Neither path creates a medication order,
prescription, confirmed diagnosis or clinical intervention.

## Verification commands and remaining work

```bash
uv run pytest services/agent_harness/tests apps/backend/tests/test_harness.py apps/backend/tests/test_migrations.py -q
uv run ruff format . --check
uv run ruff check .
uv run mypy
npm run format:check
npm run lint
npm run typecheck
npm test
npm run build
```

Tests cover all 49 state pairs plus actual workflow transitions, denial-before-
access, budget/retry exhaustion, real timeouts, cancellation in each phase,
suppressed-cancellation late results, source/patient/schema failure, idempotency,
restart at review, stale writers, authenticated review, no clinical mutations,
trace immutability and migration preservation. Unit doubles are labeled and do
not satisfy model/protocol acceptance. Exact current commands/results, running
service state and limitations are recorded in [PROGRESS.md](PROGRESS.md).

The genuine read-only MCP boundary is now implemented in Milestone 17.
The revised specialized agents and basic three-agent review workflow are now
implemented in Milestone 18, with genuine patient-mode A2A added in Milestone 20.
Next: curated reference retrieval and its separate reference-only research mode,
then the broader clinician workbench and operations/evaluation gates.
MLflow, broader identity/roles and comparative clinical/workflow evaluation
remain separate unfinished milestones.
