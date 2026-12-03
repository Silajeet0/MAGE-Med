# ADR 003: Separate reference evidence through the existing bounded workflow

Date: 2026-12-03. Decision authorized by the explicit R4/R5 request. This extends
ADR 002; its patient-only mode remains supported. Acceptance results are recorded
in PROGRESS.md, not inferred from this architecture decision.

External literature remains reference knowledge, never a third patient modality
or a patient finding. Separate schema-1.0.0 reference evidence has `ref:<chunk>`
citations and no patient ID/modality. New synthesis uses `pat:<UUID>` aliases for
existing patient evidence; the original patient UUID contracts remain unchanged.
Reference source versions/dates and corpus authorization remain independent of
patient event times and grants. There is no universal clinical freshness rule.

The existing patient retriever remains patient-only. R4 adds a public-corpus
retriever using existing MiniLM/FAISS, BM25, score normalization/RRF and typed
Neo4j repository. Graph hits require actual source-verified concept/chunk/document
paths, including at most one source-attributed concept association. Missing or
stale channels are explicit; no vector hit is relabeled as a graph path.

There is still one MCP server and exactly five read-only tool names. Only
`search_clinical_evidence` gains an optional typed `reference_request`. The
reference response is separate from patient evidence. Signed grants name the
exact public corpus/version, authorized workflow/patient/trace/purpose and tool.
The MCP server rechecks current account patient grants, workflow definition/
execution state, exact server-owned request and the public-corpus allowlist.
Patient access is never inferred from reference access. Existing reference
administration HTTP routes remain Admin-only.

The same independent Medical Evidence role gains a distinct reference A2A mode:
Agent Card 4.0.0, protocol 1.0, typed delegation schema 2.0.0. Patient tasks retain
schema 1.0.0 and the original two-tool behavior. Reference tasks request only
the existing evidence-search tool. The main harness constructs the reference
query from published catalog labels, not raw chart/question text. Opaque patient/
workflow/task/trace UUIDs remain in the existing signed authorization envelope;
reference mode contains no patient evidence, chart or clinical notes. This is
local authorization correlation, not a claim of formal de-identification.

The SDK executor enters INPUT_REQUIRED. The harness validates that exact tool
request, runs the authorized MCP call and sends only bounded authentic reference
results in the continuation. The independent service validates the typed request
and returns `medical-reference-v1`; the harness compares the returned artifact
with the supplied MCP result. The remote role has no database, filesystem,
model, MCP signing key or unrestricted tool client. No extra agent/server exists.

`clinical_intelligence_reference` 1.0.0 is a separately registered harness
definition: Context, patient graph, patient hybrid search, reference Medical
Evidence over A2A, combined local generation, Verification, review packet. The
existing `clinical_intelligence` 1.1.0 definition is retained for regression and
comparative evaluation. All steps use the existing permission/state/deadline/
token/tool budgets. No direct agent database/model access or clinical writes.

Combined synthesis uses the configured Ollama provider, with a separately
versioned constrained prompt/schema. Context reserves structured facts, notes
and external evidence; quoted source choices and fixed applicability labels
prevent fabricated values/citations. Potential relevance is unconfirmed, not a
diagnosis. The typed package preserves full provenance, bounded actual graph
paths and missingness outside the smaller model context.

Actual small-model failures led to prompt `clinical-reference-synthesis-1.1.0`:
contradictions can select only distinct supplied patient source pairs from the
same deterministic rule finding; otherwise the array is empty. This narrows
generation, without weakening rejection of unsupported/self-same-source claims.
It does not claim complete clinical contradiction detection or guaranteed model
success. Failed actual drafts remain in the dated acceptance receipts.

Existing deterministic patient verification is retained. A separate canonical
reference resolver/verifier checks corpus authorization, versions/hashes/excerpts,
graph path integrity and citation type; the existing patient verifier still
checks scope, values/units, times and conflicts. The Verification Agent receives
the report, and independent harness checkpoints repeat checks before review and
again on acceptance. Semantic entailment/applicability stays indeterminate or
requires human review. Source failure cannot produce an approvable packet.

Optional fields keep old stored artifacts/requests readable. Strict MCP schema
discovery requires updating the local client/server together. A reference task
cannot be sent to a legacy Card 3.0.0. No silent pending-workflow migration or
old patient-definition fingerprint change is intended; null reference options
are omitted from legacy idempotency hashes.

Official APIs checked before implementation:
[MCP low-level server](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/advanced/low-level-server.md),
[MCP structured output](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/servers/structured-output.md),
[A2A executor](https://a2a-protocol.org/latest/tutorials/python/4-agent-executor/),
[Neo4j parameterized queries](https://neo4j.com/docs/python-manual/current/query-simple/).
Existing pinned SDKs and transports are reused; no dependency update or training.
