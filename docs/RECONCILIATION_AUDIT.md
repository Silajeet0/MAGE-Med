# MAGE-Med reconciliation audit

Audit date: **2026-12-03**, Asia/Calcutta. Scope: the existing local checkout,
against the authoritative **FHIR R4 + two patient modalities** research PoC.
This is an audit, not a repair implementation or a release approval.

**Dated recovery update:** original A–J is the preserved pre-repair assessment.
R0–R3 actual recovery is in K, R4/R5 actual recovery is in L. Current status and
open acceptance are in CAPABILITY_CHECKLIST.md. Historical missing/runtime
findings are superseded only by the specifically demonstrated results below.
R6/R7 now have dated verified addenda M/N; R8/R9 remain OPEN. No final evaluation or release approval.

## A. Current architecture summary

**Do not restart development.** The repository contains a connected patient-data
PoC: FHIR/text ingestion, SQLite, patient Neo4j projection, genuine text
embeddings/FAISS, four-channel patient GraphRAG, local generation, exactly three
agent roles, bounded orchestration, genuine MCP/A2A, deterministic verification,
authenticated review, a React workbench and reproducible evaluations.

The important target gap is **curated reference knowledge**. Generic reference
document import and vector indexing exist, but no committed curated biomedical
corpus, reference graph projection or reference-aware clinical GraphRAG path was
found. Patient evidence must not be described as external medical knowledge.
Application-wide MLflow and fully joined distributed tracing are also incomplete.

### Inspected authorities and boundaries

Read `AGENTS.md`, `docs/POC_SCOPE.md`, `docs/ARCHITECTURE.md`,
`docs/IMPLEMENTATION_PLAN.md`, relevant historical/current sections of
`docs/PROGRESS.md`, and the only discovered handoff, `docs/HANDOFF.md`. Inspected
implementation, contracts, migrations, fixtures, dependency manifests/locks,
Compose, CI, frontend consumers and actual tests. ADR 001 fixes the three roles;
ADR 002 explicitly authorizes the current patient-evidence A2A mode while keeping
reference-only research pending. Other machines/accounts were not accessible.

The checkout was already substantially modified and contained untracked working
implementation. Git status was captured before auditing. No application code,
architecture authority, dependency declaration, model, source fixture or schema
was changed. New audit receipts are ignored under
`var/audit/reconciliation-20261203/`; this report is the requested source change.

### Actual execution path

1. Local FHIR R4 JSON is parsed with `fhirclient`, references are normalized, and
   accepted structured records and `DocumentReference` notes enter SQLite.
   Separate TXT/CSV/JSON note adapters share the canonical text path.
2. SQLite migration `0008_local_auth` owns clinical sources, provenance, accounts,
   workflows, artifacts, review history and audit. Patient timelines combine
   records and notes; graph/vector stores are rebuildable projections.
3. Neo4j projects patient facts, encounters, source artifacts and source-supplied
   terminology codes. Its schema also defines evidence/hypothesis types; those
   definitions do not establish a populated curated reference graph.
4. MiniLM CPU embeddings and FAISS have separate patient/reference scopes.
   Clinical GraphRAG reads the **patient** scope, combines structured matches,
   BM25, actual graph paths and vectors using weighted reciprocal-rank fusion,
   and rechecks canonical sources. This is genuine patient GraphRAG, not merely
   concatenation of agent answers. Reference GraphRAG is a remaining dependency.
5. The harness runs Context through three read-only MCP tools, makes its graph
   read, delegates Medical Evidence over independent A2A, mediates that agent's
   two approved MCP reads, performs local synthesis, invokes Verification and
   repeats deterministic gates before a clinician-review packet.
6. Generated artifacts stay separate from confirmed records. An authenticated,
   explicit backend review transition is required; no clinical action is exposed.

### Current runtime is not the previous session's runtime

Read-only probes today found API 8000, UI 5173, configured A2A, Ollama 11434 and
Neo4j 7687 **unavailable** (`ConnectError`/`ServiceUnavailable`). No services were
restarted during this audit. Consequently no current full clinical workflow,
browser session or real Neo4j traversal is claimed. Disposable MCP and independent
A2A test servers are different processes from that unavailable operator stack.

The existing SQLite store was opened with `mode=ro`: migration `0008_local_auth`,
2 patients, 12 notes, 14 note chunks, 2 index metadata rows, 15 workflow rows,
**0 reference documents and 0 reference chunks**. These are metadata counts,
not proof of index-file validity or a successful current workflow.

## B. Old-vs-new prompt mismatch matrix

The user reports older prompts at 5, 9–17, 22 and 23, with other work produced
elsewhere. Both complete numbered prompt sets and their execution transcripts
are not archived here. Therefore the following uses **current plan labels for
navigation**, not an invented reconstruction of what an old numbered prompt said.
Implementation findings take precedence over milestone numbers and old ledgers.

| Reported older number | Current reduced-plan subject | Actual reconciliation finding |
| --- | --- | --- |
| 5 | Local FHIR R4 ingestion | Implemented as local JSON parsing/import; no required FHIR server or imaging dependency. Keep it. Full profile/IG conformance is explicitly unclaimed. |
| 9 | Multi-tier Neo4j schema | Real typed schema/repository exists. Evidence node types are not proof that reference knowledge was ingested. |
| 10 | Patient projection/temporal queries | Real source-grounded projection exists; code-derived concepts only. Allergies remain in SQLite and are explicitly counted as skipped in graph projection. |
| 11 | Curated reference corpus | Generic licensed reference text storage/index inputs exist, but the required curated corpus and graph projection are absent. This is a target gap, not imaging work to restore. |
| 12 | Pretrained text embeddings/FAISS | Real CPU text inference and separate patient/reference indexing exist. No pretrained image model is needed or counted. |
| 13 | Vector reference baseline | Generic corpus vector search exists; patient vector baseline is evaluated. A curated-reference baseline is not yet demonstrated. |
| 14 | Hybrid GraphRAG | SQLite/keyword/Neo4j/FAISS fusion works for patient evidence. Reference concept/evidence expansion is incomplete. |
| 15 | Local generation | Real Ollama adapter and source-constrained synthesis exist. Current operator service is offline; old raw research drafts had poor source correspondence. |
| 16 | Bounded harness | Custom persisted controls exist; no large autonomous framework, imaging role or clinical write capability is required. |
| 17 | Genuine MCP | Official SDK server/client, five read-only tools and protocol tests exist. This is not a direct-call substitute. |
| 22 | React workbench | Four working backend-connected routes exist. Graph inspection is a table/JSON view, not an interactive spatial graph visualization. |
| 23 | MLflow/lightweight traces | Real local MLflow evaluation tracking exists; general API-workflow tracking and a complete request-to-review trace join remain unfinished. |
| Other reported work through 23 | Contracts, storage, text, synthetic data, three agents, A2A and review | Substantial implementation is present here. No claim is made about inaccessible checkouts, missing merges or their numbering. Verify capability by files and execution evidence. |

The older chest-X-ray experiment survives as an explicitly **blocked prerequisite
entry**, not an imaging subsystem. It must not be made a required release gate
for this two-modality target. Historical results should be preserved.

## C. Component implementation status

Classifications:

- **COMPLETE AND VERIFIED**: the bounded capability was exercised, not merely
  named. `[F]` means fresh audit execution; `[H]` means retained real execution
  evidence whose recorded source/report hashes were rechecked today. `[H]` does
  not assert current service availability or a fresh run.
- **IMPLEMENTED BUT UNVERIFIED**: code exists, but the specified target behavior
  lacks adequate execution evidence.
- **PARTIALLY IMPLEMENTED**: a working subset exists; the stated target boundary
  is incomplete.
- **MISSING**: no implementation/content satisfying that component was found.
- **BROKEN**: an exercised behavior failed or the current operational stack cannot
  provide it; availability failures are distinguished from application defects.
- **OUT OF SCOPE**: excluded from the authoritative target.

Statuses refer to the stated row, not the whole milestone. Verification of exact
source correspondence is not verification of medical truth or factual entailment.

### Data layer

| Target component | Classification | Evidence and limit |
| --- | --- | --- |
| Local FHIR R4 Bundle ingestion | COMPLETE AND VERIFIED [F] | Real parser/normalizer/import tests use temporary migrated SQLite; supported Patient, Encounter, Condition, Observation, MedicationRequest, AllergyIntolerance and DocumentReference. Local files suffice. |
| FHIR reference resolution | COMPLETE AND VERIFIED [F] | `fullUrl`, relative and URN aliases, persisted mappings, unresolved/ambiguous references, ownership and rollback are exercised. No identity guessing. |
| Clinical note ingestion | COMPLETE AND VERIFIED [F] | TXT/CSV/JSON and linked/embedded FHIR text are stored as actual note/chunk rows, with repeat-import and missing-link checks. |
| FHIR DocumentReference links | COMPLETE AND VERIFIED [F] | Embedded UTF-8 text and allowlisted relative local TXT attachments work; unsafe, missing and remote links fail. Local links require the configured import root; this is not remote retrieval. |
| Normalization, chunks and provenance | COMPLETE AND VERIFIED [F] | Stable IDs, sections/spans, original/normalized offsets, hashes and source linkage are tested. |
| SQLite timeline and scoped note/source reads | COMPLETE AND VERIFIED [F] | Chronological mixed-modality API, time fallback/unknownness and cross-patient boundaries are exercised. |
| Optional structured CSV/JSON adapters | MISSING (optional) | CSV/JSON **note** ingestion does not establish optional structured-domain adapters. They are not required for local FHIR acceptance. |

