# Main clinical intelligence workflow

`clinical_intelligence` **1.1.0** implements Milestone 21. It is a bounded,
source-grounded research workflow for fictional synthetic cases, pending clinician
review. Medical Evidence currently searches this patient's records and notes;
the separately governed reference literature corpus remains pending.

## Single-command synthetic demonstration

After installing the pinned environment, start your local Neo4j and Ollama and
explicitly cache the MiniLM weights using [EMBEDDINGS.md](EMBEDDINGS.md). Pull
`qwen2.5:0.5b` during setup using [GENERATION.md](GENERATION.md); runtime workflow
requests never download weights. Then, from the repository root:

```bash
uv run python -m scripts.run_clinical_demo
```

The runner verifies the checksummed case in
`data/synthetic/clinical_demo/v1`, migrates a new isolated SQLite database,
imports both modalities twice (asserting idempotent replay), builds a real
pretrained FAISS index, and projects the fictional patient into configured
Neo4j. Its dataset namespace differs from the older canonical fixture. Projection
replaces only this demo patient's rebuildable graph; no database reset occurs.
It starts its own backend/MCP worker and independent A2A worker on unused loopback
ports with fresh private credentials, grants only the case patient, calls the
start/status/result APIs, verifies conflict/missingness flags and unchanged
sources, and stops only those owned workers. Neo4j/Ollama remain externally
managed prerequisites. No clinical review is automatically submitted.

Each invocation creates `var/demo-runs/<uuid>/` containing `demo.sqlite`, real
index artifacts, `report.json`, `result.json`, `trace.json` and worker logs.
`--output-dir <new-directory>` selects an explicit destination; an existing
directory is refused. The report distinguishes `run`, `blocked` setup and
`failed` workflow/acceptance, returns a nonzero exit code on failure, and never
substitutes an inference result. Result artifacts contain synthetic clinical
content; the trace contains only correlation and execution metadata.

The case includes actual FHIR R4 resources, embedded `DocumentReference` text,
linked JSON narratives, same-time differing HbA1c measurements, same-time opposed
note polarity, and historical/missing information. These are fictional conflict
fixtures, not medical findings. The verifier flags potential conflicts without
adjudicating them; unsupported citations stop the run before review.

Configure `MAGE_MED_NEO4J_URI`, credentials, `MAGE_MED_OLLAMA_BASE_URL`, model,
license/digest and embedding cache through the established environment settings.
The runner explicitly uses MCP/A2A timeouts of 120/180 seconds for cold CPU
retrieval, under the unchanged 600-second workflow bound. It has no mock mode.

## Prerequisites and start commands

Use Python 3.11+ and the pinned workspace environment:

```bash
uv sync --all-packages --frozen
uv run alembic -c apps/backend/alembic.ini upgrade head
uv run mage-med import-fhir data/synthetic/fhir/r4/synthetic_patient_bundle.json --dataset-id mage-med-synthetic-r4 --dataset-version 1 --synthetic-seed 20261123
uv run mage-med import-text data/synthetic/clinical_text/synthetic_notes.json --dataset-id mage-med-synthetic-clinical-text --dataset-version 1.0.0 --synthetic --synthetic-seed 20261123
```

Start the configured Neo4j, cache the pinned MiniLM weights explicitly and build
the patient index using [EMBEDDINGS.md](EMBEDDINGS.md). Project this patient with
`uv run mage-med graph-sync --patient-id 9441a0a3-466d-5e01-9b73-6bfdd016ec69`.
Start local Ollama with the configured cached model as in
[GENERATION.md](GENERATION.md). Runtime requests never download weights.

Provision a local account with explicit patient grants as documented in
[API_AUTH.md](API_AUTH.md). Configure separate private `MAGE_MED_MCP_SIGNING_KEY`
and shared `MAGE_MED_A2A_SIGNING_KEY`, each at least 32 characters, and the
loopback endpoints in `.env.example`. Start
these processes in separate terminals with the same relevant environment:

```bash
uv run uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
uv run mage-med-evidence-agent
```

