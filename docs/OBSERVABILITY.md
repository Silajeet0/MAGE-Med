# Workflow lineage and operational measurements — R6

The existing append-only execution ledger is the tracing source. R6 adds
persisted HTTP associations and a typed projection/export; it does not create a
second independent event system or a distributed monitoring platform.

## Identifier bridge

| Identifier | Source and persisted relationship |
| --- | --- |
| API request | Server-generated UUID, returned as `X-Execution-Request-ID`; mutation requests and denials enter `workflow_requests` with timing/status. Successful scoped workflow mutations join the existing workflow ID. |
| Existing request ID | Existing validated `X-Request-ID` echo is preserved; only its SHA-256 enters operational storage. Generic request/error logs use the new server UUID. |
| Workflow / trace | Existing `WorkflowState.context.workflow_id` / `trace_id`; no patient ID appears in operational snapshots. |
| Agent execution | Span UUID derived from its actual ledger sequence; exact deterministic harness task ID retained separately. Retries have separate spans/attempts. |
| MCP call | New per-invocation UUID in SDK `_meta`, recorded by client and server in the existing ledger after their independent scope checks. |
| A2A task/message | Actual remote SDK task UUID and actual submitted/continuation message UUIDs, attached to existing task events; no extra agent or protocol simulation. |
| Retrieval | Span UUID derived from the actual MCP server event; genuine retriever elapsed time and used index ID recorded alongside that call. |
| Inference | Existing successful `SynthesisResponse.run_id`, attached to the generation operation and its actual model/usage receipt. |
| Verification | Actual checkpoint interval has its own span; final canonical report ID links to the final gate. Earlier report bodies are not invented retroactively. |
| Review | Existing persisted review ID and authenticated mutation request ID; separate from the completed inference interval and MLflow execution run. |

A valid correlation ID never grants authorization. Local sessions, current
patient grants, purpose/operation scope, signed MCP grants and A2A ownership
checks remain independent and unchanged. Unauthenticated guessed workflow paths
are not attached to another patient's workflow. Their denial is retained as an
unattributed operational request; patient summaries do not expose global denials.

Spans are grouped by workflow root; API requests are membership links to that
root, not a claim that a background workflow caused its creation request. Nested
agent/tool/MCP/retrieval and generation/inference relationships retain explicit
parent IDs. A2A point events join a bounded task interval. Deterministic span IDs
identify real recorded events; they do not fabricate missing legacy wire IDs.
Old events without protocol IDs keep null values.

## Timing and outcomes

Start/end UTC timestamps come from actual ledger/request records. Harness
elapsed times cover their real bounded operations. Verification intervals start
at the persisted checkpoint and end at its resulting state transition, including
publication/commit overhead; they are not pure verifier CPU timings. The exact
retrieval duration is the retriever's measured value, with publication timestamp
used as the span end. Generation-operation duration and provider inference
receipt duration are separate and must not be summed as independent work.
A2A status events and review decisions are point events (zero duration); their
parent task or HTTP request records the measured interval. Unfinished spans have
null end/duration. Failed or retried open stages close at the actual ledger
failure/retry boundary with a category, never a fabricated successful finish.

Generic errors use fixed categories and hashes. Retry events/attempt counts,
policy denials, timeouts and dependency failures remain observable. A generated
artifact, pending review, an explicit approval, a rejection, cancellation and an
execution failure are distinct. `FINISHED` in MLflow describes execution/delivery,
not clinical approval. No clinical probability or accuracy is inferred.

## Existing dashboard and APIs

Authenticated patient-scoped APIs:

- `GET /api/v1/patients/{patient_id}/operations?hours=24` (1–720 hours).
- `GET /api/v1/patients/{patient_id}/runs/{workflow_id}/lineage`.

The existing Knowledge & Operations page adds measured counts and lineage to its
existing service health, model availability, graph inspection and trace table.
It retains loading/empty/error/unauthorized states and keys resources by patient
and run. R7 subsequently added the actual Cytoscape graph and measured execution
presentation; no simulated activity is used. R9 current browser/protocol/lineage
receipts are reported separately in FINAL_RELEASE_REPORT.md. The R8 research
p95 policy requires20 requests; the operational UI's stated five-sample display
threshold below is a different descriptive view, not the research estimator.

Summary counts use stored runs in the stated creation-time window, bounded to
1,000 returned runs with truncation explicitly reported. Latency samples are
settled computational execution intervals, excluding delayed human-review wait.
Mean has a sample count; nearest-rank p50/p95 appear only with at least five
measured executions. Legacy runs without R6 delivery metadata are counted
separately, not labeled as freshly tracked. Policy-denial counts in patient
summaries are harness events, not global unauthorized HTTP attempts. Parent/child
failure counts describe stage failures and are not independent clinical cases.

Workflow state counts, agent executions/failures, MCP server-call counts,
distinct remote A2A task counts, tool failures, retries/timeouts, verification
source counts, artifact/review outcomes and tracking states come from actual
records. Availability uses existing live status APIs. The detail view includes
span/parent/related IDs, stage, time, outcome and MLflow run IDs. MLOPS.md gives
readback instructions; a missing run is never presented as successful tracking.

## Privacy, failure and verification

Only known metadata fields, public labels, bounded numeric configuration,
execution UUIDs and hashes are exported. Clinical/source content remains in the
restricted existing artifact store. Arbitrary caller request-ID text is not
trusted as a safe logging label. Canary tests exercise clinician questions,
names/usernames/passwords, request IDs, comments, tokens, actual note text and
raw patient IDs against MLflow parameters/tags/JSON artifacts and captured logs.
They also test scope denial and inherited remote artifact destination rejection.

Tracking markers and snapshots persist separately from generic log output but
remain foreign-keyed to the existing ledger. An unavailable MLflow destination
produces durable degraded delivery and does not stop the clinical workflow.
Automatic retries are bounded to new dirty revisions/linked mutation requests;
repeated status polling does not retry an outage. Partial-run IDs are retained,
with no hard-coded success. Source/schema projection failure is separately
reported. There is no collector, Jaeger, hosted exporter or claim of model
registry support.

See PROGRESS.md for exact actual tests and the genuine model/protocol execution.
R6 software lineage proves integration and provenance, not clinical entailment,
complete emergency coverage, clinical validation or R8 evaluation quality.

## R9 current operational verification - 2026-12-05

The real reviewed main case and additional pending-review case are recorded in
FINAL_RELEASE_REPORT.md,with current SDK readback of execution and separate
review lineage. Main execution54a8596fa32542cda4ca5e1a895a7bcd,review
ff64db6ccd1a47b09e43a1daa400284c;case A execution
0b49da3487184dcb9ba7dcf567e8b97f. Trace counts75(with review)/74,persisted
actual MCP/A2A/inference/verifier identifiers and source checks were inspected.
These are current integration receipts,not replacements for historical R8
evaluation records or clinical validity. Raw/private synthetic views remain
under ignored var/browser-smoke;safe aggregate research exports remain separate.