### Knowledge graph

| Target component | Classification | Evidence and limit |
| --- | --- | --- |
| Patient graph projection | COMPLETE AND VERIFIED [H] | Genuine final Neo4j suite and canonical projection tests passed. Facts/encounters/notes/source nodes use deterministic IDs and rebuildable projection. Today's service is offline. |
| Biomedical concept graph | PARTIALLY IMPLEMENTED | Source-supplied code/system/version concepts and MAPS_TO edges exist. No curated biomedical concept/association corpus or terminology enrichment was found. |
| Evidence graph | PARTIALLY IMPLEMENTED | SourceArtifact provenance works; EvidenceDocument/EvidenceChunk types and relationship rules exist. No curated-document projection pipeline was found. |
| Patient → concept → provenance links | COMPLETE AND VERIFIED [H] | Real graph tests cover source ownership, shared concepts and shared Bundles. |
| Curated concept → reference evidence links | MISSING | Patient source links are not reference literature links. |
| Temporal graph queries | COMPLETE AND VERIFIED [H] | Actual temporal/encounter filtering and vector/graph/hybrid comparison receipts exist; reference publication/version-time reasoning is not demonstrated. |
| Traceable graph provenance | COMPLETE AND VERIFIED [H] | Paths rechecked against the canonical projection. Retained two-patient legacy-query comparison: 5 foreign source refs before correction, 0 after. |
| Patient isolation | COMPLETE AND VERIFIED [F,H] | Fresh source/account/protocol scope tests plus retained genuine Neo4j/API regressions. No claim of an exhaustive security audit. |
| Allergy graph representation | PARTIALLY IMPLEMENTED | Allergy ingestion, timeline and structured retrieval work; graph schema has no Allergy node and sync explicitly reports omissions. This documented projection subset must not be presented as the entire chart. |

### Retrieval and AI

| Target component | Classification | Evidence and limit |
| --- | --- | --- |
| Pretrained text embeddings | COMPLETE AND VERIFIED [F] | Actual offline cached Sentence Transformers inference; CPU 384-dimensional MiniLM vectors, normalization and repeatability. No image inference or training. |
| FAISS persistence/reload/source mapping | COMPLETE AND VERIFIED [F] | Genuine imported-note semantic ranking/reload and separate reference-scope document/evidence indexing. Reference inputs in these tests are synthetic software fixtures, not clinical ground truth. |
| Vector-only patient retrieval | COMPLETE AND VERIFIED [H] | Actual FAISS baseline receipt and live retrieval gate; generic reference vectors also exercised [F]. |
| Graph-only patient retrieval | COMPLETE AND VERIFIED [H] | Actual Neo4j candidates, not a renamed keyword channel. Not rerun against an offline graph today. |
| Hybrid patient GraphRAG | COMPLETE AND VERIFIED [H] | Four actual channels, verified paths, weighted RRF, contributions, deduplication and temporal filters. Evidence-agent grouping alone is not the GraphRAG implementation. |
| Curated reference hybrid GraphRAG | MISSING | Clinical retriever constructs `EmbeddingScope(kind="patient")`; reference vector endpoints alone do not provide reference graph traversal/fusion. |
| Source validity/citation checks | COMPLETE AND VERIFIED [F,H] | Deterministic canonical-source, offsets/content/hash, patient/time and duplicate/unsupported claim checks; changed sources fail. |
| Local Ollama inference adapter | COMPLETE AND VERIFIED [H] | Retained genuine LLM/protocol workflow artifacts include actual Qwen model digest and latency. Today Ollama is unavailable; no model answer was manufactured. |
| Fact/hypothesis distinction | COMPLETE AND VERIFIED [F,H] | Typed exact-source findings, `unverified_hypothesis`, `is_diagnosis=false`, explicit uncertainty and mandatory review. Raw research baseline quality remains a separate negative finding. |
| Reliable medical entailment | OUT OF SCOPE as an established claim | Verifier deliberately requires human review where deterministic support cannot be established. No clinical validation is supplied. |

### Agents, protocols and review

| Target component | Classification | Evidence and limit |
| --- | --- | --- |
| Bounded Agent Harness | COMPLETE AND VERIFIED [F,H] | Typed/persisted transitions, policy enforcement, execution/token/tool budgets, retries, deadlines, cancellation and checkpoints. |
| Genuine MCP | COMPLETE AND VERIFIED [F] | Official `mcp==2.3.0`, actual Streamable HTTP initialize/discovery/invocation and denial; temporary real server reads imported SQLite records. Five-tool graph/vector success is additionally retained [H]. |
| Genuine A2A | COMPLETE AND VERIFIED [F] | Official `a2a-sdk[http-server]==1.3.1`; distinct process, Agent Card, task submission/continuation/status/artifact, get/cancel/ownership and unavailable-agent tests. Fixture span exchange proves transport; it does not independently prove fresh GraphRAG. |
| Independent Evidence Agent | COMPLETE AND VERIFIED [F,H] | Independent service performs the existing deterministic role. Harness mediates two approved MCP reads; no local fallback when A2A fails. Main operator service is currently offline. |
| Clinical Context Agent | COMPLETE AND VERIFIED [F,H] | Structured history/notes, source-linked chronology and missingness through approved tools. |
| Verification Agent | COMPLETE AND VERIFIED [F,H] | Deterministic verifier capability; harness repeats independent gates. |
| Agent tool permissions | COMPLETE AND VERIFIED [F] | Wrong patient/trace, restricted tools, invalid arguments and budget violations are tested before dispatch. No shell or clinical intervention tool. |
| Actual workflow/protocol execution traces | COMPLETE AND VERIFIED [F,H] | Persisted real event sequences and protocol trace propagation; bodies excluded. Full general HTTP correlation is a different partial row below. |
| Enforced human review | COMPLETE AND VERIFIED [F,H] | Actual account authorization and persisted approve/reject/revision transitions. Automated synthetic test decisions are not clinician validation. |
| Evidence Agent using curated references | MISSING | Current delegated payload and canonical verifier are patient-evidence contracts. A distinct reference evidence contract/path is needed; do not label patient retrieval as guideline research. |
| Durable remote A2A task history | OUT OF SCOPE as a required capability | Current SDK task store is explicitly in-memory and bounded; only the main harness ledger is durable. Remote restart recovery is not implemented and is not required distributed infrastructure for this PoC. |

### Frontend

| Target component | Classification | Evidence and limit |
| --- | --- | --- |
| Patient explorer | COMPLETE AND VERIFIED [F,H] | Real API consumer; fresh frontend tests/type/build and retained real Chrome patient/timeline/note/source navigation and scope checks. |
| Clinical assistant | COMPLETE AND VERIFIED [H] | Actual backend start/status/result flow, real generation and review packet in retained browser run. Cannot execute against today's offline backend. |
| Knowledge Graph visualization | PARTIALLY IMPLEMENTED | Real node table and graph JSON/link inspection. UI explicitly says interactive spatial layout is deferred. Do not claim a node-link graph visualization was tested. |
| Evidence inspector | COMPLETE AND VERIFIED [H] | Exact source spans/IDs and actual evidence anchors verified by Chrome. It currently inspects patient evidence. |
| Agent execution visualization | COMPLETE AND VERIFIED [H] | Persisted event table, MCP/A2A counts, state/errors/timings. No invented animation or live agent inference. |
| Review actions | COMPLETE AND VERIFIED [F,H] | Real backend state and immutable history; role restrictions; browser sent an explicit isolated research-test decision. |
| Real backend state and patient switching | COMPLETE AND VERIFIED [F,H] | No frontend clinical-data mocks in acceptance run; actual delayed-response switch and real 401/403/list filtering tested. Today's browser end-to-end gate is not run. |

### MLOps, evaluation and runtime

