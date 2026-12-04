# Pre-evaluation verification — 2026-12-04

**NOT READY for Revised Prompt 24.** The genuine mixed workflow, frontend and
initialized tracking tests pass. The ordinary cold-process R6 test still exceeds
its 45-second MLflow delivery wait and fails clean shutdown. No application
modules/tests were changed; no R8 experiment or release work was performed.

## Repository and dependency synchronization

- Original developer's Windows machine; clean entry `main`, commit
  **`21963decbe928f7514a5c2371a69225a5faf89ba`**, `R7 implemented`.
  Recent parents: `41b55c8 Reconciliation R5`, `f4c6033 CI fix`.
- Git status, unmerged index/diff and conflict-marker search found no unresolved
  conflicts. The pulled commit contains both R6 and R7: operations/MLflow,
  migration0010, MCP/A2A IDs, graph explorer API/contracts/Cytoscape and tests.
- Read AGENTS, scope, plan, architecture, progress, handoff, reconciliation audit,
  MLOPS, OBSERVABILITY, capability checklist and CROSS_MACHINE_HANDOFF. Earlier
  Linux paths and claims that R6/R7 are uncommitted are dated history.
- Python3.11.18 / uv0.13.9 / Node24.22.3 / npm11.16.0 via repository tooling.
  Unactivated system Python3.14.7 and missing system Node/uv were not used.
  Initial PowerShell script rejection was resolved with a process-only policy.
- Frozen offline Python sync rebuilt only the changed backend workspace package;
  **133 installed packages compatible / 140 locked packages resolved**.
  npm installed **157** locked packages, including MIT Cytoscape3.35.0.
  First offline npm attempt: `ENOTCACHED`; sandbox network retry: `EACCES`;
  approved network install passed. Both lockfiles unchanged.
- Private `.env` unchanged; typed validation passed; MCP/A2A keys present and
  never printed. New R6 keys are absent and correctly use enabled local defaults:
  `var/mlflow/workflows.db`, `var/mlflow/artifacts`. Other omitted example keys
  use validated defaults. Legacy HTTP tracking URI does not control runtime.
- No commit, push, history rewrite, clinical reimport or graph/index rebuild.
  Tracked edits: this report, PROGRESS and HANDOFF only.

## Migration, runtime and preservation

SQLite backup API saved `var/pre-evaluation/operator-before.sqlite` before
**0009_reference_corpus → 0010_workflow_tracking**. Alembic check: **No new
upgrade operations detected**. Final quick check **ok**, foreign-key violations
**0**, application foreign-key enforcement enabled.

All services were stopped at entry. Existing stores/models/configuration were
restored as local session processes; recheck listeners next session.

| Component | Actual availability |
| --- | --- |
| FastAPI / SQLite | API8000 live/ready200; SQLite0010, 2 existing synthetic patients/12 notes |
| React | Vite5173 and API proxy200; actual Chrome plus frontend checks pass |
| Neo4j | Existing authenticated native Community2026.10.1/Java21 on7687/7474; source-checked graph API200; no rebuild required |
| Patient FAISS | Both registered indexes load with trusted metadata, checksums and runtime/source compatibility;5 and9 vectors |
| Reference FAISS | Existing49-vector index `9bb96a96-9c99-4d2f-aabf-a9a12d2a06bb` compatible; no rebuild required |
| Pretrained embeddings | Actual local MiniLM encoding,384 dimensions; revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, Apache-2.0, CPU |
| Ollama | Runtime0.40.18/11434; cached Qwen2.5:0.5b/Q4_K_M; actual inference; digest `a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67` |
| MCP | Single mounted `/mcp`; genuine SDK discovery and6 authorized scoped calls |
| Independent A2A | Separate9001 process; Card4.0.0/protocol1.0; actual task/INPUT_REQUIRED/continuation/artifact exchange |
| Reference corpus | Separate existing `medlineplus-diabetes@1.0.0`:5 NLM documents,49 chunks,38 concepts,4 candidate associations |
| MLflow | Genuine local SQLite/file client; execution run and downloaded lineage; HTTP5000 server not required |

Neo4j reuses `var/reconciliation/r0-r1-20261203/operator-neo4j-conf`.
Ollama required the documented process-local `USERPROFILE=var/operator-home`
and approved execution outside the sandbox for cached manifest access. Initial
identity/manifest failures retained; no cached file deletion, downloads or training.
Final API live/ready, UI/proxy, A2A and Ollama probes all returned200.

