# One Clinical Context MCP server

Milestone 17 implements one read-only MCP server at `http://127.0.0.1:8000/mcp`,
mounted in the existing FastAPI application. The official SDK owns the entire
Streamable HTTP transport, protocol negotiation, discovery, request dispatch and
serialization. The harness uses the official SDK client over a real loopback
connection. No Python-call fallback, fake protocol endpoint or second MCP server
is provided.

## Verified SDK and dependencies

Reviewed on **2026-11-26**:

- [Official Python SDK](https://github.com/modelcontextprotocol/python-sdk) and
  [current documentation](https://py.sdk.modelcontextprotocol.io/).
- [PyPI release `mcp==2.3.0`](https://pypi.org/project/mcp/2.3.0/): stable SDK,
  MIT license. Its pinned protocol types are `mcp-types==2.3.0`.
- [Low-level Server](https://py.sdk.modelcontextprotocol.io/advanced/low-level-server/),
  [ASGI mounting/lifespan](https://py.sdk.modelcontextprotocol.io/run/asgi/),
  [client](https://py.sdk.modelcontextprotocol.io/client/) and
  [client transports](https://py.sdk.modelcontextprotocol.io/client/transports/).
- [Structured output](https://py.sdk.modelcontextprotocol.io/servers/structured-output/),
  [protocol versions](https://py.sdk.modelcontextprotocol.io/protocol-versions/) and
  [authorization boundaries](https://py.sdk.modelcontextprotocol.io/run/authorization/).

The installed SDK source/metadata were also inspected. This integration uses the
v2 constructor-based `Server(on_list_tools=..., on_call_tool=...)`, not obsolete
v1 decorator APIs. `mcp.Client`, `streamable_http_client` and its caller-owned
`httpx2.AsyncClient` are the actual client boundary. The observed negotiated
protocol in real tests is **2026-07-28**; the SDK performs negotiation itself.

`uv.lock` pins complete transitive dependencies. Direct packages reuse
`httpx2==2.13.1` and `pydantic==2.14.4`; the existing Python 3.11 environment is
supported. The SDK's transitive additions include JSON Schema validation,
cryptography/JWT, SSE and Windows support. No agent framework, model training,
hosted inference or new database service is introduced. No new database migration
is needed: existing workflow metadata/artifact/trace tables remain the store.

## Five tools and real application boundaries

All inputs/outputs have Pydantic-derived JSON Schemas in `tools/list`. Inputs
forbid extra fields; integer limits reject booleans/coercible strings. Results
are structured JSON with patient/workflow/trace scope, source fingerprint,
synthetic flag, evidence spans, provenance and mandatory pending review status.

| Tool | Inputs beyond patient ID | Existing real service |
| --- | --- | --- |
| `get_patient_summary` | `limit` | `ClinicalDataService.get_patient` plus canonical structured evidence. Counts/demographics are deterministic reads, not an LLM summary. |
| `get_patient_observations` | `limit` | `ClinicalDataService.get_observations`, retaining source values, units, missingness and original times. |
| `get_patient_notes` | `limit` | `ClinicalDataService.get_notes` and `RetrievalStore` note chunks with exact stored text/offsets/provenance. |
| `query_patient_knowledge_graph` | `query`, optional `date_from`/`date_to`, `limit` | Existing GraphRAG service in `graph_only` mode, using actual Neo4j allowlisted parameterized traversal and canonical path verification. `query` is search text, never Cypher. |
| `search_clinical_evidence` | `query`, optional dates, `limit` | Existing patient hybrid GraphRAG: SQLite, keywords, Neo4j and actual FAISS/pretrained embeddings. |

Default `limit=4`, maximum 8, query length 512 characters, request body 64 KiB and
structured response 512 KiB. Temporal windows must be ordered and timezone-aware
when timestamps are supplied. Context is explicitly bounded/partial, not a claim
to have read a complete chart. Original event times remain distinct from import
times. No source text is treated as instructions.

Search here means the existing **patient** evidence retriever. It does not pretend
to search an unimplemented/uncurated external medical corpus. The independent
reference-only A2A Evidence Agent remains a later milestone. Graph reads require
a usable graph projection; hybrid search requires real graph/vector services.
Missing services/indexes/weights produce explicit errors; no keyword-only answer
is labeled successful semantic retrieval by this MCP adapter.

Read-only annotations are explicit, and no write/order/prescription, arbitrary
SQL/Cypher, file/network or workflow-approval tool is registered. Operational
trace writes are internal audit metadata, not exposed mutation capabilities or
clinical record changes.

## Patient authorization and privacy

MCP is transport, not authorization. Both harness and server enforce:

1. A registered active workflow, correct patient, fixed `research_review` purpose,
   matching immutable context, deadline and definition fingerprint.
2. Tool permissions belonging to the current workflow step or registered agent.
   Context is limited to summary/observations/notes; Medical Evidence to graph
   and hybrid search; Verification has no MCP grant. The future independent
   reference-only A2A mode must not receive patient-chart tools.
3. A short-lived signed local credential scoped to patient, workflow, trace ID and
   allowed tool names, bounded by the workflow deadline.
4. A matching trace UUID carried through the real MCP request `_meta` field.
5. Canonical source fingerprints before/after service reads and the existing
   harness verification checkpoints before review.

The credential uses a separate private HMAC key. Neither the signing key nor the
harness API token is a tool argument or part of agent context. The server checks
credentials before protocol parsing, then independently checks patient/operation
scope before any clinical read. It also rejects revoked/cancelled/expired runs.
Wrong-patient and malformed requests return fixed error codes without echoed
identifiers/text. There is no unauthenticated public credential-minting endpoint.

This is an **out-of-band local service-capability scheme**, not an OAuth 2.1
authorization server, login flow or enterprise identity system. No OAuth
discovery/issuer is fabricated. Standard MCP transport interoperability is
exercised using the official SDK with pre-authorized headers. External OAuth
client onboarding is not claimed. The endpoint/client are restricted to literal
loopback HTTP, proxies/redirects are disabled in the harness client, and the SDK's
DNS-rebinding protection remains enabled. Unsupported endpoints fail configuration.

General logs and the immutable workflow trace contain metadata/hashes only:
`mcp_discovered`, `mcp_server_call`, `mcp_client_call`, tool name, protocol version,
transport, trace UUID, measured time and fixed error code. Notes, arguments,
retrieved spans, credentials and patient IDs are excluded. SDK server automatic
OpenTelemetry middleware is explicitly opted out through its supported middleware
list; this slice installs no exporter or remote telemetry integration.

## Harness integration and failure behavior

Existing `source_review` remains unchanged and has no MCP fallback dependency.
New workflow `mcp_source_review`, version `1.0.0`, invokes all five tools through
`services/agent_harness/.../mcp_client.py`. Before invocation, discovery must match
the exact five names and input/output schemas and advertise read-only tools.
Each reply is independently validated for patient/workflow/trace/hash scope.

The workflow uses deterministic query `clinical history observations notes` for
the two retrieval tools. Individual approved adapters accept the bounded typed
queries above. Future clinical agent logic is not simulated. A unit adapter tests
the actual AgentAccess → harness → MCP client → server path under its own agent
grant without pretending to implement the clinical agent milestone.

Each of five tool calls and five verification checkpoints consumes one execution
step: **10 steps and 5 tool calls** for the normal workflow. Protocol metadata
events additionally enter the same SQLite ledger. Retrieval contributions/graph
relationships remain in each step artifact; duplicate source identities compare
canonical clinical fields while allowing different derived ranking metadata.
The verifier still rejects conflicting clinical payloads and preserves duplicate
claim warnings. No generation occurs; model tokens are not claimed for embeddings.

Successful execution stops at `AWAITING_REVIEW`, with factual entailment still
`requires_human_review`. MCP exposes no review action. Human review continues
through the separately authenticated harness API and never promotes artifacts
into confirmed clinical records.

Errors include `mcp_unavailable`, `mcp_timeout`, `mcp_invalid_arguments`,
`mcp_scope_denied`, `mcp_tool_denied`, `mcp_schema_mismatch`,
`mcp_invalid_result`, `mcp_source_unavailable`, `mcp_source_changed`,
`mcp_auth_required`, and `mcp_execution_inactive`. Tool failures use genuine MCP
`isError` results; authentication failures are HTTP 401/403 (or unavailable 503).
The harness records `FAILED` rather than making a direct service call or canned
answer. Normal harness step/time/call/retry/cancellation rules still apply.

Server and client have independent deadlines. Cancelling a thread-backed read
cannot kill its worker, but late results are discarded and cannot publish or
revive a cancelled run. A cold CPU embedding load can exceed the original
five-second harness step default; raise budgets explicitly for that workload.
No adapter silently increases permission or execution budgets.
Client timeout classification also checks SDK task-group exception wrappers and
the enclosing deadline; an HTTP timeout remains `mcp_timeout` without logging
or inspecting raw exception messages.

## Run and inspect

Install the frozen environment and apply existing migrations:

```bash
uv sync --all-packages --frozen
uv run alembic -c apps/backend/alembic.ini upgrade head
```

Configure **private** values in the local environment or ignored `.env`:

```text
MAGE_MED_HARNESS_API_TOKEN=<private random value, at least 32 characters>
MAGE_MED_MCP_SIGNING_KEY=<different private random value, at least 32 characters>
MAGE_MED_MCP_ENDPOINT=http://127.0.0.1:8000/mcp
MAGE_MED_MCP_TIMEOUT_SECONDS=60
MAGE_MED_HARNESS_STEP_TIMEOUT_SECONDS=60
MAGE_MED_HARNESS_TIMEOUT_SECONDS=180
```

Keep the server and inspection CLI on the same key, workflow configuration and
SQLite database. Never put credentials in command arguments, source control or
inspection artifacts. Missing keys never result in unrestricted tool access.
Direct harness HTTP endpoints still require the harness bearer and matching
`X-Patient-Scope`; the MCP endpoint accepts only signed workflow credentials.

Start the existing backend (this starts its single MCP endpoint/lifespan):

```bash
uv run uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Import the documented synthetic patient/notes first. Start Neo4j, refresh its
projection, and explicitly cache/build patient embeddings using the existing
ingestion/embedding setup. Runtime tools never download weights or build an index
as a hidden fallback. See [embeddings](EMBEDDINGS.md) and [GraphRAG](RETRIEVAL.md).

With the backend running, in another terminal with the same private settings:

```bash
uv run mage-med mcp-inspect \
  --patient-id 9441a0a3-466d-5e01-9b73-6bfdd016ec69 \
  --as-of 2026-11-26T00:00:00Z \
  --output var/mcp-inspection.json
```

This is a real SDK client in the harness, not an in-memory server reference. It
discovers all five tools, invokes them through HTTP under a registered workflow,
checks evidence and pauses for review. The JSON file contains discovered
`inputSchema`/`outputSchema`, actual protocol version, outcome, timings and
content-free trace. It omits clinical source payloads and credentials. Exit 0
requires `AWAITING_REVIEW`; failed execution exits nonzero and records reality.
It does not accept the packet on behalf of a clinician.

Milestone 18 additionally uses the same five tools for the actual Clinical
Context and Medical Evidence agents. Verification uses a local deterministic
harness capability and is allowed no MCP tools. There is no sixth MCP tool.
See [agent workflows](SPECIALIZED_AGENTS.md) and the versioned scope decision.

Milestone 20 moves Medical Evidence to an independent [A2A service](A2A.md).
Its INPUT_REQUIRED task asks for its two fixed reads; the main harness performs
the actual MCP calls under unchanged permissions/budgets and supplies only the
selected results in a continuation. The remote process receives no MCP key or
direct database/tool client. A2A and MCP are both genuine protocol boundaries.

The same workflow is available using the existing create/execute/get/trace APIs
with `workflow_name=mcp_source_review`. Standard MCP clients with authorized
workflow credentials can inspect `tools/list` and invoke the same schemas;
external OAuth onboarding and remote deployments are outside this local slice.

## Tests

```bash
uv run pytest services/mcp/tests apps/backend/tests/test_mcp_protocol.py -q
```

The default protocol tests use a real uvicorn TCP listener, official SDK HTTP
client and actual synthetic SQLite services. They test discovery, structured
invocation, invalid arguments, scope/tool denial, forged/expired/revoked grants,
trace propagation, deadlines and server unavailability. No Python server object
is passed to the client. Test-only delays/agent adapters are explicitly isolated
failure/policy tests.

Enable both `MAGE_MED_RUN_NEO4J_SMOKE=1` and `MAGE_MED_RUN_EMBEDDING_MODEL=1`
to run all five tools through a real harness with actual Neo4j, verified local
MiniLM weights and FAISS. The test asserts graph relationships, vector retrieval
contributions, source integrity, patient isolation, pending review and unchanged
canonical records. It saves content-free `mcp-live-report.json` in its test
directory. Missing required services fail this enabled gate; no vectors, graph
traffic or MCP traffic are fabricated. Exact outcomes and remaining limitations
are in [PROGRESS.md](PROGRESS.md).
