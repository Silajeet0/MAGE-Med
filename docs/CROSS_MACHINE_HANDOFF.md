# Cross-machine handoff verification — 2026-12-03

**READY FOR RECOVERY PROMPT 4.** R0–R5 source implementation is present and the
bounded synthetic/reference workflow has been verified on this machine. This
handoff does not implement R6–R9 or establish final release or clinical validity.

## Checkout and committed implementation

- Branch: `main`; commit: `41b55c890c45a44857656345638407ee6dc5945d`,
  `Reconciliation R5`, committed 2026-12-03 16:31:34 +05:30.
- Entry working tree was clean. No tracked files were missing. The latest commit
  contains the recovery implementation across 127 changed files; its parent is
  `f4c6033` (`CI fix`). No commit, push or history rewrite was performed here.
- Recovery source, tests, all nine SQLite migrations, corpus assets, `uv.lock`
  and `package-lock.json` are tracked. In particular, reference corpus ingestion,
  reference graph repository/application projection, separate evidence/workflow
  contracts, retrieval/routes, prompt/generation/verifier, MCP/A2A extensions,
  harness integration and React reference inspector are present.
- Read AGENTS.md, scope, architecture, implementation plan, progress, handoff,
  reconciliation audit, capability checklist, reference corpus/contracts,
  GraphRAG/protocol documentation and ADRs 001, 002 and both ADR 003 files.
  Earlier dated “R4/R5 pending” passages and Windows paths are historical;
  the later R4/R5 addenda and this fresh verification describe current capability.
- No missing runtime source file or disconnected recovery integration was found.
  Local databases, indexes, credentials and ignored operator checkers are not
  source-code prerequisites that should have been committed.

## Local environment

| Item | Observed environment |
| --- | --- |
| OS | Ubuntu 26.04.1 LTS, x86_64; Linux 7.0.0-27-generic |
| CPU | AMD Ryzen 3 7320U, 4 cores / 8 logical CPUs |
| Memory | 6.5 GiB RAM, 6 GiB swap; about 1.5 GiB available at entry; swapping increased during concurrent checks |
| GPU | AMD Radeon 610M (PCI 1002:1506); inference used CPU; PyTorch is a CPU-only build |
| Storage | Approximately 244 GiB free at entry |
| Python | Existing `.venv`: 3.11.15, matching `.python-version`; system Python 3.14.4 was not used for the application |
| Tooling | uv 0.13.12; Node 24.18.0; npm 11.16.0; Node satisfies the declared >=24 requirement |
| Graph runtime | Installed Neo4j Community 2026.10.2, Java 21 for the repository-local instances; compose still pins 2026.10.1 and was not changed |
| Models | Cached pinned MiniLM and Ollama Qwen2.5:0.5b; no weight download or training |

`uv sync --all-packages --frozen` restored 23 missing/rebuilt installed packages,
including the locked evaluation dependencies. `npm ci` installed 156 packages.
The lockfiles were unchanged. Final offline frozen sync and installed-package
compatibility checks passed for 131 installed packages; offline lock check
resolved 140 packages. Platform-dependent counts differ from Windows.

Pinned application packages include FastAPI 0.165.0, Pydantic 2.14.4,
Sentence Transformers 6.3.0, PyTorch 2.10.0+cpu, FAISS CPU 1.16.0,
Neo4j Python driver 6.4.1, MCP 2.3.0, A2A SDK 1.3.1 and MLflow Skinny 3.18.0.
Installing the evaluation dependency does not implement runtime MLflow (R6).

The existing private `.env` already had relative model/index paths, local signing
keys and the intended loopback endpoints. Its configured graph port 17687 was
inactive at entry. No machine-specific path or credential was copied from the
previous developer, and `.env` was not changed or printed. Existing PowerShell
activation is Windows-specific; Linux uses `.venv/bin/python` and system Node.

## Restored services and artifacts