The backend hosts the single MCP server at `/mcp`; the independent Evidence
process exposes its real Agent Card at port 9001 and JSON-RPC at `/a2a`.
See [MCP.md](MCP.md) and [A2A.md](A2A.md) for inspection and protocol details.
The Evidence process receives only its delegation key, never the MCP/API keys.
HTTP authentication uses login-issued local account sessions. Clinician and
Researcher runs require current patient grants; Researcher access is synthetic
only and cannot review. Admin can manage local setup. Matching a caller-supplied
scope header does not grant access. Legacy `HARNESS_API_TOKEN` and configured
actor roles do not authenticate HTTP. This remains local prototype identity,
without enterprise identity/SSO. The four-route [dashboard](DASHBOARD.md) uses
these same real API and review contracts.

## Authenticated API

Send `Authorization: Bearer <login-issued-token>` and
`X-Patient-Scope: 9441a0a3-466d-5e01-9b73-6bfdd016ec69` on every request.
User identity/purpose come from server authentication, not a caller-supplied
actor, role, permission, claim, evidence list or workflow definition.

`POST /api/v1/patients/{patient_id}/workflows`:

```json
{
  "workflow_name": "clinical_intelligence",
  "clinician_question": "Summarize 4548-4 HbA1c and penicillin history from the supplied records.",
  "idempotency_key": "e2010f42-ce13-419c-b390-b01126d9d830",
  "as_of": "2026-11-27T00:00:00Z"
}
```

Choose a fresh UUID for each new request. Identical replay retains its original
state; a changed request under the same key conflicts. The question is bounded
to 512 characters; blank/NUL/invalid input rejects. Patient scope is immutable.
Then `POST .../workflows/{workflow_id}/execute` and
`GET .../workflows/{workflow_id}`. Execution returns the actual workflow state;
an HTTP 200 alone does not mean successful inference. Inspect `status` and
`error_code`. The GET response includes `review_packet`, `verification` and
`review`. `GET .../{workflow_id}/trace` and `/artifacts` provide authorized reads.

For nonblocking execution, use `POST .../{workflow_id}/start` (HTTP 202), poll
`GET .../{workflow_id}/status`, then read `GET .../{workflow_id}/result`.
Repeated starts return the existing state without repeating inference. Result
returns HTTP 409 while active and the durable `WorkflowView` once paused or
terminal, including failures with no review packet. Authentication, role and
server patient grants protect all three endpoints. Start owns an in-process task,
not an external job queue: graceful shutdown cancels it; interrupted persisted
runs retain the existing deadline/recovery semantics. Use one backend worker for
the local demo. Existing create/execute/GET APIs remain supported.

## Controlled execution

1. Authenticate, require explicit matching patient scope, resolve the actual
   patient and capture its canonical source fingerprint and as-of time.
2. Clinical Context reads structured history, observations and notes through
   real MCP and builds a chronological source index with missingness.
3. Verify both modalities are present, then retrieve patient graph context
   through a separately budgeted workflow MCP read.
4. Discover and submit a genuine A2A task to independent Medical Evidence. It
   requests its fixed graph/hybrid tools; the harness enforces permissions,
   performs real MCP reads and resumes the same task with selected authentic
   context. The remote artifact preserves provenance and conservative evidence
   groups. There is no local Evidence fallback or unbounded chart transfer.
5. Combine canonical, patient-scoped sources. A trusted synthesis operation
   calls the configured local LLM once on a bounded selection, preserving both
   modalities. It does not run hidden retrieval or grant the LLM tools. Questions
   and note content are untrusted data. The current conservative grammar permits
   exact supplied excerpts; candidate explanations are source-labeled unverified
   hypotheses, never new diagnoses or invented medical values.
6. Verification Agent checks all accumulated claims through its approved
   deterministic verifier. The harness independently repeats verification and
   checks sources, scope, times, exact quotes, citations and artifact consistency.