**19 canonical data/reference/index/account tables unchanged**. Complete-primary-
key comparison found all **18 prior workflows / 47 artifacts / 579 trace rows**
unchanged. **3,460** baseline reference/index/evaluation/reconciliation files
retain their SHA-256 hashes. Existing pending packets received no decision or
resubmission. Only a new synthetic workflow, access/session audits and tracking
records were added. Historical **111 observations / 108 run / 2 failed / 1 blocked**
and zero strict draft correspondence in the old generation study are preserved.

## R0–R7 acceptance reconciliation

| Recovery | Historical evidence inspected | Fresh verification / limitation |
| --- | --- | --- |
| R0 | Original-machine runtime/preservation/operator receipts | Current Windows stack restored; genuine mixed workflow reaches review |
| R1 | Audit/checklist and dated corrections | Pulled source reconciled with actual Windows artifacts; this report replaces Linux runtime assumptions |
| R2 | Local actual5-document/49-chunk MiniLM/FAISS acceptance | Corpus/index checksums preserved; actual model and reference-vector retrieval work |
| R3 | Local real graph projection/rebuild/version/isolation receipts | Existing graph passes source-checked API and actual traversals; no rebuild |
| R4 | `r4-checkpoint.json`:26 actual retrieval passes; retained mode results | Real patient/reference hybrid workflow; standalone three-mode suite not repeated |
| R5 | Final live workflow/canonical recheck and failed drafts | Genuine MCP/A2A/local mixed generation/canonical verification; pending review |
| R6 | Teammate documented execution/review readback and privacy/outage acceptance | Real execution lineage/readback passes;5 unchanged tests pass after SDK initialization; ordinary cold regression fails twice — corrective gate open |
| R7 | Teammate documented graph/auth/browser acceptance | Actual graph API and Chrome source/path/zoom/filter/execution checks pass;16 frontend tests/types/build pass |

Teammate ignored `var/r6`, `var/r7`, cross-machine receipts and named R7 browser
receipts are absent here. Their documented counts are historical, not freshly
audited raw results. Original-machine R0–R5/evaluation archives remain present.
Completed recovery implementations were not repeated.

## One genuine integrated smoke

Workflow **`63249f2b-2226-50bc-98b3-f33af2db9278`**, trace
**`ee6b6c05-f3cd-4590-9b65-c80c75ca99b2`**, reached **AWAITING_REVIEW**.
Existing FHIR-derived structured records and notes traversed patient/reference
GraphRAG, actual MCP, independent A2A, real Qwen inference and deterministic
verification: **19 steps / 7 harness tools / 74 events / 3 agent finishes /
6 MCP calls / 1 A2A task / 2 message IDs**. Twelve patient items, four reference
chunks/twelve reference paths; sixteen mixed sources available, zero unavailable.
One indeterminate claim remains explicit; source correspondence is not entailment.

Actual inference **122,651.47ms**, **1,161 input / 544 output tokens**, one
attempt; execution **237,349.98ms**. These are single smoke timings, not a study.
MLflow **`80316120a1994aea9c1484b9d8d242be`**, **FINISHED/review pending**, and
downloaded `lineage.json` were read back. **41 actual spans** retain parent,
request, MCP call, A2A task/message, inference and verifier joins. Actual
model/digest, prompt1.1.0/schema hashes, index/corpus/graph/retrieval/policy/tool
metadata were present. Patient ID, question, token/password were absent from
that export. Initialized R6 regressions additionally checked formatted-log/export
canaries, outages/destinations/failure gates and actual separate review linkage
with explicitly unit inference; these are not real-model inference results.

Graph: **75 nodes / 163 edges / 160 bounded paths**, three populated tiers;
tier4 explicitly empty. Final Chrome inspected original FHIR source, exact public
reference title/excerpt/citation anchor, selected nodes/relationships, zoom,
reference paths/tier filtering and actual execution/model views. Named controls/
landmarks and390px overflow checks passed. Inspected screenshots show reference
and desktop/mobile execution views; graph interactions used real DOM/canvas.
No operator review decision or additional workflow/generation replay.

## Commands and actual results

From repository root, activate with `Set-ExecutionPolicy -Scope Process Bypass`
and `. ./scripts/activate.ps1`. Dependency/migration commands:

```powershell
uv sync --all-packages --frozen --offline
uv pip check
uv lock --check --offline
npm.cmd ci --no-audit --no-fund
python -m alembic -c apps/backend/alembic.ini upgrade head
python -m alembic -c apps/backend/alembic.ini check
```

Focused commands (local checkers are ignored verification aids under
`var/pre-evaluation/`, not new application modules):