| Component | Actual restoration / final state |
| --- | --- |
| SQLite | Backed up through SQLite's backup API, then upgraded `0008_local_auth` → `0009_reference_corpus`; Alembic check reports no schema drift |
| Patient data | Existing one synthetic patient, seven notes, two synthetic imports retained; no clinical source reimport needed |
| Patient graph | Existing repository-local store restarted on 17687/17474; stale patient projection archived and rebuilt from SQLite: 18 nodes / 32 relationships, 2 source artifacts / 3 patient concepts; allergy graph omission remains explicit |
| Reference corpus | Imported tracked `medlineplus-diabetes@1.0.0`: 5 actual NLM documents, 49 chunks, 38 concepts, 4 source-attributed candidate associations |
| Reference graph | Rebuilt from corpus: 97 public nodes / 447 internal relationships, plus 8 scoped patient bridges; 96 source-checked cross-tier paths returned |
| Patient FAISS | Existing registered patient index retained; its original metadata row is unchanged; real operator workflow retrieved patient vectors successfully |
| Reference FAISS | Built 49 real vectors, index `d5fe2bff-01bf-451b-8510-ca97ecbfee58`; file SHA-256 `450903efb26fc3204b33e5d3b921aaa1b7517620d34bfe02828d9c27c5d50f23` |
| Embedding model | Cached `sentence-transformers/all-MiniLM-L6-v2`, revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, 384 dimensions, normalized CPU vectors |
| Ollama | Existing service on 11434, runtime 0.40.19; Qwen2.5:0.5b, Q4_K_M, digest `a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67` |
| API / single MCP | Started existing FastAPI application on 8000; MCP mounted at `/mcp` |
| Independent A2A | Started existing service on 9001; actual Card version 4.0.0 and task/artifact exchange |
| React workbench | Vite on 5173; UI and API proxy returned HTTP 200 |

API readiness returned HTTP 200, SQLite and Neo4j available. Agent Card, Ollama
version, UI and proxied readiness also returned HTTP 200. Services are local
session processes, not boot-persistent services. The system Neo4j on 7687/7474
was left untouched; the project's configured credentials did not authenticate
there. No credential guessing or system-service reconfiguration followed.

Destructive graph acceptance used a new store at
`var/cross-machine-handoff/test-neo4j` on 27687/27474 with loopback binding,
128/256 MiB initial/max heap and 64 MiB page cache. It was stopped after tests.
The existing operator graph retains its existing loopback-only, auth-disabled
configuration; application account/MCP/A2A authorization remained enforced.

Actual operator startup commands (separate repository-root shells, with output
redirected to the ignored receipt directory during this run):

```bash
NEO4J_HOME=/usr/share/neo4j NEO4J_CONF="$PWD/var/demo-neo4j/conf" JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64 neo4j console
.venv/bin/python -m uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
.venv/bin/python -m mage_med_a2a_evidence_agent.main
npm --workspace @mage-med/frontend run dev -- --host 127.0.0.1 --port 5173
```

## Commands and actual results

Run from the repository root. Local receipts, JUnit, backup, graph archives and
synthetic workflow packets are under ignored `var/cross-machine-handoff/`.
Do not commit that directory or its private account credentials.

```bash
UV_CACHE_DIR=/tmp/mage-med-uv uv sync --all-packages --frozen
npm ci --cache /tmp/mage-med-npm --no-fund --no-audit
UV_CACHE_DIR=/tmp/mage-med-uv uv sync --all-packages --frozen --offline
UV_CACHE_DIR=/tmp/mage-med-uv uv pip check
UV_CACHE_DIR=/tmp/mage-med-uv uv lock --check --offline
.venv/bin/python -m alembic -c apps/backend/alembic.ini upgrade head
.venv/bin/python -m alembic -c apps/backend/alembic.ini check
.venv/bin/python -m mage_med_backend.cli import-reference-corpus data/reference/medlineplus-diabetes/1.0.0/manifest.json
.venv/bin/python -m mage_med_backend.cli index-reference-corpus medlineplus-diabetes 1.0.0
.venv/bin/python -m mage_med_backend.cli reference-graph-sync medlineplus-diabetes 1.0.0 --patient-id ab4420ba-b859-5f05-8f5e-3607684b9e9d
.venv/bin/python -m mage_med_backend.cli reference-paths medlineplus-diabetes 1.0.0 --patient-id ab4420ba-b859-5f05-8f5e-3607684b9e9d --limit 100
```

All final commands above succeeded. Patient graph synchronization was executed
through the existing `GraphSyncService.synchronize(patient_id=patient)` adapter
in a local Python verification invocation after archiving its old properties.
The equivalent committed operator interface is
`mage-med graph-sync --patient-id <patient-UUID>`; that CLI variant was not
separately executed in this handoff.

Focused regression command (no live model substituted for actual acceptance):

```bash
.venv/bin/python -m pytest apps/backend/tests/test_reference_cli.py apps/backend/tests/test_reference_corpus.py apps/backend/tests/test_reference_graph.py apps/backend/tests/test_reference_retrieval.py apps/backend/tests/test_reference_workflow.py apps/backend/tests/test_migrations.py apps/backend/tests/test_retrieval.py apps/backend/tests/test_harness.py apps/backend/tests/test_mcp_protocol.py apps/backend/tests/test_auth_api.py services/ingestion/tests/test_reference_package.py services/agent_harness/tests services/a2a_evidence_agent/tests services/mcp/tests services/retrieval/tests packages/contracts/tests -m 'not neo4j_smoke and not embedding_model and not ollama_smoke' -q --basetemp var/cross-machine-handoff/regression-tmp --junitxml var/cross-machine-handoff/regression.xml
```