7. A deterministic operation composes `ClinicalReviewPacket` with all three agent
   outputs, local model identity/version/latency/token counts, exact source spans
   and references, supporting/contradictory groups, missingness, warning codes,
   unsupported and human-review claim IDs, and a structured verification report.
8. Final verification enters `AWAITING_REVIEW`; generated content remains
   `model_inferred`/`pending_clinician_review`, isolated from clinical records.

Successful execution consumes **18 steps / 7 tool calls**, including six MCP
calls and one deterministic local verification call. The repeated graph read
has a separate claim namespace and permission owner; both retrieval artifacts
remain traceable. Exactly three agents run, with no composer or generation agent.

The profile's defaults are 24 steps, eight tool calls, 16,384 reserved tokens,
600 seconds overall, 180 seconds per step, no workflow retries, and two synthesis
evidence slots. Configure `MAGE_MED_CLINICAL_*` explicitly in `.env.example`.
Individual agent, MCP, A2A and LLM deadlines can impose tighter limits. The
standalone CPU demo may need `MAGE_MED_MCP_TIMEOUT_SECONDS=120` and
`MAGE_MED_A2A_TIMEOUT_SECONDS=180` for a cold model load; configure these explicitly
before starting the backend. A 60-second delegation can expire during initial
semantic model loading even when the overall workflow budget is larger. The
provider's normal retry configuration cannot raise this profile's one-attempt
cap. Before dispatch, conservative UTF-8 input bytes plus output allowance and
512 overhead must fit the token reservation. Actual reported prompt/completion
counts reconcile the reservation on success. A failed/unknown-usage call retains
its reservation with `token_usage_status=incomplete`; no zero-cost fiction.

The full collected evidence stays in the packet; the LLM sees only its bounded
selection. Omitted counts and partial-context warnings are explicit. Retrieval
scores are ranking contributions, not clinical probabilities. Contradiction
rules are conservative hooks and cannot establish clinical truth. Valid source
integrity still has factual entailment `requires_human_review`.

## Failure, review and audit

Missing patient returns 404 before workflow creation; absent/mismatched scope
returns 403, invalid credentials 401, malformed payload 422. Missing notes or
structured history fails with `missing_notes`/`missing_structured_history` before
delegation. No Evidence sources fails with `no_retrieved_evidence` before
generation. Service/weight/index outages retain their existing explicit
`mcp_*`/`a2a_*` errors. Model outages/timeouts become `llm_unavailable`/
`llm_timeout`; harness deadlines use `step_timeout`/`workflow_timeout`.
Invalid citations, unsupported source excerpts or hypotheses fail with
`llm_invalid_citations`, malformed output `llm_output_invalid`, insufficient
context `llm_context_limit`, absent token counts `llm_usage_unavailable` and
source mutation `sources_changed`. No invalid synthesis becomes a review packet.
The main profile additionally requires returned graph relationships and a vector
contribution: empty graph fails `empty_patient_graph`, empty vector evidence
fails `no_vector_evidence`. Graph/model/index unavailability remains
`mcp_source_unavailable`. SDK task-group wrappers preserve these allowlisted
source errors instead of relabeling them as MCP transport outages.

`POST .../{workflow_id}/cancel` safely terminates active execution. Late results
cannot publish a packet or resurrect cancelled/failed state. Artifact and trace
size/budget limits fail explicitly. Source fingerprints are checked before and
after generation, at checkpoints and again at authenticated review.

Existing `POST .../{workflow_id}/review` accepts a `review_id` and `decision`
(`accept`/`reject`). Acceptance completes a research packet only; it does not
confirm a diagnosis, promote generated content or write a clinical record.
The immutable packet retains its original pending-generation label; the separate
audited review record records the authenticated decision. There are no medication,
prescription, order or intervention capabilities.

SQLite migration `0007` already stores state, separate artifacts, verification,
review and append-only traces; no new migration is needed. Trace sequence and
UUID correlate harness, real MCP and A2A plus generation-operation latency and
artifact hashes. Traces exclude questions, patient IDs, note text and model
output. Clinical content is visible only in authenticated patient-scoped artifacts.
Old workflow definitions/fingerprints and idempotency hashes are preserved;
additive optional fields default to `null`. Old profiles do not silently acquire
LLM inference or the new policy.

