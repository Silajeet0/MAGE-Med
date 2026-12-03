# ADR 002: Independent A2A Medical Evidence over minimized patient context

Date: 2026-11-27. Status: accepted by the user's explicit A2A implementation request.

Recovery update 2026-12-03: [ADR 003](ADR_003_REFERENCE_EVIDENCE.md) adds a distinct
authorized reference mode using the same role/service. The original decision
below remains the patient-mode history and compatibility boundary; its statements
that reference work is pending refer to that original date.

The latest request moves the existing Medical Evidence Agent into a separately
started A2A service, retaining Clinical Context and Verification inside the main
backend. It explicitly permits the existing MCP boundary and requires patient
scope. This revises the earlier sequencing that deferred A2A until reference
retrieval. The current mode is **local, patient-scoped evidence**, not medical
literature research. Milestone 19's curated reference retrieval remains pending;
the future reference-only A2A mode must still receive de-identified questions and
remain physically/logically distinct from patient evidence.

Exactly the same three roles remain. The backend registers an A2A delegation
adapter for Medical Evidence, never a local-execution fallback. Its real analysis
handler runs only in the independent service for application workflows. The
service has no clinical database, model client, MCP signing key or unconstrained
tool client. The harness remains the sole workflow orchestrator.

The genuine SDK task uses a two-stage contract:

1. The harness discovers the SDK Agent Card and submits a minimized typed task:
   correlation/scope IDs, deadline, as-of time and bounded query/optional focus.
2. The service enters A2A INPUT_REQUIRED with its two fixed approved reads.
3. The harness validates that exact tool set, authorizes/executes the existing
   MCP graph and hybrid tools, consuming ordinary harness budgets. It sends only
   the resulting bounded source spans/facts/claims in a task continuation.
4. The service validates patient/purpose/task/trace scope and signed payload
   identity, performs the existing deterministic Medical Evidence logic, and
   publishes a typed A2A artifact before completing the task.
5. The harness validates the artifact against the supplied authorized results
   and independently re-verifies canonical sources before clinician review.

The selected tool-result adapter is an explicit context-transfer boundary. It
does not pretend to execute MCP inside the service or synthesize retrieval
traffic. Real MCP calls remain in the main harness; real A2A discovery,
submission, continuation, polling, artifact exchange and cancellation cross TCP.
No wholesale chart, actor credential or arbitrary tool/schema instruction is
delegated. No model is required for this source-preserving slice.

Use official `a2a-sdk[http-server]==1.3.1`, Apache-2.0, protocol 1.0 JSON-RPC.
The SDK provides route factories, client/card resolver, executor, task updater,
owner-scoped store and lifecycle. No custom REST API is labeled A2A.

The new wire/grant schema is 1.0.0, existing typed agent result schema remains
2.0.0, and Medical Evidence/combined workflow and capability versions become
3.0.0. The other workflows remain unchanged. Old immutable artifacts/traces are
readable with additive defaults; stored v2 review packets remain reviewable.
Pending v2 Medical Evidence workflows cannot silently resume with changed
transport/definitions; submit a new v3 workflow/idempotency key instead.

Clinical numbers must retain exact types: the SDK documents that Protobuf Value
turns integers into doubles. Each genuine DataPart therefore contains a versioned
envelope with `payload_json`, validated as the exact Pydantic JSON contract after
decoding. This is structured JSON framing, not free-form prose or an LLM prompt.

Authorization is a separate local, short-lived HMAC delegation capability, bound
to payload hash, patient/workflow/task/trace/purpose and workflow deadline. It is
not OAuth or federated identity. Both endpoints are literal loopback origins;
card URLs are checked before transport selection. The SDK task owner derives
from a hash of the signed scope, so another patient/workflow cannot retrieve or
cancel its tasks even with their own valid credential.

The A2A task store is deliberately ephemeral and bounded to 128 accepted
delegations per service process; restart discards its task cache. The main
SQLite ledger/artifacts remain durable. There is no claim of distributed task
recovery or persistent remote history. Timeouts/cancellation discard late
results; remote cancellation is best effort and only a genuine cancellation
reply is traced as confirmed. SDK diagnostics and plugins do not export patient
payloads; the main harness owns content-free tracing.