```powershell
python -m pytest apps/backend/tests/test_operations.py apps/backend/tests/test_migrations.py apps/backend/tests/test_reference_workflow.py apps/backend/tests/test_mcp_protocol.py apps/backend/tests/test_workflow_access.py apps/backend/tests/test_review_cycles.py services/a2a_evidence_agent/tests -m 'not neo4j_smoke and not embedding_model and not ollama_smoke' -q --tb=short --basetemp var/pre-evaluation/regression-tmp --junitxml var/pre-evaluation/regression.xml
python -m pytest apps/backend/tests/test_operations.py -q --tb=short --show-capture=no --basetemp var/pre-evaluation/operations-recheck-tmp --junitxml var/pre-evaluation/operations-recheck.xml
python -u var/pre-evaluation/run_tracking_regression.py
python -m pytest apps/backend/tests/test_auth_api.py apps/backend/tests/test_graph_explorer.py -m 'not neo4j_smoke' -q --tb=short --show-capture=no --basetemp var/pre-evaluation/auth-graph-tmp --junitxml var/pre-evaluation/auth-graph.xml
python -m ruff check .
python -m ruff format --check .
python -m mypy
npm.cmd run format:check
npm.cmd run lint
npm.cmd run typecheck
npm.cmd test
npm.cmd run build
python -u var/pre-evaluation/verify_operator.py
python -u var/pre-evaluation/verify_operator.py 63249f2b-2226-50bc-98b3-f33af2db9278
python -u var/pre-evaluation/verify_browser.py
python -u var/pre-evaluation/final_checks.py
git diff --check
```

| Check | Actual result |
| --- | --- |
| Focused backend/protocol/review | **60 passed/1 failed/2 errors/2 deselected**,699.32s |
| Ordinary isolated R6 rerun | **4 passed/1 failed/1 teardown error**,211.93s; same45s wait |
| Genuine SDK initialized before unchanged R6 tests | **5 passed**,161.12s; no timeout/assertion changes or added doubles; pytest import-rewrite warning |
| Auth/graph contracts | **12 passed/3 live graph cases deselected**,103.60s; no destructive graph tests on operator data |
| Python lint/format/strict typing | Pass;268 formatted files/132 typed source files |
| Frontend format/lint/types | Pass |
| Frontend tests | **16 passed/5 files**,8.99s |
| Production build | Pass,Vite3.40s; existing762.90kB/239.21kB gzip JS chunk warning |
| Actual workflow/MLflow/source readback | Pass; final readback-only checker exit0, no generation replay |
| Final Chrome and preservation/runtime | Pass; `browser/report.json`, `final-checks.json` |

Counts overlap; do not sum as distinct coverage. Two model tests in the first
selection and three isolated graph tests were deselected. The operator smoke
supplies fresh integrated model/protocol evidence, not passes for those test IDs.
No complete experimental suite or Revised Prompt24 was run.

Retained cold failures: `settled()`45s timed out during real MLflow SDK/SQLite
initialization; MCP fixture8s shutdown join then failed. The first run's next
Alembic fixture raised `KeyError: config` while shutdown work remained active.
Unfinished background initialization is a plausible explanation, not proof of
a migration defect. Real SDK preinitialization made all five unchanged tests
pass; ordinary cold-path coverage remains failed.

Temporary checker errors corrected without application edits: wrong health
paths, incorrect internal adapter method/tuple assumptions, filename shadowing
Python's `operator`, wrong source API path (same saved workflow reread), Windows
UTF-8 selector decoding and a transient unmounted selector. Initial concurrent
Chrome work hit a graph timeout/one actual503; final warm checks passed. Initial
preservation lookup used partial composite keys; full-key comparison proved no
old-row changes. Preliminary receipts remain separate from final evidence.
MLflow vendor deprecation and React development key-spread warnings remain.

## Smallest remaining action and stopping point

Stabilize the **cold MLflow test lifecycle**: initialize or explicitly budget
genuine SDK/database startup separately from the45s delivery assertion, await
complete background-worker shutdown before the next Alembic fixture, then rerun
only the ordinary focused R6 command in a fresh process. Keep all privacy/review
assertions and historical failures. No implementation/test fix was made here.

Prefer sequential cold checks on this memory-constrained CPU machine. Missing
teammate raw receipts, empty tier4, corpus/clinical-entailment limits and bundle
warnings remain documented; no clinical-validation or superiority claim.
Stop after this verification. Revised Prompt24/R8 and R9 release remain unrun.