Result: **300 passed / 5 deselected, 228.41 s**. Genuine socket MCP/A2A tests use
explicit unit inference; they do not claim real-model acceptance. Four of the
five deselected cases ran in the live commands below; the standalone all-five-
MCP-tools live test was not rerun separately. The completed mixed workflow
exercised all five tool names through six actual MCP calls.

For the next three commands, use only the isolated graph, never operator data:

```bash
MAGE_MED_NEO4J_URI=bolt://127.0.0.1:27687 MAGE_MED_RUN_NEO4J_SMOKE=1 MAGE_MED_REFERENCE_TEST_GRAPH=1 MAGE_MED_RUN_EMBEDDING_MODEL=1 .venv/bin/python -m pytest apps/backend/tests/test_reference_corpus.py apps/backend/tests/test_reference_graph_live.py apps/backend/tests/test_reference_retrieval.py apps/backend/tests/test_retrieval_live.py services/knowledge_graph/tests/test_repository_live.py -q --basetemp var/cross-machine-handoff/live-retrieval-tmp --junitxml var/cross-machine-handoff/live-retrieval.xml
MAGE_MED_NEO4J_URI=bolt://127.0.0.1:27687 MAGE_MED_RUN_NEO4J_SMOKE=1 MAGE_MED_REFERENCE_TEST_GRAPH=1 MAGE_MED_RUN_EMBEDDING_MODEL=1 MAGE_MED_RUN_OLLAMA_SMOKE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/python -m pytest apps/backend/tests/test_reference_workflow.py::test_live_reference_workflow_real_models_graph_mcp_a2a_and_review -q --tb=short --show-capture=no --basetemp var/cross-machine-handoff/e2e-tmp --junitxml var/cross-machine-handoff/e2e.xml
MAGE_MED_NEO4J_URI=bolt://127.0.0.1:27687 MAGE_MED_RUN_NEO4J_SMOKE=1 .venv/bin/python -m pytest apps/backend/tests/test_auth_api.py -m neo4j_smoke -q --basetemp var/cross-machine-handoff/auth-graph-tmp --junitxml var/cross-machine-handoff/auth-graph.xml
```

Results: **19 passed, 134.71 s**; **1 passed, 99.67 s**; **1 passed / 6 deselected,
5.35 s**, respectively. Real-model corpus reload,
reference modes, concept association expansion, patient retrieval compatibility,
source integrity, graph rebuild/version/isolation and real-account graph API
scope were exercised. The live workflow fixture isolates account authentication;
the additional operator workflow below used actual account login without that
fixture or any inference/retrieval/protocol doubles.

Actual reference mode results: vector-only four chunks / zero graph paths;
graph-only four chunks / eight paths; hybrid four chunks / eighteen paths with
all four channels available. Ranks and IDs were stable on repeat retrieval.

```bash
.venv/bin/python -m pytest tests/test_service_startup.py -q --basetemp var/cross-machine-handoff/startup-final-tmp --junitxml var/cross-machine-handoff/startup-final.xml
.venv/bin/python -m pytest tests/test_synthetic_fhir_fixtures.py tests/test_synthetic_clinical_text_fixtures.py -q --basetemp var/cross-machine-handoff/fixtures-tmp --junitxml var/cross-machine-handoff/fixtures.xml
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m mypy
.venv/bin/python -m mypy --platform win32
npm run format:check && npm run lint && npm run typecheck && npm test && npm run build
git diff --check
```

Startup: **13 passed, 2.94 s**; fixtures: **5 passed, 0.05 s**. Ruff passed,
252 Python files formatted; strict mypy passed for 124 source files on both
platform selections. Frontend formatting/lint/type checks/build passed;
**11 tests passed**. Suites overlap; counts are not a single distinct-test total.
No browser interaction or final evaluation was rerun in this handoff.

## Actual end-to-end outcomes and preservation

The isolated real-model workflow reached `AWAITING_REVIEW`: 19 steps, 7 harness
tool calls, 74 trace events, 3 agent finishes, 6 MCP server calls and independent
A2A completion. Twelve patient items include structured facts and note spans;
four NLM reference chunks carry twelve actual public graph paths. Qwen inference
was 55,552.55 ms, one attempt, 1,161 input / 544 output tokens, prompt
`clinical-reference-synthesis-1.1.0`. Source fingerprints were unchanged.