The stricter evidence requirements bump only the `clinical_intelligence` workflow
definition from 1.0.0 to 1.1.0. Wire schemas and SQLite revision stay unchanged.
Existing packets and reviews remain readable; an old pending 1.0.0 run cannot be
silently executed under the changed definition. Create a new run/idempotency UUID.

## Reproducible verification

```bash
uv run pytest apps/backend/tests/test_intelligence.py services/generation/tests -q
```

Unit providers are explicitly labeled and cannot satisfy semantic/inference
acceptance. The protocol fixtures still start real MCP HTTP and an independent
A2A process. Enable `MAGE_MED_RUN_NEO4J_SMOKE=1`,
`MAGE_MED_RUN_EMBEDDING_MODEL=1` and `MAGE_MED_RUN_OLLAMA_SMOKE=1`, with actual
Neo4j, cached MiniLM and Ollama available, to run
`test_complete_synthetic_case_real_retrieval_mcp_a2a_llm_verification`. It performs
authenticated workflow HTTP calls, real graph/vector retrieval, MCP/A2A, genuine
local inference, verification and SQLite reload. It writes a content-free
`clinical-intelligence-live-report.json` in pytest's temporary directory and
asserts unchanged canonical source fingerprint. Disabled gates skip explicitly;
enabled unavailable services fail. See [PROGRESS.md](PROGRESS.md) for actual runs.

No new dependencies or model downloads are required by this slice. Existing
pinned official SDKs are reused; the integration follows
[Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs)
and the [official Python A2A SDK](https://a2a-protocol.org/latest/sdk/python/).

## Human review and revision cycles

All review inspection and submission routes use the same authenticated reviewer
role and server patient grants as workflow execution. Within
`/api/v1/patients/{patient_id}/workflows`:

- `GET /pending-reviews?limit=50&offset=0` returns patient-scoped pending views
  (limit 1–100). Original model output, evidence and verifier flags are in the
  existing workflow view and immutable `/artifacts` response.
- `POST /{run_id}/review` accepts `review_id`, `decision` (`APPROVE`, `REJECT`,
  `REQUEST_REVISION`) and a nonblank `comment` (at most 4096 characters).
- `GET /{run_id}/review-history` returns immutable decision records with reviewer,
  run/patient/review/report IDs, UTC time, comment and SHA-256 of the reviewed
  artifact sequence. `GET /{run_id}/audit` returns the content-free trace ledger.

Only pending reviews accept a first decision. Identical decision/comment/identity
replay returns the saved result without adding history. Changed comments or a
replay under another identity conflict; contradictory terminal decisions reject.
Approval rechecks canonical sources and completes only the research packet.
Rejection closes it as `FAILED/review_rejected`. Revision closes the current run
as `FAILED/review_revision_requested`, with review status `revision_requested`.
Create a fresh workflow using `revision_of: <previous-run-UUID>`, a new idempotency
key and the revised clinician question. The parent must be in this patient's
scope, request revision, and use the same workflow profile. Generation and
verification execute anew; no draft is edited in place or automatically approved.
The revision comment remains in authorized history; the requester supplies the
revised question explicitly. Follow `revision_of` through views/history to inspect
all cycles, including their original model artifacts.

Decision records append to the existing SQLite immutable artifact ledger in the
same transaction as review state and audit. No migration is required. General
traces contain reviewer hashes and event codes, never comments. Legacy lowercase
`accept`/`reject` requests remain supported with optional comments for wire
compatibility; preexisting decisions retain their original review record/trace,
and are not retroactively fabricated into new history entries. Optional new
schema fields default safely; absent revision links preserve legacy request hashes.
A model/tool cannot submit a review-history artifact through the harness.

`APPROVE` does not medically validate a diagnosis, change generated assertion
classes, remove uncertainty or modify patient records. The original generated
packet retains its pending-generation label; the separate authenticated review
record records the research decision.
