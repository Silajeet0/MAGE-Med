# Three specialized agents

This is the user-revised Milestone 18 slice; see [ADR 001](ADR_001_THREE_AGENT_REVISION.md).
Exactly three roles register in the custom Agent Harness: local Context and
Verification handlers, and an A2A delegation adapter for independent Medical
Evidence. See [A2A.md](A2A.md) and [ADR 002](ADR_002_A2A_PATIENT_EVIDENCE.md).
They cannot
access databases, network clients, files or models directly. All clinical reads
cross harness permissions and genuine MCP; deterministic verification uses a
separate narrow application-owned capability. No agent framework is added.

| Agent | Typed requests/results | Approved MCP tools | Local capability | Limits |
| --- | --- | --- | --- | --- |
| Clinical Context | `ClinicalContextRequest` / `ClinicalContextResult` | summary, observations, notes | none | 3 calls, 24 evidence items |
| Medical Evidence | `MedicalEvidenceRequest` / `MedicalEvidenceResult` | graph, hybrid evidence search | none | 2 calls, 16 evidence items |
| Verification | `VerificationAgentRequest` / `VerificationAgentResult` | none | `verify_evidence` | 1 call, 64 evidence items |

All schemas are Pydantic v2 with forbidden extra fields and version `2.0.0`.
Results retain task/workflow/patient/trace IDs and a mandatory pending-review
status. TypeScript result unions mirror the role-specific artifacts. Capability
definitions are returned by authenticated, patient-scoped
`GET /api/v1/patients/{patient_id}/workflows/agents`.

Clinical Context reads exact structured facts and note chunks, deduplicates by
stable source identity, and returns a chronological case summary as a source
index into its outer artifact's exact claims/facts. Known event times sort first;
unknown times sort last. Future events are excluded as of the requested clock.
Missing values, missing imported domains and partial context are explicit.
Negation, experiencer, uncertainty and source text are retained verbatim; no
diagnosis, negative finding or narrative interpretation is invented.

Medical Evidence calls real graph-only traversal and hybrid GraphRAG, retaining
native ranking contributions, graph relationships, source IDs and provenance.
Its corpus is **patient records and notes**, not external guidelines. A supplied
`focus` claim gets supporting IDs only for exact quote/structured-field
correspondence. Other retrieved items remain unassessed. Existing same-time,
same-unit measurement disagreement and opposed-note-polarity hooks identify
**potential** conflicts, including both sides. Different dates/units or inferred
medical meanings are not adjudicated. No LLM stance assessment is claimed.

Verification's local tool resolves caller-supplied references and/or earlier
workflow artifacts against canonical SQLite through the existing real verifier.
It checks citation identity, source existence/version, scope, time, duplicates,
missing citations/data, unsupported exact quotes/values and output consistency.
The typed report preserves rejected claims and human-review uncertainty. Only
available own-patient source content is returned. The harness re-runs that
verification request at its independent checkpoint; it does not trust an agent's
claim of success or a forged report. Bad references produce a persisted rejected
report and FAILED workflow. Factual entailment always requires human review.

## Execution and failure policy

Server-owned workflow names are `clinical_context`, `medical_evidence`,
`verification` and `three_agent_review`. Context/Verification remain `2.0.0`;
Medical Evidence/combined now use `3.0.0` and always invoke the independent A2A
service. The typed agent artifact schema remains `2.0.0`. The combined
workflow invokes Context → Medical Evidence → Verification, consuming **12
steps and 6 tool calls** including agent invocations and three independent
verification checkpoints. The existing default budgets (16 steps, 8 calls) fit;
CPU cold loads require explicitly suitable step/total deadlines. Agents have no
retries, no generated tokens, and no model dependency. A zero-token budget works.

Capabilities and workflow grants independently restrict operations and call
counts. The harness enforces deadlines/cancellation and validates result scope,
output size, exact timeline/source fields and citation/stance consistency.
Failure codes include denied scope/tool, exhausted budgets, MCP unavailable or
timeout, source changes and evidence-verification failure. The execution states
remain PENDING/RUNNING/VERIFYING/AWAITING_REVIEW/COMPLETED/FAILED/CANCELLED.
Empty evidence abstains and cannot become an accepted packet. Tool failures
return no direct-service fallback or canned model answer. General traces contain
role/tool/timing/hash/error metadata, never clinical text, queries or claims.

## Run through the existing authenticated API

Follow [MCP setup](MCP.md), using the same private signing key/backend/database.
For Medical Evidence, explicitly start Neo4j and cache/build the real patient
embedding index first. No tool silently downloads weights or rebuilds projections.
Ollama may be unavailable: this deterministic slice does not invoke it. Start
`uv run mage-med-evidence-agent` separately with the shared private A2A key;
missing/unavailable A2A fails explicitly and never executes Medical Evidence
inside the backend.

Create using `POST /api/v1/patients/{patient_id}/workflows`, with the private
harness bearer and matching `X-Patient-Scope` header, for example:

```json
{
  "workflow_name": "three_agent_review",
  "idempotency_key": "f4c80dc4-d6c4-40e8-a4fd-f0578fec02d8",
  "as_of": "2026-11-26T00:00:00Z",
  "agent_input": {"query": "clinical history observations notes"}
}
```

Execute with `POST .../workflows/{workflow_id}/execute`. Retrieve typed artifacts,
reports and content-free traces with the existing `/artifacts`, workflow-view
and `/trace` endpoints. Each artifact's `agent_output.agent` discriminates its
typed result; evidence and exact claims stay in that artifact. `agent_input`
accepts bounded `focus`, `references` and `claims` for independent evidence or
verification runs. Inputs are untrusted selections, never medical ground truth.
Review remains a separate authenticated action; no agent can accept itself.

## Verification

```bash
uv run pytest services/agent_harness/tests/test_specialized_agent_logic.py apps/backend/tests/test_specialized_agents.py -q
```

Unit tool doubles are explicitly isolated. Application tests use genuine
loopback MCP and real SQLite. Enable `MAGE_MED_RUN_NEO4J_SMOKE=1` and
`MAGE_MED_RUN_EMBEDDING_MODEL=1` for the actual independent Medical Evidence and
combined workflow gate, using verified cached MiniLM and actual FAISS/Neo4j.
It saves content-free `three-agents-live-report.json`. Exact commands/outcomes
and any unrun gates are recorded in [PROGRESS.md](PROGRESS.md).