| Target component | Classification | Evidence and limit |
| --- | --- | --- |
| MLflow evaluation integration | COMPLETE AND VERIFIED [F,H] | Fresh local SQLite MLflow write/read, allowed metrics/hashes, canary exclusion, disabled telemetry and clinical-store rejection. Retained study observations and robustness runs exist. |
| General API/workflow MLflow integration | PARTIALLY IMPLEMENTED | No runtime MLflow call path outside evaluation/benchmark producers was found. Core workflow success is not proof that every API run was tracked. |
| Embedding model/version tracking | COMPLETE AND VERIFIED [F,H] | Revision/license/dimensions/normalization/preprocessing/runtime/index checksum in manifests; evaluation recipe includes embedding revision and index hash. |
| LLM/prompt tracking | COMPLETE AND VERIFIED [H] | Generation artifacts include actual identity/digest, parameters, prompt/schema versions/hashes and latency; evaluation recipe logs safe identity/version metadata. |
| Retrieval configuration tracking | PARTIALLY IMPLEMENTED | Patient responses/settings/index/graph hashes exist and evaluation logs them. No curated corpus/version or universal runtime MLflow receipt yet. |
| Agent workflow version tracking | COMPLETE AND VERIFIED [H] | Persisted workflow version/definition/policy fingerprint; corrected new receipts share `clinical_intelligence` 1.1.0 registration. Preserve historical metadata erratum. |
| Full API → harness → MCP/A2A → retrieval/generation → review trace join | PARTIALLY IMPLEMENTED | Harness/protocol trace IDs work. HTTP middleware assigns `request_id`, workflow creation separately assigns `trace_id=uuid4()`; no complete persisted bridge/general retrieval-generation span lineage was found. |
| Reusable evaluation and actual exports | COMPLETE AND VERIFIED [F,H] | Versioned fixtures, source labels, fixed settings, null denominators, bootstrap/Wilson estimates, JSON/CSV/PNG/report generation and real receipts. Tiny dependent synthetic data limits inference. |
| Final curated-reference evaluation | MISSING | Existing comparisons measure patient-corpus retrieval, not the missing reference-knowledge contribution. |
| Current operator service stack | BROKEN (unavailable runtime, not a proven code regression) | All probed operator endpoints and Bolt were unreachable today. Do not infer successful startup from yesterday's HTTP 200s. |
| Complete authoritative-target release | PARTIALLY IMPLEMENTED | Working patient PoC does not close corpus/reference GraphRAG, global tracking/correlation and clean-start acceptance. |

The remote durable-history row above distinguishes existing task functionality
from a nonexistent durability guarantee. Persistence belongs to the main SQLite
ledger; no additional distributed task infrastructure is proposed.

## D. Implementation file map

Paths below are actual files, not proposed directories.

| Boundary | Main implementation and contracts | Execution evidence locations |
| --- | --- | --- |
| FHIR and references | `services/ingestion/src/mage_med_ingestion/validation.py`, `normalization.py`; `apps/backend/src/mage_med_backend/importing/service.py`, `routes.py` | `services/ingestion/tests/test_validation.py`; `apps/backend/tests/test_fhir_import_service.py` |
| Text/DocumentReference/chunking | ingestion `clinical_text.py`, `text_structure.py`; backend importing `text_service.py`, `text_routes.py` | ingestion text tests; backend clinical-text and text-chunk API tests |
| SQLite/timeline/sources | backend `persistence/models.py`, `database.py`, `clinical_data/service.py`, `clinical_data/routes.py`; `apps/backend/migrations/versions/` | backend migration, persistence, clinical-data and auth tests |
| Patient graph and tiers | `services/knowledge_graph/src/mage_med_knowledge_graph/models.py`, `schema.py`, `repository.py`; backend `graph_sync.py` | backend `test_graph_sync_live.py`; knowledge-graph repository live tests; retained scope replay |
| Reference storage/index inputs | backend `embeddings/service.py`, `embeddings/routes.py`; `packages/contracts/src/mage_med_contracts/embeddings.py` | backend `test_embeddings.py`, `test_embeddings_model.py`; no curated corpus release artifact |
| Real pretrained embeddings and FAISS | `services/retrieval/src/mage_med_retrieval/embedding.py`, `index.py`; backend `embeddings/service.py` | `test_embeddings_model.py` actual offline CPU/reload/reference tests |
| Patient hybrid retrieval | backend `retrieval/service.py`, `store.py`, `graph.py`; retrieval `fusion.py`; contracts `retrieval.py` | backend `test_retrieval.py`, `test_retrieval_live.py`; fusion tests |
| Ollama and synthesis | `services/generation/src/mage_med_generation/provider.py`, `ollama.py`; backend `generation/service.py`, `prompt.py`; contracts `generation.py` | generation Ollama tests; backend `test_generation_live.py`; genuine workflow artifacts |
| Harness/agents | `services/agent_harness/src/mage_med_agent_harness/engine.py`, `state.py`, `registry.py`, `agents.py`; backend `harness/service.py`, `intelligence.py`, `store.py` | harness runtime/agent logic tests; backend specialized/intelligence/review tests |
| Real MCP | `services/mcp/src/mage_med_mcp/server.py`, `security.py`; harness `mcp_client.py`; backend `harness/mcp_reads.py` | backend `test_mcp_protocol.py`; MCP security and real-account grant tests |
| Real A2A | `services/a2a_evidence_agent/src/mage_med_a2a_evidence_agent/server.py`, `main.py`; harness `a2a_client.py`, `a2a_protocol.py` | `services/a2a_evidence_agent/tests/test_a2a_protocol.py`, `test_a2a_failures.py`; root `conftest.py` process fixture |
| Verification and review | `services/verification/src/mage_med_verification/engine.py`, `sources.py`, `rules.py`; backend `verification/service.py`, `harness/routes.py`; `auth.py` | verifier, auth API and review-cycle tests; versioned verification catalog |
| Dashboard | `apps/frontend/src/App.tsx`, `api/client.ts`, `workbench/patient.tsx`, `assistant.tsx`, `operations.tsx`, `session.tsx`, `ui.tsx` | frontend Vitest; `scripts/browser_dashboard_smoke.py`, `dashboard_browser_smoke.mjs` |
| Tracking and research | `services/evaluation/src/mage_med_evaluation/tracking.py`, `research_models.py`, `research_cli.py`, `metrics.py`, `reporting.py`, `reliability.py`; backend `middleware.py` | evaluation `test_research.py`; `data/synthetic/research_evaluation/v1`; retained research and integration receipts |
| Setup/release commands | `pyproject.toml`, `uv.lock`, `package.json`, `package-lock.json`, `.env.example`, `scripts/activate.ps1`, backend `demo.py`, `scripts/run_clinical_demo.py`, `infrastructure/compose.yaml`, `.github/workflows/ci.yml` | dependency/static/build checks; startup regressions; retained real demo |

## E. Actual verification commands and results

### Fresh audit execution

Only disposable fixture stores/protocol listeners were created. No normal graph
projection, user review, patient import, model download, service installation,
dependency update or operator-service restart was performed.

The commands below ran from the repository root. The selected test directories
were inspected first. The existing `.venv` was used without installation; no
fixture model was substituted in the three genuine embedding tests.

```powershell
$env:MAGE_MED_RUN_NEO4J_SMOKE='0'
$env:MAGE_MED_RUN_OLLAMA_SMOKE='0'
$env:MAGE_MED_RUN_EMBEDDING_MODEL='1'
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
.venv\Scripts\python.exe -m pytest services/ingestion/tests apps/backend/tests/test_fhir_import_service.py apps/backend/tests/test_clinical_text_service.py apps/backend/tests/test_clinical_data_api.py apps/backend/tests/test_text_chunks_api.py apps/backend/tests/test_embeddings_model.py apps/backend/tests/test_mcp_protocol.py services/mcp/tests services/a2a_evidence_agent/tests services/agent_harness/tests services/verification/tests apps/backend/tests/test_review_cycles.py apps/backend/tests/test_auth_api.py -m 'not neo4j_smoke and not ollama_smoke' -q --junitxml var/audit/reconciliation-20261203/focused-junit.xml --basetemp var/audit/reconciliation-20261203/test-tmp
```

**299 passed, 2 deselected in 511.69 s; exit 0.** The two deselected cases are
the all-five-tool Neo4j/FAISS gate and real-account Neo4j scope test; neither was
counted as passing. Breakdown: 25 ingestion parser/structure, 35 FHIR/text store,
5 clinical data/chunk API, 3 genuine pretrained embedding/index, 9 genuine MCP
protocol, 12 MCP security, 24 A2A contract/protocol/failure, 138 harness/agent
logic, 41 verifier, 2 review-cycle and 5 real-account API cases. Unit tests use
explicit test adapters where appropriate; transport tests use actual SDK wire
communication. The backend domain tests' test-only authentication override is
not evidence of production authentication; `test_auth_api.py` instead exercises
real accounts/grants independently, including MCP server-side grant checks.

```powershell
$env:MLFLOW_DISABLE_TELEMETRY='true'
$env:DO_NOT_TRACK='true'
.venv\Scripts\python.exe -m pytest services/evaluation/tests/test_research.py -k 'actual_mlflow or tracking_rejects or denominators_recall or repeats_are_clustered or fixture_generator' -q --junitxml var/audit/reconciliation-20261203/evaluation-junit.xml --basetemp var/audit/reconciliation-20261203/evaluation-tmp
```