The separate operator workflow used a newly provisioned local Clinician with an
explicit grant to the existing synthetic patient and a real login/logout. Its ID
is `380677e5-32fb-5667-91e7-49db936c89d6`. It reached `AWAITING_REVIEW` with the
same 19/7/74 and 3-agent/6-MCP/1-A2A counts, twelve patient items, four reference
chunks/twelve paths, canonical reference integrity `passed` and pending review.
Actual inference: **40,154.79 ms**, one attempt, 1,161 input / 544 output tokens.
No approval/rejection was submitted. The local helper
`.venv/bin/python var/cross-machine-handoff/verify_operator.py` records the saved
run ID before starting and resumes that ID rather than silently resubmitting.
It is an ignored receipt aid; committed tests and MCP_A2A.md contain the portable
contracts. Private generated credentials are in an ignored mode-600 file.

Hash comparisons to the pre-migration SQLite backup match all **12** pre-existing
clinical/import/source tables and the original registered patient index row.
Reference rows, new account/session/audit metadata and workflow artifacts were
added intentionally. Original source data, model caches, index files, private
settings and historical local demo artifacts were preserved. The old patient
graph was stale and was intentionally rebuilt, not claimed unchanged. Its
pre-rebuild properties and visible graph are archived locally.

## Failures, missing prerequisites and limits

- Initial offline Python/npm installs failed because required wheels/tarballs
  were absent from cache. Authorized network installs from the frozen locks
  succeeded; only package retrieval needed network access, never patient content.
- Initial Linux mypy failed on `subprocess.CREATE_NO_WINDOW` in `demo.py`.
  Changing an inline `os.name` guard to an inline `sys.platform` guard alone did
  not fix mypy. The final explicit platform branch fixes static portability
  without changing platform behavior; two platform regression cases were added
  to `tests/test_service_startup.py`. Both mypy platform checks and startup tests
  passed afterward. This is the only application-source correction in this task.
- Initial operator reference path resolution rejected the older patient graph
  (`stale_or_invalid_reference_graph_path`). The first authenticated run stopped
  at step 6 / 4 tools with `mcp_source_unavailable`, before model generation.
  Its failed state/receipts remain. After archiving and rebuilding the derived
  patient projection and resyncing bridges, 96 paths resolved and a **new** run
  passed; the failure was not relabeled or resumed as success.
- Previous-machine `var/reconciliation/r0-r1-*`, `r2-r3-*`, `r4-r5-*` receipts and
  full historical evaluation/MLflow exports are absent here. Committed reports,
  manifests, evaluation implementation and labels exist; older local demo
  artifacts also exist. Historical metrics remain historical documentation,
  not independently recovered raw results. Obtain archived artifacts from the
  prior developer if needed for historical audit; do not fabricate them or run
  R8 to recreate them during this handoff. Their absence does not block R6 work.
- Neo4j/Ollama runtime patch versions differ from the earlier machine and are
  recorded above; real integration passed without architectural changes.
  Limited RAM and swap use favor sequential model/service checks.
- NLM documents are patient education, not comprehensive guidelines. Publication
  dates remain unknown; 38 concepts/four associations remain candidate and
  clinically unverified. Exact citation correspondence does not establish
  entailment, causation, applicability, diagnosis or clinical validation.

No unresolved prerequisite remains for the demonstrated R0–R5 bounded workflow.
Runtime-wide MLflow/trace joins, interactive graph visualization, final evaluation
and final release remain **R6–R9 OPEN**. Historical negative study results
(108 measured, 2 failed, 1 blocked; zero strict draft source correspondence) are
preserved in existing documentation and were not rerun or superseded here.

## Recovery status and next session

| Recovery | Fresh conclusion |
| --- | --- |
| R0 | Local runtime restored; authenticated synthetic/reference operator workflow reaches review; isolated genuine integration also passes |
| R1 | Committed checklist/reconciled documentation present; this report and refreshed progress/handoff distinguish machine state from historical claims |
| R2 | Corpus imports and validates; actual cached embeddings and separate reference FAISS build/reload/search pass |
| R3 | Source-supported concepts/associations project and traverse; actual source-checked paths, rebuild/version/patient isolation pass |
| R4 | Separate patient/reference contracts and vector-only, graph-only, hybrid reference GraphRAG pass with real graph/model; patient retrieval retained |
| R5 | Genuine MCP reference reads, independent A2A reference delegation, actual local synthesis, mixed deterministic verification and mandatory review demonstrated; patient-mode protocol regressions pass |

**READY FOR RECOVERY PROMPT 4.** No R0–R5 acceptance repair remains for this
bounded case. Next work requires the next recovery request; R6–R9 were not
implemented. Preserve the pending operator workflow and failure receipts.