**5 passed, 10 deselected in 33.76 s; exit 0.** Real local MLflow write/read,
canary exclusion, clinical-store rejection, deterministic fixtures and honest
denominator/uncertainty behavior. One vendor MLflow/SQLAlchemy `noload`
deprecation warning remains; it did not fail a test and was not suppressed.

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
. .\scripts\activate.ps1
npm.cmd --workspace @mage-med/frontend test -- --reporter=junit --outputFile=../../var/audit/reconciliation-20261203/frontend-junit.xml
npm.cmd run typecheck
npm.cmd run build
uv lock --check
uv pip check
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m mypy
git diff --check
```

**9 frontend tests passed**, TypeScript checks and frontend/shared-contract
production builds passed. Vite built 31 modules and reported a plugin-timing
advisory, not a build error. Frozen lock check resolved 140 packages; 133
installed packages compatible. Ruff passed; strict mypy passed **111 source
files**. `git diff --check` passed. These checks do not amount to rerunning a
browser session or all repository tests.

Read-only metadata probes are recorded in `runtime.json`; code/report integrity
in `historical-integrity.json`; fresh JUnit and module counts in `summary.json`.
The normal SQLite connection used `mode=ro`, and the attempted Neo4j query was
only `MATCH (n:GraphEntity) RETURN n.kind AS kind, count(*) AS count`; it failed
to connect. No clinical text, credentials, patient IDs or model prompts were
exported by these probes.

### Retained evidence revalidated, not rerun

`historical-integrity.json` checks **181/181 source hashes** and **59/59 report
hashes**, with **zero mismatches** against the preceding integration run. The
source hash set is not a claim to hash every repository test/config file.
Parsed actual XML/JSON rather than treating progress prose as proof:

| Retained artifact | Actual recorded outcome | Interpretation |
| --- | --- | --- |
| `var/integration/robustness-20261202/core-junit.xml` | 494 cases, 0 failures/errors, 0 skipped | Prior core regression; not today's test count. |
| `.../live-final-junit.xml` | 13 cases, 0 failures/errors, 0 skipped | Actual Neo4j, genuine embeddings/FAISS, local generation and protocol acceptance. |
| `.../scope-final-junit.xml` | 3 cases, 0 failures/errors, 0 skipped | Distinct-patient real graph and real-account API scope tests. |
| `.../graph-scope-comparison.json` | Legacy query: 5 foreign source refs; corrected: 0 | Actual historical issue/fix; no repair made in this audit. |
| `.../system-probes-v101/baseline.json` | 7/7 expected outcomes, 7 MLflow receipts | Three AWAITING_REVIEW successes and four intended safe failures; not seven completed syntheses. |
| `.../final-baseline/baseline.json` | 50 actual warm component samples | Hybrid n=10 mean 543.04 ms, empirical p95 885.64 ms; serial single-chart result, not throughput/capacity. |
| `var/browser-smoke/2c26c15c-5536-43db-9b74-23847ebb7e32/report.json` | Passed | Real Chrome, four routes, genuine workflow, account isolation, evidence anchors, mobile/accessibility checks and one explicit isolated synthetic review. |
| `var/evaluation/research-live-final/observations.json` | 111 observations: 108 run, 2 failed, 1 blocked | Research runner was not all green. Blocked entry was chest X-ray; two actual LLM calls failed. |

Read-only inspection of the existing MLflow database found 7 experiments and
279 total runs (275 FINISHED, 4 FAILED). This is a cumulative store across runs,
not the 111-observation study denominator. A FINISHED run can carry a blocked
evaluation-status tag; it is not automatically a successful experiment.

The previous raw-generation comparison reported strict source groundedness and
citation correctness of zero among scored drafts across arms. Those negative
results must remain visible. Production exact-excerpt validation and successful
integration do not establish that unconstrained baseline answers are medically
correct. No metrics, labels or historical failures were changed in this audit.

### Unrun gates today

No current real Neo4j, real Ollama clinical synthesis, full GraphRAG/MCP/A2A
clinical workflow or browser-to-live-backend acceptance was run: operator
services were unavailable, and graph live tests rebuild/delete projections.
They must use an isolated graph on the next authorized run. CI configuration was
read but not executed on GitHub; no clean-machine bootstrap is claimed.

## F. Broken or missing dependencies

| Finding | Actual state | Impact |
| --- | --- | --- |
| Operator runtime processes | API/UI/A2A/Ollama/Bolt unavailable today | Blocks fresh complete workflow, clinical model and live graph/browser verification. Availability failure does not prove code is defective. |
| Curated reference content and manifest | Missing in checkout; configured SQLite reference tables empty | Required external biomedical evidence cannot be retrieved or evaluated. Synthetic verification catalogs are not substitutes. |
| Reference graph projection/linkage | Missing ingestion-to-Neo4j path for curated evidence | Evidence type declarations cannot deliver concept-to-document traversal. |
| Reference-aware retrieval/verification/agent wire path | Patient-only clinical contracts and retriever | Cannot safely relabel corpus results as patient records; needs explicit scope-preserving contract work. |
| Global MLflow and correlation | Partial | Evaluation exports do not establish routine API-run metadata coverage or a joined request-to-review trace. |
| Local model/service prerequisites | Cached text weights were exercised; Ollama process unavailable | No training or hosted model is needed. Restore local runtime before live acceptance. |
| Dependency compatibility | Pinned environment checks passed | No broken package dependency was identified; no dependency installation/update was needed. |
| Historical documentation/status labels | Old milestone/history sections still describe earlier absence of now-working features | Reconcile dated summaries and current acceptance evidence; do not use the old 11–25 “not started” table as present state. |
| Release reproducibility | Substantial dirty/untracked implementation; prior source hashes retained | Current working implementation cannot be equated with an already packaged clean release. No commit/push was made. |

Readiness presently aggregates SQLite/Neo4j connectivity only. A green readiness
response, when running, does not certify model weights, FAISS freshness, MCP/A2A,
reference corpus, workflow or MLflow readiness. Model/service-specific errors
remain necessary. The previous cold graph read exceeded a 10-second diagnostic
deadline (20.19 s server time); warm read was 107 ms. Keep this limitation visible.

## G. Unnecessary imaging-related components

Searched application/service/package source, infrastructure, configuration,
dependency manifests and locks for DICOM/Orthanc/PACS, imaging agents/services,
PostgreSQL drivers and excluded infrastructure.

| Candidate | Finding | Classification / action |
| --- | --- | --- |
| DICOM, Orthanc, PACS, imaging APIs | No active implementation or required direct/locked dependency found | OUT OF SCOPE; nothing identified for removal. |
| Imaging Agent / imaging A2A process | No such registered role or service found | OUT OF SCOPE; keep exactly the existing three roles. |
| Pretrained imaging model/training pipeline | No required pipeline found | OUT OF SCOPE. PyTorch/Sentence Transformers are needed for text embeddings. |
| PostgreSQL/psycopg | No required service/driver found | OUT OF SCOPE. SQLAlchemy/Alembic/SQLite are valid core dependencies. |
| Kubernetes/Kafka | No required service/dependency found | OUT OF SCOPE; do not add them. |
| Chest-X-ray research entry | `research_cli.py` emits a blocked prerequisite; `reporting.py`, `tracking.py` and a test preserve/report it | OUT OF SCOPE for current release acceptance. It contains no working imaging inference or AUROC. Preserve history; select `--experiments 1 2 3 4 6` for the core study rather than obtaining imaging infrastructure. |
| Docker Compose | Defines Neo4j only | Optional startup mechanism, not an Orthanc/PACS dependency. Local Neo4j remains valid. |

No source or dependency was deleted. No excluded imaging service was found that
prevents the core application from starting.

## H. Minimal repair plan in dependency order

These are proposals for a subsequent implementation task. They authorize no
changes during this audit. Complexity estimates describe integration breadth,
not measured delivery time. Reuse the existing code and preserve contracts.

| Order / dependency | Minimal work | Estimated complexity | Exact acceptance criteria |
| --- | --- | --- | --- |
| R0 — before any acceptance run | Restore documented local operator services; use isolated SQLite/Neo4j/index paths for verification. Resolve configuration/process availability before changing application logic. | Low: configuration/process verification | API/UI/A2A/Ollama reachable; actual Neo4j connection succeeds; schema at expected revision; cached model availability succeeds; no port falsely accepted from an unrelated listener; no clinical source changes. Record actual versions/statuses. |
| R1 — before reference work | Reconcile capability-based acceptance mapping and current-vs-historical documentation. Preserve the old labels/results; explicitly exclude imaging experiment 5 from required core release. | Low: documentation/configuration selection | One current checklist maps each required target to implementation and evidence; missing corpus and global tracking remain open; no renumbering implies work completed on inaccessible machines; core evaluation selects only in-scope experiments. |
| R2 — after R1 | Curate a small legally usable corpus using existing ReferenceDocumentsRequest/import/chunk/index APIs. Commit only allowed reference assets/manifests, not arbitrary model-generated medical facts. | Medium: content provenance and deterministic import | At least a small nonempty, identified corpus with title/publisher/source/version/date/license/hash and exact chunk spans; repeat import is idempotent; invalid license/version conflict rejected; actual reference text retrievable; patient/reference stores remain separate. |
| R3 — after R2 | Implement the missing deterministic reference graph projection and curated concept/evidence links using existing typed node/relationship repository. | Medium–high: projection, provenance and rebuild semantics | Actual EvidenceDocument/EvidenceChunk and curated concept links appear in real isolated Neo4j; every clinical edge resolves to its exact corpus span/version; duplicates/rebuild stable; patient data do not populate reference knowledge; no unreviewed relation is presented as verified causality. |
| R4 — after R3 | Connect reference vector/keyword/graph candidates through a versioned reference evidence contract and canonical reference resolver, reusing existing fusion/index infrastructure. Do not cast references to patient modality/IDs. | High: retrieval and verification contracts | Vector-only, graph-only and hybrid reference queries return real source spans with separate contributions; a test requiring an actual curated cross-tier graph path succeeds; stale/corrupt/outdated/missing sources fail/degrade honestly; reference and patient scope cannot leak into one another. |
| R5 — after R4 | Connect the existing Evidence role, synthesis/verifier and evidence inspector to that separate bounded reference path. Preserve patient-mode ADR 002 compatibility; no fourth agent or autonomous tool. | High: versioned protocol/artifact integration | Real independent A2A task receives a minimized non-identifying reference request; existing authorized transport/tool boundary is enforced; actual corpus artifacts reach synthesis and deterministic citation checks; exactly three agents remain; every displayed reference citation resolves; no chart is sent wholesale or patient finding invented. |
| R6 — after R1; can follow existing patient flow before R5 | Close runtime MLflow and trace-correlation gaps with the current safe tracking boundary; add explicit policy/tool-contract and corpus lineage metadata as available. | Medium: lifecycle instrumentation and privacy tests | An actual API workflow has a persisted join from validated request ID to workflow/protocol/retrieval/generation/review IDs; versions/configs/hashes and actual outcomes recorded in local MLflow; tracking outage visibly degrades; canary clinical text, IDs, prompts, secrets and spans absent from general metadata/logs; model identity is the executed identity. |
| R7 — presentation gate after R3/R5 | Resolve the graph-visualization acceptance gap. Existing table/JSON inspection already meets the narrower repository workbench criterion; add a bounded node-link view only if that richer user-facing visualization is retained as required. | Low–medium: existing API/UI binding | Accepted criterion is explicit. If node-link visualization is required, it renders only actual scoped backend nodes/edges, supports source inspection and empty/error states, and passes patient switching/accessibility tests. Do not silently describe today's table as an interactive spatial graph. |
| R8 — after R5/R6 | Run final versioned core comparisons with curated-reference labels/configurations and genuine services; retain the earlier patient-only study separately. | Medium: fixture labels and execution/reporting | Fixed manifests/seeds/model revisions; actual metrics and denominators; all failures/blocked/not-run states exported and tracked; temporal and verifier/harness ablations clearly labeled; uncertainty estimates acknowledge shared-chart dependence; no superiority claim from unbalanced failed generations; no fabricated imaging metric. Poor measured quality may be reported honestly rather than hidden or forced to pass. |
| R9 — final gate after required rows above | Clean-start reproduction and research-release packaging, without rewriting working components. | Medium: cross-service acceptance and documentation | From frozen Python/Node setup and cached model instructions, a synthetic patient traverses both modalities, patient and curated reference retrieval, genuine MCP/A2A, actual local synthesis, verification, explicit authenticated review and audit/MLflow/traces. Run configured static/unit/security/protocol/frontend/build/live gates, patient isolation and outages. Record exact commands/outcomes and remaining limits; no clinical order or automatic approval. |

No mandatory FHIR server, image pipeline, extra agent, database replacement,
training, production deployment or distributed infrastructure is needed for any
repair above. Full FHIR profile certification, remote durable task recovery,
interactive graph layout beyond the accepted UI criterion, and optional
structured CSV/JSON adapters must not silently become release blockers.

## I. Estimated repair complexity

The table in H gives the estimate for each repair. R0/R1 are low-complexity
runtime/documentation work. R2, R3 and R6 reuse existing stores/typed repositories
but require provenance/privacy tests. R4/R5 carry the highest integration risk:
the current clinical evidence and canonical verification contracts require a
patient scope, while reference embeddings deliberately do not. Preserve the
two-modality enum and patient-mode compatibility through a separate versioned
reference contract rather than weakening existing checks. R7 is conditional
presentation work. R8/R9 are primarily evaluation/reproduction effort; duration
depends on the CPU model and external service availability. No implementation
time or success probability has been measured by this audit.

## J. Exact final acceptance and audit conclusion

Each repair's checkable acceptance is in H. Before final target release, all
required R0–R6, R8 and R9 conditions must have recorded actual results; resolve
the R7 visualization criterion explicitly. In particular, a real source citation
must resolve through the curated corpus and reference graph, an API workflow
must have joined privacy-safe metadata across transports and review, and a clean
synthetic case must run with the actual local models and genuine protocols.
Unavailable services, a missing corpus or skipped required gates remain blockers.

The minimum credible next implementation slice is the curated reference corpus
and its graph/retrieval connection, alongside closing runtime tracking/correlation.
The existing patient-data/protocol/workflow foundation should be retained. This
audit does not certify the authoritative target or final release as complete.

## K. Authorized recovery addendum — 2026-12-03, R0–R3

This addendum records implementation after the audit, authorized by the user's
separate recovery requests. It does not retrospectively change the original
audit commands, classifications, negative findings or scope. The original R7
proposal is now an explicit interactive-visualization requirement, still OPEN.

### R0/R1 prerequisites and current runtime

R0 restored the existing local SQLite/Neo4j/FastAPI/React/Ollama/MCP/independent
A2A stack, preserving user work, existing data/authentication and model caches.
Its genuine patient-only clinical workflow reached AWAITING_REVIEW: 18 steps,
7 tool calls, 3 agents, 12 evidence items, actual graph/vector contributions,
real MCP/A2A traffic and Qwen generation. No clinician decision was simulated.
R1 created the capability checklist and reconciled documentation/input handoff.
Receipts: `var/reconciliation/r0-r1-20261203/`. This is historical actual
verification, not a fresh R2/R3 end-to-end generation result.

R2 checked those receipts and current API/UI/Ollama/A2A HTTP200, Bolt listener
and cached embedding weights before proceeding. Final R3 checks again returned
HTTP200 from API readiness, UI, frontend API proxy, A2A Card and Ollama tags;
actual authenticated graph reads succeeded. No critical runtime prerequisite
remained blocked. API was safely restarted after checking no active workflows.
Normal services remain session processes; the isolated graph was stopped.

### R2 — COMPLETE AND VERIFIED for the authorized small corpus

Corpus `data/reference/medlineplus-diabetes/1.0.0/` contains actual NLM
MedlinePlus medical-test text for HbA1c, glucose, diabetes tests, insulin and
blood ketones. NLM's applicable public-domain permission/attribution record,
source URLs, displayed update dates, extraction versions and checksums are
preserved. Publication dates are unknown/null. No generated literature,
invented codes or synthetic patient notes are external medical evidence.

Actual operator SQLite: **5 documents, 49 chunks, 38 concepts, 4 candidate
associations**; corpus catalog is versioned and actual text is retrievable.
Existing reference writer/chunker and cached CPU MiniLM/FAISS are reused:
**49 real vectors**, stable checksum/reload/relevant search and repeat reuse.
Both original patient index metadata rows remain unchanged.

R2 source paths: new contracts `packages/contracts/src/mage_med_contracts/reference.py`,
loader `services/ingestion/src/mage_med_ingestion/reference_corpus.py`,
application `apps/backend/src/mage_med_backend/reference/service.py`, additive
SQLite migration `0009_reference_corpus`, existing embeddings transaction writer,
CLI and license validation. TXT/Markdown and concept/relationship CSV/JSON are
supported. PDF is not required and no PDF parser was introduced.

### R3 — COMPLETE AND VERIFIED for projection/source-linked traversal

Actual operator reference scope: **97 nodes** (5 documents, 49 chunks, 38 concepts,
5 source artifacts), **447 internal edges** (141 DERIVED_FROM,
302 MENTIONS_CONCEPT, 4 ASSOCIATED_WITH), plus **8 scoped patient bridges**,
**455 edges total**. Actual bounded query returned **96 source-verified paths**.
The demonstration includes Patient→Encounter→HbA1c Observation→Hemoglobin A1C
concept←EvidenceChunk→NLM HbA1c document→SourceArtifact; original offsets 903–1689.
The isolated live test also traversed a ClinicalNote. These are real graph
queries over actual external text, not synthetic medical relations or graph mocks.

R3 source paths: `apps/backend/src/mage_med_backend/reference/graph.py`,
`services/knowledge_graph/src/mage_med_knowledge_graph/reference.py`, additive
graph schema migration `0003_reference_projection`, existing typed DERIVED_FROM
endpoint extension and patient repository compatibility guard. Corpus-scoped
transactional rebuilds preserve other versions and other patients' valid bridges.
Traversal compares identities, source spans and graph properties to SQLite;
stale/corrupt sources fail explicitly. Shared concepts do not open another chart.
Patient-only queries exclude reference edges, preserving existing retrieval.

**Qualification:** all initial concepts/associations and patient mention bridges
remain candidate/extracted and clinically UNVERIFIED. Source-span correspondence
does not establish factual entailment, diagnosis, causation or a complete ontology.
This corpus is small patient education, not comprehensive practice guidelines.
Current GraphRAG/MCP/A2A/LLM still use patient evidence. R4/R5 are not implemented.

### Actual commands, failures and preservation

Exact reproducible commands/settings are in the dated R2/R3 section of
PROGRESS.md; machine receipts are in `var/reconciliation/r2-r3-20261203/`:

| Verification | Actual result |
| --- | --- |
| Corpus loader/store + existing embeddings/migrations, cached model enabled | 35 passed, 157.05 s |
| Reference graph + full KG, graph sync, patient retrieval and auth; isolated actual Neo4j and cached embeddings enabled | 43 passed, 281.46 s |
| Final source-specific license/metadata refinement | 23 passed, 1 explicitly deselected model test, 16.64 s; real model already passed above |
| CLI old/new argument regression suite | 7 passed, 0.48 s |
| Ruff lint / formatting | Passed / 238 files already formatted |
| Strict mypy | Passed, 117 source files |
| Frozen lock / installed package compatibility / whitespace | Passed, 140 resolved / 133 compatible / clean diff check |
| Real operator import, reference index/reload/search, graph sync/path query and repeated imports/index | Exit 0; expected counts and stable IDs/hashes |

Initial R3 had 4 failures/15 passes: caller supplied a reserved `causal` property.
Fixed caller, retained original guard; corrected focused run 6 passed before the
broader passing run. Initial operator import/index hit CLI subparser shadowing
and exited before imports; additive migration had succeeded. Fixed parser with
seven regression tests, then reran actual commands successfully. A final shell
without activation could not find `uv`; existing activation restored PATH and
both real compatibility checks passed. No failed attempt is counted as success.

A private SQLite backup precedes 0008→0009. All **11 original clinical/import
table hashes, both patient index rows and both patient-only graph views** match
their entry values. Protected harness/MCP/A2A/generation, previous evaluation
outputs and unrelated dirty work were preserved. No clinical records, secret,
patient fixture or model cache was replaced. No new dependency/infrastructure,
training, commit, push, source deletion or Git reset. Permissioned external
downloads contained no patient content. The only checked-in-intended new data
is the specifically allowlisted permitted corpus.

### Minimum remaining work

R4 is ready to begin as a separate authorized slice: reference-aware retrieval
contracts/resolver, vector/keyword/graph candidates/fusion and temporal/version
checks. R5 then integrates reference evidence into the existing three roles,
A2A, synthesis and verification without weakening patient-mode permissions.
R6 runtime MLflow/trace joins, R7 interactive multi-tier visualization, R8 final
evaluation and R9 clean release reproduction remain OPEN with exact acceptance
in the current checklist. No claim of reference GraphRAG or final integration
is made from a successful R3 traversal.

The previous 111-observation study, 108 measured/2 failed/1 blocked outcomes and
zero strict draft source/citation correspondence remain unchanged. Chest-X-ray
evaluation is excluded from mandatory two-modality release. No imaging or
PostgreSQL component needs removal. Stop after R3; no final release approval.


## L. R4/R5 recovery addendum — 2026-12-03

The authorized scope was R4 first, then R5, preserving existing implementations.
Actual R0–R3 stores/model/index/graph/paths and service prerequisites were checked
before work. No prerequisite was assumed from a progress label or stub. R4's
real acceptance receipt preceded R5. Original A–K findings remain dated history.

| Component | Current classification | Implementing paths and actual evidence |
| --- | --- | --- |
| Separate reference evidence | COMPLETE AND VERIFIED | `packages/contracts/src/mage_med_contracts/reference_evidence.py`, `reference_workflow.py`; no patient ID/modality, stable ref citations, exact metadata/span/hash/version, independent authorization. Old patient contracts retained. |
| Reference retrieval modes | COMPLETE AND VERIFIED for small corpus | Backend `reference/retrieval.py`, `routes.py`, existing KG `reference.py`, shared fusion utility. Real CPU FAISS/vector-only, actual graph-only, hybrid BM25/concept/vector/graph; 26 acceptance tests passed. Four results/mode; graph-only eight paths, hybrid eighteen, vector zero graph paths. Missing/stale channels explicit, no mode fallback. |
| Patient/reference package and local synthesis | COMPLETE AND VERIFIED for bounded case | `reference/generation.py`, `prompt.py`, existing harness service/intelligence and additive contracts. Exact-quote source choices, fixed uncertain applicability, both patient modalities and reserved reference context; actual local Qwen, no mocked acceptance. |
| MCP reference branch | COMPLETE AND VERIFIED | Existing single server/evidence-search tool and harness `mcp_reads.py`/`mcp_client.py`; exact signed corpus grant plus unchanged current patient/purpose/account/tool checks. Five names, genuine SDK transport, actual scope denial/outage tests. |
| Independent A2A reference mode | COMPLETE AND VERIFIED | Existing `a2a_client.py`, Evidence `server.py`, delegation schemas. Card 4.0.0, protocol 1.0, schema 2.0 reference, schema 1.0 patient retained; actual independent task/input-required/MCP/continuation/artifact flow. Public catalog query only, opaque ownership IDs, no chart/notes. |
| Canonical mixed verification and review | COMPLETE AND VERIFIED for deterministic checks | `reference/verification.py`, existing checkpoints/Verification Agent/composer; source type/scope/version/hash/excerpt/path and patient value/unit/time retained. Unsupported/indeterminate/human-review states; source correspondence is not entailment. Current saved packet rechecked with identical report identity; no operator approval. |
| Reference evidence inspector | COMPLETE AND VERIFIED for R5 | `workbench/reference.tsx`, assistant/client/typed additions; real Chrome exact source/title/citation navigation, eleven frontend tests and production build. No R7 graph redesign. |
| Runtime-wide MLflow/correlation | PARTIALLY IMPLEMENTED | Existing event correlation verified across this workflow; broader run tracking and privacy-safe joins remain R6. No R6 completion claim. |
| Interactive graph / final evaluation / release | PARTIALLY IMPLEMENTED / OPEN | R7/R8/R9 acceptance retained in current checklist; not performed by R4/R5. |
| Imaging / extra agents / PostgreSQL / training | OUT OF SCOPE | None introduced. Two patient modalities, three functional roles, same infrastructure. |

### Actual execution, failures and preservation

Exact commands, source paths, all passing/failing JUnit and qualifications are in
the dated R4/R5 PROGRESS.md section and ignored
`var/reconciliation/r4-r5-20261203/`. Final focused tests **44 passed / 3 explicitly
deselected external gates**: two new reference gates passed separately; existing
auth graph gate retains R2/R3 verification. Earlier broad
regression **222 passed / 2 failed / 3 skipped**; failures were legacy hash test
expectations, corrected with harness rerun. Real patient-only workflow passed.
Final real reference workflow **1 passed / 171.60 s**; no unit model counted as
live inference. Static checks passed, as did actual browser/backend inspection.

Normal operator workflow reached **AWAITING_REVIEW**, 19 steps, 7 tool calls,
74 events, three agent finishes, six actual MCP server calls and one completed
A2A task. Typed package: twelve patient items, four actual NLM chunks, twelve
public source-checked graph paths. Existing Qwen2.5:0.5b actual generation
**90,952.41 ms**, 1,161 input/544 output tokens, prompt 1.1.0, one attempt.
All sixteen source checks passed on current-code canonical re-verification with
the same report/review identity. Entailment/applicability remain human review.
No approval/rejection, clinical action, chart import, operator graph/index rebuild
or original clinical source edit.

Early reference drafts failed citation/self-contradiction validation. An actual
packet metadata-loss integration failure was repaired with regression. Final
prompt restricts contradictions to distinct source pairs flagged together by a
deterministic rule; verifier guards remain. A separate cross-rule-group mismatch
was deliberately reproduced and fixed with regression. Failures are retained,
not counted as successful inference. Operator checker also encountered a header
construction bug, one unavailable read without a captured cause, and a transient
status-GET disconnect. Subsequent real modes and the same workflow completed;
no model task was silently resubmitted. Cold reads remain a performance limit.

All original eleven clinical/import table hashes, both original patient index
metadata rows and both patient-only graph views match entry values. Private
settings/credentials, permitted corpus assets, model caches, lockfiles,
unrelated dirty/untracked teammate work and prior evaluation outputs preserved.
The audit cannot infer missing teammate merges from inaccessible history. No
dependency install, new mandatory infrastructure, source deletion, commit/push,
history rewrite or medical source fabrication.

### Minimum remaining work and readiness

R4/R5 are verified for the small permitted corpus and synthetic case, subject to
documented clinical/source/model limits. **R6 is ready as the next separate task**:
runtime MLflow, complete configuration/outcome metadata and privacy-safe trace
joins. Then R7 bounded interactive multi-tier graph, R8 final reproducible
comparative evaluation and R9 clean release reproduction. Exact acceptance and
dependency order remain in CAPABILITY_CHECKLIST.md. Existing study's 108 measured,
2 failed, 1 blocked observations and negative strict citation correspondence are
unchanged. This smoke establishes integration, not clinical validity, statistical
superiority or final-release readiness. Stop after R5.

## M. Authorized R6 recovery addendum — 2026-12-03

The subsequent user request authorizes R6 only, superseding earlier stop-after-R5
instructions. Earlier A–L findings remain dated history. No R7–R9 work or final
research release is claimed by this addendum.

R6 reuses the existing ledger, workflow/review persistence, retrieval/generation
receipts and local MLflow evaluation API. Backend `operations/{mlflow,projection,
service,routes}.py`, typed `mage_med_contracts.operations`, SQLite migration0010,
request middleware, additive MCP/A2A trace fields and the existing Operations UI
provide persisted request/workflow/agent/protocol/retrieval/inference/verifier/
review joins. Delivery markers are atomic with checkpoints; metadata exports
remain separate from clinical execution. Delayed review uses its own MLflow run;
failed approval gates do not overwrite the execution outcome.

Actual new operator workflow `70af5345-13fd-553b-a89b-e0f389388fb8` reached
AWAITING_REVIEW with real FHIR-derived context, notes, patient/reference GraphRAG,
Neo4j, cached MiniLM/FAISS, six actual MCP calls, one independent A2A task, three
agents and local Qwen inference. Twelve patient items/four reference chunks/
twelve public graph paths; sixteen mixed sources available, no unavailable
sources, canonical source integrity passed. Inference53,304.48ms,1161 input/
544 output tokens, prompt1.1.0; execution interval84,995.93ms. These are single
software smoke observations, not performance or clinical quality claims.

Execution MLflow run `585b63aa3dfd427faa3067a69a6bc7d6` was read back. After an API
restart, an actual authenticated rejection of only this new synthetic software
test packet created review run `a42d427d1de44854879853ab5f7d5052`, linked to the
execution. The execution remains FINISHED/pending-review; the review is delivered
FINISHED/rejected, workflow FAILED/review_rejected. No clinical approval was
claimed. An idempotent same-decision replay preserved the review revision and
verified final HTTP-request/report IDs in the downloaded MLflow artifact.
Original user pending reviews were untouched.

Dedicated tests exercise real local MLflow and actual MCP/A2A with explicitly
unit inference, canary exclusion, scope denial, outages, failure outcomes,
delayed review, request-delivery races, destination denial and evaluation API
compatibility. Broad clinical/auth/harness/protocol/review/generation/evaluation
regression:303 passed/6 deselected,497.67s. Later targeted tests cover the final
delivery refinements; their exact final results and all initial failures are in
PROGRESS.md. No unit inference is counted as genuine model acceptance.

The shared client rejects clinical SQLite and inherited remote artifact URIs.
Runtime exports omit raw patient IDs, names, notes, prompts, answers, clinical
questions, comments, authentication tokens and secrets; formatted JSON-log and
MLflow readback checks use explicit canaries. MLflow unavailable leaves the
clinical workflow pending review and records durable degraded delivery, with
one attempt per dirty revision/request rather than unbounded retry. Existing
historical experiments/results are not deleted, rewritten or relabeled. The
previous-machine raw archives remain absent as documented at cross-machine
handoff; no historical results were fabricated or rerun to replace them.

R6 addresses the previously partial routine workflow MLflow/trace capability.
Full exact acceptance status follows the dated PROGRESS.md verification ledger.
R7 interactive graph visualization, R8 final evaluation and R9 release remain
OPEN. Existing source-span/association/clinical-model limitations still apply.

## N. Authorized R7 presentation recovery — 2026-12-04

The user's subsequent R7 request makes interactive visualization mandatory and
supersedes the dated stop-after-R6 instruction. Earlier A–M findings remain
historical. This slice extends the four existing routes; it does not replay
original milestones or implement R8 evaluation/R9 release.

| Capability | Fresh R7 evidence / boundary |
| --- | --- |
| Actual interactive graph | Cytoscape.js3.35.0 renders actual authorized Neo4j nodes/edges, with distinct patient/concept/reference tiers and explicit empty tier4; zoom/pan/fit, keyboard selection/search, filters, bounded expansion, reset and legend. No invented inference nodes. |
| Graph authorization and size | New additive scoped endpoint uses fixed queries, canonical projection checks and independent reference authorization; strict200-node/600-edge/160-path/two-hop bounds, center retention and conservative truncation. Actual isolated API/account suite15 passed/55.37s, including401/403/404/409/422/503 cases and missing-corpus degradation. |
| Source and path inspection | Original authorized FHIR/note APIs and manifest-backed reference excerpts/offsets/version/license. Actual saved retrieval paths and cross-tier paths remain distinct, with saved paths prioritized when clipped. Individual patient retrieval edges are not fabricated into routes. ASSOCIATED_WITH is noncausal. |
| Evidence presentation | Patient observations/notes, external references, generated hypotheses, missingness and contradictory evidence remain distinguishable. Per-claim unsupported/indeterminate status is retained. A citation ID or vector hit is not medical verification or a graph path. |
| Execution and status | Actual R6 spans/trace events drive measured bars, timing/state/tool/protocol/error/retry/correlation details. Real counts/latency/model/corpus/retrieval/tracking metadata and existing diagnostic tables remain. No predetermined success or hidden reasoning. |
| Preserved behavior | Source/workflow access/review/MCP/A2A regressions20 passed/1 explicitly skipped; existing user/patient routes and review mutations retained. Ruff/format/strict mypy132 files, frontend lint/format/types/16 tests/build passed. |
| Real Chrome acceptance | Passed real mixed workflow `8b0b42f1-25a0-55e2-a65e-8769d22c405c`: six MCP calls, independent A2A, four reference chunks, Qwen inference51.30s, real graph/source/path/filter/scope interactions, timeline and explicit synthetic test review. Receipt `var/browser-smoke/6b318383-ea2a-45f3-a415-450d103a1d7e/report.json`; final rendered-view rerun `560d762a-a0fe-5ac7-9657-2dc1c1d183e4` also passed with desktop/390px screenshots inspected. Exact receipts/timing in PROGRESS. |
| Operator preservation | Final real API read75 nodes/163 edges/160 clipped paths:8 saved reference retrieval,72 patient relationship contributions,80 cross-tier. All19 backed-up canonical source/reference/index/workflow table hashes unchanged; no source reimport or workflow resubmission. |

Failed browser attempts from test-driver casing/asynchronous selectors/intentional
patient-run reset and a blocked service-unavailable resume are retained in
PROGRESS.md. They do not count as passes. Required local session services were
restored from existing stores/configuration; system graph7687 was untouched.
Screenshots/receipts/backups/private synthetic artifacts are ignored local data,
not new source prerequisites or committed credentials.

Remaining limits: the existing patient candidate view is bounded to three hops;
no unrestricted graph browser/editor, saved layouts or exhaustive paging.
Tier4 has no current Neo4j application projection. Patient retrieval persists
individual relationships; no guarantee of a full connected path. Bundle763kB/
239kB gzip triggers Vite's chunk warning. Chrome named-controls/landmark and390px
checks are not manual screen-reader/contrast certification. Reference source
correspondence/association does not establish patient applicability or clinical
entailment. Historical evaluation failures/negative findings and missing
previous-machine raw archives remain recorded.

**R7 verified for the bounded synthetic workflow. READY FOR R8.** Stop after R7; R8 final versioned core evaluation and R9 release remain open.

## R8 addendum - original Windows machine, 2026-12-04

The user's subsequent R8 A-G request supersedes the dated R7/pre-evaluation
stopping instruction. HEAD21963decbe928f7514a5c2371a69225a5faf89ba contains
R6/R7; current R8 changes are uncommitted. No original milestone was replayed,
data deleted, historical result replaced, model trained, extra modality/agent
added or release performed. Full evidence/commands are in
[EVALUATION_RESULTS.md](EVALUATION_RESULTS.md) and its linked methodology/failure
analysis. PRE_EVALUATION_CHECK remains the dated prerequisite investigation.

| R8 acceptance | Actual evidence / limitation |
| --- | --- |
| Reconciled two-modality evaluation | Real local FHIR/clinical notes, canonical SQLite, patient and distinct public-reference graph/vector evidence; ten questions, one fictional patient/two encounters |
| Correct baselines | All-canonical-source evaluation FAISS index addresses note-only production coverage; real graph-only candidates require graph relationships, no vector/keyword result fallback; same scopes/queries/labels/budgets |
| Reference contribution | Two three-arm cases; reference vectors add relevant definitions, graph expansion runs real paths but misses gold definitions; no demonstrated generated-interpretation improvement |
| Temporal/verification ablations | Six paired time cases,34 patient+11 reference independently labeled verifier fixtures,matched six raw drafts; actual verifiers,defined/null denominators |
| Actual protocols | Five direct/A2A pairs and four fault probes, genuine independent SDK exchange; two G workflows each six MCP calls/one A2A task |
| Historical findings preserved | Original111 observations/13 drafts,failed calls,patient-only arms,dependent cases,cold-start limits and blocked imaging unchanged; no mandatory imaging experiment |
| Actual observations | 302 measured A-G rows,all RUN; invalid claims/expected task failures remain in metric denominators. RUN describes measurement,not clinical success |
| Failed/blocked visibility | Historical108 RUN/2 FAILED/1 BLOCKED and interrupted2.0.0 pilot retained; new undefined/unmeasured values null; no unavailable mandatory runtime dependency hidden |
| Actual MLflow | 302 study runs read back; two real execution runs plus separate authenticated test-review lineage;302 derived correction rows explicitly not new samples |
| Reproduction/export | Versioned fixture/source/model/prompt/seed/corpus/graph/lock hashes; JSON/CSV/per-case/failure/environment/config/seven PNGs; documented CLI/fresh-path/isolated-service commands |
| Engineering vs clinical validity | Source identity/exact correspondence separate from semantics; zero raw-supported claims and rejection coverage0 retained; no clinical/diagnostic accuracy,superiority or universal-security claim |

Measured retrieval recall:patient vector.65/graph.40/hybrid.50; reference
1.00/.25/.75. Six raw drafts/ten claims:zero strict support; all ten rejected
in matched verification. Temporal wrong-window rate0 filtered vs.4583
unfiltered. All26 labeled invalid verification candidates detected,zero control
false rejections. Five A2A pairs consistent,154.04ms mean overhead. Two real
governed workflows reach AWAITING_REVIEW with correlated traces/MLflow; the
warm fictional packet alone receives explicit authenticated test review.
No independent clinical adjudication occurred.

New evaluation defects are documented/versioned, not used to dismiss old poor
results:2.0.1 fixes an observation-only temporal denominator before C ran;
2.0.2 separately corrects30 patient graph-participation diagnostics from saved
authentic channel contributions after fusion dropped relationship metadata.
Graph1.0/hybrid.9/vector0,with unchanged ranks/quality/latencies/model outputs.
The2.0.0 interrupted pilot and all725 original2.0.1 input files remain intact.
Read-only rescoring reproduces13/13 historical zero-groundedness drafts:38/53
context-invalid links,15 valid IDs failing strict excerpts,one shorter verbatim
subspan. No old metric bug explains the zero; source-copy support is not a
semantic truth oracle. The old two failed provider bodies were not archived.

Actual checks:final R8 unit13 passed/23.11s; earlier research/R8 regression23
passed/143.38s;95 selected security/protocol cases passed/118.80s. Ordinary R6
five tests now pass115.93s after real SDK/schema fixture initialization;
delivery assertions unchanged and old failures preserved. Ruff/format287 files
and strict mypy143 sources pass; locks unchanged140 resolved/133 compatible.
Frontend unchanged; prior actual R7 browser/16 tests/types/build retained.

Final validation exited0:302 measured/302 derived,30 corrected diagnostics,
108 executed source hashes match archive,725 input files identical,two
correlated G workflows. Redirected correction shell reported1 after SDK INFO
stderr although its artifact result is RUN302/302; both outcomes retained.
SQLite0010/quick_check/FK checks pass;19 canonical tables,18 old workflows/
47 artifacts/579 traces and3460 operator files unchanged;study additionally
checks2169 historical evaluation/fixture files. No operator graph/index rebuild
or source reimport. Teammate ignored raw receipts remain unavailable,not
invented; new original-machine evidence is independently retained.

**R8 executed and verified for the documented synthetic research scope.
Ready for separately requested R9 acceptance; stop after R8.** R9/release remains
unrun. One dependent/exposed patient fixture,limited corpus/model/labels,
indeterminate applicability,small transport/system samples and absent clinical
ground truth remain material limits.

## R9 final audit addendum - 2026-12-05

The final R9 request supersedes the dated R8 stopping instruction. Clean entry
e67fae6a60ffa7f207fbb76d02f272d30b75b0aa contains owner-committed R8 source.
No original milestone replay,new modality/training/role/infrastructure or full
comparative-study rerun. Current capability classifications/source/contract/test
evidence and all20 final criteria are documented in FINAL_RELEASE_REPORT.md.

Actual R9 gates:592 component tests passed/22 live deselected,1452.76s;separate
22 real graph/model/retrieval/protocol gates passed/596 deselected,674.91s.
Final focused startup/release19 passed,16.50s. These groups overlap and are not
pooled with older results. Frontend16 tests/types/lint/format/build pass;Ruff/
format299 files and mypy143 sources/four release scripts pass. Frozen locks
unchanged133 compatible installed/140 resolved. Fresh0010 migration,integrity,
FK and no-drift checks pass. Vendor/bundle/platform warnings remain disclosed.

Real Chrome main workflow30527e92-60fa-5ed3-8b12-bcc7737ac42c reaches review,
then authenticated explicit test APPROVE/COMPLETED with real local inference,
patient/reference GraphRAG,six MCP calls/one independent A2A task/three roles,
source/provenance/graph/execution views and actual execution/review MLflow
readback. Twelve patient items/four chunks/twelve paths;source check passed,
one mixed indeterminate and missingness retained. Actual inference90.98s,
execution152.00s;not clinical correctness. Main real graph75 nodes/163 edges,
three populated tiers/empty inference tier,source/path/filter/zoom/isolation,
390px and named-control/landmark checks passed;screenshots inspected.

Controlled incomplete case990674d2-1fa0-5e8b-a46b-d285f24dcdae remains
AWAITING_REVIEW,three missing entries/one indeterminate and real protocol/model/
tracking evidence. A real restricted Clinician's foreign-patient read returns403,
workflow count unchanged. Both questions share one fictional chart,not two
independent clinical patients. Report and full private receipts:
var/browser-smoke/b9f84c26-548b-4f25-9eb9-b7780acfa7c0/. No fabricated outputs,
reviews,protocol traffic or metrics satisfy acceptance.

Critical small fix:Windows venv launcher cleanup could leave its child serving.
The final worker owns the actual interpreterPID while retaining CPython venv
prefix/packages;actual PID/package/socket regression and real startup/demo pass.
Earlier failed cleanup/blocked tree-kill/test-import attempts remain in the R9
ledger. No privileged process-tree enumeration is required by the final code.
Initial model-manifest sandbox failure and owned-service restoration are also
retained;existing cached models reused,no downloads. No stable clinical module
rewrite. New consolidated starter preserves external stores and distinguishes
connectivity from model/index/protocol/workflow readiness.

Final read-only preservation confirms3608 recorded source/index/evaluation files
and27 complete operator table hashes unchanged. R8 original302/derived302 rows,
30 diagnostics andten public aggregate payload hashes pass sanity with zero new
experimental samples. Historical111 observations,failed calls,strict-zero
groundedness,patient-only/dependent fixtures,blocked imaging and cold-start limits
remain. Teammate private archives remain unavailable,not recreated. Public
aggregate export is portable;raw data/drafts/private stores remain ignored.

Owner-approved MIT LICENSE added;all separate data/model/package attribution
preserved. Required technical documents and28-section academic report,paper,
demo,viva and final release report prepared with verified primary references.
No clinical validity,GraphRAG superiority,universal security or architectural-
novelty claim. Partial inference projection/allergy graph/full FHIR validation/
manual accessibility/other-OS assessment are explicitly bounded,not hidden.

**R9 local engineering verification and academic release preparation passed.
Stop after R9.** This is a candidate for owner source/document/export review
and explicit commit/tag/archive authorization,not a publication,production
deployment or clinical certification. No commit,push,tag or release performed.
