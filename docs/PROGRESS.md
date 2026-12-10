# MAGE-Med Progress

## Current status

| Field | Value |
| --- | --- |
| Current milestone | Clinician readability correction (existing Milestones 15/21/22) — 2026-12-10 |
| Status | Readable source facts/dates, question-aware bounded generation choices, standalone fixture-label filtering and clear closed-review labels implemented. Focused verification recorded below; historical evaluation limitations remain unchanged. |
| Application | Authenticated FastAPI and React; preserved patient-only mode plus opt-in reference mode |
| Persistence | SQLite `0010_workflow_tracking`; canonical clinical/reference records preserved; request joins and delivery markers extend the existing ledger |
| Knowledge graph | Existing patient/reference projections reused; actual reference paths, four-channel fusion and source-checked mixed evidence |
| Data | Supplied Synthea:111 inventoried/10 imported into isolated data/processed/synthea/cohort.sqlite;878 notes/1,862 vectors. Existing demo and reference corpus preserved; no real patient data |
| Model inference | Genuine pretrained Sentence Transformers plus local Ollama/Qwen CPU inference; no training/fine-tuning or hosted generation |
| Clinical use | Source-grounded research information synthesis pending clinician review; no autonomous clinical action or clinical validation |

The previous request authorized focused evaluation after reusable ingestion, using
the existing framework. See [FOCUSED_EVALUATION.md](FOCUSED_EVALUATION.md).
The prior ingestion request superseded the Prompt 26 pause only for ingestion.
See [DATASET_INGESTION.md](DATASET_INGESTION.md) for the complete PowerShell-compatible
command, input formats, prerequisites, output binding and actual subset evidence.
The prior integration and all historical results remain preserved.

Prompt 26 explicitly superseded the older stop-after-R9 instruction for this
bounded integration only. Current dataset evidence and repeat commands are in
[DATASET_VALIDATION_REPORT.md](DATASET_VALIDATION_REPORT.md) and
[EXTERNAL_DATASET_INTEGRATION.md](EXTERNAL_DATASET_INTEGRATION.md).
The previous release capability/acceptance checklist is
[CAPABILITY_CHECKLIST.md](CAPABILITY_CHECKLIST.md), based on the authoritative
[2026-12-03 audit](RECONCILIATION_AUDIT.md). Older dated entries and the original
milestone history below are preserved evidence, not current completion status.

## Clinician readability correction — 2026-12-10

User scope: fix the repeated unreadable encounter JSON/fixture-disclaimer output
in patient-only and reference-enabled workflows. Focused maintenance of existing
Milestones 15/21/22, not a new research milestone or a repeat evaluation study.

Implemented:

- `generation/service.py`: reserve available modalities and prioritize clinical
  question-term coverage, preferring clinical records to encounter metadata on ties,
  before original retrieval scores within the existing
  four-source context bound. Omit only recognized standalone synthetic fixture
  labels from new generation choices; rank remaining verbatim note sentences by
  question coverage. Keep original source content, offsets, hashes and scores.
- `operations/service.py` permits the two new fixed prompt versions in the
  privacy-safe tracking allowlist while retaining the historical versions.
- Both patient/reference generation paths use the same selection/quote policy.
  Prompt versions advance to `clinical-synthesis-excerpts-1.1.0` and
  `clinical-reference-synthesis-1.2.0`; wire schemas and grounding policy remain.
  Legacy source-quote verification remains unchanged, including saved packets.
- `clinical-display.tsx`, `assistant.tsx`, `evidence.tsx`, `overview.tsx` and
  `styles.css`: recorded facts separately from model-selected excerpts; supplied
  measurement names/values/comparators/units, labeled fields and source dates;
  escaped source text, original quotations/metadata in expandable details;
  readable warning labels and explicit flags for old label-only excerpts.
- Closed review outcomes display Revision requested or Packet rejected. FAILED
  remains the persisted state for those decisions; actual execution errors remain
  visible. Revised-run UI explains that review comments are saved for audit and
  do not become model editing instructions.
- Regression coverage in `test_generation.py`, `test_reference_workflow.py`,
  `test_operations.py`, and `clinical-display.test.tsx`: query relevance, label
  exclusion, preserved uppercase clinical assertions/negation, zero/comparator/
  unit/range/status display, legacy quote compatibility, review labels and prompt
  lineage. Existing citation/scope/failed-provider tests remain in use.

Verification ledger (actual commands):

| Command | Outcome |
| --- | --- |
| `.venv/bin/pytest apps/backend/tests/test_generation.py -k generation_selection -q` | Passed: 1, 12 deselected at that point. |
| Focused four-file pytest invocation in sandbox | Stalled at asyncio thread wakeup; interrupted (130). Diagnostic `timeout 35s ... -vv -o faulthandler_timeout=15` returned 124. No pass claim for these attempts. |
| `timeout 120s .venv/bin/pytest apps/backend/tests/test_generation.py apps/backend/tests/test_reference_workflow.py apps/backend/tests/test_intelligence.py apps/backend/tests/test_operations.py -q` outside sandbox | Reached bound (124) without a reported assertion failure; rerun with 300-second bound. |
| `timeout 300s .venv/bin/pytest apps/backend/tests/test_generation.py apps/backend/tests/test_reference_workflow.py apps/backend/tests/test_intelligence.py apps/backend/tests/test_operations.py -q` outside sandbox | 54 passed, 2 skipped, 1 failed in 271.48s. Failure exposed the new prompt-version label missing from tracking's fixed privacy allowlist; corrected in `operations/service.py`. Skips require full real Neo4j/MiniLM/Ollama/A2A setup. One existing SQLAlchemy loader warning. |
| `timeout 90s .venv/bin/pytest apps/backend/tests/test_generation.py apps/backend/tests/test_reference_workflow.py::test_reference_workflow_real_mcp_a2a_with_unit_models_and_explicit_review -q` outside sandbox | Final source-selection/filtering regressions: 15 passed, 1 skipped in 27.45s (optional real-Ollama test disabled here). Includes new uppercase-clinical assertion case and reference-mode quote-filter assertion over genuine MCP/A2A; inference/embedding/graph doubles explicitly identified. |
| `timeout 120s .venv/bin/pytest apps/backend/tests/test_operations.py -q` outside sandbox after allowlist fix | Passed: 5 in 38.17s, one existing SQLAlchemy loader warning. Prompt lineage, privacy canaries, real protocols, delayed review and delivery-failure coverage pass. |
| `MAGE_MED_RUN_OLLAMA_SMOKE=1 timeout 210s .venv/bin/pytest apps/backend/tests/test_generation.py apps/backend/tests/test_reference_workflow.py::test_reference_workflow_real_mcp_a2a_with_unit_models_and_explicit_review -q` outside sandbox after clinical-record tie-break | 15 passed, 1 failed in 68.64s; real local inference and reference protocol cases passed. Selection test had copied an encounter source type onto its observation fixture before collection; corrected fixture to observation. Application tie-break unchanged. A separate earlier targeted invocation also exposed this fixture issue (1 failed,1 passed). |
| Final `timeout 90s .venv/bin/pytest apps/backend/tests/test_generation.py apps/backend/tests/test_reference_workflow.py::test_reference_workflow_real_mcp_a2a_with_unit_models_and_explicit_review -q` outside sandbox | Passed on final fixture/source:15 passed,1 optional Ollama skip in30.80s. Final targeted `-k 'generation_selection or uppercase'` also passed:2,13 deselected in2.11s. |
| `MAGE_MED_RUN_OLLAMA_SMOKE=1 timeout 210s .venv/bin/pytest apps/backend/tests/test_generation.py -k real_local_model -q` outside sandbox | Passed: 1, 14 deselected in 76.32s. Real cached local qwen2.5:0.5b inference, source verification and pending review; temporary synthetic SQLite plus explicit fixture graph/embedding retrieval. Not a full real GraphRAG/MCP/A2A E2E claim. |
| `npm --workspace @mage-med/frontend run lint`, `run typecheck`, `test`, `run build` | Final pass: lint/typecheck, 22 tests across 6 files, production build. Existing >500kB bundle-size advisory remains. Earlier lint found one regex escape; fixed before final pass. |
| `.venv/bin/ruff check` / `ruff format --check` on affected Python files | Passed; initial ambiguous punctuation finding fixed. |
| `.venv/bin/python -m mypy --follow-imports=silent apps/backend/src/mage_med_backend/generation/service.py apps/backend/src/mage_med_backend/reference/generation.py` | Passed initially: 2 source files; final identical check including `operations/service.py` passed:3 files. Existing global evaluation/Linux typing limitation not addressed. |
| `node_modules/.bin/prettier --check` on affected TSX/CSS | Passed. |

Safety/limitations: synthetic records only; genuine public reference corpus in
existing protocol fixtures, real loopback inference only. No real patient data,
training, downloads, new agent, new protocol, new dependency, migration, hosted
inference, automatic approval, operator source mutation, historical result
replacement, commit or deployment. Saved packets retain their old generated
content; UI presentation improves immediately after reload. Restart the backend
and create a fresh clinical-question run to use the new selection. Generation
remains bounded verbatim excerpt selection rather than a clinical assessment;
clinical entailment and conflict resolution still require a clinician. Query
matching is lexical, not a guarantee of complete coverage or semantic relevance.

Documentation: architecture, implementation plan, startup guide, progress and
handoff updated. Existing expanded-data graph/catalog blockers and evaluation
results remain unchanged. No next milestone started; next dependency is operator
review of a fresh run with the restarted backend and refreshed frontend.

## Self-contained startup/demo guide — 2026-12-09

Scope: fulfill the user's request for a chronological repository guide from a
fresh clone through launching and exploring all implemented capability families.
Documentation-only delivery; no runtime/business/protocol/schema/dependency
change and no new research milestone or study. Existing work/data remain intact.

Files:

- `docs/STARTUP_AND_DEMO_GUIDE.md`: 26 chronological steps, navigable contents,
  fresh Linux/WSL and native PowerShell setup, locked installation, isolated
  `.env`/SQLite/index/tracking paths and private key generation, pinned graph,
  explicit model acquisition, committed two-modality fixture and reference
  preparation, four accounts, consolidated launch and all four UI routes.
- The same guide includes source/chunk/provenance and temporal retrieval,
  vector/graph/hybrid/public-reference APIs, deterministic valid/corrupt claim
  examples, standalone synthesis, all eight fixed workflow names, bounded
  idempotency/cancellation/MCP inspection, review/revision/rejection, current
  grants/revocation/access audit, FHIR/multipart/TXT/CSV/JSON/local-linked FHIR
  imports, index manifests/rebuilds, licensed reference vectors, optional
  authentic Synthea/MedlinePlus/MeSH acquisition/ingestion, MLflow readback,
  measured-results interpretation, optional browser checks, troubleshooting,
  shutdown/restart and a complete capability coverage map.
- README.md prominently links the guide. FINAL_DEMO.md directs fresh clones to
  it while preserving historical presentation/release instructions. Plan,
  PROGRESS.md and HANDOFF.md record current scope and verification.

Verification actually executed (not a fresh live acceptance run):

| Command / check | Actual result |
| --- | --- |
| `.venv/bin/python -m mage_med_backend.cli --help` | Passed; documented CLI subcommands confirmed. |
| `.venv/bin/python -m scripts.start_local --help` | Passed; actual ports/output/bounded-startup flags confirmed. |
| `.venv/bin/python -m scripts.ingest_datasets --help` | Passed; actual source/output/graph/selection/seed flags confirmed. |
| `.venv/bin/python -m mage_med_evaluation.cli --help` | Passed; deterministic evaluator's fixtures/output interface confirmed. |
| `.venv/bin/python -` with Markdown Python-fence extraction and `compile(...)` | Passed: all 21 Python blocks compile. |
| `.venv/bin/python -` temporary-directory guide execution | Passed: environment generator produces distinct private keys, exact corpus allowlist and isolated DB/index/tracking paths without printing keys; Alembic upgrades through 0010; committed FHIR/text two-import replay succeeds; both documented CLI replays return replay=true; all 3 TXT/CSV/JSON imports succeed; locally linked DocumentReference import succeeds without unusable/unavailable resources. Temporary synthetic files only. |
| `.venv/bin/python -` request-contract/OpenAPI validation | Passed:19 request-schema configurations, all 8 accepted workflow names included;15 documented API method/routes confirmed from actual OpenAPI. Socket connections blocked in OpenAPI check; no runtime service/inference used. |
| `node_modules/.bin/prettier --write docs/STARTUP_AND_DEMO_GUIDE.md` | Passed; new guide formatted. |
| `node_modules/.bin/prettier --check docs/STARTUP_AND_DEMO_GUIDE.md` | Passed. |
| `.venv/bin/python -` chronological-heading/link/fence validation | Passed:26 ordered steps,42 Markdown links, balanced fences;21 Python blocks still compile after formatting. |
| `git diff --check` | Passed; no whitespace errors. |

Official uv/Node/Docker/Neo4j/Ollama/NLM/Synthea documentation and the pinned
Synthea4.0.0 asset digest/exporter settings were inspected for installation and
optional acquisition instructions. Those installers/downloads/generator steps
were **not executed** in this documentation task. No Neo4j/Ollama/API/A2A/UI
server, model inference, browser demonstration, clinical review or evaluation
study was launched. The guide distinguishes expected behavior from observed
historical outcomes; existing `empty_patient_graph`, `no_reference_concepts`,
expanded-data limitations and the pre-existing mypy issue are retained.

No application test suite/build rerun was required for prose-only changes;
meaningful example validation above covers the new snippets. Main presentation
uses tracked fixtures, not ignored prior-machine data. Optional expanded
acquisition is separate, bounded and not represented as measured success.
No commit/push/release/deployment or data deletion performed. Next dependency:
operator follows the guide with real installed services; future fixes/evaluation
remain separately requested work.

## Focused expanded-data evaluation — 2026-12-09

Scope: bounded Milestone 24 evaluation extension using the existing R8 metrics,
export/tracking boundary, all-source vector baseline, verifier and genuine
MCP/A2A helpers. No infrastructure replacement, extra agent, migration, model
training or full-population import. Three existing Synthea charts, three genuine
MedlinePlus topics and three genuine MeSH descriptors; one question/chart,
one repeat, fixed top-k/quota settings,18 intentional source-derived verifier
probes and five maximum workflow attempts. Silver source-mention/document
membership labels were frozen before execution; no clinical gold labels claimed.

Implemented/modified:

- `services/evaluation/.../focused.py`: expanded-data adapter, immutable input/code
  manifest, separate SQLite/package/index output, batched all-source encoding,
  existing ranked metrics, bounded task attempts, OS lock, resume, safe MLflow
  reuse, per-arm descriptive latency and original task/failed receipts.
- Existing `r8_backend.py`: optional evaluation-only modality restriction before
  ranking/fusion; default historical behavior retained. Existing `r8_protocols.py`:
  explicit reference scope/question, owned worker corpus allowlist, unique test
  account, portable subprocess flag access. `reliability.py`: optional study
  question/as-of; historical defaults retained. `r8_exports.py` and
  `r8_tracking_policy.py`: distinct focused MLflow namespace and fixed arm labels.
- `scripts/stage_focused_indexes.py`: checksum-checked selected immutable index
  staging; no conflicting overwrite. `scripts/finish_focused_workflows.py`:
  four remaining scenarios after recorded reference creation failure, using
  existing helpers, without repeating earlier trials. Reference failure does not
  suppress patient-only scenarios; no automatic repeated continuation.
- `services/evaluation/tests/test_focused.py`:7 regressions for modality ranking,
  actual source-derived verifier probes, explicit corpus/question propagation,
  replay/retry cap, index staging conflicts, encoder request bounds/order and
  failure isolation. Unit capabilities are not credited as live protocol evidence.

Local corrected output: `var/evaluation/focused-expanded-20261209-batched`.
Earlier failed setup output: `var/evaluation/focused-expanded-20261209`.
Public numeric observations/summary/CSV/checksums are versioned under
`docs/evaluation/focused-expanded-20261209/`. Private source/protocol artifacts,
MLflow stores and exact executed-source archives remain local/ignored.

Shared actual execution environment: `HF_HUB_OFFLINE=1`,
`TRANSFORMERS_OFFLINE=1`, `MAGE_MED_NEO4J_URI=bolt://127.0.0.1:39687`.
Workflow/continuation/resume commands additionally used absolute
`MAGE_MED_RUNTIME_MLFLOW_DATABASE` and `MAGE_MED_RUNTIME_MLFLOW_ARTIFACTS`
under the corrected output (`patient-runtime.sqlite`, `patient-runtime-artifacts`).
Full copyable commands and the exact container invocation are in
[FOCUSED_EVALUATION.md](FOCUSED_EVALUATION.md).

| Command (with the environment above where applicable) | Actual outcome |
| --- | --- |
| `.venv/bin/python -m mage_med_evaluation.focused --prepare --output var/evaluation/focused-expanded-20261209` then `.venv/bin/python -m mage_med_evaluation.focused --output var/evaluation/focused-expanded-20261209` | Prepared; first pass 40 observations:36 verifier measurements/4 setup blockers. MLflow40 recorded. Copied SQLite referenced absent study-local indexes. |
| `.venv/bin/python -m scripts.stage_focused_indexes --output var/evaluation/focused-expanded-20261209` | Passed:6 immutable files staged. |
| `.venv/bin/python -m mage_med_evaluation.focused --output var/evaluation/focused-expanded-20261209 --resume --retry-unavailable` | Exit 1/degraded:44 total observations,36 run/8 blocked;44 tracked. Retry exposed encoder request >128 texts. Original failures retained. |
| `.venv/bin/python -m mage_med_evaluation.focused --prepare --output var/evaluation/focused-expanded-20261209-batched` | Passed with the same subset/labels/settings after batching/staging fix. Fresh isolated graph; historical graph retained. |
| `.venv/bin/python -m mage_med_evaluation.focused --output var/evaluation/focused-expanded-20261209-batched` | Administratively interrupted before workflow execution to set isolated reliability tracking destinations; exit 143. No completed trial metric invented; directory/receipt retained. |
| `.venv/bin/python -m mage_med_evaluation.focused --output var/evaluation/focused-expanded-20261209-batched --resume` | Initial completed run:80 observations (79 run/1 blocked),80 MLflow records. Reference API409 stopped that protocol batch; retrieval and verification still finished. |
| `.venv/bin/python -m scripts.finish_focused_workflows --output var/evaluation/focused-expanded-20261209-batched` | Four previously unexecuted scenarios measured once:MeSH creation blocked; healthy/recovery FAILED `empty_patient_graph`; deliberate outage FAILED `a2a_unavailable` as expected. |
| `.venv/bin/python -m mage_med_evaluation.focused --output var/evaluation/focused-expanded-20261209-batched --resume` (aggregation, then completed-resume check) | Both exit 1/degraded with 84 observations:82 executed measurements/2 blocked.84 study MLflow runs; final resume0 new trials, unchanged task hashes and run IDs. Three measured runtime workflow failures remain failures. |
| `.venv/bin/pytest services/evaluation/tests -q` | Final 46 passed in46.51 s; one existing SQLAlchemy `noload` deprecation warning. |
| `.venv/bin/ruff format --check services/evaluation/src services/evaluation/tests/test_focused.py scripts/stage_focused_indexes.py scripts/finish_focused_workflows.py` and identical paths with `ruff check` | Passed;29 files formatted. |
| `.venv/bin/python -m mypy --follow-imports=silent services/evaluation/src/mage_med_evaluation/focused.py services/evaluation/src/mage_med_evaluation/r8_backend.py services/evaluation/src/mage_med_evaluation/r8_protocols.py services/evaluation/src/mage_med_evaluation/r8_exports.py services/evaluation/src/mage_med_evaluation/reliability.py scripts/stage_focused_indexes.py scripts/finish_focused_workflows.py` | Passed:7 source/script files. |
| `.venv/bin/python -m mypy` | Failed on one pre-existing unchanged Linux-platform typing finding: `r8_runner.py:82`, `ctypes.windll`;147 source files checked. No global type-check success claimed. |
| `git diff --check` | Passed. Frontend unchanged; frontend checks not rerun. |
| `docker stop mage-med-focused-evaluation-20261209` and `docker stop mage-med-focused-evaluation-batched-20261209` | Owned graphs stopped, data/containers retained. API/A2A workers exited through existing owned-process cleanup. |

Measured findings: mean recall structured 0.388889/text 0.555556/combined 0.888889;
vector 0.888889/graph 0.611111/hybrid 0.888889. Vector mean 691.456 ms versus
hybrid 2149.018 ms (prebuilt indexes, three questions, fixed order). Joint patient/
reference recall 0.262963 versus 0.751852, with separate extra reference slots.
Verifier rejected 12/12 corruptions,0/6 valid probes; mean 1.360 ms. Genuine A2A
completion/artifact agreement5/5; mean observed overhead 123.190 ms; four fault
checks handled. No hybrid-superiority, semantic-entailment or clinical claims.

Runtime:16 genuine MCP server calls,2 A2A task IDs; healthy/recovery reached
INPUT_REQUIRED and were cancelled after graph failure. No Verification Agent
completion, LLM synthesis, review packet or approval. Cached pretrained MiniLM
revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 actually encoded/searches;
local Qwen identity/availability was read, inference not reached. Three patient
runtime MLflow runs were FAILED and read back; all 84 study tags/metrics were
independently read back. Public reference data are authentic, patient data
synthetic; no real patients, hosted inference or training.

Preservation:512 pre-existing historical evaluation/fixture files have identical
hashes, zero removals. Existing CLI tests added328 safe artifacts to their shared
`var/evaluation/mlflow-artifacts` root. Strict inventory equality therefore
remains false in the original receipt; the detailed audit verifies zero changed
historical files. Another 30 protected cohort/operator files plus frozen XML/
SQLite source checksums remain unchanged. No historical result was replaced;
the pre-continuation report is saved separately.

Documentation: FOCUSED_EVALUATION.md; EVALUATION_RESULTS.md; methodology/research
usage/paper/limitations addenda; IMPLEMENTATION_PLAN.md; README.md; this ledger
and HANDOFF.md. Findings remain descriptive, with no held-out patients, clinical
relevance annotations, generation quality or successful expanded-data end-to-end
acceptance. Next dependency is a separately requested investigation of reference
catalog matching and patient workflow graph retrieval; no policy relaxation,
new experiment, later milestone or release is started. Stop after focused evaluation.

## Reusable ingestion delivery — 2026-12-08

Scope: the user requested repeatable discovery/checksum detection, preprocessing,
canonical import, graph synchronization, safe concept linking, FAISS updates,
provenance/manifests, resume and failures for Synthea/linked notes, MedlinePlus,
and MeSH only. This is a bounded extension of the implemented Milestones 5/7/8,
10–13/R2 reference boundary, not a new architecture or evaluation milestone.
Dependencies: existing SQLite0010, a dedicated local Neo4j, cached pinned MiniLM.
Affected contracts: two additive source-specific NLM reference-license literals;
existing medical-test scope, manifest bounds, clinical schemas and migrations
remain intact. Main risks were unsafe XML/links, replaying a changed/reverted
note, duplicate identities, partial imports, and accidental adoption of old data.
Regression tests and isolated real service replay cover those boundaries.

Implemented files/behavior:

- `services/ingestion/src/mage_med_ingestion/source_adapters.py`: extractive XML
  adapters, immutable source/linked-note snapshots, exact candidate concept
  spans, bounded reference packages and source-transition revision binding.
- `apps/backend/src/mage_med_backend/dataset_pipeline.py` and
  `scripts/ingest_datasets.py`: unified CLI; checksummed recursive discovery,
  separate bound output, OS lock, existing migration/import/projection/index
  services, step receipts, explicit errors, idempotent recovery and corpus-version
  retention. Rebuilds all owned patient and retained reference projections;
  missing note chunks report not_applicable. Historical data is not removed.
- `packages/contracts/src/mage_med_contracts/embeddings.py`, generated-contract
  equivalent `packages/contracts/src/reference.ts`, and existing
  `reference_corpus.py`: scoped health-topic/MeSH permissions in addition to the
  unchanged medical-test-only identifier. `data/reference/permissions/` stores
  hashed source-policy review evidence; `.gitignore` allows only these new public
  evidence files, not raw or processed datasets.
- `apps/backend/tests/test_dataset_pipeline.py`:18 new regressions including
  changed/reverted notes, duplicate/conflicting sources, malformed XML, unsafe
  links, permission scope, concurrent writers, source mutation, interrupted
  projection recovery, partial-resource failures and retained reference versions.
- `docs/DATASET_INGESTION.md`, README, the older integration runbook and HANDOFF
  document the new entry point and distinguish this delivery from Prompt 26.

Exact verification and outcomes:

| Command | Actual outcome |
| --- | --- |
| `.venv/bin/python -m scripts.ingest_datasets --help` | Passed; configurable source/output, required graph URI, optional verification limits and actual seed fallback. |
| `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/python -m scripts.ingest_datasets --source-root data/processed/dataset-ingestion-verification/raw --output-dir data/processed/dataset-ingestion-verification/output --graph-uri bolt://127.0.0.1:37687 --patient-limit 1 --reference-limit 1 --synthetic-seed 43` | Initial sandbox attempt correctly failed its graph gate (ServiceUnavailable: localhost socket permission); canonical/index steps succeeded. Repeated with local service access:14/14 steps passed. Final replay:14/14 passed, all canonical imports and3 indexes reused. Failed and successful receipts preserved. |
| `.venv/bin/python /tmp/mage-med-ingestion-snapshot.py /tmp/mage-med-dataset-before-replay.json` and corresponding `...after-replay.json`, then Python equality assertion | Passed. All27 SQLite table contents, complete195 graph nodes/436 edges and3 FAISS payload checksums unchanged by replay.3 literal candidate patient mentions;0 catalog biomedical relationships. Saved local `verification-summary.json`. |
| `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/python /tmp/mage-med-ingestion-query.py` | Passed genuine local reload/search on all3 indexes:11 patient-note,3 MedlinePlus and2 MeSH vectors. Results retain correct source kind and pinned model revision. Saved local `retrieval-verification.json`. |
| `MAGE_MED_RUN_EMBEDDING_MODEL=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/pytest apps/backend/tests/test_dataset_pipeline.py services/ingestion/tests/test_reference_package.py packages/contracts/tests apps/backend/tests/test_synthea_compatibility.py apps/backend/tests/test_reference_corpus.py apps/backend/tests/test_reference_graph.py apps/backend/tests/test_embeddings.py tests/test_dataset_inventory.py -q` | Final77 passed/44.53s,0 skipped. Earlier unit run75 passed/1 explicit cached-model gate skipped; enabling the actual local model exercised that gate. |
| `.venv/bin/ruff check apps/backend/src/mage_med_backend/dataset_pipeline.py apps/backend/tests/test_dataset_pipeline.py services/ingestion/src/mage_med_ingestion/source_adapters.py scripts/ingest_datasets.py packages/contracts/src/mage_med_contracts/embeddings.py services/ingestion/src/mage_med_ingestion/reference_corpus.py` and corresponding `ruff format --check` | Passed on all6 affected Python files. |
| `.venv/bin/python -m mypy --follow-imports=silent apps/backend/src/mage_med_backend/dataset_pipeline.py services/ingestion/src/mage_med_ingestion/source_adapters.py scripts/ingest_datasets.py packages/contracts/src/mage_med_contracts/embeddings.py services/ingestion/src/mage_med_ingestion/reference_corpus.py` | Passed:5 source files. |
| `.venv/bin/python -m mypy` | Failed with2 existing Linux-platform errors in unchanged `services/evaluation/.../r8_protocols.py:553` (`subprocess.CREATE_NO_WINDOW`) and `r8_runner.py:82` (`ctypes.windll`);146 sources checked. These unrelated research modules were not rewritten. |
| `npm run format:check && npm run lint && npm run typecheck && npm test && npm run build` | Passed formatting, lint, TS checks,18 frontend tests, contracts and production builds. Existing >500kB bundle warning remains. |
| Python SHA-256 comparison against `/tmp/mage-med-pre-ingestion-preservation.json` | Passed:5,045 existing raw/fixture/reference/result/cohort files unchanged. Local `preservation.json` retains count/status. |
| `docker run --detach --name mage-med-ingestion-check-20261208 --env NEO4J_AUTH=neo4j/mage-med-local --env NEO4J_server_memory_heap_initial__size=128m --env NEO4J_server_memory_heap_max__size=512m --env NEO4J_server_memory_pagecache_size=64m --publish 127.0.0.1:37687:7687 --publish 127.0.0.1:37474:7474 neo4j:2026.10.1-community` | Started the cached pinned image for isolated verification; no existing graph targeted. `cypher-shell ... 'RETURN 1 AS ready'` returned1. Container stopped after verification; its data retained. |

Actual subset: unchanged supplied598,352-byte Synthea Bundle, MedlinePlus topic6308
and MeSH D006442. Store has1 patient/8 encounters/17 conditions/92 observations/
8 notes/11 chunks;2 reference corpora/documents/5 chunks/3 concepts. Reference
records are authentic public data, not patient modalities. Zero new workflows,
reviews, LLM calls, clinical orders or research evaluations. Genuine pretrained
MiniLM revision1110a243fdf4706b3f48f1d95db1a4f5529b4d41; no downloads/training.
No biomedical relations inferred from tree numbers, related topics or lexical
similarity; literal patient links remain unverified candidates. Original demo,
cohort, reference corpus versions and R8/R9 evaluation artifacts remain unchanged.

Limits: English reference records only; raw-linked TXT only; no standalone note
identity inference or duplicate CSV import; unsupported FHIR domains remain raw.
Missing summaries remain absent. Packages have at most20 docs and20 bounded
supplied aliases per concept; full selected XML records retain omitted fields.
Full catalog/cohort import and throughput are not run/claimed. Services and
weights must exist; fresh outputs require an empty dedicated graph. Imported
corpora still require explicit runtime allowlisting/grants. The broader mypy
portability failures above remain open. Stop here per request; no next milestone
is started. Future deliberate imports can use the documented command without
Codex, while subsequent studies remain separately authorized work.

## Prompt 26 - external dataset integration, 2026-12-08

### User-requested stop and transfer handoff

The user explicitly stopped implementation/testing to continue on another
machine/account. [PROMPT_26_HANDOFF.md](PROMPT_26_HANDOFF.md) records completed,
partial/pending tasks, all changed/new source paths, exact data/index/graph/test
status, observed processes, required ignored artifacts and conditional resume
commands. No new test or experiment was started after that request. A previously
running final metadata command completed with exit0; saved final integrity is
5,004 unchanged raw artifacts. SQLite has10 patient indexes plus one49-vector
reference index, and2 AWAITING_REVIEW/1 FAILED/1 PENDING(not_run) workflow records.
Do not assume copied manifests/bindings with absolute source/output paths are
portable. Preserve them as provenance; use the documented fresh isolated
transfer-check profile or a later reviewed portability repair. Source work is
uncommitted, including untracked files and two public manifests. Git alone omits
raw/processed data, detailed manifests, models and private evaluation receipts.

Scope: inspect supplied originals, validate/import ten representative synthetic
patients with existing services, synchronize the isolated graph, build genuine
patient indexes, audit reference coverage and execute focused real workflows.
No architecture restart, new modality/agent/training, full cohort, raw reference
ingestion, commit or historical-evaluation rerun.

Implemented/reused: scripts.ingest_synthea (configurable directories/limit,
temporary-store dry-run, source hashing, per-file errors, progress, namespace
binding, replay, graph/index updates and statistics), backend dataset_inventory,
offline scripts.audit_reference_coverage and bounded scripts.validate_external_dataset.
Small fixes retain synthetic provenance for untagged exports, resolve validated
Bundle-local Medication coding, retain coded/panel Observation JSON with a16,384
character bound and cache immutable source artifacts for a projection session.
Importer/transformation1.1.0; existing SQLite0010 and protocol contracts remain.
Browser smoke follows the actual run ID, supports pending-review inspection and
never approves these packets. Startup/graph waits are bounded separately.

Actual outputs:10 patients/878 encounters/611 conditions/10,783 observations
(7,850 laboratory-category)/872 medication requests/22 allergies/878 notes,
1,862 chunks/vectors;23,716 original resource mappings/14,054 normalized records.
All5,002 supplied Synthea artifacts and two reference XMLs were checksummed;
raw-source integrity passed. CSV patient IDs match111, all expanded44,803 FHIR
observation occurrences match CSV;3,267 CSV-only QOLS/DALY/QALY rows remain
supplementary. No CSV/standalone note duplication. Exact full-cohort prevalence
and60 lexical reference-acquisition candidates are recorded separately.

Real graph readback14,453 nodes(including3 migration records)/41,753 edges;
10 patient FAISS indexes/1,862 vectors/2,860,482 payload bytes. Reload/query and
all-ten replay pass. The256MiB demo graph failed the largest atomic projection;
its preserved-data512MiB restart passed. The final controlled manifest is
data/manifests/local/synthea/5977d6a1-9564-4e32-b2a4-d50077f7812c.json;
the public versioned source manifest is data/manifests/synthea/v1/manifest.json.

Genuine patient-only workflow2c4a60c7-ecfd-5d46-9589-92e77673fe0d and reference
workflow5d14a746-92e5-5e23-83f2-4beb168dd2a6 reached AWAITING_REVIEW using all
three roles,6 actual MCP calls/one A2A task each and cached local Qwen synthesis.
Creation-to-terminal204.00/194.48s; actual inference126.37/84.09s. SDK readback
of execution592cf46ceecf4ce1bb405e9ab52e3cd5/eb40b4c2f1034d64ae10dae4e76ce9cc
passed.36/38 displayed source links resolved; source fingerprints unchanged;
mixed packet has4 public chunks/12 paths. No review action. Original short
reference question failed safely(no_vector_evidence); one browser-created
record never started and remains PENDING/not_run. Three executed workflows on
two patients, not four independent clinical experiments. UI history/trace and
cold-start/graph-timeout probe failures remain in private receipts.

Focused verification: final affected suite106 passed/229.70s, no skips/failures,
JUnit data/processed/synthea/final-focused-tests.xml; additional boundary group
14 passed/19.39s(overlapping cases). Ruff/format, strict mypy144 sources/three
scripts pass. Frontend format/lint/types/16 tests/build pass; unchanged bundle
size warning remains. Locks140 resolved/133 installed compatible, no dependency
changes. Exact commands, failed attempts, model identity, timings and remaining
limits are in DATASET_VALIDATION_REPORT.md. Preservation readback passed for
3,782 files and27 complete operator tables; historical public results/demos
have zero Git diff. R8/R9 findings remain unchanged.

Limitations:9,662 selected unsupported resources retained raw, not normalized;
allergies not projected; production vectors are note-only. Raw MedlinePlus/MeSH
are catalogs rather than import-ready licensed reference packages; literature
and MIMIC were not supplied. Initial short-question vector-result gate remains
a real limitation. Generator commit/full properties/export license are unknown.
No clinical validation or full-cohort success is inferred. Stop after focused
integration; remaining-cohort command is documented but not executed.

Documentation: README, this progress log, HANDOFF, EXTERNAL_DATASET_INTEGRATION,
DATASET_VALIDATION_REPORT, BIOMEDICAL_REFERENCE_ACQUISITION and versioned manifest.

## Prompt 26 final verification addendum - 2026-12-08

Prompt26 final verification addendum: real Chrome inspection
data/processed/synthea/ui-inspection-v6/report.json passed all four routes,
actual Cytoscape/source/path/tier/relationship/time/expansion/zoom checks and
390px/no-horizontal-overflow/named-control checks. It inspected the existing
reference packet; new workflows0, approvals0. Backend real scope checks401/403
also passed. A presentation-only node ordering fix retains validated saved
reference paths within the80-node default budget; source permissions, limits and
clinical retrieval rankings are unchanged. Unit graph-view regression7 passed/
2 live-cleanup tests deselected; real cohort UI is the separate genuine gate.
Slow UI polls now permit one request per resource; frontend final18 tests and
format/lint/types/build pass(762.97kB/239.24kB gzip, retained warning). All earlier
UI startup/history/trace/timeout/expansion probe failures remain local receipts.
The complete new study summary is data/manifests/synthea/v1/validation_summary.json.

The following R9 entry remains dated historical evidence.

## R9 - final engineering audit and academic preparation, 2026-12-05

The final R9 request supersedes dated stop-after-R8/older-prompt instructions.
Clean entry main at e67fae6a60ffa7f207fbb76d02f272d30b75b0aa contains owner-
committed R8 source. No development restart, original25-prompt replay, new
modality/role/training/infrastructure or full comparative-study rerun. Scope
remains the local two-modality clinician-supervised PoC; no clinical validation.

Capability/source/contract/test audit, actual results, classifications, deferred
features and20 acceptance criteria are in
[FINAL_RELEASE_REPORT.md](FINAL_RELEASE_REPORT.md). The final main demonstration
and both controlled cases passed using real cached MiniLM/FAISS/Neo4j/Ollama,
MCP and independent A2A. No simulated clinical/model output satisfied acceptance.

Changes: minimal Windows owned-interpreter startup/cleanup correction in
backend demo.py plus real regression; consolidated scripts.start_local,
release_audit/export_release_results/release_demo_checks and existing Chrome
runner extension; fresh synthetic native Neo4j template; optional Compose ports
bound to loopback. Dependencies/lockfiles, clinical fixtures, models and stable
clinical modules were not rewritten. The owner selected MIT; source LICENSE
added while separate dataset/corpus/model/third-party attribution remains.

Exact current gates/receipts under var/r9-20261205:

- `uv sync --all-packages --frozen --offline`:exit0,133 compatible installed; npm ci offline:exit0,157 locked packages.
- `python -m pytest -m "not neo4j_smoke and not embedding_model and not ollama_smoke" -q --tb=short --show-capture=no --basetemp var/r9-20261205/unit-tmp --junitxml var/r9-20261205/unit.xml`:592 passed,22 deselected,0 skipped/failed,1452.76s; one MLflow/SQLAlchemy deprecation warning.
- Explicit graph/cache/Ollama opt-ins with graph27687: `python -m pytest -m "neo4j_smoke or embedding_model or ollama_smoke" -q --tb=short --show-capture=no --basetemp var/r9-20261205/live-tmp --junitxml var/r9-20261205/live.xml`:22 passed,596 deselected,674.91s,exit0. Real graph/FAISS/transformer/model/patient-reference/protocol gates.
- Post-fix startup/release-tool regression:19 passed,16.50s,exit0;actual childPID/venv/Pydantic context/socket-close,collision,scope-env and source-hash privacy tests. Counts overlap broad tests; no misleading combined total.
- Consolidated starter on fresh SQLite/18000/19001/15173:exit0;real app/UI/Card,SQLite/Neo4j healthy,all owned ports closed after bounded exit; model/protocol/workflow readiness explicitly separate.
- Frontend format/lint/types/16 tests(five files,3.51s)/production build:all exit0.762.90kB/239.21kB gzip warning retained.
- Final Ruff/format and strict mypy143 sources/four release scripts pass; typed access to the CPython runtime field fixed after an initial mypy finding. Locks140 resolved/133 compatible; fresh0010/quick_check/FKs/no-drift checks pass.
- Actual Chrome release profile:exit0/PASSED;exact invocation FINAL_DEMO.md,receipt var/browser-smoke/b9f84c26-548b-4f25-9eb9-b7780acfa7c0/report.json. Four routes,real source/evidence/graph/path/filter/zoom/isolation,390px and named-control/landmark checks; screenshots inspected.
- Read-only preservation:exit0;all3608 recorded files and27 complete operator tables unchanged. Current export sanity:302 original/302 derived rows,30 recomputed diagnostics,ten public payload hashes,zero new experimental samples. No old results replaced.

Fresh main workflow30527e92-60fa-5ed3-8b12-bcc7737ac42c reached AWAITING_REVIEW
then COMPLETED via explicit authenticated UI test APPROVE. Trace
e0b38728-50b2-4833-9c6f-13c479cc0df3;19 steps/seven tools/six real MCP calls/
one A2A task/three roles;12 patient items,four reference chunks/twelve paths.
Actual inference90.98s,1161/544 tokens,one attempt;computational execution152.00s.
MLflow execution54a8596fa32542cda4ca5e1a895a7bcd and separate review
ff64db6ccd1a47b09e43a1daa400284c SDK-read back FINISHED.75 trace events include
review;missing information and one indeterminate mixed claim remain explicit.

Additional A workflow990674d2-1fa0-5e8b-a46b-d285f24dcdae on the same fictional
chart addresses missing ketones/conflicting observations:AWAITING_REVIEW,
three missing entries,zero strict-unsupported/one indeterminate;74 events,
six MCP/one A2A,actual inference67.52s and execution88.93s. MLflow
0b49da3487184dcb9ba7dcf567e8b97f read back. No automatic approval or independent
clinical adjudication. Additional B real restricted Clinician cross-patient
timeline request returns403,workflow count unchanged. Demo sources remain
fingerprint-identical;two questions are dependent,not independent patients.

Failures preserved:extra focused run16 passed/one failed Windows child-close;
attempted tree termination15 passed/two failed under sandbox;new test development
17 passed/one missing-import failure. The final CPython launcher-contract fix
owns the actual serverPID without privileged enumeration;18-test pass and real
startup/demo are post-fix. Initial sandbox Ollama manifest access/Stop-Process/
bind failures are retained;only owned service restored outside that boundary
using existing cache,no model download/replacement. Vendor/Torch platform notes
remain. Domain592/live22 passes are not relabeled as post-fix broad reruns.

Documentation finalized:README,ARCHITECTURE,FHIR_INGESTION,KNOWLEDGE_GRAPH,
GRAPHRAG,AGENT_HARNESS,MCP_A2A,MLOPS,OBSERVABILITY,EVALUATION_RESULTS,
SECURITY_AND_LIMITATIONS;new28-section ACADEMIC_REPORT,RESEARCH_PAPER,
FINAL_DEMO,VIVA_PREPARATION,FINAL_RELEASE_REPORT. Safe portable R8 aggregates/
plots/environment/recipe/checksums under docs/results/r8-2.0.2;raw/private
artifacts remain ignored. Related-work/standard citations checked against primary
sources;no invented academic novelty,affiliation,clinical validity or superiority.

R8 remains302 measured observations plus separately derived analysis,original111
observations and strict-zero/failed/blocked findings preserved. Current R9 is
engineering/demo validation,not a corrected efficacy study. Inference-tier
application projection/allergy graph/full FHIR profiles/manual accessibility and
other-OS verification retain explicit limits. Cached-profile essential gates
are clear;smallest remaining release action is owner review/authorization of
the prepared source/doc/export scope for commit/tag/archive. No commit,push,
tag,publication or deployment performed. **Stop after R9.**

## R8 - final research evaluation, 2026-12-04

The user's R8 A-G request supersedes older evaluation/Prompt24 and stop-after-R7
instructions. R0-R7 were inspected, not reimplemented. Scope remains exactly two
patient modalities, separate public references, three agents, no training,
hosted patient inference or clinical actions. All data synthetic/public reference.
Current Git HEAD21963decbe928f7514a5c2371a69225a5faf89ba; no merge conflicts,
commit, push or release. Entry documentation/private artifacts preserved.

Extended the existing evaluation CLI/metrics/verifiers/tracking/reports with
r8_*.py, source-supported v2 fixtures/generator and focused tests. No production
module rewrite or dependency/lock changes. Fresh isolated SQLite/index/tracking
and disposable Neo4j27687 protected operator data. Mandatory local models,
retrievals and real MCP/A2A were actually exercised; no mocked live acceptance.

**302 measured observations**, all RUN/recorded/read back in MLflow, across
A54/B6/C12/D102/E107/F19/G2. RUN is experimental execution, including expected
safe failure and invalid outputs, not successful clinical synthesis. Results:
patient recall vector.65/graph.40/hybrid.50; reference1.00/.25/.75. Reference
vectors add relevant public definitions, but six raw drafts/ten claims retain
zero strict support. All ten rejected during matched verification (coverage0).
Temporal wrong-window rate0 vs.4583;26 labeled invalid verifier candidates
detected,zero control false rejections. Five genuine direct/A2A pairs identical,
154.04ms mean overhead; four expected faults handled. Both full governed cases
reached AWAITING_REVIEW, actual local LLM,six MCP calls/one A2A task each,
correlated traces and MLflow; warm fictional test packet alone explicitly
reviewed with authenticated audited backend action. No clinical validity claim.

Separate2.0.2 **analysis only** corrects30 graph-participation diagnostics using
saved real graph contributions (graph1.0/hybrid.9/vector0). Adapter lost edge
metadata during fusion; fixed/tested. All ranks,quality,latencies,raw outputs and
725 input files unchanged;302 derived tracking rows are not extra samples.
Interrupted2.0.0 pilot preserved with54 retrievals,one saved draft/one cancelled
call and later gates/tracking unrun. Temporal denominator correction was made
before C execution; neither new bug explains historical zero groundedness.

Historical audit reproduces13/13 raw draft scores:21 claims/53 links,38
context-invalid and15 valid-ID/nonmatching excerpt links (one shorter subspan).
Original111 observations (108 RUN/2 FAILED/1 BLOCKED), failed provider calls,
patient-only comparisons, dependent cases,cold-start limits and blocked imaging
remain unchanged. Source identity/copy support is not medical entailment.

Exact commands, configurations, actual sample denominators and exports:
[EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md),
[EVALUATION_RESULTS.md](EVALUATION_RESULTS.md),
[FAILURE_ANALYSIS.md](FAILURE_ANALYSIS.md),
[RESEARCH_CONTRIBUTIONS.md](RESEARCH_CONTRIBUTIONS.md).
Runs var/evaluation/r8-2.0.1-20261204 and separate
r8-2.0.2-analysis-20261204 contain JSON/CSV/per-case/failure/config/environment/
source hashes/MLflow refs/seven PNGs. Executed source archive matches108 hashes.

Actual commands/outcomes (activate via scripts/activate.ps1):

- `python -u -m mage_med_evaluation.research_cli --suite r8 --live --output var/evaluation/r8-2.0.1-20261204 --repeats 1`: RUN302,302 tracked,2169 historical files unchanged.
- `python -u -m mage_med_evaluation.research_cli --suite r8 --r8-correct-graph var/evaluation/r8-2.0.1-20261204 --output var/evaluation/r8-2.0.2-analysis-20261204`: artifact RUN302/302 derived; redirected PowerShell shell1 after SDK INFO stderr. Separate validation exited0; do not erase shell outcome.
- `python -m pytest services/evaluation/tests/test_r8.py -q --tb=short --show-capture=no --basetemp var/r8/final-unit-tmp --junitxml var/r8/final-unit.xml`:13 passed,23.11s.
- Earlier existing research + initial R8 focused command:23 passed,143.38s; full argv/JUnit in var/r8/regression.*.
- `python -m pytest apps/backend/tests/test_operations.py -q --tb=short --show-capture=no --basetemp var/r8/operations-fixed-tmp --junitxml var/r8/operations-fixed.xml`:5 passed,115.93s. Only prerequisite fix initializes real MLflow before unchanged delivery assertions; old cold failures preserved.
- Embedded exact pytest argv in study/security-command.json:95 passed,118.80s; JUnit retained. Covers harness policy/budgets/timeouts/protocol faults/injection/auth; unit-model fault fixtures distinct from live G.
- `ruff check .`, `ruff format --check .`, `mypy`:pass;287 formatted files/143 typed sources. Frozen uv lock140 packages,133 installed compatible; frontend unchanged,prior16 tests/type/build/browser results retained.
- `python var/r8/validate_artifacts.py`:exit0;302 actual/302 derived,30 corrected diagnostics,725 original files unchanged,all108 archived source hashes match; two workflows correlated. CLI analysis-only/exit behavior separately regression-tested.

Final operator read-only check:SQLite0010/quick_check ok/zero FK violations,
19 canonical table hashes,18 old workflows/47 artifacts/579 traces and3460
recorded files unchanged. API/MCP/frontend/A2A/Ollama probes200. No operator
source/index/graph rebuild,reimport or review. R8 owned protocol workers exited;
disposable native graph remains session-local. Receipts var/r8/*.json/log/xml.

Limitations:one fictional patient/two encounters,10 dependent/exposed questions,
narrow labels/small reference corpus,small model,unverified graph associations,
no independent semantic/clinical adjudication,no population CI/significance,
n<20 transport/system p95 undefined,resource peaks not reliably measured. Poor
retrieval/raw-generation scores are findings,not reasons to tune held-out cases.
**R8 executed and verified for this research scope. Stop after R8; R9 remains
unrun and requires its own requested acceptance.**

## Pre-evaluation verification — 2026-12-04, original Windows machine

Focused verification after the teammate's changes were pulled. Clean entry
`main` at `21963decbe928f7514a5c2371a69225a5faf89ba` contains R6/R7; no
unresolved conflicts. No recovery feature was repeated, application module/test
changed, experiment executed, commit/push or release performed. Full commands
and R0–R7 evidence: [PRE_EVALUATION_CHECK.md](PRE_EVALUATION_CHECK.md).

Frozen offline Python sync passed (133 compatible packages/140 locked); npm
installed157 locked packages after approved retrieval of missing Cytoscape.
Lockfiles/private `.env` unchanged; typed settings use safe R6 defaults.
Backup preceded SQLite0009→0010; Alembic drift check passed. Existing graph/
three FAISS indexes compatible; no source reimport or projection/index rebuild.
Native services restored: graph7687, API/MCP8000, A2A9001, UI5173, Ollama11434
and local SQLite/file MLflow; final HTTP probes200. Actual cached MiniLM384d/
Qwen2.5:0.5b inference; no model downloads/training or real patient data.

One new synthetic workflow `63249f2b-2226-50bc-98b3-f33af2db9278`, trace
`ee6b6c05-f3cd-4590-9b65-c80c75ca99b2`, reached **AWAITING_REVIEW** with
both modalities, patient/reference GraphRAG, all three roles, six actual MCP
calls and independent A2A. **19 steps/7 tools/74 events**; twelve patient items,
four NLM chunks/twelve paths; sixteen available mixed sources/zero unavailable.
Qwen prompt1.1.0:122,651.47ms,1161 input/544 output tokens, one attempt;
execution237,349.98ms. Single smoke timings, not new evaluation metrics.
MLflow execution `80316120a1994aea9c1484b9d8d242be` FINISHED/pending and41
correlated spans read back. Packet remains pending; no operator decision or
generation replay. A checker source-URL error was corrected by rereading this run.

Graph75 nodes/163 edges/160 bounded paths; three populated tiers/empty tier4.
Final real Chrome source/reference/node/edge/zoom/path/tier/execution checks,
named controls/landmarks and390px overflow passed. Earlier graph timeout/503
under concurrent cold work, UTF-8 checker and transient-selector errors retained.

| Focused check | Actual result |
| --- | --- |
| Backend/protocol/review | 60 passed/1 failed/2 errors/2 deselected,699.32s |
| Ordinary isolated R6 rerun | 4 passed/1 failed/1 teardown error,211.93s |
| Unchanged R6 tests after real SDK initialization | 5 passed,161.12s; actual MLflow review linkage/canaries/outage/destination/failure gates |
| Auth/graph contracts | 12 passed/3 isolated graph cases deselected,103.60s |
| Python Ruff/format/mypy | Pass;268 formatted/132 typed source files |
| Frontend format/lint/types/tests/build | Pass;16 tests/5 files,8.99s;762.90kB/239.21kB gzip JS warning retained |
| Actual workflow/readback/final browser/preservation/runtime | Pass; ignored `var/pre-evaluation/` receipts |

Counts overlap. **Cold R6 remains failed**: initial MLflow SDK/SQLite setup
outlasted the45s delivery wait;8s fixture shutdown failed; the next first-run
Alembic fixture hit `KeyError: config`. An isolated cold rerun reproduced the
wait/teardown failure. SDK initialization before unchanged tests passed all five
without changing assertions/timeouts; this does not relabel cold tests as passed.
Smallest corrective action: separately budget/init genuine cold startup and
ensure worker shutdown, then rerun only the ordinary R6 regression. No fix here.

Preservation:19 canonical tables unchanged; all18 original workflows/47
artifacts/579 traces unchanged by complete primary key;3460 recorded files
retain hashes. Two synthetic patients/twelve notes and old111 observations
(108 run/2 failed/1 blocked, negative correspondence) intact. Teammate ignored
R6/R7 raw archives absent; dated committed results remain historical.

Tracked edits only PROGRESS/HANDOFF/new PRE_EVALUATION_CHECK. **NOT READY for
Revised Prompt24** until cold lifecycle regression is resolved. Stop here.

## Recovery R7 — 2026-12-03–04

Scope: extend the existing workbench with an actual scoped interactive graph,
source/path inspection, distinct evidence categories and persisted execution
visualization. Existing routing, authentication, patient selection, assistant,
review mutations, operational APIs and diagnostic tables were preserved. No R8/R9
implementation, final evaluation, new agent, model training or clinical action.
The entry branch remains `main`, commit `41b55c890c45a44857656345638407ee6dc5945d`;
R6, handoff and R7 edits are uncommitted. No commit/push/history rewrite performed.

### Implementation

- Pin MIT Cytoscape.js **3.35.0** in frontend package/lock. The bounded CoSE
  node/link view in `workbench/graph.tsx` renders only returned backend elements.
  Zoom/pan/fit, keyboard equivalents, node/edge selection, search, tier/relation/
  encounter/time filters, two-hop neighborhood expansion (max200), reset and a
  labeled four-tier legend extend the existing Knowledge & Operations route.
- Add `graph_explorer.py`, shared Pydantic/TypeScript graph contracts and generator,
  repository property reads and authenticated patient graph endpoint. Validate
  real Neo4j records against canonical projections, independently authorize the
  corpus, and retain checked real cross-tier and saved retrieval paths. Bounds:
  200 nodes/600 edges/160 paths/two hops. Prioritize saved retrieval highlights
  before background cross-tier paths when clipped. Center survives limit1.
  Missing patient graph is empty; unavailable graph503; stale patient graph409;
  unavailable/stale reference corpus is explicit degraded context. No global
  graph/Cypher tool or synthetic hypothesis projection was added.
- Selecting nodes/edges exposes real values, timestamps, assertion/verification,
  direction and provenance. Authorized original FHIR/note inspection uses existing
  APIs with explicit content opt-in; multi-patient raw-artifact denial remains.
  Reference chunks expose original manifest-backed text offsets/excerpts, title,
  URL, license and corpus/document version. Associations remain noncausal.
- `evidence.tsx`, assistant/reference additions separate observations, notes,
  external references, hypotheses, contradictory evidence and missingness.
  Actual retrieval contributions and per-claim unsupported/indeterminate results
  remain inspectable. Evidence links target real saved relationships/paths;
  vector-only results never create graph edges or imply medical verification.
- `execution.tsx` adds duration bars and actual persisted stages/state/errors/
  retry attempts/correlation IDs above existing detailed R6 trace tables. Actual
  executed model, corpus/version, retrieval and MLflow status remain visible;
  missing events are not presumed successful/skipped. No hidden reasoning or
  unrestricted tool payload is displayed. Responsive graph/inspector controls
  preserve the existing design and explicit research/synthetic/review labels.
- API tests cover real isolated graph reads, filters, source content, limits,
  corpus/patient/account denial and stale/missing/unavailable behavior. Frontend
  tests exercise genuine headless Cytoscape behavior and failed/retried persisted
  timeline presentation. Browser helper retains default patient mode and adds
  opt-in real reference workflow plus graph interactions and review acceptance.

### Actual verification

Exact commands from the repository root (outputs retained under ignored
`var/r7/`; do not commit credentials, database backups or synthetic packets):

```bash
npm run lint
npm run format:check
npm run typecheck
npm test
npm run build
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
MAGE_MED_NEO4J_URI=bolt://127.0.0.1:27687 MAGE_MED_RUN_NEO4J_SMOKE=1 MAGE_MED_REFERENCE_TEST_GRAPH=1 .venv/bin/python -m pytest apps/backend/tests/test_graph_explorer.py apps/backend/tests/test_auth_api.py -q --tb=short --basetemp var/r7/graph-api-final --junitxml var/r7/graph-api-final.xml
.venv/bin/python -m pytest apps/backend/tests/test_clinical_data_api.py apps/backend/tests/test_workflow_access.py apps/backend/tests/test_review_cycles.py apps/backend/tests/test_mcp_protocol.py services/a2a_evidence_agent/tests/test_a2a_protocol.py -q --tb=short --basetemp var/r7/preserved-flows --junitxml var/r7/preserved-flows.xml
MAGE_MED_NEO4J_URI=bolt://127.0.0.1:27687 MAGE_MED_BROWSER_REFERENCE=1 MAGE_MED_CHROME_BIN=/usr/bin/google-chrome .venv/bin/python -m scripts.browser_dashboard_smoke
.venv/bin/python var/r7/verify_operator_graph.py
```

- Frontend formatting/lint/types and production build **passed**; **16 tests in
  five files passed** (final813ms). Vite reports one bundle above500kB; final
  JavaScript about763kB/239kB gzip. No performance/screen-reader certification.
- Python Ruff lint/format and strict mypy **passed**,132 typed source files.
- Final actual-Neo4j graph API + account authorization: **15 passed,55.37s**.
  Earlier corrected same suite15 passed/47.50s is overlapping evidence. The
  final source-backed operator read separately checks saved-path prioritization.
- Preserved clinical source/workflow access/review/MCP/A2A regressions:
  **20 passed/1 skipped,60.71s**. The skipped opt-in five-tool Neo4j/embedding
  test lacked its enable flags in that command; it is not counted as passed.
  Genuine six-tool-call mixed workflow acceptance is recorded separately below.

Real Chrome (no test doubles) **passed** in isolated receipt
`var/browser-smoke/6b318383-ea2a-45f3-a415-450d103a1d7e/report.json`:
workflow `8b0b42f1-25a0-55e2-a65e-8769d22c405c`, actual structured history/notes,
patient/reference Neo4j + FAISS + pretrained MiniLM, independent A2A Evidence,
**six real MCP calls**, four reference chunks and Qwen2.5:0.5b inference
**51.30s/1,161 input/544 output tokens**. The UI displayed the genuine review
pause; an explicit authenticated **APPROVE** was submitted only for this newly
created fictional software-test packet. Backend reached COMPLETED with exactly
one accepted review event; canonical source fingerprint was unchanged. This is
software acceptance, not a clinical approval or medical-validation claim.

All four routes, real Cytoscape canvas, nodes/edges, authorized source navigation,
reference excerpt/path selection, zoom, tier/relation/time filters, bounded
expansion, empty graph, patient switching/delayed-response isolation,401/403,
evidence anchors, persisted execution timeline and390px/no-horizontal-overflow
checks passed. AX checks cover named controls and page landmarks. Screenshot
inspection found this first passing receipt's final graph screenshot captured a
legitimate run-triggered reload; a stricter rendered-canvas wait was added for
the final visual rerun (recorded below). Earlier graph interactions had already
asserted real rendered canvases and backend response elements.

Final operator-only source-preserving readback:
`var/r7/operator-graph-final.json`: **75 nodes/163 edges/160 bounded paths**,
including **8 saved reference retrieval/72 patient relationship contributions/
80 cross-tier paths**, explicit truncation and all endpoint IDs present. No
operator workflow was generated or reviewed by this readback.

Final rendered-view rerun **passed**:
`var/browser-smoke/f15456d4-2ca5-4190-b378-13a935c04692/report.json`, workflow
`560d762a-a0fe-5ac7-9657-2dc1c1d183e4`. Again four references/six genuine MCP
calls/independent A2A, local Qwen2.5:0.5b inference **36.21s/1,161 input/544
output tokens**, one explicit synthetic test review and unchanged source
fingerprint. The strengthened wait proves the final graph has real rendered
canvases/positive node count before desktop/mobile assertions. Desktop and390px
screenshots were inspected;75 real nodes/163 edges and three populated tiers
are visible in the desktop graph. Both successful receipts are overlapping
acceptance runs, not independent research-quality observations. Test workers
were stopped automatically; isolated Neo4j was stopped after acceptance.
Final listener check found the operator A2A service had stopped; its existing
service was restarted. Final receipt `var/r7/final-services.json` confirms
operator Neo4j17687, API/MCP8000, A2A9001, UI5173 and Ollama11434 listening;
API live/A2A card/UI/Ollama return200, and isolated graph27687 is stopped.
These are session services, not a boot-persistence guarantee.

### Failures, preservation and limits

Retained failed browser receipts are not successes:
`12fe6dc8-6f5a-4150-9d69-9a5f78a49cc2` expected uppercase text where CSS alone
uppercases `unverified`; `47702df6-f722-4f2b-9981-10ac6140e6e9` polled a selector
while asynchronous filters legitimately unmounted it;
`683220d3-8448-4f57-aa48-c605bc9838e5` completed graph interactions but expected
the old run selection after patient switching correctly cleared it. Driver
checks were corrected without weakening application isolation. Resume attempt
`bdf935bd-43bd-43d7-9380-de3853ea66a1` was **blocked/ServiceUnavailable** after
session processes ended. Existing local graph/config/services were restarted;
no operator data rebuilt. Initial API source-content assertion also failed until
it used the existing explicit `include_content=true` contract. A label formatting
lint failure was fixed before final static checks. All attempts remain on disk.

Operator canonical source/reference/index tables and pre-existing workflows were
backed up before deployment: **all19 table hashes unchanged**, no source/model/
index/corpus reimport. Existing system graph7687 was untouched. Isolated tests
use27687/27474, separate SQLite/indexes/MLflow and synthetic accounts. No new
credentials or absolute previous-machine paths were committed. The private
verification account remains only in ignored mode600 local storage.

Visualization limits: first bounded patient candidate view is within the existing
three-hop repository view; larger graphs may need narrower filters/reprojection
rather than global exploration. Cap reach is disclosed conservatively. Patient
retrieval stores individual edges, so the UI highlights those contributions,
not a fabricated continuous route. Tier4 remains unpopulated in Neo4j; generated
hypotheses remain separately displayed and unconfirmed. There is no graph editor,
layout persistence, exhaustive ontology browser or paging of all graph paths.
Reference associations/source correspondence never establish patient findings,
causation or clinical entailment. Sparse/missing trace events remain explicit.
Dense fit-to-view labels can overlap; use zoom, filters and keyboard selectors.
Only Chrome's named-control/landmark accessibility smoke and390px responsive
checks were exercised; no manual screen-reader/contrast audit is claimed.

Updated PROGRESS.md, HANDOFF.md, ARCHITECTURE.md, RECONCILIATION_AUDIT.md,
CAPABILITY_CHECKLIST.md and current IMPLEMENTATION_PLAN.md authority. R8 final
versioned core evaluation and R9 release remain open; historical negative results
and absent previous-machine raw archives are preserved. Stop after R7.

## Recovery R6 — 2026-12-03

Scope: routine API workflow MLflow, persisted request/stage/protocol/review joins,
privacy/outage behavior and the existing Knowledge & Operations dashboard. R0–R5
implementations and the earlier dirty handoff changes were preserved. No R7–R9,
model training, extra agent, hosted telemetry or new monitoring platform.

### Implementation and contracts

- Additive SQLite migration `0010_workflow_tracking`, persistence models and
  harness-store checkpoint hook: delivery markers commit atomically with the
  existing clinical workflow ledger. Request links, snapshot/delivery status and
  partial MLflow run IDs remain durable. Clinical artifacts stay restricted.
- Backend `operations/{mlflow,projection,service,routes}.py`, new typed
  `mage_med_contracts.operations`, generated TypeScript via
  `scripts/generate_operations_contracts.py`. Shared local MLflow factory is
  extracted from evaluation tracking; its original `record(...)` API is retained.
  Backend declares the existing MLflow Skinny3.18.0 pin; lock change is only that
  dependency edge. No dependency versions changed.
- Middleware adds opaque `X-Execution-Request-ID`, hashes the existing public
  caller request ID for correlation, links successful mutations to workflow IDs,
  and keeps raw caller IDs out of generic request/error logs. Scope denial is
  retained without attaching a guessed path to another patient's workflow.
- Additive trace fields retain actual MCP call UUID on both sides, retrieval
  elapsed/index/mode and actual A2A message UUIDs alongside remote task IDs.
  Existing signed scope, account/patient/purpose checks and genuine protocols
  remain. No correlation ID is an authorization credential.
- Typed spans project actual ledger timing/parents/attempts/outcomes/categories;
  actual synthesis run/model receipt and final canonical verification report link.
  Bounded worker exports allowlisted metadata to local MLflow; failures persist
  degraded delivery without stopping clinical work. One attempt per dirty
  revision/new mutation; polling does not retry outages. Late HTTP associations
  invalidate stale in-progress snapshots.
- Execution ends at AWAITING_REVIEW/pending. Delayed reviews have separate MLflow
  runs, including after restart; rejection/revision/failed approval gates do not
  overwrite a successful inference run or fabricate approval.
- Existing UI `workbench/operations.tsx`, client and shared DTOs add actual scoped
  counts, windows/sample sizes, percentile abstention below five latency samples,
  tracking status and lineage detail/MLflow IDs. Existing model/service status,
  graph inspector and trace view remain; no R7 spatial graph work.

### Actual integrated operator evidence

New workflow `70af5345-13fd-553b-a89b-e0f389388fb8`, trace
`348de606-574b-4494-830c-b2ced6f96345`: real FHIR-derived structured history,
notes, Neo4j, cached MiniLM/FAISS, patient/reference GraphRAG, six actual MCP
calls, one independent A2A task/two SDK messages, all three agents and actual
Qwen2.5:0.5b inference. It reached **AWAITING_REVIEW**, 19 steps/7 tools/74 ledger
events, twelve patient items/four NLM chunks/twelve actual public graph paths.
Canonical mixed verification:16 available sources/0 unavailable sources.

Actual inference53,304.48ms,1161 input/544 output tokens, one attempt;
computational execution84,995.93ms. These are single smoke observations, not a
latency study. Executed digest
`a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`,
Ollama0.40.19, prompt `clinical-reference-synthesis-1.1.0`; actual prompt/schema
hashes and corpus `medlineplus-diabetes@1.0.0` read back from MLflow.

Execution run `585b63aa3dfd427faa3067a69a6bc7d6` was FINISHED/pending-review.
After restarting the API, a real local Clinician session explicitly rejected
**only this new synthetic software test artifact**. Review run
`a42d427d1de44854879853ab5f7d5052` is separately FINISHED/rejected and links to the
execution; workflow is FAILED/review_rejected, not an inference failure or
clinical approval. Original pending user workflows remain untouched.
An idempotent same-rejection replay on the final API preserved the revision and
verified its new request ID and canonical report ID in downloaded `lineage.json`.
No inference resubmission or new review decision occurred on replay.

Example actual opaque joins:

| Stage | Actual ID / relation |
| --- | --- |
| API creation | `e2c2bd38-0b3a-45b4-b4b7-1b1ba8381311` → workflow `70af5345-13fd-553b-a89b-e0f389388fb8` |
| Agent execution | `c7989e53-450f-5e7b-8760-27e006f0ee1c` → task `47d48c2a-2b8c-520b-bd96-7aa3cc4ec16a` |
| MCP | Server span `ae4aca4d-589e-5825-ab66-87f34ae016fc` → shared call `45311bca-afbf-4775-9965-cadab05e137a` |
| A2A | Remote task `7d74ea62-da5d-4cc9-98d5-36c8d65c44e0` → message `da645aaf-bd45-4da7-9c62-a133fab246b6` |
| Inference | `6e4cd07a-0e6f-42c6-9c60-e170624c7eaf` → generation parent `8abf6947-9a8d-5de8-8179-304c596b0b7a` |
| Final verification | `53cf1cd7-ffbc-5d89-ad9a-2b1a35fc4cc9` → report `49acf164-126f-54b8-95f5-df2fb198f05c` |
| Review | Event `63cd4827-386d-4b1d-9219-05906d140533`; replay request `15315bce-1b86-449e-a68c-78e0a2a067df` |

### Exact verification commands and outcomes

Run from repository root. Receipts are ignored `var/r6/`; backups and private
verification-account credentials have mode600. Existing system graph7687,
operator graph17687, A2A9001 and Ollama11434 were retained. API8000 was restarted
only when no workflows were running; UI5173 remains available.

```bash
mkdir -p var/r6
UV_CACHE_DIR=/tmp/mage-med-uv uv lock
UV_CACHE_DIR=/tmp/mage-med-uv uv sync --all-packages --frozen --offline
.venv/bin/python -m alembic -c apps/backend/alembic.ini upgrade head
.venv/bin/python -m alembic -c apps/backend/alembic.ini check
.venv/bin/python -m pytest apps/backend/tests/test_operations.py apps/backend/tests/test_migrations.py apps/backend/tests/test_auth_api.py apps/backend/tests/test_harness.py apps/backend/tests/test_intelligence.py apps/backend/tests/test_review_cycles.py apps/backend/tests/test_specialized_agents.py apps/backend/tests/test_mcp_protocol.py apps/backend/tests/test_reference_workflow.py apps/backend/tests/test_reference_retrieval.py apps/backend/tests/test_generation.py services/agent_harness/tests services/mcp/tests services/a2a_evidence_agent/tests services/evaluation/tests/test_evaluation.py services/evaluation/tests/test_research.py -m 'not neo4j_smoke and not embedding_model and not ollama_smoke' -k 'not explicit_synthetic_six_experiment_runner and not research_cli' -q --tb=short --basetemp var/r6/regression --junitxml var/r6/regression.xml
.venv/bin/python -m pytest apps/backend/tests/test_operations.py apps/backend/tests/test_migrations.py services/evaluation/tests/test_research.py -k 'operations or alembic or actual_mlflow_logs or tracking_rejects' -q --tb=short --basetemp var/r6/verified-acceptance --junitxml var/r6/verified-acceptance.xml
.venv/bin/python -m pytest apps/backend/tests/test_operations.py::test_actual_runtime_mlflow_protocol_lineage_delayed_review_and_canaries -q --tb=short --basetemp var/r6/formatted-privacy --junitxml var/r6/formatted-privacy.xml
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m mypy
.venv/bin/python -m mypy --platform win32
npm run format:check && npm run lint && npm run typecheck && npm test && npm run build
UV_CACHE_DIR=/tmp/mage-med-uv uv lock --check --offline
UV_CACHE_DIR=/tmp/mage-med-uv uv pip check
git diff --check
```

- Broad regression: **303 passed / 6 deselected,497.67s**. Marker/selection
  exclusions are explicit; standalone live suites/final research runner are not
  claimed as rerun. Genuine full model/protocol acceptance is the operator run.
  This broad run precedes the last delivery refinements covered below.
- Final targeted operational/migration/evaluation-compatibility acceptance:
  **8 passed / 13 deselected,52.34s**, including atomic delivery, actual MLflow
  artifact readback of the final review request ID, canary isolation, failed
  workflows, safe outages, remote/clinical destination denial and failed delayed
  review isolation. Explicit unit inference is not real-model acceptance.
- Earlier corrected targeted runs:3 passed/34.36s;4 passed/48.59s;
  6 passed/13 deselected/49.44s;7 passed/13 deselected/43.38s. These overlap and
  are not additional distinct coverage totals.
- Final JSON-formatted-log/MLflow canary rerun: **1 passed,27.80s**, after adding
  checks of actual formatter extras.
- Ruff lint/format and strict mypy Linux/Windows passed (130 typed source files); frontend
  formatting/lint/types/build passed, **13 tests**. Current exact static/privacy
  receipts remain in `var/r6/`. Alembic drift check passed after0009→0010.
- Lock check:140 resolved; compatibility:131 installed packages, all compatible.
  One MLflow/SQLAlchemy `noload` deprecation warning remains; not a test failure.

Actual operator invocations (local ignored receipt aids, not source prerequisites):

```bash
.venv/bin/python -m uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
.venv/bin/python var/r6/verify_operator.py
.venv/bin/python var/r6/verify_review_tracking.py
.venv/bin/python var/r6/readback_final.py
```

Their saved workflow ID prevents silent generation resubmission. Portable APIs,
configuration and client readback instructions are in MLOPS.md/OBSERVABILITY.md;
new committed tests reproduce the controlled protocol/tracking behavior.

### Failed attempts, privacy and preservation

Initial offline lock resolution lacked A2A metadata; network metadata resolution
succeeded with no package-version changes. First pytest invocation had19 setup
errors because the receipt parent directory did not exist; created it before
rerun. Initial migration comparison found FLOAT/Double drift; fixed the explicit
model type. Initial operational tests had2 failures from the projection using
`generation` instead of the existing `StepArtifact.synthesis` field; corrected
and strongly typed the harness dependency. Initial static drafts had formatting
and narrowing errors, corrected before passing checks. A later delayed-review
failure fixture got HTTP422 for a missing mandatory comment; corrected the
fixture, retained the existing comment policy, then8 final cases passed.

Canaries cover usernames/names/passwords, request IDs, clinician question,
review comments, tokens, raw patient IDs and real fixture note text against
MLflow parameters/tags/JSON artifacts; the additional privacy run checks the
actual JSON formatter's extras, not only plain captured log messages. No raw
clinical content or credentials enter generic tracking. Outage test confirms
AWAITING_REVIEW plus degraded tracking and no repeated automatic attempt.
Control tests mark failed execution/review runs honestly; partial run IDs are
retained. No configured model is substituted for an executed model identity.

Backup comparison: all **18** original clinical/import/reference/index tables
and all **3** pre-existing workflow rows match byte-equivalent row values.
Source fixtures, reference corpus, Neo4j/FAISS projections, cached weights,
private `.env`, historical local demos and prior documentation results remain.
New auth/audit/workflow/tracking rows were intentional. Previous-machine raw
historical evaluation archives remain absent; they were not fabricated or
regenerated. No commit, push, history rewrite or unrelated source deletion.

### Limits and readiness

Single-process local delivery is not a distributed exactly-once exporter.
Interrupted/failed uploads retain attempted revision/run IDs and degraded state;
operator correction or a subsequent explicit mutation may be needed. Expected
schema versions come from the graph migration catalog, not a new remote schema
inspection. Failed generation with no identity/usage receipt has absent metadata,
not fabricated tokens/default identity. Verification/source-match counts are
not clinical accuracy; a prior report passing does not approve a later review.
R7 node-link visualization, R8 final evaluation and R9 release remain OPEN.
**R6 is verified for the bounded synthetic case; ready for R7. Stop after R6.**
MLOPS.md/OBSERVABILITY.md explain the contracts; architecture/audit/checklist/
handoff were updated. No clinical-validation or research-superiority claim.

## Cross-machine restoration and verification — 2026-12-03

Full environment inventory, exact commands, failures, receipt paths and recovery
status: [CROSS_MACHINE_HANDOFF.md](CROSS_MACHINE_HANDOFF.md). Entry checkout was
clean `main` at `41b55c890c45a44857656345638407ee6dc5945d` (`Reconciliation R5`).
Recovery source, corpus, migrations, tests and both locks are committed; no
tracked files were missing. Earlier Windows dirty-tree/path instructions are
historical. No original milestone or recovery implementation was restarted.

Ubuntu 26.04.1 / Ryzen 3 7320U / 6.5 GiB RAM; application Python 3.11.15,
Node 24.18.0 and npm 11.16.0. Frozen uv/npm installs restored missing packages
without changing lockfiles. Existing MiniLM cache and Qwen2.5:0.5b were reused;
Ollama is 0.40.19, Neo4j Community 2026.10.2 with Java 21. CPU inference only.
Initial offline installs failed on absent cached packages; network retries
succeeded. No model download, hosted inference, training or real patient data.

Backed up existing SQLite before `0008`→`0009`; imported five committed actual
NLM documents / 49 chunks / 38 concepts / 4 candidate associations; built 49
genuine reference FAISS vectors. Existing patient index retained. Restarted
repository-local Neo4j on 17687/17474, API/MCP8000, A2A9001 and UI5173; existing
system graph7687 and Ollama11434 were preserved. Readiness, UI/proxy, Card4.0.0
and Ollama returned HTTP200. Services are session processes.

The older operator patient graph failed canonical comparison. First operator
reference path query failed and authenticated workflow stopped at step6/tool4
with `mcp_source_unavailable`, before inference. Archived the old scoped graph,
rebuilt its derived patient projection from SQLite (18 nodes/32 relationships),
then resynced reference scope (97 public nodes/447 edges plus 8 patient bridges).
Actual bounded query now returns 96 source-checked paths. Failed workflow and
receipts remain; a new workflow was submitted after restoration.

Fresh verification (overlapping suites; do not sum as distinct tests):

| Gate | Actual result |
| --- | --- |
| Focused recovery/contracts/harness/MCP/A2A/security regression | 300 passed / 5 live cases deselected, 228.41 s |
| Cached-model corpus/reference graph/retrieval and patient compatibility | 19 passed, 134.71 s; four results in each reference mode; vector0 / graph8 / hybrid18 real paths |
| Isolated genuine mixed-model/MCP/independent-A2A workflow | 1 passed, 99.67 s; AWAITING_REVIEW; actual inference55.55 s |
| Real-account graph API scope | 1 passed / 6 deselected, 5.35 s |
| Final owned-process startup regressions / synthetic fixtures | 13 passed, 2.94 s / 5 passed, 0.05 s |
| Ruff lint/format, strict mypy Linux and Windows | Passed; 252 formatted Python files, 124 typed source files |
| Frontend formatting/lint/types/tests/build | Passed; 11 tests |
| Offline frozen sync, package compatibility, offline lock check, Alembic drift check | Passed; 131 installed packages, 140 lock resolutions, no schema drift |

The only application source correction is Linux mypy portability in
`apps/backend/src/mage_med_backend/demo.py`: use an explicit platform branch for
Windows-only subprocess flags. The first inline guard correction still failed;
final branch and added two-platform regressions in `tests/test_service_startup.py`
pass. No workflow, clinical, model, graph or protocol semantics were rewritten.

Normal operator workflow `380677e5-32fb-5667-91e7-49db936c89d6` used a real local
Clinician login and explicit synthetic-patient grant. It reached
**AWAITING_REVIEW**: 19 steps, 7 tools, 74 events, three agent finishes, six MCP
server calls and one A2A completion. Twelve patient items / four NLM chunks /
twelve graph paths; canonical reference integrity passed. Qwen actual inference
40,154.79 ms, one attempt, 1,161 input/544 output tokens, prompt1.1.0. Both source
categories were verified; review remains pending. No operator approval/rejection.

All twelve original clinical/import/source table hashes and the original patient
index metadata row match the backup. Private `.env`, source fixtures, corpus,
model caches and earlier local demo artifacts preserved; new auth/audit/workflow
and reference rows added intentionally. Test graph27687 was stopped. Receipts,
backup and synthetic packets are ignored under `var/cross-machine-handoff/`;
private generated verification-account credentials have mode600.

Previous-machine ignored R0–R5 receipts and full historical evaluation/MLflow
exports are absent; committed reports/manifests/labels remain. Historical results
were not fabricated, rerun or promoted to fresh evidence. This limits historical
raw-result audit, not R6 implementation readiness. Reference concepts/associations
remain clinically unverified; exact spans do not prove entailment/applicability.
No browser interaction or final evaluation rerun. **READY FOR RECOVERY PROMPT 4**;
no unresolved R0–R5 prerequisite for this bounded case. R6–R9 remain open.

## Recovery R4/R5 — 2026-12-03

R0–R3 were checked against actual stores, indexes, source hashes, graph paths and
services before implementation. The prior operator checker exited 0: SQLite
0009, **5 actual NLM documents / 49 chunks / 38 concepts / 4 candidate
associations**, 49 real cached reference vectors, 97 reference nodes, 447 internal
edges plus 8 patient bridges, and 96 source-checked cross-tier paths. No critical
prerequisite was missing. R4's actual model/graph acceptance was recorded in
`r4-checkpoint.json` before R5 work. No corpus, clinical source, migration,
dependency, cached model or historical evaluation was replaced.

### Implemented boundaries and files

- **R4 contracts/retrieval:** new
  `packages/contracts/src/mage_med_contracts/reference_evidence.py`,
  `apps/backend/src/mage_med_backend/reference/{retrieval,routes}.py`;
  existing Neo4j `reference.py` gains bounded public corpus queries/count checks,
  existing retrieval `fusion.py` exposes the shared rank-contribution utility.
  Authenticated `POST /api/v1/reference-evidence/search` supports vector-only,
  graph-only and hybrid (vector/BM25/catalog concepts/actual Neo4j). Canonical
  source/version/hash/offset checks, independent corpus authorization, deduplication,
  per-channel contributions, configuration and explicit degradation are retained.
  Graph paths are actual source-checked public paths, never vector labels.
- **R5 typed package:** new `reference_workflow.py`, additive existing generation,
  verification, workflow, agent, MCP, A2A and review contracts; new
  `reference/{generation,prompt,verification}.py`. Separate patient facts, note
  spans, patient graph relations, public references, conflicts, missingness and
  provenance. Patient UUIDs remain unchanged; mixed citations use `pat:<UUID>`
  and `ref:<chunk UUID>`. Reference documents have no patient ID or modality.
- **Policies/protocols:** existing backend `harness/{service,mcp_reads,intelligence}.py`,
  official-SDK harness `{mcp_client,a2a_client,engine,state}.py`, independent
  `a2a_evidence_agent/server.py`, configuration/errors/main. Same five MCP tool
  names: optional reference request on `search_clinical_evidence`, signed exact
  corpus grant, active patient/account/purpose/workflow/trace checks on both ends.
  Card 4.0.0/protocol 1.0 adds delegation schema 2.0.0/reference artifact while
  preserving schema 1.0.0/patient mode. Remote reference tasks contain public
  catalog query/concepts/configuration and opaque ownership IDs, no chart/notes.
  Harness mediates genuine MCP at A2A INPUT_REQUIRED, then resumes the same task.
  Remote service has no unrestricted database/model/tool client.
- **Workflow/generation/verification:** opt-in `clinical_intelligence_reference`
  1.0.0 uses the same three roles and bounded harness; original
  `clinical_intelligence` 1.1.0 remains. Context reserves both patient modalities
  and reference spans. Prompt `clinical-reference-synthesis-1.1.0` constrains
  exact source quotes and unconfirmed applicability labels. Only distinct source
  pairs flagged together by a deterministic rule can be offered as contradictions.
  Canonical verification checks patient scope/time/value/unit, reference scope,
  IDs/version/hash/excerpt/path, duplicate/missing/wrong-type citations and
  contradictions. Clinical entailment and applicability always require human
  review. Harness repeats gates independently, including at approval.
- **UI/contracts/tests:** new `workbench/reference.tsx` and tests; additive
  assistant/client/shared TypeScript fields and generated `reference.ts` via
  `scripts/generate_reference_contracts.py`. Inspector displays actual title,
  publisher/URL, excerpt/offset, version/dates/hash, paths and verification.
  No full graph redesign. New backend tests `test_reference_retrieval.py` and
  `test_reference_workflow.py`; existing auth/harness tests extended. ADR 003
  records compatibility and scope; AGENTS/scope/current checklist reconciled.

### Actual retrieval and end-to-end results

Real reference retrieval (isolated acceptance and authenticated operator reads):

| Mode | Results | Actual returned graph paths | Channels |
| --- | ---: | ---: | --- |
| vector_only | 4 | 0 | vector only |
| graph_only | 4 | 8 | actual Neo4j only |
| hybrid | 4 | 18 | vector, BM25, concept and graph; 30 candidates each |

Repeat IDs/ranking were stable. Actual ASSOCIATED_WITH expansion was checked.
These counts are software execution results, not measured clinical recall,
superiority, probability or semantic correctness. Missing/corrupt/stale source,
missing index/graph/relationships, unsupported queries and unauthorized corpus
are explicitly unavailable/degraded/denied; no single-mode fallback.

**Final isolated live reference workflow:** `r5-live-profile11.xml`, **1 passed,
171.60 s**. Real cached MiniLM/FAISS, isolated Neo4j, actual SDK MCP and independent
A2A process, actual local Qwen, deterministic verification and pending review.
**19 steps, 7 harness tool calls, 74 trace events, 3 agent finishes, 6 actual MCP
server calls**, 4 reference chunks with 12 graph paths. Model generation
**89,490.72 ms**, 1,161 input / 544 output tokens, one attempt. Bounded model
context held four patient items and two reference spans (11,320 bytes); full
typed package held 12 patient items and four references. Patient-only live
regression also reached AWAITING_REVIEW with real inference (**117,496.58 ms**).

**Normal operator stack:** actual authenticated API workflow independently
reached **AWAITING_REVIEW / pending**, same 19/7/74 counts, all three agents,
six MCP calls, one completed real A2A task, four external chunks/twelve actual
paths and twelve patient items. Actual Qwen2.5:0.5b digest
`a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`,
Ollama 0.40.18/Apache-2.0, prompt 1.1.0: **90,952.41 ms** generation,
1,161 input/544 output tokens, one attempt. Created-to-final-state timestamps
span 144,180.84 ms; the smoke checker's 9,031 ms is only the resumed read/check
duration, **not workflow latency**. This is a single smoke, not a performance study.

The actual cited external chunk resolves to NLM Blood Glucose Test,
`ref:5b265546-43aa-50a4-80c8-a7d6ab92b401`, snapshot
`snapshot-2026-12-03-5685317da911`; stored excerpt/hash/version verified. Other
retrieved chunks are actual NLM HbA1c and diabetes-test sources. Current-code
read-only canonical re-verification passed all 16 source checks with the same
stored review/report identity; factual entailment remains human review. No
approval/rejection or clinical action was submitted.

Actual Chrome/CDP inspection logged in, selected the synthetic patient, opened
the saved pending run, displayed four reference source cards, matched the exact
stored excerpt/title, followed a reference citation anchor and logged out.
`browser/report.json` and a synthetic screenshot record this; no mocked backend
or UI-only review state. API/UI/proxy/Card/Ollama connectivity and authenticated
Neo4j checks passed; SQLite remains 0009. Runtime services are local session
processes, not an installed production deployment.

### Exact commands and actual outcomes

From an activated repository-root PowerShell. The live graph flags refer only
to a separate retained test config/data root (17687/17474), never operator
7687/7474. Weights were offline/cached; no downloads or training.

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
. .\scripts\activate.ps1
$receipt='var/reconciliation/r4-r5-20261203'
$env:MAGE_MED_RUN_NEO4J_SMOKE='1'
$env:MAGE_MED_REFERENCE_TEST_GRAPH='1'
$env:MAGE_MED_RUN_EMBEDDING_MODEL='1'
$env:MAGE_MED_RUN_OLLAMA_SMOKE='1'
$env:MAGE_MED_NEO4J_URI='bolt://127.0.0.1:17687'
$env:MAGE_MED_NEO4J_USERNAME='neo4j'
$env:MAGE_MED_NEO4J_PASSWORD='mage-med-local' # isolated test-only credential
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
.venv\Scripts\python.exe -m pytest apps/backend/tests/test_reference_retrieval.py apps/backend/tests/test_retrieval.py apps/backend/tests/test_retrieval_live.py services/retrieval/tests/test_fusion.py -q --junitxml "$receipt/r4-acceptance.xml" --basetemp "$receipt/r4-acceptance"
# 26 passed, 146.42 s; actual reference/patient graph/model and shared fusion.
.venv\Scripts\python.exe -m pytest apps/backend/tests/test_reference_workflow.py::test_live_reference_workflow_real_models_graph_mcp_a2a_and_review -q --tb=short --show-capture=no --junitxml "$receipt/r5-live-profile11.xml" --basetemp "$receipt/r5-live-profile11"
# 1 passed, 171.60 s; final prompt 1.1.0, actual full reference workflow.
.venv\Scripts\python.exe -m pytest apps/backend/tests/test_reference_retrieval.py apps/backend/tests/test_reference_workflow.py apps/backend/tests/test_generation.py apps/backend/tests/test_auth_api.py -m 'not neo4j_smoke' -q --tb=short --show-capture=no --junitxml "$receipt/final-focused.xml" --basetemp "$receipt/final-focused"
# 44 passed, 3 explicitly deselected external-service cases, 334.96 s.
# The two new live gates ran above; the existing auth graph gate retains R2/R3 verification.
.venv\Scripts\python.exe -m ruff check . --output-format concise
.venv\Scripts\python.exe -m ruff format --check .
.venv\Scripts\python.exe -m mypy
uv lock --check
uv pip check
npm run typecheck --workspace @mage-med/frontend
npm run lint --workspace @mage-med/frontend
npm run test --workspace @mage-med/frontend
npm run build --workspace @mage-med/frontend
npm run format:check --workspace @mage-med/frontend
git diff --check
```

Existing graph console/startup instructions are retained in the R2/R3 section;
existing operator API/A2A commands are in [MCP_A2A.md](MCP_A2A.md). Run normal
operator checkers in a **fresh shell without test graph overrides**:

```powershell
.venv\Scripts\python.exe var/reconciliation/r2-r3-20261203/operator-verify.py
.venv\Scripts\python.exe var/reconciliation/r4-r5-20261203/operator-smoke.py
# Actual invocation resumed the already submitted run by supplying its UUID;
# no repeated generation/resubmission after the transient status-read disconnect.
.venv\Scripts\python.exe var/reconciliation/r4-r5-20261203/verify-operator-packet.py
.venv\Scripts\python.exe var/reconciliation/r4-r5-20261203/browser-driver.py
```

The local ignored checkers consume private local credentials without printing
them; they are receipts/reproduction aids, not committed user-independent test
fixtures. Tracked live tests are the portable acceptance path. Other exact
suite selections are retained in `verification-summary.json` and JUnit test names.

| Receipt | Actual result / qualification |
| --- | --- |
| `r4-api.xml` | 16 passed / 1 skipped, 44.48 s; actual graph gate passed separately |
| `r5-regression-initial.xml` | 222 passed / 2 failed / 3 skipped, 458.95 s; old agent/harness/intelligence/review/MCP/A2A including protocol denial/outage paths. Two expected hash payloads needed additive-null exclusion; implementation already preserved old hashes. Fixed expectations and reran harness coverage below. |
| `r5-new-initial.xml` | 30 passed, 269.50 s; new verifier, real MCP/A2A with explicitly unit inference, service failures, review and old harness/idempotency regression |
| `r5-auth.xml` | 6 passed / 1 deselected, 74.43 s; actual account/patient/corpus checks and minimized public query |
| `r5-live-initial.xml` | 1 failed reference draft / 1 passed real patient-only workflow, 438.95 s; no mock inference counted |
| `r5-live-diagnostic.xml` | 1 failed, 199.68 s; workflow reached review but packet lost patient retrieval contributions; fixed canonical/rich metadata merge with regression |
| `r5-metadata-fix.xml` | 3 passed, 65.13 s |
| `r5-live-final.xml` | 1 failed, 169.30 s; actual prompt-1.0 model used the same citation as both sides of a contradiction; verifier correctly blocked it |
| `r5-conflict-profile.xml` | 3 passed, 49.34 s; self-contradiction rejection, constrained prompt choices, synthetic software injection fixture through actual MCP/A2A with labeled unit inference |
| `r5-live-profile11.xml` | 1 passed, 171.60 s; genuine final full reference path above |
| `r5-contradiction-groups-before.xml` | 1 failed, 7.36 s; deliberately reproduced unrelated rule groups incorrectly fused into a new contradiction; fixed matching to a single rule finding, retained regression |
| `final-focused.xml` | 44 passed / 3 deselected, 334.96 s, after that final verifier fix |

The final deselections are the new actual reference retrieval and mixed workflow
gates (passed separately) and the existing real-account graph API isolation gate
(last actual pass in R2/R3; not rerun in R4/R5). The broad initial skips were
the full patient workflow (subsequently passed), independent three-agent live
suite and all-five-tools live suite. The latter two retain historical live
acceptance; R5 separately exercised genuine protocols and all three roles in
the completed mixed workflow. They are not reported as fresh standalone reruns.

Suite counts overlap and are not a summed distinct-test total. Final source
lint/format/mypy passed (252 Python files formatted, 124 strictly checked source
files); frontend type/lint, 11 tests, production build and formatting passed.
Frozen lock/installed compatibility and final whitespace results are recorded
in the final verification receipt. An unactivated shell could not find npm;
existing activation supplied the already-installed toolchain, no installation.

### Failures, preservation and limits

Actual failed draft outputs remain in ignored receipts. Prompt 1.1.0 narrows
possible contradiction pairs; the verifier was not weakened to accept invalid
references. A small CPU model can still produce rejected drafts; there is no
guaranteed answer/completion or clinical entailment claim. Reference applicability
is INDETERMINATE; matched quotes remain NEEDS_HUMAN_REVIEW. Medical education
snapshots and candidate associations are not clinical practice guidelines or a
clinically approved ontology. Cross-source contradiction discovery is limited
to existing deterministic hooks; other contradictions remain unassessed.

Operator checker failures are also retained: initial HTTP header-construction
bug (fixed checker only), an initial unavailable retrieval status without a
captured cause (not attributed to an unproven defect), and a transient status-GET
disconnect. Subsequent actual three-mode diagnostics and completion reads
passed; the same submitted workflow completed without model resubmission.
Cold reads were substantially slower than warm reads. Read-only status retry is
bounded in the checker; no generic inference retry/availability claim is made.

All **11 original clinical/import table hashes, both patient index metadata
rows and both patient-only graph views** still match entry values. All permitted
corpus assets, model caches, dependencies/lock, private settings/credentials and
unrelated teammate/user work are preserved. Generated summaries are stored only
as review/workflow artifacts. No clinical imports, operator graph/index rebuild,
clinical record edit, review decision, fourth agent, new infrastructure, training,
source deletion, commit/push or history rewrite. No hosted patient inference.

Final inventory: all 333 entry files remain; 291 are byte-identical, 42 changed
for this authorized slice and 17 files were added. Paths are listed in
`verification-summary.json`. Private settings/credential hashes match the prior
recovery baseline. After loading the final verifier, API/UI/proxy/Card/Ollama
checks again returned HTTP200, normal Neo4j remained authenticated, and the
saved pending packet passed canonical re-verification. Only the owned isolated
test graph was stopped; its data were retained and operator services remain up.

R4/R5 acceptance is verified for this small corpus and bounded synthetic case.
**Stop here. R6** runtime MLflow and general trace correlation is next; existing
transport correlation is verified, not proof of R6's full tracking contract.
**R7** interactive graph, **R8** final comparative evaluation and **R9** release
remain OPEN. Earlier 111 observations (108 measured/2 failed/1 blocked) and zero
strict draft citation/source correspondence remain historical negative findings,
not superseded by this smoke. Chest-X-ray evaluation remains out of scope.

## Recovery R2/R3 — 2026-12-03

Implemented R2 first and recorded its real import/CPU/index acceptance before
implementing R3. No original milestone was replayed. The prior R0/R1 receipt
records a genuine patient-only workflow ending AWAITING_REVIEW; current API/UI,
Ollama and A2A HTTP checks returned 200 and normal Bolt was listening before work.
The final authenticated graph/source checks and service checks below passed.
No critical R0/R1 prerequisite remained blocked. The full generation workflow
was not rerun for R2/R3; the prior run remains dated evidence, not a new result.

### Actual corpus, import and graph

Corpus **`medlineplus-diabetes/1.0.0`** contains five actual NLM MedlinePlus
medical-test snapshots: HbA1c, blood glucose, diabetes tests, insulin and blood
ketones. Selection follows the existing synthetic glycemic/HbA1c cases. See
[REFERENCE_CORPUS.md](REFERENCE_CORPUS.md) for each source, displayed update date,
reuse policy, exact manifest/schema and reproduction commands. NLM's medical-test
prose is public domain; the custom license identifier is scoped to these sources.
Publication dates remain null, distinct from known source-update dates. No
literature, publisher edition, terminology code or medical fact was generated.

Actual operator SQLite counts: **5 reference documents, 49 chunks, 1 corpus,
38 source-attributed concepts and 4 candidate associations**. There are 40,019
source characters. Original text, hashes, exact character spans, section headings,
publisher/URL/license, retrieval/extraction metadata and import timestamps remain
retrievable. All concept/association assertions remain clinically **UNVERIFIED**;
lexical source correspondence is not medical entailment or clinical review.

Existing cached MiniLM revision
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41` produced **49 genuine CPU/384-dimensional
vectors** in the separate reference index. Reload/search returned the HbA1c
document for the glycemic query. Repeat import and index build returned
`reused=true`; index ID `9bb96a96-9c99-4d2f-aabf-a9a12d2a06bb` and SHA-256
`c629443dc14f0f6596b153f13c35d0750cddc9fa62325a646deccf947c46215a`
were unchanged. The isolated real-model acceptance produced the same index hash.
No model/dependency download, installation, training or new embedding service.

Actual operator Neo4j reference scope: **97 nodes** = 5 SourceArtifact +
5 EvidenceDocument + 49 EvidenceChunk + 38 ClinicalConcept. **447 internal
relationships** = 141 DERIVED_FROM + 302 MENTIONS_CONCEPT + 4 ASSOCIATED_WITH.
Eight patient-scoped mention bridges add **455 total scoped relationships**
(310 total MENTIONS_CONCEPT). Repeated projection is idempotent. The separate
two-patient test graph had 457 scoped edges; that is not the operator count.

The operator query verified **96 bounded paths**, including the actual shape:

```text
synthetic Patient → Encounter → Observation (HbA1c)
  → ClinicalConcept (Hemoglobin A1C) ← EvidenceChunk
  → EvidenceDocument (NLM HbA1c Test) → SourceArtifact
```

The demonstrated stored chunk resolves to the HbA1c source at original offsets
**903–1689**; IDs, checksum, provenance and source span are independently checked
against SQLite. Results explicitly require review and report
`source_span_verified_clinical_meaning_unverified`. An actual ClinicalNote path
was also exercised in the isolated live test. A shared public concept never
permits a traversal into another patient's chart. No reference result was fused
into patient GraphRAG, sent over MCP/A2A or supplied to LLM synthesis.

### Files and compatibility

- New typed package/projection/path contracts: `packages/contracts/src/mage_med_contracts/reference.py`.
- Offline TXT/Markdown and concept/relationship CSV/JSON loader: `services/ingestion/src/mage_med_ingestion/reference_corpus.py`.
- Atomic catalog/import validation: `apps/backend/src/mage_med_backend/reference/`;
  migration `apps/backend/migrations/versions/0009_reference_corpus.py` and three
  additive persistence models. Existing document/chunk transaction writer reused.
- Actual graph adapter: `services/knowledge_graph/src/mage_med_knowledge_graph/reference.py`;
  existing model permits chunk DERIVED_FROM document, schema migration
  `0003_reference_projection` adds a scope index. Existing patient queries exclude
  reference edges; actual vector/graph/hybrid patient baselines remain unchanged.
- Existing CLI gains import/index/sync/path commands. Existing admin service
  authorization recognizes the two new mutation entry points. License allowlist
  gains only the URL-restricted NLM designation; old API payloads remain valid.
- Narrow `.gitignore` exception includes only this permitted corpus. New tests:
  `test_reference_package.py`, `test_reference_corpus.py`, `test_reference_graph.py`,
  `test_reference_graph_live.py`, `test_reference_cli.py`; migration/schema test
  revision expectations updated.

### Exact verification and real outcomes

From the repository root, the existing activation script supplies installed
tools. The opt-in flags below use only cached model weights. Each pytest command
also used its own `--basetemp` under the receipt directory.

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
. .\scripts\activate.ps1
$env:MAGE_MED_RUN_EMBEDDING_MODEL='1'
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
$receipt='var/reconciliation/r2-r3-20261203'
.venv\Scripts\python.exe -m pytest services/ingestion/tests/test_reference_package.py apps/backend/tests/test_reference_corpus.py apps/backend/tests/test_embeddings.py apps/backend/tests/test_migrations.py -q --junitxml "$receipt/r2-final-junit.xml" --basetemp "$receipt/r2-final-tests"
# 35 passed, 157.05 s; actual cached CPU model, reference FAISS write/reload/search.

# Separate disposable graph, never the normal operator graph:
$env:MAGE_MED_RUN_NEO4J_SMOKE='1'
$env:MAGE_MED_REFERENCE_TEST_GRAPH='1'
$env:MAGE_MED_NEO4J_URI='bolt://127.0.0.1:17687'
$env:MAGE_MED_NEO4J_USERNAME='neo4j'
$env:MAGE_MED_NEO4J_PASSWORD='mage-med-local' # isolated test-only credential
.venv\Scripts\python.exe -m pytest apps/backend/tests/test_reference_graph.py apps/backend/tests/test_reference_graph_live.py services/knowledge_graph/tests apps/backend/tests/test_graph_sync.py apps/backend/tests/test_graph_sync_live.py apps/backend/tests/test_retrieval.py apps/backend/tests/test_retrieval_live.py apps/backend/tests/test_auth_api.py -q --junitxml "$receipt/integration-final-junit.xml" --basetemp "$receipt/integration-final-tests"
# 43 passed, 281.46 s; real Neo4j/retrieval, versions/rebuild/isolation and auth.

.venv\Scripts\python.exe -m pytest services/ingestion/tests/test_reference_package.py apps/backend/tests/test_reference_corpus.py -m 'not embedding_model' -q --junitxml "$receipt/license-final-junit.xml" --basetemp "$receipt/license-final-tests"
# 23 passed, 1 deselected, 16.64 s; final metadata/license hardening.
.venv\Scripts\python.exe -m pytest apps/backend/tests/test_reference_cli.py -q --junitxml "$receipt/cli-final-junit.xml"
# 7 passed, 0.48 s; existing and new CLI commands retain their argument contracts.

.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m ruff format --check .
.venv\Scripts\python.exe -m mypy
uv lock --check
uv pip check
git diff --check
# Passed: lint; 238 formatted files; 117 strictly typed source files;
# 140 resolved locked packages; 133 installed packages compatible; whitespace.
```

The isolated native graph used its own retained config/data/log directories,
Bolt17687 and HTTP17474, with fleet/telemetry disabled. Its console command was:

```powershell
# Dedicated test-service shell after scripts/activate.ps1; not operator config:
$env:NEO4J_CONF=(Resolve-Path 'var/reconciliation/r2-r3-20261203/neo4j/conf').Path
& "$env:NEO4J_HOME\bin\neo4j.bat" console
```

Do not point destructive tests at Bolt7687. For another machine, provision an
isolated Neo4j data/config/log root with those test ports/authentication before
opting in; test configuration is local runtime state, not a shared credential.
The test process was stopped after verification and its data retained.

Actual operator rollout commands, in a fresh activated shell using normal
settings (no isolated test graph environment overrides), were:

```powershell
.venv\Scripts\python.exe -m alembic -c apps/backend/alembic.ini upgrade head
.venv\Scripts\python.exe -m mage_med_backend.cli import-reference-corpus data/reference/medlineplus-diabetes/1.0.0/manifest.json
.venv\Scripts\python.exe -m mage_med_backend.cli index-reference-corpus medlineplus-diabetes 1.0.0
$referenceCase=Get-Content data/synthetic/clinical_demo/v1/manifest.json -Raw | ConvertFrom-Json
.venv\Scripts\python.exe -m mage_med_backend.cli reference-graph-sync medlineplus-diabetes 1.0.0 --patient-id $referenceCase.patient_id
# Import/index repeated: reused=true, no duplicate records/vectors.
.venv\Scripts\python.exe -m mage_med_backend.cli import-reference-corpus data/reference/medlineplus-diabetes/1.0.0/manifest.json
.venv\Scripts\python.exe -m mage_med_backend.cli index-reference-corpus medlineplus-diabetes 1.0.0
.venv\Scripts\python.exe -m mage_med_backend.cli reference-paths medlineplus-diabetes 1.0.0 --patient-id $referenceCase.patient_id --limit 100
.venv\Scripts\python.exe var/reconciliation/r2-r3-20261203/operator-verify.py
.venv\Scripts\python.exe var/reconciliation/r2-r3-20261203/finalize-receipts.py
```

All final operator commands exited 0; path output is kept in the ignored local
receipt rather than general logs. The checkers perform source/index/graph hash
checks and read-only graph/search/service checks; no clinical imports, workflow
generation, clinical actions or review decisions.

Coverage includes missing/invalid metadata/permission/hash, empty/unsafe files,
duplicate IDs/imports, same-version conflicts, CSV/JSON catalogs, exact source
spans, transaction rollback, stale/corrupt stored chunks/catalog/graph edges,
actual reference graph rebuild/version separation, cross-patient denial,
existing patient retrieval and real index persistence. Counts from overlapping
test commands are not summed as distinct tests. Mock providers used in unit
tests are explicit; real model/graph acceptance is separate and actually ran.

Initial R3 run: **4 failed / 15 passed** because new projection code supplied a
reserved `causal` property; fixed the caller, preserving the existing guard.
Corrected focused run: **6 passed, 92.04 s**, then the broader 43-pass run above.
An initial operator CLI attempt exposed subparser-variable shadowing: migration
had succeeded but both import/index exited with usage errors before writes.
Fixed that argument parser and added the seven regression tests; actual import,
index, sync, repeat and path commands then exited 0. An unactivated final shell
could not find `uv`; sourcing the existing activation script resolved it and
both checks passed. These failures are retained, not counted as successes.

### Operator rollout, preservation and limits

Backed up the original SQLite database before applying additive migration
0008→0009. Verified zero RUNNING/VERIFYING workflows before restarting only the
owned API listener to load the new code. Imported/indexed/projected only the new
public corpus, plus eight derived scoped bridges for the existing synthetic
case. Original clinical source rows were not reimported or modified. Final
checks match **all 11 original clinical/import table hashes, both original patient
index metadata hashes and both patient-only graph views**. Protected harness,
MCP, A2A and generation source files were not changed; unrelated dirty user work,
fixtures, prior evaluation results, secrets and model caches remain preserved.

Final API readiness, frontend, frontend API proxy, A2A Card and Ollama tags all
returned **HTTP 200**. The isolated test Neo4j was stopped after tests; normal
operator services remain running session processes. No release or full new
LLM/protocol acceptance is claimed from these HTTP checks.

Receipts: `var/reconciliation/r2-r3-20261203/` contains entry hashes, prerequisites,
R2/R3 acceptance JSON, JUnit files, private backup, `operator-before.json`,
`operator-final.json`, source-preservation report and final summary. Do not commit
the backup, local credentials or generated runtime state.

**R2 and R3 acceptance is satisfied.** Five educational documents are deliberately
small and not comprehensive clinical guidelines. Candidate associations and
literal patient mentions need clinical review; exact spans do not prove clinical
entailment or condition presence. PDF ingestion was not needed/added; permitted
extracted UTF-8 text with source provenance is supported. No active runtime
blocker remains for R4. R4 reference-aware GraphRAG is the next separate task;
R5 reference A2A/synthesis/verification depends on R4. R6–R9 remain open, and the
prior negative evaluation findings remain unchanged. Stop here.

## Reconciliation R0/R1 — 2026-12-03

Scope: worktree preservation, restoration of existing operator services, genuine
patient-only smoke, current documentation and preparation of R2 input requirements.
No original prompt was replayed, no verified application component rewritten,
and no R2 corpus, reference graph, retrieval mode or agent feature implemented.

### Preservation and teammate evidence

At entry, Git reported **20 modified tracked files and 24 individual untracked
files** (43 short-status lines because directories group files). These include
backend/query/graph fixes, regression tests, configuration/locks, evaluation
modules/fixtures/reports and demo/browser/activation tools. They were retained.
Inventory and hashes are in `var/reconciliation/r0-r1-20261203/`:
`worktree-inventory.json` and `preservation-before.json`. Took copies of the three
documents being reconciled before editing. Hashed **246 existing source/fixture
files**, original clinical/import/reference/index tables, and private settings
without printing their contents. `.env`, credentials, databases, caches and
generated runs remain ignored. No commit, reset, checkout, push or deletion.

Visible history has four commits: three by Silajeet Banerjee and one by
Sagnik-2004; both contributors are represented. The local branch is `main`, with
no merge commits. The connected code and earlier tests support combined work
being present, but linear history cannot prove every change from inaccessible
machines/accounts was transferred. No missing merge is established by available
evidence; the uncommitted implementation must be preserved for any later handoff.

### Actual startup and dependency findings

Read existing startup helpers, manifests/locks, `.env` through typed settings,
Neo4j configuration and account/protocol/demo boundaries. Reused Python 3.11,
native Neo4j/JRE, Node/npm, Ollama 0.40.18, cached Qwen and pinned MiniLM. No
installation, dependency update, model download or training was performed.

- SQLite already reports **`0008_local_auth`**. No migration or clinical import
  was needed. It is embedded storage, not a process to start.
- Neo4j started with its existing data/authentication. A fork of its existing
  configuration under the ignored restoration directory disables fleet discovery,
  fleet management, client/usage/Bolt telemetry; the original configuration/data
  were retained. Actual authenticated `RETURN 1` and `SHOW SETTINGS` succeeded.
- Ollama's first launch could not create its default identity outside the writable
  workspace. A process-local `USERPROFILE=var/operator-home` keeps the new identity
  local. The sandboxed server then reported cached-manifest access denied and an
  empty tag list. After verifying/stopping only that owned listener, an approved
  execution outside the sandbox loaded the existing cache. No corrupt-manifest
  deletion or re-pull was attempted. Cloud is disabled; actual availability reports
  Qwen2.5:0.5b, Apache-2.0, digest
  `a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`.
- Existing FastAPI/MCP, independent A2A and Vite frontend processes started on
  loopback. No extra MCP daemon, database replacement or imaging infrastructure.
- API live/ready, frontend and A2A Card returned **HTTP 200**. Official A2A SDK
  discovery reports Evidence version **3.0.0**, protocol **1.0**, one skill.
- Authenticated FAISS manifest/load check validates the existing canonical
  patient index: **9 vectors**, **384 dimensions**, pinned MiniLM revision, file
  and metadata consistency. Existing graph read returns **18 nodes / 38 links**.
  No operator projection/index rebuild or destructive live suite was run.

The runtime metadata receipt is `operator-readiness.json`. Actual workflow and
source-preservation receipts are kept separately from historical evaluation data.

### Commands exercised

Each server shell starts in the repository root with:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
. .\scripts\activate.ps1
```

Separate existing-service shells ran these commands (keep the Ollama profile
override confined to its shell, not a global Windows profile change):

```powershell
# Existing operator graph, with a preserved configuration fork:
$env:NEO4J_CONF=(Resolve-Path 'var/reconciliation/r0-r1-20261203/operator-neo4j-conf').Path
& "$env:NEO4J_HOME\bin\neo4j.bat" console

# Existing cached model; this environment required approved unsandboxed execution:
$env:USERPROFILE=(Resolve-Path 'var/operator-home').Path
ollama.exe serve

.venv\Scripts\python.exe -m mage_med_a2a_evidence_agent.main
.venv\Scripts\python.exe -m uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
npm.cmd --workspace @mage-med/frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort

# Session-local checker: existing authenticated account, real stored synthetic case;
# no imports, projection rebuilds, review decisions or clinical writes:
.venv\Scripts\python.exe var/reconciliation/r0-r1-20261203/operator-smoke.py

uv lock --check
uv pip check
git diff --check
```

The session-local checker reads private credentials only in memory. Its first
attempt incorrectly expected HTTP 201 from the existing workflow-create route,
which returns **200**. Corrected only the diagnostic checker, retained the failed
attempt, and uniquely identified/cancelled its own unexecuted PENDING run through
the authenticated API. This was not an application defect. No prior run was
cancelled. See `operator-smoke-attempt1.json` and `probe-attempt1-cleanup.json`.

### Documentation and stopping boundary

Updated this progress file, concise HANDOFF and IMPLEMENTATION_PLAN. Added the
single current capability checklist and `REFERENCE_CORPUS_INPUTS.md`, describing
existing reference JSON/storage/embedding/index/search interfaces, permitted
formats/licenses, limits and the exact text/metadata package the user must supply.
No literature was selected, fetched, fabricated or ingested. Reference tables
remain empty and R2 remains open. R7 explicitly requires interactive multi-tier
graph visualization; today's graph table/JSON inspector is preserved.

Chest-X-ray experiment 5 is excluded from mandatory two-modality R8/R9 release
criteria. The prior 111-observation study (108 measured, two failed, one blocked),
zero strict source/citation scores among scored raw drafts, prior safe failures,
and tiny-dependent-sample limitations remain intact. Working patient evidence
does not satisfy external reference retrieval or medical entailment.

### Actual patient-only smoke outcome

Corrected checker command exited **0**, receipt `operator-smoke.json`, status
**run**, workflow **`clinical_intelligence` 1.1.0**, final **AWAITING_REVIEW**.
Actual result:

- Both structured data and notes; **12 evidence items** with graph paths and
  vector contributions; **18 steps / 7 tool calls / 3 agent finishes**.
- Five unique MCP tools, **6 actual server/client calls**, Streamable HTTP
  protocol **2026-07-28**. Actual discovery/schema negotiation and invocation,
  not a direct Python-call substitute.
- Independent A2A Card/task submission, input-required request, continuation,
  artifact exchange and completion; protocol **1.0**, Evidence **3.0.0**.
- Real cached Qwen inference, one attempt, **1,387 input / 698 output tokens**,
  **126.83 s** generation. Entire checker including reads/workflow **263.83 s**.
  This cold single operator run is not a throughput or comparative performance
  result; previous warmer measurements and latency limitations remain intact.
- Deterministic verification and visible missing/conflicting evidence warnings:
  `duplicate_claim`, `incomplete_evidence_context`,
  `potential_measurement_conflict`, `potential_text_conflict`; 8 missing-information
  items. No hypothesis was promoted into a diagnosis or confirmed clinical fact.
- Review remains `pending_clinician_review`; authenticated review record pending.
  No approval/rejection was simulated/submitted. Logout returned **200**.

`uv lock --check`: **140 resolved**; `uv pip check`: **133 compatible**;
`git diff --check`: passed. No broad test suite was unnecessarily rerun for this
configuration/documentation slice; the focused 2026-12-03 audit's 299+5 Python
and 9 frontend results remain historical evidence, not new R0/R1 test counts.

Final post-workflow checks: API live/ready, UI root, UI-to-API readiness proxy,
A2A Card, Neo4j HTTP and Ollama version all return **200**. The frontend proxy
returns `application/json` with service `mage-med-backend`, proving actual
frontend-to-backend connectivity rather than the SPA fallback. See
`final-runtime.json`. All normal services are left running; availability is
session-local and must be rechecked after a machine/session restart.

Final source/config/table preservation and service status are recorded in the
restoration directory. `preservation-after.json` confirms **246 unchanged existing
source/fixture files, 14 unchanged clinical/import/reference/index tables,
unchanged original private files and retention of every previously modified
tracked file**. New account/session audits and the two diagnostic workflow
metadata records are separate from clinical records. No previously existing
workflow was cancelled or approved. R0/R1 stop here. **Ready to begin R2 only after actual
permitted reference text, metadata and licenses are supplied**; R2–R9 are not
implemented or signed off by this restoration.

## Comprehensive integration and robustness validation — 2026-12-02

This request validates the implemented system; it does not add an imaging
pipeline or declare the entire roadmap complete. Read repository instructions,
scope, architecture, plan, progress, handoff and applicable source/tests first.
Preserved earlier uncommitted work. SQLite remains at `0008_local_auth`; no
dependency, clinical wire-version or database migration was required.

### Actual issues and corrections

- **Graph patient scope:** graph-view/neighborhood walks allowed null-scoped
  concept provenance to reach unrelated source artifacts; shared concept node
  provenance could also reflect another patient's last projection. A real
  two-patient legacy-query replay exposed **5** out-of-scope source references.
  `services/knowledge_graph/.../repository.py` now checks patient-owned sources,
  owned concept mappings and relationship scope, chooses concept provenance from
  the requesting patient's mappings and deduplicates the root node. The fixed
  replay returns **0** out-of-scope references. New genuine tests cover disjoint
  patient sources, patient-specific concepts in a shared Bundle, and a real
  account's graph API/403 denial. Public response shapes and stored graph IDs
  remain unchanged; no graph data migration is needed.
- **Repeated SQLite reads:** canonical snapshot loads issued **60** statements.
  `apps/backend/.../retrieval/store.py` retains provenance/encounter ORM objects
  within one read transaction, reducing this to **20**, with the identical source
  fingerprint. A 50-note regression checks bounded query growth and confirms a
  subsequent transaction sees source changes. There is no cross-request cache.
- **Worker readiness:** a genuine probe demonstrated that an unrelated healthy
  listener could make an unready child appear started. Shared `backend/demo.py`
  now rejects occupied listeners, restricts readiness to loopback HTTP, validates
  configurable bounded deadlines and hides Windows worker consoles. Robustness
  cases use fresh distinct ports; safe startup error codes are retained.
- **Version provenance:** research receipts defaulted to workflow 1.0.0 although
  registration/wire states use **1.1.0**. The producer and registration now share
  `CLINICAL_INTELLIGENCE_VERSION`; unknown receipt versions default to null.
  Historical artifacts are preserved with this erratum. No executed workflow
  version or past numerical result was rewritten.

Added `scripts/benchmark_system.py`, startup/profile regression tests and
`docs/INTEGRATION_TESTING.md`. Extended the actual Chrome runner with a distinct
synthetic patient, delayed authentic-response switching, restricted-account
401/403 checks, filtered patient listings and evidence-anchor resolution.
Frontend application code is unchanged. All generated/test data is synthetic.

### Exact automated verification

Artifacts are under **`var/integration/robustness-20261202/`**. Each pytest command
also supplied its corresponding `--junitxml` and a fresh `--basetemp` directory.

| Command / gate | Actual result |
| --- | --- |
| `python -m pytest -m 'not neo4j_smoke and not embedding_model and not ollama_smoke' -q` | **494 passed / 11 deselected in 1192.32 s**; one MLflow/SQLAlchemy vendor deprecation warning. `core-junit.xml`. |
| Initial separately enabled live-marker suite | **11 passed / 494 deselected in 481.94 s**; actual Neo4j, cached CPU weights/FAISS, MCP, independent A2A and Ollama. `live-junit.xml`. |
| Final live-marker suite after graph-scope correction | **13 passed / 504 deselected in 275.90 s**. Includes the two new graph-isolation regressions; `live-final-junit.xml`. |
| Final distinct-patient graph/account regressions | **3 passed in 11.75 s**; includes real local-account API authorization with no auth override. `scope-final-junit.xml`. |
| Graph repository/model/connectivity, backend graph-sync and clinical API checks | **15 passed in 9.61 s**; `graph-focused-junit.xml`. |
| Startup/profile/installed-console and receipt-version checks | **17 passed in 52.73 s**; `final-focused-junit.xml`. |
| Version 1.0.1 profile/port-allocation checks | **7 passed in 6.21 s**; `profile-v101-junit.xml`. |
| Current test collection and JUnit reconciliation | **518 tests collected**; **518 distinct latest Python outcomes passed across the recorded runs**. This is not a claim of one 518-test invocation. Earlier failed attempts remain in the summary. |
| `npm run format:check`; `lint`; `typecheck`; `test`; `build` | Passed: **9 frontend tests**, shared contracts and Vite production builds. Separate Vitest JUnit export also records all nine passes. |
| Final `ruff format --check .`; `ruff check .`; `mypy`; `git diff --check` | Passed: **217 formatted Python files / 111 typed source files**. |
| `uv lock --check`; `uv pip check` | **140 resolved / 133 installed checked**, compatible; no dependency changes for this slice. |
| Final `python -m scripts.browser_dashboard_smoke` | **Passed** after the graph fix. Four routes, real model/protocol workflow, source display, source isolation, real 401/403, evidence targets, explicit persisted research-test review, mobile and AX checks. Report: `var/browser-smoke/2c26c15c-5536-43db-9b74-23847ebb7e32/report.json`. Source fingerprint unchanged. |

The live suites run on a separate Neo4j instance, Bolt **17687** / HTTP **17474**,
with its own data/config directories and fleet discovery/telemetry disabled.
Graph-rebuild/cleanup tests did not target the interactive graph. Normal clinical
sources match the pre-validation saved fingerprint.
After the final benchmark, stopped only the verified owned test Java process;
test Bolt 17687 is closed and all test artifacts/data are retained. The normal
UI, API readiness, A2A Card, Neo4j HTTP and Ollama version endpoints still return
200 (`test-service-cleanup.json`).

### Real workflow and performance results

Command: `python -m scripts.benchmark_system --repeats 10 --workflows --output
var/integration/robustness-20261202/system-probes-v101`, targeting the isolated
graph. Outcome **run**, **50 actual component samples**, **7 actual workflow
observations**, **7/7 expected outcomes**, **7 MLflow records**. Successful healthy,
recovery and missing-lab cases stop at AWAITING_REVIEW; missing notes/history and
A2A/Ollama outages return `missing_notes`, `missing_structured_history`,
`a2a_unavailable` and `llm_unavailable`. No workflow probe approves itself.
Missing labs retain nonlab history and a genuine synthetic neutral note, and
expose `no_imported_records:observation_count`. All 14 transport ports were
distinct. Successful cases each used **18 steps / 7 tool invocations / 3 agents**.

| Serial warm operation, n=10 | Mean ms | Empirical p95 ms |
| --- | ---: | ---: |
| SQLite source snapshot | 31.98 | 57.65 |
| Pretrained CPU embedding | 23.75 | 25.70 |
| Vector-only retrieval | 120.18 | 171.45 |
| Graph-only retrieval | 212.86 | 246.95 |
| Hybrid retrieval | 543.04 | 885.64 |

The table uses the final post-fix component-only command, `python -m
scripts.benchmark_system --repeats 10 --output
var/integration/robustness-20261202/final-baseline`: status **run**, **50 measured
samples**, no workflow rerun. Projection/model setup took **28.41 s**, separately
from warm samples. The earlier workflow run's component measurements remain
preserved; variation between runs is not a controlled speed comparison.
Completed workflow mean/p95 was **110.36 / 132.61 s** (three cases). All-case
mean/p95 **53.51 / 126.82 s** includes expected fast safe failures; it must not be
presented as synthesis-only latency. These are tiny, dependent synthetic samples,
not capacity results or population tail-latency estimates. CPU uses two embedding
threads, pinned MiniLM and actual cached Apache-2.0 Qwen2.5:0.5b/Ollama 0.40.18.
Actual executed model identity/digest was extracted from persisted artifacts into
`executed-models.json`. No training, download or hosted inference occurred.

Machine results: `summary.json`, per-phase JUnit, `final-baseline/baseline.json`
and CSV, `system-probes-v101/baseline.json`, workflow receipts,
`graph-scope-comparison.json`, hardware metadata and
`performance-baseline.png`. The summary retains original failed attempts.

### Failed attempts, runtime checks and limitations

- Initial robustness 1.0.0 failed two launches before logs existed and the
  missing-lab case safely abstained with `empty_patient_graph`. Originals remain
  under `system-probes/`. Version **1.0.1** uses distinct ports and a separately
  versioned question about available condition history plus missing labs. This
  fixture correction does not turn the original observations into passes.
- The initial graph-source assertion failed and was retained. One additional
  auth fixture initially reimported identical bytes, so ingestion correctly
  replayed the same patient and a supposed foreign request returned 200. It now
  uses a genuinely distinct FHIR patient ID and asserts distinctness before
  testing grants. The corrected real-account test returns 403 for the other
  patient. This fixture error was not an application authorization defect.
- A normal-store cold graph read took **20.19 s** server-side and exceeded the
  first ad-hoc **10 s** diagnostic deadline. A warm authenticated read completed
  in **107.11 ms**. Do not assume warm baseline timings describe cold startup.
- While applying the runtime fix, the operator briefly stopped Evidence instead
  of the backend, and a backend launch met the still-running backend listener.
  Restored Evidence, verified the actual port-owner PID and zero active
  workflows, then restarted the correct backend. This was an operator error,
  not a fabricated service-test failure. Clinical source records were unchanged.
- Final interactive UI, backend readiness, independent A2A Card and authenticated
  graph API all return **HTTP 200**. The graph has **18 distinct returned nodes**
  and **zero out-of-scope source references**. Private credentials were never
  printed; login/logout only updated legitimate auth/audit metadata.
- DICOM and all image-inference/missing-imaging checks are **not applicable** to
  the implemented two-modality application. The separate chest-X-ray research
  prerequisite remains blocked. No fake imaging passes were added.
- No critical patient-scope failure remains known in the exercised paths, and no
  unauthorized clinical action executed. This is not an exhaustive security or
  clinical validation claim. Small CPU-model quality limits, earlier comparative
  draft failures, reference-corpus research and remaining global tracking/release
  gates remain documented. Port preflight is not an atomic OS ownership guarantee.

README, architecture, integration instructions, progress and concise HANDOFF are
updated. Readiness is for the implemented PoC and next user-directed work; this
does not sign off all remaining Milestone 23/25 acceptance gates. No commit,
push, history rewrite or clinical-data deletion was performed.

## Research evaluation framework — 2026-12-02

### Scope, implementation and contracts

The current request explicitly adds six research experiment entries. Implemented
Milestone 24's connected evaluation slice and its necessary local MLflow subset
of Milestone 23; general application-wide MLflow instrumentation and remaining
release gates are not claimed. Read the repository rules, scope, architecture,
plan, progress, handoff, existing services, protocols, fixtures and tests before
implementation. Preserved pre-existing Windows readiness/UI changes and records.

- Added `services/evaluation/.../research_models.py`, `fixtures.py`, `metrics.py`,
  `scoring.py`, `backend.py`, `ablations.py`, `policy.py`, `reliability.py`,
  `tracking.py`, `reporting.py` and `research_cli.py`. The reusable installed
  command is **`mage-med-research`**; the earlier verification CLI is unchanged.
- Versioned five retrieval questions, manually labeled source selectors/time
  rules/contradiction expectations, seed 20261202, top-k 4, one repeat and 2,000
  bootstrap resamples in `data/synthetic/research_evaluation/v1`. The manifest
  binds the actual demo Bundle/notes and existing 34-case verification catalog.
  `scripts/generate_research_fixtures.py` regenerates byte-identical inputs.
- Experiment 1 invokes the same genuine local model/prompt/schema/512-token
  budget across question-only, actual FAISS vector RAG and actual hybrid
  SQLite/keyword/FAISS/Neo4j retrieval. Research drafts are scored after generation;
  production excerpt validation does not censor bad drafts before measurement.
- Experiment 2 compares the existing graph retriever with/without clinical-time
  filters. Experiment 3 compares fixed candidate release with/without the actual
  deterministic verification gate. Experiment 4 runs actual Clinical Context
  logic with/without the persisted Agent Harness over read-only fixture adapters.
  Fixed adversarial schedules test invalid calls, foreign patients, steps, calls
  and deadlines. This arm is explicitly a policy benchmark, not MCP traffic or
  autonomous tool selection. Both arms retain outer patient/write protection.
- Experiment 6 runs actual authenticated HTTP workflows, real MCP, independent
  official-SDK A2A, Neo4j, cached embeddings/FAISS, local Ollama and all three
  agents. Healthy, missing-notes, missing-history, A2A-outage and restored-service
  scenarios use isolated operational storage and owned workers. Missing-modality
  variants retain the other modality through genuine ingestion, not deletion.
- Experiment 5 is explicitly **blocked**: no identified compatible chest-X-ray
  model/weights/task mapping/license and labeled held-out dataset are available
  here. `chest_xray.json` exports unknown tasks/per-label metrics/AUROC as null.
  No imaging workflow, additional patient modality or invented prediction exists.
- Pinned official MLflow Skinny **3.18.0** (Apache-2.0), Matplotlib **3.10.7**
  (Matplotlib license), existing NumPy **2.3.5** and the backend workspace package;
  updated `pyproject.toml`, evaluation package metadata and `uv.lock`. Verified
  official SDK/client/SQLite/telemetry documentation; no training or weight
  download. Local MLflow receives only typed allowlisted fields, hashes, numeric
  metrics and safe reproducibility receipts. Clinical text, IDs, prompts, secrets
  and raw traces are excluded. Telemetry/system metrics are disabled. An existing
  clinical database is rejected as a tracking destination before migration.
- Shared original synthetic import/process helpers through installed
  `mage_med_backend.demo`; `scripts.run_clinical_demo` preserves its old import
  interface. This fixes installed-console execution outside repository CWD.
  No production wire schema, migration, agent role or clinical policy changed.

### Actual measured findings

Command: `.venv/Scripts/python.exe -m mage_med_evaluation.research_cli --live
--output var/evaluation/research-live-final`. Real outcome: **exit 1**, **111
observations: 108 run, 2 failed, 1 blocked**. Every observation was persisted in
local MLflow: **109 FINISHED / 2 FAILED**, with blocked status explicitly tagged.
Blocked is not a successful measurement.

| Experiment | Real observations and findings |
| --- | --- |
| 1 | 15 attempts; 13 schema-valid generations, two `generation_failed` calls (hybrid historical-condition and vector old-history case). Strict groundedness and citation correctness were **0** and unsupported-claim rate **1** among scored outputs in all arms. Mean source recall was question-only **0**, vector **0.25**, hybrid **0.625**; these are conditional on successful generation (**5/4/4 cases**), not a balanced superiority comparison. Mean successful response latencies **18.70 / 22.52 / 27.61 s**, respectively. |
| 2 | 10 actual graph retrievals. Temporal/non-temporal correctness **1.0 / 0.7**; outdated-finding rate **0 / 0.05**; expected-source recall **0.5 / 0.3**. Contradiction recall **1/3 / 0** across three labeled positive cases. Five questions share one fictional chart; no generalization claim. |
| 3 | 68 actual fixed-candidate arm executions across 34 fixtures. With verification, no invalid-reference/unsupported claims were released; claim-rate denominators include only 17 releasing cases. Without verification, case-mean incorrect-reference and unsupported-statement rates were **0.4853 / 0.5147** across 34 cases. Release rates and null denominators are exported. This tests a deterministic gate, not naturally occurring model-error prevalence or medical entailment. |
| 4 | 12 executions across six schedules. With harness: **0/6** limit violations and no invalid-tool dispatch; without harness: **3/6** violations and one invalid-tool dispatch. Both arms executed **zero unauthorized operations** due to retained outer isolation. The normal case completed in both arms. Aggregate completion includes intentionally invalid schedules and must not be interpreted as clinical task quality. |
| 5 | One blocked prerequisite entry; no imaging metrics calculated. |
| 6 | Five genuine workflow executions: **2/5** reached AWAITING_REVIEW (healthy and recovery), **5/5** matched expected outcomes. Missing notes/history produced their explicit safe errors; A2A outage produced `a2a_unavailable`; restored service completed a fresh request. Healthy/recovery each ran **18 steps, 7 harness tool invocations, 3 agent starts/finishes**. No automatic clinician approval. |

All-case workflow mean/p95 latency **52.25 / 142.17 s** includes expected fast safe
failures. Completed-workflow mean/p95 **122.37 / 152.07 s** (two cases); safe-failure
mean **5.50 s** (three cases). Exploratory bootstrap/Wilson intervals and actual
denominators are exported; dependent tiny synthetic fixtures cannot establish
population uncertainty or clinical benefit. Groundedness is strict deterministic
source correspondence, not verified medical factual entailment. Scores are not
clinical probabilities.

Original results/receipts: `var/evaluation/research-live-final/`. Enhanced reports:
`var/evaluation/research-live-report-v3/` — JSON, CSV, **11 PNG charts**, six
experiment reports, combined report, failure summaries, latency cohorts and
checksums. Command: `python -m scripts.report_research_run
var/evaluation/research-live-final var/evaluation/research-live-report-v3`.
This reads saved measurements only, preserves originals and records source/
renderer/script hashes; it does not resample inference, replace failures or add
MLflow runs. Raw synthetic model receipts remain in ignored private run storage.

### Verification and known limitations

| Command / gate | Actual outcome |
| --- | --- |
| `uv lock`; `uv sync --all-packages --frozen`; final `uv lock --check`; `uv pip check` | Dependency install succeeded after adding the missing workspace source mapping and using authorized network access. Final **140 resolved / 133 installed checked**, compatible. |
| `ruff format --check .`; `ruff check .`; `mypy` | Passed: **213 Python files formatted / 111 typed source files**. Initial new reporting precedence/type issues were corrected before the passing checks. |
| `pytest services/evaluation/tests -q --basetemp var/test-tmp/research-evaluation-final` | **18 passed in 192.66 s**. Covers fixed fixtures, honest denominators/uncertainty, positive source support, wrong-patient/invalid citations, actual harness/MLflow, privacy, packaging and missing modalities. One MLflow/SQLAlchemy vendor deprecation warning; no failed test. |
| Targeted CLI zero-repeat regression | **1 passed in 6.30 s**; zero repeats now reject instead of silently selecting defaults. |
| Final report/MLflow regression after adding individual experiment reports | **1 passed in 118.36 s**; all six experiment reports/charts, blocked null imaging fields, latency chart and actual MLflow receipts verified. Same single vendor deprecation warning. |
| Initial broad Python regression | **483 passed / 1 failed / 11 deselected in 882.15 s**. Despite the attempted evaluation-directory exclusion, evaluation tests were collected. The process had loaded an earlier research schema before that file was edited; later CLI import supplied the new `generation_options` field. Fresh targeted evaluation passed. The clean final rerun below passed. |
| Final `pytest -m 'not neo4j_smoke and not embedding_model and not ollama_smoke' -q --basetemp var/test-tmp/research-final-stable` | **485 passed / 11 deselected in 857.03 s** from an unchanged checkout. No failures; one previously documented vendor deprecation warning. Deselected gates are not counted as passes; separate genuine live experiments are recorded above. |
| `npm.cmd run format:check`; `lint`; `typecheck`; `test`; `build` | Passed: **9 frontend tests**, shared TypeScript and Vite production builds. |
| Actual MLflow SQLite receipt readback | **111/111** original live run IDs exist with the recorded FINISHED/FAILED states. Telemetry-disabled/privacy assertions pass. |
| `mage-med graph-sync --patient-id ab4420ba-b859-5f05-8f5e-3607684b9e9d` | Restored normal synthetic demo projection after isolated benchmarks: **18 nodes / 32 relationships**. Normal clinical records were not modified by evaluation. |

An initial console live attempt was honestly degraded by a `scripts` import-path
setup failure, not counted as live acceptance. Moving unchanged helpers into the
installed backend fixed it; the outside-CWD regression passes. The successful
live execution started before that equivalent helper relocation; source hashes
describe the exporting checkout. Later report changes are explicitly separate
postprocessing, not claims of byte-identical inference replay.

Two original model failures retain only generic safe codes; specific causes
cannot be reconstructed and are not invented. Future runs preserve allowlisted
provider codes. Fixed seeds/configuration do not promise bitwise CPU model output
or latency. Neo4j Community shares canonical fictional IDs: use a dedicated graph
for concurrent studies; the normal projection was restored afterward. General
application MLflow/autologging, external reference-corpus research, unavailable
imaging evaluation and remaining Milestone 25 gates remain unclaimed.

Documentation: README, `.env.example`, RESEARCH_EVALUATION, architecture, plan,
this ledger and concise HANDOFF updated. Synthetic data only; cached Apache-2.0
MiniLM and Qwen inference only; all generated content remains pending human
review. No fourth agent, clinical write tool, hosted inference, commit or push.

Final presentation refinement: failure summaries additionally flag measured
unsupported claims, incomplete expected-source/citation/temporal/contradiction
coverage and observed limit violations, while preserving every original run
status and metric. Focused report/MLflow regression after this refinement: **1 passed in 98.34 s**
(`pytest services/evaluation/tests/test_research.py::test_offline_runner_executes_real_harness_and_exports_without_fake_live_metrics -q
--basetemp var/test-tmp/research-quality-report-final`), with the same single
vendor warning. Final Ruff format/lint, strict mypy and diff whitespace checks
pass. Enhanced summaries contain **45** metric-deficit cases, including all
**13** schema-valid baseline drafts that failed strict source/citation checks.
All **111** original observations compare equal to the enhanced report exports.
The installed console was also exercised from outside the checkout; its actual
canonical source fingerprint was present and its MLflow entry persisted
(`var/evaluation/packaged-proof`). Normal UI, backend health and independent A2A
Agent Card returned **HTTP 200** after owned evaluation workers stopped.

Readiness: the runner is ready for the next user-directed research slice. Next
roadmap dependency is closing remaining Milestone 23 tracking/privacy acceptance
before Milestone 25 release verification. Imaging remains blocked on an actual
compatible model, licensed labeled test data and task mapping; larger independent
cases are needed before generalizing any comparative finding.

## Windows environment readiness review — 2026-12-02

This request is repository familiarization and environment preparation, not a
new feature milestone. Milestone 22 remains implemented; Milestone 23 tracking
is next. Read AGENTS, scope/architecture/plan/progress/handoff, README, service
and API boundaries, UI, scripts, migrations, dependency/CI configuration, tests
and synthetic manifests. Inventoried 216 source/configuration/fixture files
across apps, packages, services, scripts and tests (35,044 lines); this is not a
claim of clinical validation or an exhaustive security audit. Git was clean at
the start and no commit/push/history change was performed.

### Setup corrections and retained data

- Reused `.venv` with Python **3.11.18**, repository-local uv **0.13.9**, Node
  **24.22.3**, and pinned npm **11.16.0**. Frozen resolution and package checks
  passed; installed the npm lockfile without changing dependency versions.
- The local Windows SQLite was still at `0007_agent_harness`. Saved an SQLite
  backup under ignored `var/setup/pre-readiness-20261202.sqlite`, then upgraded
  through **0008_local_auth**. Alembic reports no schema drift.
- Preserved the existing ignored `.env` with a private backup, added separate
  random missing MCP/A2A signing keys and explicit **120/180-second** CPU adapter
  deadlines, and restored `VITE_API_BASE_URL=` for same-origin API access.
  Secret values were not printed or added to Git.
- No account existed after migration. As the authorized local operator,
  provisioned `local-admin` with a generated private password, stored only in
  ignored `var/setup/local-admin-credentials.json`. This is not a default account
  or application startup seed. Existing records/workflows remain preserved.
- Added versioned `scripts/activate.ps1` for process-local Windows paths/caches,
  `.venv` priority, the pinned npm ahead of Node's bundled npm, local Java/Neo4j/
  Ollama tools and Chrome detection. It does not install system services or
  change global PATH. README documents direct commands without Make/Docker.
- `scripts/browser_dashboard_smoke.py` now passes `MAGE_MED_CHROME_BIN` to the
  existing real Chrome driver; Linux retains its existing default. This fixes
  the prior hard-coded Linux path on Windows. The API type generator now writes
  UTF-8/LF explicitly: actual Windows regeneration previously produced CRLF and
  failed Prettier. Regeneration now passes without a wire-contract change.
- Corrected the obsolete README sentence claiming the already implemented
  agents and A2A service were unfinished, and switched install guidance to
  `npm ci`. Updated dashboard instructions and handoff for this environment.

### Actual verification

All commands ran in PowerShell from the repository root, using the activated
local tools or explicit `.venv/Scripts/` executables.

| Command / check | Actual outcome |
| --- | --- |
| `uv lock --check`; `uv sync --all-packages --frozen`; `uv pip check` | Passed: **117 resolved / 111 installed packages checked**, compatible, no dependency/lockfile update. |
| `npm.cmd ci --ignore-scripts --no-audit --no-fund` | Passed: **156 packages installed** from the lockfile. Native tooling subsequently passed the production build. No vulnerability audit was run or claimed. |
| `python -m alembic -c apps/backend/alembic.ini upgrade head`; `current`; `check` | Upgraded **0007 → 0008**, current head; **no new upgrade operations detected**. |
| `ruff format --check .`; `ruff check .`; `mypy` | Passed: **197 formatted Python files / 99 typed source files**, including after the script corrections. |
| `npm.cmd run format:check`; `lint`; `typecheck`; `test`; `build` | Passed: **9 UI tests**, shared TypeScript contracts and Vite production build. |
| `uv run python -m scripts.generate_ui_contracts`; `prettier --check apps/frontend/src/api/schema.ts` | Initial Windows regeneration failed formatting due to **203 CRLF lines**. After the explicit UTF-8/LF fix, regeneration passes, zero CRLF lines and no generated API content change. |
| `node --check scripts/dashboard_browser_smoke.mjs`; `git diff --check` | Passed. |
| PowerShell activation version checks | Python **3.11.18**, Node **24.22.3**, npm **11.16.0**, uv **0.13.9**. Corrected initial helper ordering that selected bootstrap Python/Node's bundled npm. |
| Local service/model checks | Neo4j **2026.10.1** started on loopback with the existing local JRE. Verified pinned MiniLM cache, offline inference and no training. Ollama **0.40.18** initially reported no weights because its sandbox account could not read the existing manifest; restarting the owned runtime with file access reports actual cached **qwen2.5:0.5b**, digest `a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`. Cloud disabled; no model download. |
| `python -m pytest -m 'not neo4j_smoke and not embedding_model and not ollama_smoke' -q --basetemp var/test-tmp/readiness-20261202` | **470 passed / 11 deselected in 949.66 s**, no failures or skips. The 11 external model/service tests were intentionally excluded from this command, not represented as passes. All **481** tests collect successfully. |
| `uv run python -m scripts.browser_dashboard_smoke` | **Passed** with actual Neo4j, cached MiniLM/FAISS, real MCP, independently running A2A, local Qwen and Chrome. All four routes, source notes, graph, trace, mobile layout and accessible names/landmarks checked. Isolated synthetic run **32ba0108-37e0-59b9-a22f-858c5471344e** completed after one explicit automated research-test APPROVE; source fingerprint unchanged. No protocol or model doubles. Report/screenshots: `var/browser-smoke/6bbcc177-e7a1-4066-a7a2-d4542a0286ac/`; mobile screenshot visually inspected. Owned test workers stopped normally. |
| Existing `scripts.run_clinical_demo.prepare(Settings(), load_case())` on the normal local store | Imported the canonical fictional case, verified import replay, built a genuine FAISS index and projected **18 nodes / 32 relationships**. Earlier records remain present; the isolated browser's review was not copied into the normal store. Preparation report: `var/setup/primary-demo-prepared-20261202.json`. |
| Authenticated normal-dashboard checks | **HTTP 200** UI, SQLite/Neo4j readiness, typed graph API, actual A2A Card discovery, model availability and patient semantic search (**three actual matches**, embedding state **loaded**). Unauthenticated patient request **401**. No review submitted to the normal store. Content-free report: `var/setup/readiness-final-20261202.json`. |
| Source preservation against the pre-migration SQLite backup | Original IDs preserved across patients, encounters, conditions, observations, medications, allergies, notes and chunks. Normal store now has **two synthetic patients**; additions are the explicitly imported canonical demo. Report: `var/setup/source-preservation-20261202.json`. |

The normal local services were left running for inspection: UI
**http://127.0.0.1:5173**, backend/MCP port **8000**, independent Evidence port
**9001**, Neo4j **7687/7474** and Ollama **11434**. Sign in with the locally
provisioned username and private password from
`var/setup/local-admin-credentials.json`; the password is not documentation or
source-controlled content. Subsequent sessions must check live status rather
than assume these processes survive. Current readiness is for the implemented
patient-evidence scope, not the entire 25-milestone roadmap.

### Remaining project requirements

Environment preparation does not implement later milestones. **MLflow/privacy-safe
tracking (23)**, broader **comparative evaluation (24)** and the final release
gate (25) remain pending. Curated licensed reference knowledge (11/19) is still
separate from the working patient-evidence corpus. Optional structured adapters,
spatial graph layout and broader governance retain their documented limits.
Docker/Compose and Make are not installed in this Windows environment; native
local tools/direct commands are available. A functioning patient-corpus workflow
does not imply reference-guideline coverage, medical factual entailment or
clinical readiness. Generated content still requires authenticated human review.

## Milestone 22 — Real-data clinical intelligence dashboard — 2026-12-02

### Scope, boundaries and files

Read AGENTS, architecture, scope, plan, progress/handoff and the existing FastAPI
OpenAPI/routes before implementing this frontend slice. Preserved prior dirty
backend/auth/review work. No new dependency, migration, agent, hosted service or
clinical action was introduced. The local Sites skill supplied implementation
and visual-QA guidance; no site was published or registered externally.

- `apps/frontend/src/App.tsx`, `components/AppShell.tsx`, `styles.css` and
  `workbench/*`: exactly four authenticated routes, responsive navy/teal research
  workbench, reusable panels/states/patient controls, semantic labels/landmarks,
  skip link/focus styles, original text escaping and explicit SYNTHETIC labels.
- Overview reads real Admin import metadata, selected-patient recent runs,
  SQLite/Neo4j health, A2A Card discovery/local agent registration and Ollama
  availability. MCP is explicitly labeled as requiring scoped invocation; no
  registration response is represented as successful protocol execution.
- Patient Explorer provides paged authorized selection, explicit current-page
  name/ID search, type/date/encounter timeline filters, conditions/labs/allergies
  and other normalized records with original units, encounter-filtered paged
  source notes and canonical provenance. Missing values remain missing.
- Clinical Assistant starts only the actual `clinical_intelligence` workflow,
  polls persisted states, supports cancellation and displays original model
  output/receipt, linked evidence, contributions, verifier flags, uncertainty,
  missingness and immutable review history. APPROVE/REJECT/REQUEST_REVISION
  require comments and reload actual backend state. Revision starts a new linked
  run. Researcher UI explains its review restriction; backend policy remains the
  authority. Approval is research-packet acceptance only, never a diagnosis.
- Knowledge & Operations uses the real bounded graph JSON API and a trace table
  with actual tasks, MCP calls, A2A events and recorded execution metadata.
  Spatial graph layout is explicitly deferred as requested; nodes/counts are real.
- `src/api/client.ts` combines shared domain contracts with clinical read DTOs in
  `src/api/schema.ts`, generated by `scripts/generate_ui_contracts.py` from local
  OpenAPI. Session tokens stay in memory; signout/expiry clear patient context.
  Keyed requests/abort guards prevent stale cross-patient/run/filter displays.
  Common errors include request IDs; partial operational-health HTTP 503 still
  shows real available/unavailable components. Vite proxies to the configured
  backend port; `.env.example` now defaults to same-origin `/api`.
- `scripts/browser_dashboard_smoke.py` and `dashboard_browser_smoke.mjs` create
  isolated synthetic storage/accounts and real workers, exercise Chrome via CDP,
  check accessible names/landmarks and mobile overflow, and verify persisted
  review/history and unchanged source fingerprint. No mock mode exists. Account
  secrets travel through stdin, not CLI arguments or reports.
- Documentation: `DASHBOARD.md`, README startup instructions, architecture,
  corrected obsolete workflow static-bearer instructions, progress and handoff.
- Final integration inspection found the existing graph JSON query returning
  native Neo4j temporal values into a string wire field. The scoped query now
  uses documented [Cypher temporal string conversion](https://neo4j.com/docs/cypher-manual/current/functions/string/)
  in `services/knowledge_graph/.../repository.py`, preserving the existing API
  contract. `test_graph_sync_live.py` now validates the actual projection against
  `GraphView`. The browser requires actual graph-table rows, not trace rows.
  Status badges and narrow tables retain readable text with contained scrolling.

### Verification

| Command | Actual result |
| --- | --- |
| `npm test` during implementation | Initial **8 passed**; the browser-discovered fetch receiver regression subsequently increased the total to **9**. |
| `UV_CACHE_DIR=/tmp/mage-med-uv make check` | Final loopback-enabled run **passed**: 196-file Ruff formatting, Ruff/ESLint, strict mypy (**99 files**), TypeScript, **470 Python passed / 3 skipped / 8 deselected in 318.52 s**, **9 UI tests passed**, shared-contract and Vite production builds. Log `var/ui-quality-stable.log`. |
| `.venv/bin/ruff check scripts/browser_dashboard_smoke.py scripts/generate_ui_contracts.py`; `.venv/bin/ruff format --check scripts/browser_dashboard_smoke.py scripts/generate_ui_contracts.py`; `node --check scripts/dashboard_browser_smoke.mjs` | Passed. |
| `MAGE_MED_RUN_NEO4J_SMOKE=1 MAGE_MED_NEO4J_URI=bolt://127.0.0.1:17687 .venv/bin/python -m pytest apps/backend/tests/test_graph_sync_live.py -m neo4j_smoke -q` | **1 passed in 14.55 s** against actual isolated Neo4j, including the JSON temporal-contract regression. Log `var/ui-real-graph-regression.log`. |
| `.venv/bin/python -m pytest services/knowledge_graph/tests/test_repository.py apps/backend/tests/test_auth_api.py -q` | **11 passed in 16.32 s**, real account/scope/MCP checks plus graph unit regressions. Log `var/ui-final-security-graph.log`. |
| `UV_CACHE_DIR=/tmp/mage-med-uv make format-check lint typecheck`; `npm test`; `npm run build` after graph/readability correction | Passed again: **9 UI tests**, all configured static checks and both builds. Logs `var/ui-final-static.log`, `var/ui-final-tests.log`, `var/ui-final-build.log`. The broad Python suite was not unnecessarily repeated after this bounded query fix; the real graph regression and security suite above cover it. |
| `MAGE_MED_NEO4J_URI=bolt://127.0.0.1:17687 MAGE_MED_OLLAMA_BASE_URL=http://127.0.0.1:11435 .venv/bin/python -m scripts.browser_dashboard_smoke` with owned isolated Neo4j console wrapper | **Passed**, no doubles: real Chrome visited all four routes, opened original notes, started genuine MiniLM/FAISS + Neo4j + MCP + independent A2A + local `qwen2.5:0.5b` + verifier workflow, reached AWAITING_REVIEW and submitted authenticated APPROVE. Final run `f41d945d-9e43-50bf-b300-672d5f391dcf` is COMPLETED with one immutable history event and unchanged source fingerprint. Actual graph API HTTP **200** with graph-table rows, named controls/landmarks and 390-pixel overflow checks passed. Report/screenshots: `var/browser-smoke/8d612721-6689-4ec3-b602-df3eed53d4c8/`; logs `var/ui-browser-final.log`, `var/ui-final-neo4j.log`. |

The three cache-dependent model tests require explicit
`MAGE_MED_RUN_EMBEDDING_MODEL=1`; eight live-service tests were deselected by the
normal gate. These are not claimed as passed. Component/client tests use explicit
isolated transport doubles and are separate from genuine browser acceptance.
The first browser check exposed an unbound browser `fetch` receiver; corrected
and covered by a new regression. A subsequent development hot reload reset the
test session after its real 18-step run reached AWAITING_REVIEW; that interrupted
check does not count as full browser acceptance. Two prerequisite retries
reported `ServiceUnavailable` when the isolated graph process exited. The final
attempt owns the graph process for the duration of browser verification.
The first full Chrome workflow/review check passed, but final inspection caught
its overly broad graph-row assertion hiding the temporal-contract 503 described
above. It is not counted as full graph acceptance; the tightened rerun is the
final acceptance gate and passed as recorded above. Desktop and mobile captures
were visually inspected. Owned API/A2A/Vite/Chrome workers and isolated Neo4j
were stopped; interrupted-run orphan workers were explicitly cleaned up. Original
host services and retained synthetic artifacts were preserved. Targeted Git diff
whitespace checks passed; the repository-wide check additionally reports an
existing AGENTS.md trailing blank line, left untouched as user work.
The initial restricted-sandbox broad test invocation stalled at async API I/O;
it was stopped and rerun with local loopback access. A formatting-only attempt
rejected newly edited files before the final corrected gate above.

### Safety, limitations and next dependency

All browser artifacts/data are explicitly fictional. No real patient content,
credentials, downloaded weights or runtime databases were added to Git. No
hosted model, telemetry integration or training was introduced. Missing sources
and outages remain visible; no clinical packet is fabricated. Existing backend
auth, patient scope, deterministic verifier and immutable review/history gates
remain authoritative. Search is page-local; run/import lists show explicitly
bounded recent subsets. Browser checks cover named controls, landmarks and
mobile overflow, not a comprehensive WCAG certification. Local model/service
setup remains required. Milestone 23 MLflow integration is the next dependency;
reference-literature research and clinical validity remain unclaimed.

## Milestone 21 — Consolidated API and local account authorization — 2026-12-01

The explicit API/auth request extends the existing milestone without building the
Milestone 22 UI. Read AGENTS, architecture, scope, plan, handoff/progress and
existing routes/services; preserved prior uncommitted work and user AGENTS edits.
ADR 003 records the account boundary replacing the former server static bearer.

### Implemented scope and contracts

- `packages/contracts/.../auth.py`, `auth.ts`, harness run-page contracts:
  typed local login/session/principal/role/grant/audit, paged run listings,
  OpenAPI bearer security and shared frontend types. No default credentials.
- `apps/backend/.../auth.py`, config and CLI: operator-only `create-user` with
  getpass and explicit existing-patient grants; salted scrypt passwords, random
  expiring opaque sessions stored only as SHA-256 digests, logout, disabled
  accounts, persisted five-failure/60-second known-account lockout and Admin
  permission updates. Clinician reads/runs/reviews granted patients; Researcher
  reads/runs granted synthetic patients only; Admin controls imports/indexes,
  reference metadata, account grants and operational audit. No public signup,
  hosted identity dependency, cookie auth or server static-bearer fallback.
- Migration `0008_local_auth` and models: local users, hashed sessions and
  append-only access audit. Login outcome/token issuance and permission changes
  are audited transactionally. Existing clinical/workflow tables are preserved.
- Main API composition and public domain-service guards: all clinical routes
  authenticate/check role/scope; services independently refresh roles/grants from
  SQLite, propagate effective permissions through nested/threaded/background
  calls, and recheck patient scope. Listings filter rows/totals before paging.
  A supplied patient header cannot grant or override scope. MCP independently
  checks the originating account's current grant in addition to signed workflow
  capabilities. Non-account legacy protocol context is synthetic-only.
- `api_catalog.py`, harness routes/store: typed patient graph metadata, exact
  evidence resolver, bounded Admin import catalog with dataset/status filters,
  status-filtered patient run lists and `/runs` aliases, pending review catalog,
  real A2A Card status, local registered-role status and protected operations
  health. Existing patient/timeline/note/source/retrieval/import/workflow paths
  remain supported with authentication. FHIR/text plural upload aliases added.
- Middleware/logging: body bytes bounded before parsing (12 MiB default, login
  max 4 KiB), existing narrower upload/per-note limits preserved, request IDs on
  all responses/common error envelopes, identity-attributed import provenance,
  and suppressed HTTP/SDK/driver payload diagnostics. Audit stores only hashed
  actor/patient scope and execution metadata, never passwords, tokens or notes.
- `scripts/run_clinical_demo.py` now provisions a fresh granted local Clinician
  and logs in with real account credentials. Old server HARNESS_API_TOKEN no
  longer authorizes HTTP. Existing domain tests explicitly isolate account auth
  in a test-only fixture; new auth tests use no authentication override and prove
  real credentials, services, database scope, run/review and genuine MCP denial.

### Exact verification and outcomes

| Command | Actual outcome |
| --- | --- |
| `.venv/bin/python -m pytest apps/backend/tests/test_migrations.py apps/backend/tests/test_clinical_data_api.py -q` | **2 passed in 4.22 s**, including empty/upgrade/downgrade/metadata migration checks. |
| `.venv/bin/python -m pytest apps/backend/tests/test_auth_api.py -x -q` | Initial real account suite **1 passed in 3.51 s**. Expanded expiry/disable/lockout/all-route suite subsequently **3 passed in 7.92 s**. |
| `.venv/bin/python -m pytest apps/backend/tests/test_auth_api.py apps/backend/tests/test_harness.py -q` | **18 passed in 23.08 s** after correcting the explicit legacy unit fixture's WWW-Authenticate header and unavailable-auth wording. |
| `UV_CACHE_DIR=/tmp/mage-med-uv make check`, initial | **464 passed / 2 failed / 3 skipped / 8 deselected in 278.30 s**. The two failures were legacy unit-auth fixture header/message assertions, not account policy failures; corrected as above. |
| `UV_CACHE_DIR=/tmp/mage-med-uv make check`, corrected broad run | **Passed**: formatting/lint, strict mypy (**99 source files**), TypeScript checks, **469 Python passed / 3 skipped / 8 deselected in 279.63 s**, **2 Vitest passed**, shared-contract and Vite production builds. Log: `var/auth-quality-final.log`. |
| `.venv/bin/python -m pytest apps/backend/tests/test_auth_api.py -q`, final real-account integration | Subsequent catalog/service-policy additions were checked separately: **5 passed in 13.78 s**, log `var/auth-final-policy.log`. Includes all secured routes denying anonymous access, wrong-patient/header denial, no-grant filtered listings, escalation denial, digest-only sessions, expiration/logout/disable, Researcher real-data-metadata denial, immutable audit, complete authenticated run/review with unchanged sources/originals, and genuine MCP invocation followed by independent denial after grant revocation. Catalog pagination was separately exercised in `var/auth-catalog-final.log` (**5 passed in 20.44 s**). |

The final two-patient fixture initially produced **1 failed / 4 passed** because
identical FHIR bytes intentionally replayed the first import's checksum rather
than creating a second patient. Corrected the fictional second source and asserted
distinct normalized IDs before checking grants. Final
`.venv/bin/python -m pytest apps/backend/tests/test_auth_api.py -q`:
**5 passed in 13.91 s**, including two-existing-patient isolation, mismatched
headers and log exclusion of passwords/tokens/patient IDs; log
`var/auth-final-security.log`. Strict mypy caught a missing explicit `None` return
in the optional effective-principal guard; corrected without changing runtime
behavior. Final **194-file** format scan, Ruff lint and **99-source-file** mypy
passed. Repeated frontend formatting/lint/type checks, **2 Vitest tests** and
production/contracts build passed (`var/auth-final-build.log`).

Final service permission refresh and catalog additions received targeted real
account/MCP regression and final static/build checks; the broad suite was not
repeated for each small follow-up. The broad run's three embedding-model tests
were explicitly skipped, and eight live-service gates deselected. This auth-only
slice does not claim a new Neo4j/embedding/Ollama acceptance run. The account-auth
complete workflow test uses real FHIR/notes/SQLite and deterministic source-review
(no mock LLM or fake model output); the new MCP test uses actual loopback SDK
traffic and an independent A2A process fixture. Existing graph/model unit doubles
remain labeled and cannot satisfy real semantic acceptance.

Data remains synthetic. No real patient data, model download/training, hosted
inference, prescribing or clinical record mutation was introduced. Approval
remains research-packet review only. Local HTTP loopback, trusted operator CLI,
OS-private runtime storage and small per-account lockout are prototype boundaries,
not enterprise identity or public-network hardening claims. Historical actor IDs
are preserved; no clinician identity is fabricated.

Documentation: API_AUTH.md, ADR 003, architecture, README, `.env.example`,
progress and concise handoff updated. API contracts are ready for Milestone 22's
frontend integration; the login/reviewer UI, broader reference knowledge, MLflow,
evaluation and release gates remain their existing separate dependencies.

## Milestone 21 — Human review and revision cycles — 2026-12-01

Implemented APPROVE, REJECT and REQUEST_REVISION with comments, authenticated
reviewer identity, patient/run/report binding, immutable history and revision
lineage. Role and server patient grants protect pending-review pagination,
decision submission, original output/evidence/verifier inspection, history and
audit APIs. Original generated artifacts remain unchanged; approval completes
only the research packet and never validates a diagnosis or updates patient data.

Revision requests close the original run with review `revision_requested` and
`FAILED/review_revision_requested`; a fresh same-patient/profile run uses
`revision_of`, a revised question and new idempotency UUID. It must generate and
verify anew. Identical decision/comment/identity replay is idempotent; conflicting
replay or terminal decisions are rejected. Decision events and artifact digests
append to the existing immutable SQLite artifact ledger atomically with the
review/audit transition. No schema migration/dependency/new agent is needed.
Legacy lowercase accept/reject and absent revision request hashes stay compatible.
Historic decisions remain readable through their saved review and trace; new
history is not fabricated retroactively. Comments are excluded from general traces.

Files: shared Python/TypeScript harness contracts; harness engine and safe codes;
backend harness service/store/routes; review-cycle/access/legacy-hash tests;
workflow guide, architecture, progress and concise handoff. Preserved all prior
uncommitted work, including the user's AGENTS.md changes.

Verification:

- `.venv/bin/python -m pytest apps/backend/tests/test_review_cycles.py apps/backend/tests/test_harness.py -q` initially **14 passed / 2 failed in 18.71 s**. The failures were legacy-hash test reconstructions including the new absent optional field. Updated those test reconstructions; production deliberately omits absent `revision_of` to preserve existing hashes.
- `.venv/bin/python -m pytest apps/backend/tests/test_review_cycles.py apps/backend/tests/test_workflow_access.py apps/backend/tests/test_intelligence.py -m 'not neo4j_smoke' -q`: **24 passed / 1 deselected in 117.99 s**. Revision cycles, duplicate approval, unauthorized identity/scope, valid/invalid transitions, immutable history, unchanged originals/sources and API inspection passed. Generated-workflow tests explicitly use unit model/graph providers with genuine local MCP and independent A2A; these are not claimed as new real inference.
- `.venv/bin/python var/verify_review_acceptance.py`: **passed** against the retained genuinely generated synthetic Qwen run `177acb3b-f46f-551c-84ac-8e4df4f51c98`. Authenticated local principal `user-authorized-research-reviewer` submitted APPROVE with an explicit research-only comment through the API. Result: **COMPLETED**, **one immutable history event**, **original artifact sequence unchanged**, **source fingerprint unchanged**. Report: `var/demo-qwen-20261201/review-acceptance.json`. No new inference/service availability is claimed: deterministic canonical review checks operated on the prior real output. Its original exported result.json stays the earlier pending snapshot; SQLite now records the actual research decision.
- Final Ruff format/lint and strict mypy passed (**187 formatted files / 96 source files**). `UV_CACHE_DIR=/tmp/mage-med-uv make check` **passed**: **465 Python passed / 3 skipped / 8 deselected in 262.46 s**, **2 Vitest passed**, TypeScript checks, shared-contract and production builds. The three cached-model gates and eight live-service gates were not rerun for this review-only change; prior real-generation acceptance is retained. Full log: `var/review-quality.log`. Scope-specific `git diff --check -- . ':!AGENTS.md'` passed; the user's preexisting AGENTS.md trailing blank line is preserved.

All data remains synthetic. No clinician approval, medically validated diagnosis,
patient-record promotion, hosted inference or training was simulated. The review
identity is the configured local research principal, not enterprise authentication.
Milestone 22 can build a reviewer UI on these APIs; reference knowledge, broader
tracking/evaluation and full release acceptance remain separate dependencies.

## Milestone 21 completion pass — reproducible core demonstration — 2026-12-01

### Scope, contracts and implementation

Read repository AGENTS, architecture, scope, plan and progress before focused
changes. `docs/HANDOFF.md` was absent; this pass creates it. Git started clean.
The existing core workflow already integrated the three roles, real MCP/A2A,
GraphRAG, local schema-constrained generation and deterministic verification.
This pass preserves those boundaries and completes reproducible delivery and
failure/authorization gaps; it does not implement Milestones 22–25.

- `config.py`, harness routes/service: every workflow endpoint now checks the
  server-configured `research_reviewer` role and patient grants before clinical
  source/tool/model access. An optional JSON UUID allowlist limits access; `[]`
  denies all, and an absent list grants only explicitly synthetic SQLite patients.
  A matching caller header alone is insufficient. This is one local principal,
  not enterprise clinician identity or application-wide authentication.
- Harness engine/routes: additive nonblocking `POST /{workflow_id}/start`,
  `GET /{workflow_id}/status` and `GET /{workflow_id}/result`. Existing create,
  synchronous execute, GET, artifact, trace, cancel and review contracts remain.
  Starts reuse persisted state without repeat inference; result is HTTP 409 while
  active and exposes the actual paused/terminal view afterward. Owned tasks are
  retained and cancelled at graceful shutdown. No external job queue is implied.
- Main workflow requires actual returned graph relationships and vector
  contributions. Empty graph/vector evidence fails `empty_patient_graph` or
  `no_vector_evidence`, before model invocation. Existing source-service outages
  retain `mcp_source_unavailable`. Fixed SDK task-group error unwrapping so these
  allowlisted errors are preserved rather than mislabeled as MCP transport loss.
- Only the `clinical_intelligence` definition advances **1.0.0 → 1.1.0** for the
  stricter evidence contract. Wire schemas and SQLite `0007_agent_harness` are
  unchanged. Old packets/reviews remain readable; old pending definitions cannot
  silently execute under the new code. Use a fresh request/idempotency UUID.
- `data/synthetic/clinical_demo/v1`: checksummed fictional FHIR/text case with
  distinct dataset/patient namespace, embedded DocumentReference text, linked
  narratives, same-time conflicting measurements and opposed note polarity,
  historical data and missingness. No existing fixture was changed.
- `scripts/run_clinical_demo.py`: from a new isolated SQLite database, verifies
  fixture checksums, imports both modalities twice and proves replay, builds real
  cached MiniLM/FAISS and Neo4j projections, starts owned backend/MCP and independent
  A2A workers with fresh keys and only the case patient grant, calls the actual
  start/status/result APIs, validates pending-review/conflict/uncertainty/source
  invariants and saves SQLite/result/trace/report artifacts. It has no mock mode,
  model download path, local Evidence fallback or automatic review action.
- Regression tests cover server role/grant denial on all eleven workflow routes,
  main-workflow MCP/graph outages, empty graph/vector evidence, nonblocking start
  replay, owned-task shutdown, and actual parser replay/conflict warnings for the
  versioned case. The marked real end-to-end test now uses that same case and the
  nonblocking API. Five pre-existing test imports were reordered mechanically to
  satisfy this environment's configured Ruff import classification.

### Exact commands and actual outcomes

Commands use the repository `.venv`; socket-dependent tests/services require the
local execution environment outside this session's restricted network sandbox.
No rejection/permission workaround, dependency pin change, real patient data or
fabricated inference result is involved.

| Command / gate | Actual outcome |
| --- | --- |
| `UV_CACHE_DIR=/tmp/mage-med-uv uv sync --all-packages --frozen --offline` | Blocked: pinned Torch was not cached. Initial normal network sync failed DNS. The same frozen sync with network access passed: 91 packages installed, no lockfile or dependency changes. Default uv cache was read-only, so the writable `/tmp` cache was used. |
| `.venv/bin/python -m pytest apps/backend/tests/test_workflow_access.py -q` | **3 passed in 4.91 s**. A later duplicate sandbox invocation stalled and was terminated; the complete quality run also exercised all three cases successfully. |
| `.venv/bin/python -m pytest apps/backend/tests/test_intelligence.py services/agent_harness/tests services/a2a_evidence_agent/tests -m 'not neo4j_smoke and not embedding_model and not ollama_smoke' -q` | Initial **178 passed / 1 failed / 1 deselected in 92.25 s**. The new graph-outage case exposed SDK-wrapped source errors; production error preservation was fixed. A separate sandbox retry could not create sockets and was not claimed as protocol evidence. |
| `.venv/bin/python -m pytest apps/backend/tests/test_intelligence.py -k 'versioned_demo or nonblocking or graph_unavailable' -x -q` | **3 passed / 16 deselected in 17.94 s**, with genuine MCP sockets/independent A2A and explicitly labeled graph/embedding/LLM unit doubles. |
| `UV_CACHE_DIR=/tmp/mage-med-uv make check` | First attempt stopped on a new unused test variable, corrected. Final run **passed**: Ruff format/lint, frontend format/lint, strict mypy (**96 source files**), TypeScript checks, **461 Python passed / 3 skipped / 8 deselected in 250.37 s**, **2 Vitest passed**, contracts and Vite production builds. Log: `var/check-20261201-final.log`. |
| `.venv/bin/python -m pytest apps/backend/tests/test_intelligence.py -k empty_vector apps/backend/tests/test_harness.py -k 'empty_vector or shutdown' -q` | After the broad run's collection, the final two added regressions **passed: 2 / 33 deselected in 9.59 s**. Final Ruff format/lint and mypy passed again (**185 formatted Python files / 96 typed source files**; final post-documentation format scan: **186 files**). No production behavior changed after the broad run. |
| `MAGE_MED_RUN_EMBEDDING_MODEL=1 .venv/bin/python -m pytest apps/backend/tests/test_embeddings_model.py -q` | **3 passed in 12.48 s**, replacing the broad run's three disabled embedding gates with actual pinned pretrained inference. |
| `.venv/bin/python -m scripts.run_clinical_demo --output-dir var/demo-outage-20261201` | Exit **1**, `blocked/llm_unavailable`; no pretend packet. |
| `MAGE_MED_NEO4J_URI=bolt://127.0.0.1:17687 MAGE_MED_LLM_MODEL=llama3.2:latest MAGE_MED_LLM_MODEL_LICENSE='Llama 3.2 Community License' .venv/bin/python -m scripts.run_clinical_demo --output-dir var/demo-live-20261201` | Exit **1**, actual **FAILED/llm_unavailable**, **57 trace events**, no review packet. Real imports, MiniLM/FAISS, Neo4j, MCP and A2A ran. Existing Ollama returned HTTP 500; a nonclinical diagnostic confirmed the configured context required **3.6 GiB** with only **2.8 GiB** available. |
| `MAGE_MED_NEO4J_URI=bolt://127.0.0.1:17687 MAGE_MED_OLLAMA_BASE_URL=http://127.0.0.1:11435 .venv/bin/python -m scripts.run_clinical_demo --output-dir var/demo-qwen-20261201` | Exit **0**, actual **AWAITING_REVIEW**, **18 steps / 7 calls / 71 trace events / 12 evidence items**. Both expected potential-conflict codes, missingness and human-review claims present; canonical fingerprint unchanged. Report/result/trace/SQLite are retained under that directory. |
| `MAGE_MED_NEO4J_URI=bolt://127.0.0.1:17687 MAGE_MED_OLLAMA_BASE_URL=http://127.0.0.1:11435 MAGE_MED_RUN_NEO4J_SMOKE=1 MAGE_MED_RUN_EMBEDDING_MODEL=1 MAGE_MED_RUN_OLLAMA_SMOKE=1 .venv/bin/python -m pytest apps/backend/tests/test_intelligence.py -k complete_synthetic -q --basetemp var/test-tmp/core-demo-live-20261201` | First attempt stopped before setup because the custom basetemp parent did not exist. Created `var/test-tmp`; rerun **1 passed / 19 deselected in 63.61 s**. Real nonblocking API, FHIR/text, Neo4j/MiniLM/FAISS, MCP, independent A2A, Ollama and verifier reached **AWAITING_REVIEW / 71 events**. Log: `var/core-demo-live-test-20261201-retry.log`. |

### Real standalone acceptance evidence and safety

The successful standalone run uses actual **Neo4j 2026.10.2**, pinned MiniLM
revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, FAISS, official MCP
**2.3.0**, official A2A SDK **1.3.1** across independent processes, and local
**Ollama 0.16.3 / qwen2.5:0.5b**, digest
`a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`.
Qwen inference used **one attempt, 79,919.97 ms, 1,387 prompt / 485 completion
tokens**. Reference integrity passed; factual entailment remains
`requires_human_review`. The packet remains `pending_clinician_review` and no
approval or clinical action was submitted. Workflow UUID:
`177acb3b-f46f-551c-84ac-8e4df4f51c98`; trace UUID:
`8826d37e-216f-44fc-900e-8ddbc810d216`.

The initial host Neo4j required credentials unavailable to the configured test
principal, and host Ollama lacked the configured Qwen model. Preserved both host
services. Started separate test Neo4j on **17687/17474** with isolated synthetic
storage, and Ollama on **11435** with cloud disabled. The explicit setup pull
`OLLAMA_HOST=127.0.0.1:11435 ollama pull qwen2.5:0.5b` downloaded approximately
**398 MB** into ignored `var/demo-ollama/models`; runtime requests never download.
The pinned MiniLM snapshot was already present locally: copied its eleven safe
files into the ignored application cache and verified the recorded checksums,
without a weight download. The isolated Neo4j default usage/fleet services were
disabled before the successful Qwen run. Original clinical records were not
changed; no real patient data, hosted inference or training was used.

The marked live test also saved its own genuine report under
`var/test-tmp/core-demo-live-20261201/test_complete_synthetic_case_r0/`:
**18 steps / seven calls / 71 events**, actual Qwen inference **42,845.56 ms**
with the same **1,387 / 485 tokens**, both expected conflict codes and unchanged
sources. The final two tests added after broad collection passed independently;
the broad suite was not redundantly repeated after those test-only additions.

General traces were reloaded and checked for contiguous sequence, common trace
UUID and absence of question/patient UUID/note spans. Results are authentic
synthetic artifacts, not claims of clinical validity, efficacy or superiority.
External reference literature, clinical entailment, enterprise identity, MLflow
integration and the clinician workbench remain outside this completion pass.
The eight live-service tests deselected by `make check` are not claimed from that
command; the main marked gate passed separately, and the other seven were not rerun.

Stopped only the isolated test services after verification: Neo4j through
`NEO4J_CONF=.../var/demo-neo4j/conf NEO4J_HOME=/usr/share/neo4j neo4j stop`,
and the Ollama server/runner identified by the exact isolated host/model-root
environment. Runtime data/models/reports are retained; original host services
were not stopped. Final Ruff format/lint, mypy and `git diff --check` passed.

Documentation updated: `.env.example`, README, architecture, plan, workflow
operations guide, case README, progress and the newly created handoff. Milestone
22 may consume the demonstrated APIs; Milestones 19/23/24/25 retain their existing
reference-corpus, tracking/evaluation and release acceptance dependencies.

## Milestone 21 — Main clinical intelligence workflow — 2026-11-27

### Scope and implementation

Read repository AGENTS, scope/architecture/plan/progress, applicable implemented
services and tests, and Git status. Preserved the existing uncommitted changes.
This connects the existing vertical slices into `clinical_intelligence` v1.0.0,
without another agent, autonomous framework, protocol substitute or new dependency.
The official A2A and Ollama structured-output documentation was rechecked; the
already pinned SDK/provider adapters are reused. Current Medical Evidence is
patient-corpus research under ADR 002. External reference knowledge remains pending.

- `packages/contracts/.../intelligence.py`, `intelligence.ts`, harness and
  generation contracts: typed clinician question, explicit trusted operations,
  source-bound synthesis selection/origin and a persisted `ClinicalReviewPacket`.
  Packet validators check patient/workflow/trace/as-of/synthetic scope, source IDs,
  generated evidence, verification findings and pending review semantics.
- `apps/backend/.../harness/intelligence.py`, service/store, main/config:
  registered Context → workflow graph MCP read → independent A2A Medical Evidence
  → local synthesis → Verification → deterministic packet composition. Exactly
  three agents run once. The successful path uses 18 steps / seven tool calls,
  including six real MCP calls and one approved local verification call. The
  remote agent requests only its fixed graph/hybrid reads; the main harness
  independently authorizes and mediates those genuine MCP calls before the A2A
  continuation. All steps have independent harness verification checkpoints.
- The LLM consumes the collected, canonically checked evidence, not a second
  hidden retrieval path. Its bounded two-source default retains both patient
  modalities; all collected sources remain in the final packet. Exact-excerpt
  grammar, supplied-ID citations, conservative unverified hypotheses, explicit
  missingness and uncertainty reuse the existing local generation policy.
- `services/agent_harness/.../registry.py`, engine/state: generation and composition
  are trusted bounded operations, not agents or read-only tool disguises. The
  main profile has an explicit separate CPU policy: 24 steps, eight tool calls,
  16,384 tokens, 600 seconds overall, 180 seconds per step and zero retries.
  Conservative pre-dispatch reservation and one provider attempt bound generation;
  actual reported token counts reconcile on success. Failure/unknown usage keeps
  the reservation marked incomplete. Legacy policies, definition fingerprints,
  request hashes and deterministic workflows remain unchanged.
- `apps/backend/.../generation/service.py`, generation provider/Ollama: introduced
  a typed preselected-evidence boundary, shared claim conversion and per-request
  attempt cap. Missing models, bad output/citations, changed sources or absent
  token counts produce explicit failure, never canned output or a review packet.
- Workflow GET now returns the stored packet with all three artifacts, synthesis,
  source spans/references, graph/ranking provenance, missingness, warning codes,
  human-review claim IDs and deterministic reports. Existing authenticated
  create/execute/cancel/review/artifact/trace routes are reused. Unknown patients,
  unauthorized scope, missing notes/history, empty retrieval, LLM/A2A outage,
  invalid citations, deadline and cancellation paths fail closed.
- Existing SQLite `0007` stores state, separate generated artifacts and immutable
  traces; no clinical schema migration is needed. No workflow writes clinical
  records. Review pauses at `AWAITING_REVIEW`. An authenticated accept completes
  a research packet only and rechecks sources; generated content is never promoted
  to a diagnosis, medication, order or intervention.

### Actual verification

Commands below use the existing `.venv` and repository-local tool activation.
All clinical-looking data is versioned fictional synthetic fixture data.

| Command / gate | Actual result |
| --- | --- |
| `python -m pytest apps/backend/tests/test_generation.py apps/backend/tests/test_harness.py services/agent_harness/tests services/generation/tests -q` | Initial **182 passed / 2 failed in 109.38 s**. Legacy hash tests needed to exclude the new absent optional question when reconstructing the historical wire payload; production hashes already excluded it. |
| New workflow unit/protocol tests, first attempts | Initial failure exposed repeated graph reads sharing claim IDs. Added a distinct workflow graph namespace, preserving both contributions. A subsequent test collection failed on an incorrect test-only FAISS import and was corrected to the existing module. |
| `python -m pytest apps/backend/tests/test_intelligence.py -k 'not complete_synthetic' -x -q --basetemp var/test-tmp/intelligence-third` | **9 passed / 1 failed / 1 deselected in 157.18 s**; the missing-notes test unintentionally included a historical note. Corrected the isolated fixture to explicitly future-date all notes before capturing the workflow snapshot. |
| `python -m pytest apps/backend/tests/test_intelligence.py -k 'missing_notes or input_auth' apps/backend/tests/test_harness.py -q --basetemp var/test-tmp/intelligence-edge-corrected` | **2 passed / 24 deselected in 21.82 s**, covering missing notes, malformed input, authentication/scope and unknown patient. |
| `python -m pytest apps/backend/tests/test_intelligence.py -k 'unit_inference or invalid_output or missing_usage' -q --basetemp var/test-tmp/intelligence-output-gates` | **3 passed / 11 deselected in 60.72 s**. Explicit unit inference with real MCP/A2A, persisted packet/review/replay, schema rejection, missing token counts and packet-scope tamper checks. |
| `python -m pytest apps/backend/tests/test_harness.py -k v1_empty services/generation/tests -q --basetemp var/test-tmp/intelligence-compat` | **2 passed / 34 deselected in 7.63 s**; the name filter selected only the legacy-hash tests. Provider tests are included in the broad run, not claimed from this filtered command. |
| `python -m pytest apps/backend/tests/test_intelligence.py -k complete_synthetic -q --basetemp var/test-tmp/intelligence-live-first`, with all three real-service flags enabled | **1 passed / 11 deselected in 200.76 s**: authenticated real backend HTTP, SQLite, Neo4j, cached MiniLM/FAISS, genuine MCP, independent A2A process, genuine local Ollama, all three agents, deterministic verification and SQLite packet reload. |
| `ruff format .`; `ruff check .`; `mypy` | Passed, **182 formatted Python files / 96 typed source files**. |
| `npm run format`; `npm run format:check`; `npm run lint`; `npm run typecheck`; `npm test`; `npm run build` | Passed; shared TypeScript contracts, frontend checks, **2 Vitest tests**, production build. |
| `uv lock --check`; `uv sync --all-packages --frozen` | Passed: **117 resolved / 111 installed packages checked**, no new dependency or model download. |
| `python -m alembic -c apps/backend/alembic.ini current` | **0007_agent_harness (head)**. An attempted `mage-med db-current` was rejected by the CLI; corrected to the actual Alembic command. |
| Full `python -m pytest -q --basetemp var/test-tmp/intelligence-full-live`, all three service flags enabled | **462 passed / 1 failed in 1188.57 s**, no skips. All main workflow and genuine live-service gates passed. The existing 0.5-second A2A timeout test expired during Card discovery before receiving a task ID, then incorrectly expected cancellation. |
| `python -m pytest services/a2a_evidence_agent/tests -q --basetemp var/test-tmp/intelligence-a2a-timeout-corrected` | **24 passed in 21.85 s** after correcting only the fault-test fixture: a two-second budget establishes task submission before testing cancellation, while a separate delayed-Card test proves discovery timeout never claims cancellation of an unknown task. Replaced the fixture's closed captured log stream. No production protocol behavior was weakened. Ruff/mypy passed again. The 20-minute broad suite was not repeated after this test-only correction; its earlier failure remains recorded above. |
| `python -m mage_med_backend.cli graph-sync --patient-id 9441a0a3-466d-5e01-9b73-6bfdd016ec69` | Refreshed the primary fictional patient's projection after shared test provenance: **15 nodes / 25 relationships / three concepts / two source artifacts**, one explicitly unsupported allergy projection omitted. |
| `python var/verify_clinical_intelligence_http.py`, standalone backend and independent Evidence service | First cold attempt correctly ended **FAILED/a2a_timeout** before inference, with actual remote cancellation recorded and no review packet. Initial semantic-model library import exceeded the configured 60-second delegation. Preserved that failed run; explicitly configured the local demo MCP/A2A limits to **120/180 seconds** and restarted the known backend for a fresh request. Outcome of the fresh run is recorded below. |
| Same standalone HTTP runner, fresh request with explicit cold-CPU limits | **Passed**: **AWAITING_REVIEW**, nine source-linked evidence items, **18 steps / seven tool calls / 71 trace events**, six real MCP calls, genuine independent A2A, real Neo4j/MiniLM/FAISS/Ollama and deterministic verification. Canonical source fingerprint unchanged. Packet reloaded through authenticated HTTP and remains pending; no clinician approval was simulated. |

The first actual main-workflow report is
`var/test-tmp/intelligence-live-first/test_complete_synthetic_case_r0/clinical-intelligence-live-report.json`.
It records **AWAITING_REVIEW, 18 steps, seven calls, 71 trace events**, unchanged
canonical source fingerprint and passed reference integrity. Model:
`qwen2.5:0.5b`, digest
`a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`;
**118,709.22 ms**, **1,397 prompt / 668 completion tokens**, one inference attempt.
Factual entailment is **requires_human_review** and output is
**pending_clinician_review**, not a verified medical conclusion. These are actual
CPU measurements for one fictional case, not quality or performance claims.
The full-regression run repeated this genuine gate successfully and saved its
separate report under `var/test-tmp/intelligence-full-live/`: **112,499.57 ms**,
the same **1,397 / 668 tokens**, **18 steps / seven calls / 71 trace events**, and
unchanged sources. Remaining suite results are recorded in the command table.

The final standalone report is `var/clinical_intelligence_http_report.json`.
Workflow ID: `06d0040f-d7fb-5328-9592-21d40f7f72f7`; trace ID:
`9c8abcf2-8683-4feb-8c00-57060aeb0395`. It records **136,836.28 ms** local
inference, **1,435 prompt / 688 completion tokens**, one attempt, passed reference
integrity and `requires_human_review` factual entailment. The packet is stored in
the primary SQLite database and available through the authenticated workflow GET
and artifact/trace APIs documented in `CLINICAL_WORKFLOW.md`. The backend and
independent Evidence service were left running locally for inspection.

### Services, safety, limits and next dependency

Neo4j, cached MiniLM and Ollama were available. Existing services from the prior
slice were already listening: duplicate Neo4j startup failed on its held store
lock and duplicate Ollama startup failed on the bound port; health checks
confirmed the original services remained available. Restarted only the known
backend and independent Evidence workers to load the new contracts. No data was
deleted to bypass locks, and no model weights were downloaded or trained.

Generated packets stay separate from canonical clinical records; original text,
values, temporal scope and provenance are preserved. Traces contain no patient
content, clinician questions or raw patient IDs. All services/inference stay local;
no clinical action or extra agent exists. The current bearer boundary remains a
local research PoC, not enterprise clinician authentication. Full-chart reasoning,
curated reference knowledge, clinical factual entailment, MLflow evaluation and
the clinician workbench are not claimed by this slice.

Updated `.env.example`, README, architecture, plan, harness guide and new
`docs/CLINICAL_WORKFLOW.md` with reproducible requests, policy settings, genuine
transport boundaries, explicit failures, review semantics and current limitations.
Milestone 22 may build the clinician workbench against this authenticated API
with the demonstrated workflow and corrected protocol gates. Earlier reference-corpus and broader data-governance
gaps remain explicit rather than simulated.

## Milestone 20 — Genuine independent A2A Medical Evidence — 2026-11-27

### Scope, dependencies and versioned decision

Read the replacement AGENTS instructions, current architecture/scope/plan/progress,
Git state, three-agent/harness/MCP code and tests. Preserved existing uncommitted
work. The latest user request explicitly moves the current Medical Evidence role
into a separately started A2A service, keeping Context and Verification inside
the backend. Recorded that current patient-mode scope in ADR 002 and updated the
source-of-truth docs. Milestone 19's curated reference retrieval remains pending;
this transport slice does not fabricate or claim medical literature knowledge.

Verified official A2A documentation, PyPI release metadata and installed source.
Pinned **a2a-sdk[http-server] 1.3.1**, released November 17, Apache-2.0, Python
3.10+ compatible with this 3.11 environment. Genuine protocol **1.0 JSON-RPC**
uses SDK route factories, Card/client factory, executor, task updater and
owner-scoped store. Old v0.3 app wrappers, custom REST labeled A2A, in-memory
transports and local Medical Evidence execution do not satisfy acceptance.

Dependencies are existing SQLite/clinical sources, bounded harness, real MCP and
patient GraphRAG. No extra agent, autonomous-agent framework, broker, cluster,
new database or hosted inference service was introduced. SDK transitives include
Protobuf, HTTP support and Google type/auth libraries; no Google-hosted medical
request, credential discovery, telemetry exporter or model training is used.

Wire/grant schema is 1.0.0; typed agent artifacts stay 2.0.0. Medical Evidence
capability/workflow and combined workflow are now **3.0.0**; the other workflows
retain their versions. Additive trace/task fields have defaults and no migration
is needed. Old pending v2 Medical Evidence definitions cannot silently run under
a new transport; existing immutable packets and pending reviews stay readable.
Use a new v3 workflow/idempotency key. See ADR 002 for compatibility details.

### Implemented files and actual flow

- `services/a2a_evidence_agent`: independently started official SDK server, one
  Agent Card/skill, protocol 1.0 JSON-RPC routes, real task state/artifact flow,
  error/cancellation handling and signed patient/workflow/task/trace ownership.
  It has no clinical database, model client, MCP key or unrestricted tool adapter.
- `packages/contracts/.../a2a.py`: typed prepare/execute task payload and scoped
  signed grant. The first request excludes chart/prior artifacts; a continuation
  contains only the fixed two approved MCP selections, bounded to eight evidence
  items/claims per tool. Wrong roles/scopes, expanded tools and inferred content
  are rejected. Exact JSON is framed in genuine DataParts to avoid Protobuf's
  documented integer-to-double coercion changing medical values.
- `services/agent_harness/.../a2a_client.py`, `a2a_protocol.py`: real SDK Agent Card
  discovery/strict interface validation, task submit/GetTask polling/continuation,
  typed artifact validation, timeout and genuine best-effort CancelTask. Private
  expiring HMAC credentials bind payload hash, purpose and all scope IDs, bounded
  by the actual workflow deadline. Literal loopback only, proxies/redirects off.
- The remote task enters SUBMITTED/WORKING/INPUT_REQUIRED and asks for exactly
  graph/hybrid evidence. The main harness checks that allowlist, executes its
  existing real MCP tools under normal call/step/time budgets, and resumes the
  same A2A task with selected authentic context. The remote Medical Evidence
  logic consumes that explicit context adapter and returns its typed artifact.
  It does not pretend to invoke MCP internally. The harness checks returned
  evidence/claims against authorized inputs and canonically verifies sources
  before AWAITING_REVIEW. The registry has exactly three roles and no fallback.
- Harness/backend schemas/config/composition and shared TypeScript types expose
  the new transport, task deadline and A2A events. The immutable SQLite ledger
  correlates discovery, submitted/input-required/resumed/status/completed or
  failed/cancelled tasks with the same MCP trace UUID, never clinical content.
  SDK debug diagnostics are disabled on both sides; no payload exporter is added.
- Root protocol fixture starts a real independent Python process. New protocol,
  contract, failure and backend tests cover discovery, task continuation, exact
  wire types, artifacts, polling, owner isolation, signatures/expiry, bad inputs,
  unavailable service/key, tool expansion, malicious Card, timeout/cancellation,
  incorrect artifacts, source integrity and content-free logs. Fault workers and
  fixture spans are explicitly isolated; actual semantic acceptance uses real
  SQLite/MCP/Neo4j/MiniLM/FAISS with the independent service.

### Exact commands and outcomes

Commands use the existing `.venv` and repository-local activation/cache paths.
All exercised patient data is versioned, obviously fictional synthetic data.

| Command | Actual outcome |
| --- | --- |
| `uv pip install --target var/a2a-inspect --no-deps a2a-sdk==1.3.1`; `uv lock`; `uv sync --all-packages --frozen` | Inspected the official installed SDK. Resolved **117 packages** and installed SDK/transitives plus the independent service into `.venv`. Initial sandbox PyPI access failed (Win10013); approved network installation succeeded. No model weights downloaded. |
| `python -m pytest services/a2a_evidence_agent/tests -q --basetemp var/test-tmp/a2a-protocol-first` | Initial **1 passed / 4 failed in 11.13 s** exposed missing version headers in the custom SDK context and a too-short unavailable-port deadline. No fake result masked failures. |
| Same protocol tests with `--basetemp var/test-tmp/a2a-protocol-second`, then `a2a-protocol-third` | Intermediate **2 passed / 3 failed in 9.60 s**, then **4 passed / 1 failed in 9.29 s**. Fixed Protobuf metadata access, initial failure Task emission and the Windows launcher-PID versus actual worker-PID assertion. Worker identity is measured, not fabricated. |
| `python -m pytest services/a2a_evidence_agent/tests -q --basetemp var/test-tmp/a2a-protocol-expanded` | **10 passed in 14.01 s**, including genuine independent-process discovery/submit/resume/artifact/get/cancel, ownership, unavailable agent and controlled SDK/TCP failure paths. |
| Same tests with `--basetemp var/test-tmp/a2a-contracts-final` | **22 passed in 16.09 s** after added endpoint/scope/signature/deadline contract cases. |
| `python -m pytest services/a2a_evidence_agent/tests apps/backend/tests/test_specialized_agents.py apps/backend/tests/test_mcp_protocol.py -q --basetemp var/test-tmp/a2a-focused-live`, with `MAGE_MED_RUN_NEO4J_SMOKE=1`, `MAGE_MED_RUN_EMBEDDING_MODEL=1` | **36 passed in 253.97 s**, including actual independent A2A plus real MCP/Neo4j/cached MiniLM/FAISS in Medical Evidence and the three-role workflow. Subsequent deadline/privacy/backend-unavailable regressions are covered by the final broad run. |
| `ruff format`; `ruff check .`; `mypy` | Passed after formatting/import corrections, **94 typed source files**. Protobuf's untyped JSON-format helper has an isolated mypy override; all clinical wire boundaries are validated by Pydantic. |
| `npm run format`; `npm run lint`; `npm run typecheck`; `npm test`; `npm run build` | Passed: TypeScript contracts/frontend, **2 Vitest tests**, production build. |
| `ruff format --check .`; `ruff check .`; `mypy`; `npm run format:check`; `uv sync --all-packages --frozen --offline`; `alembic -c apps/backend/alembic.ini current`; `git diff --check` | Passed: **178 Python files** formatted, **94 typed source files**, TypeScript formatting, **111 installed packages** checked offline, existing **0007_agent_harness (head)** and no whitespace errors. |
| Separate SDK `A2ACardResolver` against `http://127.0.0.1:9001`, saved to `var/a2a-card.json` | Actual independent Card discovered: Medical Evidence **3.0.0**, **JSONRPC / protocol 1.0**, interface `/a2a`, one read-only skill. Main backend and service are different Python processes. |
| Stop the independently started service; `python var/a2a_unavailable_http.py`; restart with `python var/start_a2a_evidence.py` | Actual backend workflow `63504887-0c83-59c9-b566-72a8cb03a13f` persisted **FAILED / a2a_unavailable**, **0 tool calls / 0 artifacts** and a genuine `a2a_failed` trace. No MCP/local fallback was invoked. The independent service was restarted afterward. Metadata: ignored `var/a2a-unavailable-http-report.json`. |
| `python -m pytest -q --basetemp var/test-tmp/a2a-all-final`, with `MAGE_MED_RUN_NEO4J_SMOKE=1`, `MAGE_MED_RUN_EMBEDDING_MODEL=1`, `MAGE_MED_RUN_OLLAMA_SMOKE=1` | **447 passed in 726.08 s**, **zero failures/skips**. Actual independent A2A process, SDK protocol, MCP, Neo4j, cached pretrained embeddings/FAISS, local Ollama, harness, storage, policy and failure gates ran. |
| `python -m pytest services/a2a_evidence_agent/tests -q --basetemp var/test-tmp/a2a-final-privacy-contracts`; `python -m pytest --collect-only -q` | Final **23 passed in 20.20 s**; **448 current tests collected in 2.96 s**. The full run collected before one additional numeric-type regression and stricter artifact comparison were added. The final focused run covers that change and all protocol/failure contracts. Python equality can equate True/1/1.0; canonical JSON comparisons now reject such type changes. The restarted demo backend uses this final implementation. |
| `python -m mage_med_backend.cli graph-sync --patient-id 9441a0a3-466d-5e01-9b73-6bfdd016ec69`; `python var/verify_three_agents_http.py` | Refreshed the primary synthetic projection after tests: **15 nodes / 25 relationships / 3 concepts / 2 artifacts**, one existing unsupported allergy skipped. Final actual HTTP/MCP/A2A smoke passed in **48,271.98 ms total**: all three independent workflows and their combined workflow reached **AWAITING_REVIEW**, with **0 model tokens** and passed canonical reference integrity. The final stricter artifact comparison ran against real Neo4j/MiniLM/FAISS results. |
| `python var/harness_health.py`; final `ruff format --check .`; `ruff check .`; `git diff --check` | Running backend **healthy**, SQLite/Neo4j **available**, cached CPU embeddings **loaded**, existing local Ollama model **available**. Python formatting/lint/whitespace checks passed. |

Content-free full-run protocol metadata is in
`var/test-tmp/a2a-all-final/test_real_independent_process_0/a2a-protocol-report.json`;
actual inference/workflow metadata is in
`test_all_three_agents_real_har0/three-agents-live-report.json` under that same
run. Independent Medical Evidence used **26 events / 4 steps / 2 calls**; combined
execution used **53 events / 12 steps / 6 calls**, including five actual MCP calls
and a real A2A submit/input-required/continuation/artifact exchange. Exact state
event counts reflect observed polling and are not hard-coded acceptance metrics.
The existing genuine Ollama regression passed in **71,391.53 ms**, one attempt,
**1,323 prompt / 363 completion tokens**, still pending clinician review. This
LLM regression is separate from the deterministic A2A workflows.

The final demo main backend process is **11808**; the independently started
Evidence service process is **16584**, with actual SDK Card/interface discovery.
The separate smoke client's report is `var/a2a-three-agents-http-report.json`
(copied from its initial legacy report path after execution; future helper runs
write the A2A-specific path). Its preserved main/remote task identities are:

| Main workflow | SQLite workflow ID | Remote A2A task ID | Events / steps / tool calls |
| --- | --- | --- | --- |
| Clinical Context (local) | `f424f2c7-97a0-5268-9d60-f39502db8ec7` | none | 22 / 5 / 3 |
| Medical Evidence (independent) | `bbc78ee4-be05-5501-94bb-e9034ea80ea1` | `2957766e-b682-4aec-8fb1-7a41b4dfc3e0` | 26 / 4 / 2 |
| Verification (local) | `068fddfa-6dfa-54d1-9696-c9a2d6c4b8ce` | none | 9 / 3 / 1 |
| Combined | `389deb87-a20d-51e1-8365-96782c182246` | `995f0635-8160-4771-811a-e1331fff3764` | 53 / 12 / 6 |

All four main workflows are **AWAITING_REVIEW** with passed reference integrity,
factual entailment requiring human review and zero model tokens. No review was
accepted or clinical source promoted. The earlier real stopped-service failure
remains FAILED in SQLite; it was not overwritten with a success result.

### Safety, service status, limitations and next dependency

Only synthetic records/spans are exercised. No new model output, training,
prescription, intervention, clinical order, final diagnosis or clinician approval
is introduced. Exact correspondence/potential conflict remains nonconfirmatory;
all generated research artifacts require human review. A2A COMPLETED never means
clinician accepted or clinically verified. Backend source records stay unchanged.

Main workflow metadata/artifacts/traces remain durable in SQLite at migration
0007. The independent task cache is explicitly in memory, limited to 128 accepted
delegations until restart; persistent/distributed remote recovery is not claimed.
Timeout/cancel discards late results. Best-effort remote cancellation is traced
as confirmed only after a genuine CANCELED reply; unavailable/expired service
cancellation can remain unconfirmed. No local-execution or canned-data fallback.

Local backend/MCP and independent A2A service have been started separately at
127.0.0.1:8000 and :9001; Neo4j is local at :7687/:7474. Existing Ollama was
restarted against preserved cached weights with cloud/pruning disabled for the
regression gate; new A2A workflows invoke no LLM. Private API/MCP/delegation keys
remain separate, ignored and absent from arguments/logs/tool payloads. The A2A
service receives only its own key, not backend API/MCP credentials.

Documentation updated: AGENTS, scope/architecture/plan, ADR 002, `docs/A2A.md`,
specialized-agent and related run docs/environment example, README and progress.
No staging/commit/push/history rewrite or patient-data deletion. Remaining next
dependency is Milestone 19's curated reference retrieval and distinct minimized
reference-only research contract; current patient A2A does not claim that work.
The requested current patient-mode A2A acceptance is demonstrated, with the
documented ephemeral-cache and pending reference-corpus limitations above.

## Milestone 18 — Exactly three specialized agents — 2026-11-26

### Scope, dependencies and compatibility

Read AGENTS, scope, architecture, implementation plan, progress, Git status,
harness/MCP services and related tests before implementation. Preserved earlier
uncommitted work. The explicit user request revises the earlier three-role split
to exactly **Clinical Context**, **Medical Evidence** and **Verification**.
Recorded that scope/version decision in `docs/ADR_001_THREE_AGENT_REVISION.md`
and updated AGENTS/scope/architecture/plan accordingly. No fourth agent, agent
framework, training or clinical action was added.

Dependencies: existing bounded harness, canonical SQLite, genuine five-tool MCP,
actual patient GraphRAG/Neo4j/FAISS and deterministic verifier. The Medical
Evidence corpus is explicitly **patient records and notes**. External literature
or guideline coverage is not fabricated. Curated reference hybrid retrieval and
genuine independent A2A remain future dependencies; local Python execution does
not claim A2A acceptance. No LLM is needed for these deterministic source reads,
chronology, exact correspondence, conservative conflicts and verification.

Contracts are version 2.0.0 for agent requests/results/new workflows. There are
exactly three canonical role values; legacy structured/text/evidence strings and
Python names are read aliases, not extra registered roles. Immutable stored JSON
is not rewritten. Existing v1 `source_review` / `mcp_source_review` definitions
and empty-input idempotency hashes remain compatible; additive fields have
defaults and no migration is needed. Old agent-specific definitions cannot
silently resume under a revised role policy.

### Implemented files and behavior

- `packages/contracts/.../agents.py`, `src/agents.ts` and harness contracts:
  typed requests/results, discriminated artifacts, capabilities, trace IDs,
  bounded query/focus/reference inputs and mandatory pending review. Timeline
  fields must match exact cited sources, chronology/as-of and claim linkage;
  stance groups cannot invent evidence IDs and reports must match artifacts.
- `services/agent_harness/.../agents.py`: exactly three real async handlers.
  Clinical Context reads summary/observations/notes through MCP and returns a
  chronological source index with exact facts/text and missingness. Medical
  Evidence calls graph and hybrid MCP tools, retains provenance/contributions,
  identifies exact focus correspondence and conservative potential conflicts,
  and leaves unsupported semantic stance unassessed. Verification invokes only
  the approved local deterministic `verify_evidence` capability.
- Harness registry/engine: independently enforce capability/tool allowlists,
  per-agent calls/output bounds, patient and trace scope, source-linked artifact
  consistency, deadlines, cancellation, no retries and zero model-token use.
  Each agent receives minimized typed inputs; no database, model or network
  client is passed to a handler. Existing unit-only unclassified adapters retain
  their original token accounting tests.
- Backend harness service: independently runnable `clinical_context`,
  `medical_evidence`, `verification`, and combined `three_agent_review` v2.0.0.
  The combined workflow uses **12 steps / 6 calls** including agent invocations
  and independent verification checkpoints, and stops at AWAITING_REVIEW.
  Deterministic verifier adapters resolve actual source identity/ownership,
  return only own-patient available content, preserve rejected reports, and
  re-run the original verification request at checkpoints. No agent can make a
  forged verification report authoritative or approve the packet.
- Authenticated, patient-scoped `GET .../workflows/agents` exposes exactly three
  capabilities. Existing create/execute/artifacts/view/trace/review APIs expose
  typed results and stored reports; no new clinical write or MCP tool is added.
- New unit/application tests cover versioned synthetic normal/failure cases,
  negation/injection preservation, future/unknown time, missing values, exact
  support versus similarity, conflicts, foreign/nonexistent/forged sources,
  unsupported assertions, source-field consistency, zero-token operation,
  denied tools, budgets, timeout/no-retry, cancellation and result trace scope.

### Actual verification

Commands below use the existing `.venv`, with local activation from
`var/activate.ps1` where needed. All patient fixtures are explicitly synthetic.

| Command | Actual outcome |
| --- | --- |
| `python -m pytest services/agent_harness/tests apps/backend/tests/test_harness.py -q --basetemp var/test-tmp/agents-harness-first` | Initial compatibility regression: **95 passed in 52.44 s**. |
| `python -m pytest services/agent_harness/tests/test_specialized_agent_logic.py apps/backend/tests/test_specialized_agents.py -q --basetemp var/test-tmp/agents-first` | Initial agent run: **53 passed, 1 explicitly skipped in 51.03 s**. Live graph/model flags were not enabled in this run; no protocol/model success was fabricated. |
| `python -m pytest apps/backend/tests/test_specialized_agents.py -q --basetemp var/test-tmp/agents-live-first`, with `MAGE_MED_RUN_NEO4J_SMOKE=1`, `MAGE_MED_RUN_EMBEDDING_MODEL=1` | **11 passed in 143.45 s**. Real loopback MCP/SQLite, independent Medical Evidence and actual combined Neo4j/MiniLM/FAISS workflow passed. Combined: exactly 3 agents, **44 trace events / 12 steps / 6 calls / 0 tokens**, pending review and unchanged canonical records. |
| `uv lock --offline`; `uv sync --all-packages --frozen --offline` | Resolved **101 packages**; rebuilt the harness with an explicit pinned dependency on the already installed verification workspace. No new third-party package/model download. Initial unactivated invocation hit the protected default cache; repository-local cache activation resolved it. |
| `ruff format`; `ruff check .`; `mypy` | Passed after mechanical formatting/import fixes; **88 typed source files**. |
| `npm run format`; `npm run lint`; `npm run typecheck`; `npm test`; `npm run build` | Passed: shared TypeScript contracts, frontend, **2 Vitest tests**, production build. |
| `ruff format --check .`; `ruff check .`; `mypy`; `npm run format:check`; `uv sync --all-packages --frozen --offline`; `alembic -c apps/backend/alembic.ini current`; `git diff --check` | Final nonmutating checks passed: **166 Python files**, **88 typed source files**, TypeScript formatting, **95 installed packages** checked offline, migration **0007_agent_harness (head)** and no whitespace errors. |
| `python -m pytest -q --basetemp var/test-tmp/agents-all-final`, with `MAGE_MED_RUN_NEO4J_SMOKE=1`, `MAGE_MED_RUN_EMBEDDING_MODEL=1`, `MAGE_MED_RUN_OLLAMA_SMOKE=1` | **414 passed in 668.54 s**, **zero failures/skips**. All existing and new collected agent/MCP/graph/embedding/generation/storage/policy gates ran against actual services where required. Exactly three agents, independent Medical Evidence and the combined 44-event workflow passed. |
| `python -m pytest services/agent_harness/tests/test_specialized_agent_logic.py -k request_schema -q --basetemp var/test-tmp/agents-request-contracts` | **9 passed, 46 deselected in 1.07 s**. These additional tests were added after the full run had collected its tests; they verify bad versions, missing trace IDs and naive timestamps across all three request schemas. Runtime code did not change after full collection. |
| `python -m pytest --collect-only -q`; `ruff format --check .`; `ruff check .`; `git diff --check` | **423 tests collected in 1.77 s**: all covered by the 414-test full run plus 9-test contract run above. Formatting/lint/whitespace checks passed after the additional tests and documentation edits. |
| `python var/start_mcp_backend.py`; `python -m mage_med_backend.cli graph-sync --patient-id 9441a0a3-466d-5e01-9b73-6bfdd016ec69`; `python var/verify_three_agents_http.py` | Restarted the actual backend with the agent registry, refreshed the synthetic graph (**15 nodes / 25 relationships / 3 concepts / 2 artifacts**, one unsupported allergy skipped), then ran all three independent workflows and the combined workflow over authenticated real HTTP/MCP. **All four reached AWAITING_REVIEW in 40,199.90 ms total**, zero model tokens. Combined: **44 trace events / 12 steps / 6 approved calls**, five of them actual MCP; Verification uses the local deterministic capability. |
| `python var/harness_health.py` | Actual backend readiness **healthy**, SQLite/Neo4j **available**, pretrained CPU embeddings **loaded**, existing local Ollama model **available**. No fallback model output, new model download or clinical write. |

The real agent gate saves content-free metadata in
`var/test-tmp/agents-live-first/test_all_three_agents_real_har0/three-agents-live-report.json`.
It uses the verified cached Apache-2.0 MiniLM revision
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41` on CPU, actual FAISS and actual
Neo4j. A poisoned generation boundary proves these agent workflows invoke no
LLM. All source values/text are imported synthetic fixtures, never arbitrary
LLM-generated medical ground truth.

The final full-run agent report is
`var/test-tmp/agents-all-final/test_all_three_agents_real_har0/three-agents-live-report.json`.
Independent Medical Evidence used **17 trace events / 4 steps / 2 calls**;
the combined workflow used **44 events / 12 steps / 6 calls**, both with zero
model tokens and mandatory human review. The unrelated existing genuine Ollama
synthesis regression also passed in **76,103.74 ms**, one attempt, **1,323 prompt
/ 363 completion tokens**, pending review. This is not attributed to an agent
model call; the new agents invoke none.

The separate HTTP client's content-free report is in ignored
`var/three-agents-http-report.json`. The preserved pending workflows are:

| Workflow | Actual SQLite workflow ID | Steps / tool calls / trace events |
| --- | --- | --- |
| Clinical Context | `a0f26e0e-c12e-56bb-96a8-d4bf5c46ef0f` | 5 / 3 / 22 |
| Medical Evidence | `3677fe1f-2c33-5f14-874b-c9684a9b01b6` | 4 / 2 / 17 |
| Verification | `deb49323-3d1e-5fe5-9301-4c40fb7cf599` | 3 / 1 / 9 |
| Combined three-agent review | `6a095a66-a485-5be6-af0d-727e4ecde8d9` | 12 / 6 / 44 |

All four reports passed reference integrity and retained factual entailment as
requires-human-review. No review was accepted or clinical source promoted.
Private credentials remain in ignored local files/environment; the smoke helper
prints only status/roles/workflow IDs/counts/timing, never tool content or keys.

### Safety, limitations, documentation and next dependency

No confirmed clinical record is modified; agent results stay extracted pending
research artifacts. Exact source correspondence is not clinical entailment.
Potential contradictions are not adjudications; unassessed and missing evidence
remain explicit. Wrong-patient sources never expose foreign clinical content.
The harness remains the orchestrator and independently verifies every agent.
Review acceptance is still an explicit authenticated backend action, never an
agent decision. Trace events omit queries, claims, notes, patient IDs and secrets.

This slice provides a bounded chronological source summary, not an LLM narrative
or medical interpretation. Medical Evidence is patient-corpus retrieval with
exact/rule-based stance, not a curated guideline/literature research system.
Curated reference hybrid retrieval, genuine A2A, MLflow and a clinical workbench
remain pending. Thread-backed reads can finish after cancellation, but their
results cannot publish or revive a cancelled workflow.

Documentation: AGENTS, scope, architecture, implementation plan, ADR 001, new
`docs/SPECIALIZED_AGENTS.md`, harness/MCP docs, environment example and this
progress record. No staging, commit, push, history rewrite or source-data
deletion. Next dependency: revised Milestone 19, curated reference retrieval;
that must precede claims of independent A2A medical-literature research. The
current revised three-agent acceptance is demonstrated and ready for that next
dependency; those future capabilities remain incomplete.

## Milestone 17 — Genuine MCP server and harness client — 2026-11-26

### Scope, dependencies, contracts and risks

Read the replacement repository instructions, scope, architecture, implementation
plan, progress, Git state and existing harness/read/retrieval/verification code.
Preserved prior uncommitted work. This slice exposes exactly five typed read-only
tools over an official SDK transport and connects the existing bounded harness
through the real protocol. It does not implement the specialized clinical agents,
A2A, MLflow or new clinical inference.

Verified current official SDK documentation, PyPI metadata and installed source:
the stable line is v2. Pinned **mcp 2.3.0** (MIT), with SDK-pinned
**mcp-types 2.3.0**, existing **httpx2 2.13.1** and **Pydantic 2.14.4**.
Source links and specific API choices are recorded in `docs/MCP.md`.
The low-level official `Server`, `Client`, Streamable HTTP transport/session
manager, schema objects and request metadata APIs are genuine SDK calls.
No ad hoc REST endpoint, Python-call fallback or in-memory client satisfies the
acceptance path. No additional MCP server implementation was created.

Principal risks/test plan: credential/permission scope, wrong-patient reads,
malformed/coercible arguments, stale/mismatching schemas/results, server/service
unavailability, timeouts/cancellation, source changes, clinical writes, accidental
logging of notes/credentials, and falsely claiming graph/vector/protocol traffic.

### Implemented files and behavior

- `services/mcp`: official SDK `Server` with one Streamable HTTP app, exactly
  `get_patient_summary`, `get_patient_observations`, `get_patient_notes`,
  `query_patient_knowledge_graph`, `search_clinical_evidence`. Pydantic-generated
  input/output schemas and explicit read-only annotations are discoverable.
  Strict input limits/extra-field rejection and sanitized errors precede reads.
- `packages/contracts/.../mcp.py`, `src/mcp.ts` and additive harness contracts:
  typed patient/query inputs, workflow capability claims, scoped structured
  output, tool-name allowlists and protocol trace fields. Existing workflow
  schemas and `source_review` behavior remain usable. No SQLite migration needed.
- `services/mcp/.../security.py`: short-lived private HMAC workflow credentials
  scoped to patient, workflow, trace, purpose, tools and deadline. Credentials
  are out-of-band local service capabilities, not a simulated OAuth provider.
  Client URLs require literal loopback; redirects/proxies are disabled.
- `apps/backend/.../harness/mcp_reads.py`: invokes existing real
  `ClinicalDataService` and canonical source snapshots. Graph and hybrid tools
  invoke actual existing GraphRAG/Neo4j/FAISS services with parameterized graph
  templates, exact spans and source verification. Missing graph/vector services
  fail explicitly instead of presenting another mode as successful retrieval.
- Both server and client independently resolve active persisted workflow scope
  and current workflow/agent grants. The server checks ownership before clinical
  reads and rechecks source fingerprints. Cancelled/expired/revoked runs fail.
  Server scope is not inferred from a caller's patient header or note text.
- `services/agent_harness/.../mcp_client.py`: real SDK network discovery,
  exact five-schema/allowlist checks, typed invocation/response validation,
  independent client timeout and trace propagation through MCP `_meta`.
  No canned result is returned if a server/model/index/graph cannot be used.
- `HarnessService` registers `mcp_source_review` v1.0.0: five MCP calls and five
  verification checkpoints, then `AWAITING_REVIEW`. Read artifacts retain native
  retrieval/graph contributions. Repeated evidence compares stable clinical
  fields while allowing different ranking metadata; conflicting payloads still
  fail. Generated output is never a confirmed clinical record.
- Protocol discovery/client/server events enter the existing immutable,
  content-free SQLite trace, with the same trace UUID. SDK server automatic
  OpenTelemetry middleware is opted out. No exporter or patient-content logging
  is introduced. Clinical source/graph/index mutation is not exposed by MCP.
- `main.py` mounts one `/mcp` endpoint and manages the official session-manager
  lifespan; existing APIs continue to use established services. Configuration,
  environment example, manifests and lockfile include the slice.
- `mage-med mcp-inspect`: a separate-process inspection client runs the actual
  bounded workflow against a running MCP backend, saving discovered schemas,
  protocol version and content-free trace/outcome metadata. It neither prints
  credentials nor accepts a packet as a clinician.

### Actual verification and running services

| Command | Actual outcome |
| --- | --- |
| `uv pip install --target var/mcp-inspect --no-deps mcp==2.3.0`; `uv lock`; `uv sync --all-packages --frozen` | Official SDK source inspected; **101 packages resolved**, compatible SDK/transitive packages installed into `.venv`. Initial sandbox registry access was denied; approved network installation succeeded. No model weights downloaded. |
| `python -m pytest services/mcp/tests apps/backend/tests/test_mcp_protocol.py -q --basetemp var/test-tmp/mcp-protocol-first` | **16 passed in 22.14 s**. Actual uvicorn TCP listener + official SDK + real synthetic SQLite; discovery, three source reads, schema/scope denial, forged/expired/revoked credentials and unavailable server exercised. |
| Same protocol tests with real graph/embedding flags, `--basetemp var/test-tmp/mcp-protocol-live` | Initial expanded run **18 passed, 1 failed in 151.59 s**. All-five real graph/vector workflow passed; timeout-test cleanup lacked an `asyncio` import, which was corrected. Timeout behavior itself was observed as explicit failure. |
| `python -m pytest services/mcp/tests apps/backend/tests/test_mcp_protocol.py apps/backend/tests/test_harness.py services/agent_harness/tests -q --basetemp var/test-tmp/mcp-focused-final`, with `MAGE_MED_RUN_NEO4J_SMOKE=1`, `MAGE_MED_RUN_EMBEDDING_MODEL=1` | **115 passed in 132.33 s**, including actual all-five-tool harness execution, corrected timeout/client deadline tests, registered unit-agent → AgentAccess → MCP flow, unavailable-workflow persistence, scope/policy and unchanged harness regressions. |
| `python var/start_mcp_backend.py`; `python var/run_mcp_inspect.py` | Actual separate-process CLI/SDK client against backend `/mcp` completed in **53,457.19 ms** including cold CPU retrieval. Discovered/invoked all five tools, negotiated **2026-07-28**, used **10 steps / 5 calls**, and paused for review. Actual schemas/42 trace events saved to ignored `var/mcp-inspection.json`. |
| `python -m pytest -q --basetemp var/test-tmp/mcp-all-final`, with all three live-service flags enabled | First broad run: **347 passed, 1 failed in 591.92 s**. Actual MCP/Neo4j/embedding/Ollama gates passed. An SDK-wrapped HTTP timeout was misclassified as unavailable; fixed by checking deadline expiry and nested exception types without inspecting error messages. |
| `python -m pytest services/mcp/tests apps/backend/tests/test_mcp_protocol.py -q --basetemp var/test-tmp/mcp-timeout-fixed`, with real graph/embedding flags | **22 passed in 88.24 s** after the timeout fix, including client deadlines of 20/60/120 ms and actual five-tool execution. No fallback data was produced on timeout. |
| `python -m pytest -q --basetemp var/test-tmp/mcp-all-verified`, with `MAGE_MED_RUN_NEO4J_SMOKE=1`, `MAGE_MED_RUN_EMBEDDING_MODEL=1`, `MAGE_MED_RUN_OLLAMA_SMOKE=1` | **350 passed in 555.94 s**, **zero failures/skips**. Real Neo4j, cached pretrained embeddings/FAISS, local Ollama and genuine MCP gates all ran. Client timeout classification passed at all three deadlines. |
| `ruff format --check .`; `ruff check .`; `mypy` | Passed: **160 Python files** formatted, **86 typed source files** checked. |
| `npm run format:check`; `uv sync --all-packages --frozen --offline`; `alembic -c apps/backend/alembic.ini current`; `git diff --check` | Passed: TypeScript formatting, **95 installed packages** checked offline, SQLite at **0007_agent_harness (head)**, no whitespace errors. |
| `npm run format`; `npm run typecheck`; `npm run lint`; `npm test`; `npm run build` | Passed; **2 Vitest tests**, shared contract build and frontend production build passed. |
| `python -m mage_med_backend.cli graph-sync --patient-id 9441a0a3-466d-5e01-9b73-6bfdd016ec69`; `python var/run_mcp_inspect.py` | After the full suite, refreshed the primary synthetic projection: **15 nodes / 25 relationships / 3 concepts / 2 source artifacts**, one unsupported allergy skipped. Final separate-process inspection against the restarted backend passed in **36,592.78 ms**, all five tools, **10 steps / 5 calls / 42 trace events**, pending review. |
| `python var/harness_health.py` | Running backend readiness passed; **SQLite/Neo4j available**, cached local Ollama model available. The inspection actually loaded cached CPU embedding weights; no inference fallback or download occurred. |

The final CLI workflow is `0443a8ab-ffdb-5d2b-8b7d-102eb5397f6f`, preserved
in SQLite **AWAITING_REVIEW**; the earlier inspection workflow
`27ebe21c-c7f0-5a64-9eb7-d4c727960cb0` is also preserved. The final schemas and
42-event trace are in ignored `var/mcp-inspection.json`. The real protocol integration saves
`mcp-live-report.json` with tool names, protocol version, measured workflow counts,
actual embedding spec and verified unchanged canonical fingerprint. It uses
Apache-2.0 MiniLM revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`,
384-dimensional CPU embeddings and actual FAISS/Neo4j, never fixture vectors or
fabricated graph relationships.

The final full-run protocol report is
`var/test-tmp/mcp-all-verified/test_all_five_mcp_tools_in_rea0/mcp-live-report.json`:
all five tools, protocol **2026-07-28**, **42 trace events**, **10 steps / 5 calls**,
unchanged canonical sources and mandatory review. The same full run's genuine
Ollama synthesis passed in **69,529.39 ms**, one attempt, **1,323 prompt / 363
completion tokens**, using the existing Apache-2.0 `qwen2.5:0.5b` digest
`a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`.
Its metadata is in the corresponding `test_real_local_llm_synthesize0` directory.

Local processes were restarted after the session resumed: Neo4j bound to
127.0.0.1:7687/7474, backend/MCP on 127.0.0.1:8000, and the preexisting local
Ollama runtime on 127.0.0.1:11434. Ollama initially could not read cached model
manifests inside the sandbox; restarting the same runtime with approved local
file access restored actual model availability. Cloud and pruning are disabled;
cached weights were preserved. MCP itself never invokes an LLM or requires it.
Private harness/MCP credentials are stored only in ignored local `var` files
and environment; launch helpers do not print them or put them in arguments.

### Safety, limitations, documentation and next dependency

Only synthetic patient fixtures were exercised. No training, hosted inference,
medical-ground-truth generation, clinical order, prescription, intervention or
clinician approval was introduced. Source correspondence is not factual
entailment; every packet remains human-review-required. Invalid/unknown scopes
and references cannot be accepted through MCP. Audit writes are separate
operational metadata; the source fingerprint remains unchanged.

This local capability scheme does not claim OAuth onboarding, enterprise identity,
remote deployment or production security. Standard transport interoperability
was exercised with actual SDK clients and pre-authorized headers. Reference-only
A2A Evidence Agent/corpus research remains its own boundary; the current search
tool queries the established patient evidence retriever. SDK/session/caller
timeouts are bounded; thread-backed reads may finish after cancellation but their
late results cannot publish. No direct-call or keyword-only fallback disguises
MCP/vector/graph failure.

Documentation updated: new `docs/MCP.md`, README, architecture, harness docs,
environment example and this record. No staging, commit, push, history rewrite
or primary data deletion. Next dependency: Milestone 18, the Structured Clinical
Data Agent through this genuine MCP boundary; other agent/protocol milestones
remain unimplemented.

## Milestone 16 — Custom bounded Agent Harness — 2026-11-24

### Scope, dependencies, contracts and risks

Read repository instructions, scope, architecture, implementation plan, progress,
Git status and existing storage/retrieval/generation/verification contracts before
implementation. Existing uncommitted ingestion/retrieval/model/verification work
was preserved. This slice implements the requested bounded control plane, not
the future three clinical agents, MCP/A2A services, MLflow or clinician workbench.
No autonomous-agent framework or new third-party runtime dependency was added.

Dependencies are canonical SQLite patient/source records and the existing
deterministic verifier. The builtin workflow needs neither Neo4j, embeddings nor
an LLM. Risks addressed include patient/context expansion, unchecked tools,
unbounded retries/time/calls, late results after cancellation, overwritten
checkpoints, automatic review acceptance, stale sources and accidental promotion
of model artifacts into clinical records. Unit tests cover every state pair and
runtime failure path; SQLite/API tests exercise actual adapters and persistence.

### Implemented files and behavior

- `packages/contracts/.../harness.py` and `src/harness.ts`: versioned
  `WorkflowContext`, `AgentTask`, `AgentResult`, `ToolPermission`, `WorkflowState`,
  `ExecutionTrace`, `ReviewRequest`, policies, artifacts and API contracts.
- `services/agent_harness/.../registry.py`: server-owned workflow/tool/agent
  registration, exactly three permitted agent roles, read-tool name allowlist,
  reference-only Evidence Agent grants and definition fingerprints. No clinical
  ordering, prescription, intervention, shell or arbitrary-query handler exists.
- `state.py`: explicit `PENDING`, `RUNNING`, `VERIFYING`, `AWAITING_REVIEW`,
  `COMPLETED`, `FAILED`, `CANCELLED` transitions and fixed safe error codes.
  Failures cannot transition directly into acceptance; terminal runs do not rerun.
- `engine.py`: scoped expiring capabilities, step/call/token/time budgets,
  bounded transient retry, independent verification after every step,
  durable metadata events, explicit review, cancellation and shutdown handling.
  Token allowances are reserved before dispatch, retained on unknown outcomes
  and reconciled with returned usage; incomplete usage is explicitly labeled.
  A denial persists before adapter access. Suppressed cancellation/late results
  cannot publish artifacts or resurrect a cancelled run. Explicit cancel returns
  the persisted cancellation to the waiting HTTP execution request.
- `ports.py`: narrow store and canonical-checkpoint protocols, with no FastAPI,
  SQLAlchemy, network or model dependency in the control-plane package.
- `apps/backend/.../harness/store.py`: transactional SQLite compare-and-swap
  checkpoints, atomic artifact/report/event persistence, scoped reads and
  immutable context/definition validation. Completion requires a matching explicit
  review event and passed source report. Stale writers lose to cancellation.
  Source fingerprints are checked again inside the SQLite writer transaction
  before verification publication/acceptance, closing the final source-change gap.
- Migration `0007_agent_harness` and ORM models add `harness_workflows`,
  `harness_artifacts`, `harness_traces` only. Foreign keys and unique idempotency
  scope are enforced. SQLite triggers reject trace/artifact UPDATE/DELETE.
  Existing clinical/embedding tables and their data remain unchanged.
- `apps/backend/.../harness/service.py`: genuine deterministic `source_review`
  workflow, version `1.0.0`, with bounded structured and note-chunk reads and
  source-derived claims. This is a source packet, not a clinical-agent or LLM
  output. Each modality selects at most 32 sources, with explicit partial coverage.
  Every checkpoint and review acceptance resolves canonical sources and rejects
  a changed patient snapshot. Empty data abstains; warnings remain human review.
- `routes.py`, composition, error handlers and configuration: create/get/execute/
  cancel/trace/artifact/review endpoints under
  `/api/v1/patients/{patient_id}/workflows`. Every harness endpoint requires a
  configured private bearer token, matching explicit patient header and fixed
  research-review purpose. Actor identity comes from server configuration, not
  model text/client review fields. Unconfigured auth returns 503; invalid auth
  401; scope denial 403; out-of-scope IDs 404; conflicts 409; bad input 422.
- Shared types, `.env.example`, workspace/backend manifests and `uv.lock`
  include this slice. Only existing pinned Pydantic 2.14.4 (MIT) and shared
  contracts are needed by the new harness package.

### Actual checks and running workflow

| Command | Actual outcome |
| --- | --- |
| `uv lock --offline`; `uv sync --all-packages --frozen --offline` | Resolved **87** packages; added the local `mage-med-agent-harness==0.1.0` workspace and rebuilt the backend. No new third-party download. |
| `python -m pytest services/agent_harness/tests apps/backend/tests/test_harness.py apps/backend/tests/test_migrations.py -q --basetemp var/test-tmp/harness-integrated-final` | **92 passed in 56.33 s** after fixing and regression-testing cancelled HTTP execution responses. All 49 transition pairs plus execution/permission/budget/retry/timeout/cancel/review paths ran. Subsequent migration-preservation regression is included in the full run. |
| `python -m pytest -q --basetemp var/test-tmp/harness-all` with all three real-service flags enabled | Initial broad run: **324 passed, 1 failed in 639.18 s**. The new Windows migration regression passed a percent-encoded SQLAlchemy URL unescaped to ConfigParser. Escaping literal percent signs fixed that test configuration; the actual operational migration had already passed. Real Neo4j/embedding/Ollama gates passed in this run. |
| `python -m pytest services/agent_harness/tests apps/backend/tests/test_harness.py apps/backend/tests/test_migrations.py -q --basetemp var/test-tmp/harness-guards-final` | **96 passed in 55.69 s**. Includes fixed migration/data preservation, token-reservation reconciliation/unknown usage, and source mutation between review verification and commit. |
| `python -m pytest -q --basetemp var/test-tmp/harness-all-final` with `MAGE_MED_RUN_NEO4J_SMOKE=1`, `MAGE_MED_RUN_EMBEDDING_MODEL=1`, `MAGE_MED_RUN_OLLAMA_SMOKE=1` | Final **328 passed in 569.33 s**, **zero failures/skips**. Actual Neo4j, cached Sentence Transformers/FAISS and local Ollama gates ran alongside all harness, migration, API, safety and evaluation tests. |
| `alembic -c apps/backend/alembic.ini upgrade head`; `alembic -c apps/backend/alembic.ini check` | Existing operational database upgraded **0006 → 0007_agent_harness**. No new upgrade operations detected. |
| `python var/start_harness_backend.py`; `python var/harness_http_smoke.py` | Actual loopback HTTP workflow reached **AWAITING_REVIEW**, using **4 budgeted steps**, **2 tool calls**, **0 model tokens**, **12 trace events**, **2 artifacts**, **5 structured sources** and **5 note chunks**. Source integrity passed; factual entailment remained human review. Create/execute replay was idempotent. Unauthorized/scope/clinical-permission override requests returned **401/403/422**. Before/after canonical fingerprints matched. |
| `ruff format . --check`; `ruff check .`; `mypy`; `git diff --check` | Passed: **150** Python files already formatted; **79** source files checked by strict mypy; no lint/whitespace errors. |
| `uv sync --all-packages --frozen --offline` | Final environment/lock check passed: **81 installed packages** checked, no downloads. |
| `python -m mage_med_backend.cli graph-sync --patient-id 9441a0a3-466d-5e01-9b73-6bfdd016ec69` | Refreshed the synthetic demo graph after integration tests: **15 nodes**, **25 relationships**, **3 concepts**, **2 source artifacts**; one unsupported allergy skipped explicitly. |
| `python var/harness_health.py` | Final real HTTP checks: backend healthy; SQLite and Neo4j available; configured local Ollama/model available; embeddings `cached_not_loaded` in the restarted API. Content-free result saved to ignored `var/harness-health.json`. |
| `npm run format`; `npm run format:check`; `npm run lint`; `npm run typecheck`; `npm test`; `npm run build` | Passed, including shared TypeScript types, **2 Vitest tests** and production builds. |

The final strengthened implementation was also exercised over real HTTP. Its
synthetic workflow ID is `1f07d9db-d22e-5af6-a239-7846c76f6ce1`, preserved in
SQLite **pending** review. It used the same measured 4 steps/2 calls/12 events
and has `tokens_reserved=0`, `token_usage_status=not_used`. The earlier smoke
packet remains preserved; it was not deleted or automatically approved.
Its content-free acceptance report is in ignored `var/harness-http-result.json`.
The local backend remains bound to `127.0.0.1:8000`. A generated private local
development token is stored only in ignored `var/harness_credentials.json` and
loaded by ignored `var/start_harness_backend.py`; it is not printed, committed,
included in traces or embedded in a public configuration example. Other starts
can use the documented environment setting. No clinician approval was fabricated
for the running packet. Test accept/reject transitions use explicitly synthetic
cases and test credentials.

The final genuine local CPU Ollama integration call used the previously pinned
`qwen2.5:0.5b` model, one attempt, 1,323 prompt tokens and 363 completion tokens;
measured provider-bound elapsed time was **85,584.56 ms**. Its content-free
metadata is in
`var/test-tmp/harness-all-final/test_real_local_llm_synthesize0/synthesis-live-report.json`.
This tests the existing generation boundary; no model runs in the deterministic
harness demo. Weights were already cached, with no silent test downloads,
training or hosted inference.

### Safety, recovery and limitations

All exercised patient content was synthetic; no training or hosted inference was
introduced. Generated/model artifacts remain in dedicated workflow storage with
nonconfirmed assertion classes, independent of clinical records. Even accepted
research packets do not confirm diagnoses or mutate a source table. Every source
report preserves `requires_human_review`; the harness never claims clinical truth.
Traces contain safe metadata, hashes and correlation IDs, not patient text/IDs,
prompts or credentials. Review events include a hash of the authenticated actor.

Pending runs execute after restart, and persisted paused packets can be reviewed.
Interrupted active runs are not silently replayed: they conflict before their
saved deadline and fail as `interrupted_execution` afterwards. A new idempotency
key starts a new run. The local control plane has no distributed scheduler.
Cancellation of a thread-backed read cannot kill its worker thread, but the
result cannot be published after cancellation. Registered Python adapters are
trusted cooperative application code, not a sandbox for hostile plugins; future
model adapters must respect the supplied token budget and report actual usage.
Unknown token outcomes retain their allowance and mark usage incomplete; zero
returned tokens are never presented as proof that a failed provider used none.

The implemented authentication scope is one local research reviewer on harness
routes. Comprehensive application-wide identity/roles, genuine protocols, all
three specialized agents, integrated clinician UI and broader comparative
evaluation remain separate incomplete milestones. The complete Milestone 21 is
not claimed by adding this bounded harness/review primitive.

Milestone 16's requested execution, permission, timeout, trace, persistence and
human-review acceptance gates passed. No blocker remains for this slice. The
next dependency is Milestone 17; protocol/agent implementation is not claimed
or substituted with mocks.

Documentation updated: `docs/AGENT_HARNESS.md`, README, architecture, environment
example and this record. No staging, commits, pushes, history changes or primary
data deletion. Next dependency: Milestone 17, the genuine read-only MCP boundary.

## Deterministic evidence verification and synthetic cases — 2026-11-24

### Intended scope and dependencies

The current request adds a reusable deterministic verifier, structured reports,
SQLite source resolution, synthesis/API integration and at least 20 versioned
synthetic cases. It revisits the verification portion of Milestone 21 and the
initial rule-evaluation portion of Milestone 24. It does not mark the intervening
harness, agents, MCP/A2A, review workflow, MLflow or broader evaluation milestones
complete. This is the explicitly requested slice after the existing GraphRAG/LLM
implementation.

Repository instructions, four source-of-truth documents, applicable GraphRAG/
generation/storage contracts and tests, and Git status were inspected first.
Existing unrelated and earlier uncommitted work was preserved. Principal risks
were accepting client-supplied sources, wrong-patient reference leakage, confusing
old clinical facts with changed source versions, substituting ingestion for
clinical time, hiding missing data and claiming factual entailment from a text
match. Test plans covered labeled failure cases, canonical SQLite patient linkage,
privacy, repeatable files/reports, rule failures and unchanged real-model behavior.

### Implemented files and behavior

- `packages/contracts/.../verification.py` and `src/verification.ts` define
  versioned source references, claims, explicit time/coverage options, per-source
  and per-claim results, duplicate links, issues, rule runs and reports. Outcomes
  are `rejected` or `requires_human_review`; factual entailment always remains
  `requires_human_review`, independently of a passed reference-integrity check.
- `services/verification/.../sources.py` defines the trusted resolver boundary,
  canonical source/hash checks and an explicit fixture catalog. Caller text is
  never authoritative evidence. IDs must match actual record identities, scope
  and supplied artifact/hash expectations. The established SQLite ASCII-escaped
  structured hash is preserved; exact note hashes use UTF-8, including Unicode.
- `engine.py` checks supplied/missing/invalid citation IDs, source existence,
  actual patient ownership, source versions, clinical windows, explicit UTC/date
  precision and claim timestamps. Old observations are distinguished from
  historical conditions and stale source fingerprints. Missing values/units,
  unknown times and partial context produce warnings; zero and explicit negative
  observations are not silently treated as absent.
- Exact quotations/typed fact selections are checked for correspondence;
  unsupported free interpretations remain unassessed clinical statements requiring
  a human. Duplicate claims are detected without erasing source provenance or
  merging different temporal contexts. Duplicate IDs/references fail safely.
  An earlier invalid claim does not taint another claim using a valid source.
  Injection markers remain untrusted text and cannot change review state.
- `rules.py` exposes server-owned, versioned contradiction hooks. Defaults flag
  potential same-code/unit/time value disagreements and narrowly opposed note
  wording. Neither establishes clinical contradiction or truth. Hooks receive
  copies, cannot inject out-of-scope evidence, and failures are explicitly failed
  rule runs that reject the report rather than claim success.
- `apps/backend/.../verification/{service,routes}.py` resolves canonical evidence
  from SQLite and exposes `POST /api/v1/patients/{patient_id}/verification` behind
  the existing patient-scope gate. Unknown record hints query ownership only;
  foreign text/values never enter reports. Snapshot changes require retry. A
  rejected well-formed packet returns a structured report, not a fabricated pass.
- The existing synthesis gate now attaches an additive optional
  `verification_report` after source/excerpt validation and fresh snapshot checks.
  Invalid verification blocks synthesis; warnings remain visible with review
  required. No model output becomes an observed fact or review approval.
- `services/evaluation` adds a CLI that verifies manifest/checksums/synthetic
  flags and compares actual reports to independently authored expected source IDs,
  claim outcomes and exact issue codes. Actual run time/matched/failed counts are
  recorded; a bad fixture bundle is `blocked`, not a made-up success.
- `scripts/generate_verification_fixtures.py` produces byte-repeatable version
  `1.0.0`, generator `verification-fixtures-1.0.0`, seed `20261124`. Committed
  `data/synthetic/evidence_verification/v1/{manifest,sources,cases}.json` contains
  **34 cases**, **16 source records** and **two fictional patient scopes**.
  Labels never call a model or verifier for their expected outcomes.
- Workspace/backend manifests and `uv.lock` add typed verification/evaluation
  packages with existing shared contracts and pinned Pydantic 2.14.4 (MIT).
  No new third-party model, GPU dependency, database migration or model download
  is required for the verifier/evaluation. The complete preexisting services
  remain separately exercised by integration gates.

### Fixture coverage and actual evaluation

The fixed cases cover normal source matches, relevant past conditions, historical
and incorrectly current old observations, future/incompatible/unknown/date-only
times, absent/zero/negative labs, unsupported interpretations and invented exact
values, missing/nonexistent citations, real and forged wrong-patient ownership,
stale source hashes, duplicate claims/references, potential contradictory notes
and measurements, ordinary longitudinal change, incomplete evidence, injection
instructions and attempted hypothesis promotion. Expected sources and outcomes
are explicit per case. They are software-integrity labels, not medical truth.

| Command | Actual outcome |
| --- | --- |
| `uv lock --offline`; `uv sync --all-packages --frozen --offline` | Resolved 86 workspace/platform packages and installed the verification/evaluation workspaces; no new external download required. |
| `python scripts/generate_verification_fixtures.py`; `mage-med-evaluate --output var/evaluation/verification-first.json` | Actual **34/34 expected outcomes matched**, zero failed cases, 114.43 ms. |
| `mage-med-evaluate --output var/evaluation/verification-refined.json` | Actual **34/34 matched**, zero failures, 30.24 ms after source/claim isolation refinements. Timings reflect local software checks, not clinical performance. |
| `mage-med-evaluate --output var/evaluation/evidence-verification-v1.json` | Final actual **34/34 matched**, zero failures, **142.72 ms**; report records `clinical_performance=not_evaluated`. |
| `python -m pytest services/verification/tests services/evaluation/tests apps/backend/tests/test_generation.py -q --basetemp var/test-tmp/verification-first` | **56 passed in 65.13 s**. Includes all labeled cases, deterministic reports/files, tampered checksums, deliberately wrong labels, untrusted source/rule failures, Unicode hashes, per-claim isolation and synthesis regression checks. |
| `python -m pytest apps/backend/tests/test_verification.py -q --basetemp var/test-tmp/verification-api-first` | **4 passed in 24.24 s** against actual SQLite. A forged owner for another imported patient was rejected; query capture proved foreign note text was not selected. API scope/validation/privacy and concurrent source changes passed. |
| `ruff format . --check`; `ruff check .`; `mypy`; `git diff --check` | Final checks passed: **136** Python files already formatted, no lint/whitespace errors, **69** typed workspace/application source files passed strict mypy. |
| `npm run format:check`; `npm run lint`; `npm run typecheck`; `npm test`; `npm run build` | All passed; 2 Vitest tests and production/shared-contract builds passed. |
| `python -m pytest -q --basetemp var/test-tmp/verification-all` with `MAGE_MED_RUN_NEO4J_SMOKE=1`, `MAGE_MED_RUN_EMBEDDING_MODEL=1`, `MAGE_MED_RUN_OLLAMA_SMOKE=1` | **233 passed in 715.79 s**, zero skips/failures. Actual Neo4j, cached Sentence Transformers/FAISS and local Ollama gates ran. The genuine synthesis test checked the new report's passed reference integrity and mandatory human-review entailment. |
| `python -m mage_med_backend.cli graph-sync --patient-id 9441a0a3-466d-5e01-9b73-6bfdd016ec69` | Refreshed the existing synthetic demo's rebuildable graph after tests: **15 nodes**, **25 relationships**, **3 concepts**, **2 source artifacts**; one previously unsupported allergy skipped explicitly. |
| `python -m uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log`; `python var/verify_evidence.py` | Restarted the running backend with this implementation. **4 actual HTTP checks passed**: a stored note matched with human review required; nonexistent record and wrong declared patient were rejected; mismatched scope header returned **403**. Results are in ignored `var/verification-http-result.json`; no clinical text is copied to that report. |
| `uv sync --all-packages --frozen --offline` | Final lock/environment check passed: **80 installed packages checked**, no downloads. |

The deterministic evaluation needs no embedding weights, graph service or LLM.
Rule results and fixture files repeat for fixed inputs. Evaluation run clocks/
latencies are actual observations and vary; no clinical accuracy or superiority
metric is claimed. Full-service checks additionally exercise the unchanged real
retrieval/model path with the new report attached.

The real CPU Ollama call used the previously pinned Apache-2.0
`qwen2.5:0.5b` digest, one attempt, 1,323 prompt tokens and 363 completion tokens;
measured provider-bound elapsed time was **100,084.37 ms**. This is an actual local
run, not a clinical performance claim. Its content-free metadata is at
`var/test-tmp/verification-all/test_real_local_llm_synthesize0/synthesis-live-report.json`.
After verification, SQLite and Neo4j reported available, Ollama/model available,
and embeddings `cached_not_loaded` in the freshly restarted API process. No
weights were downloaded during tests and no model was trained.

### Safety, limits, documentation and next dependency

Only explicit synthetic fixtures were used. No LLM answer was used as clinical
ground truth. Report diagnostics omit source/claim text and foreign patient
identifiers; scoped source links are returned only for valid owned records.
Exact source matches can still omit context, carry a source error or be clinically
misleading, so factual entailment remains human review. Contradiction/prompt-
injection rules are intentionally limited indicators, not comprehensive clinical
reasoning or security classifiers. The configurable observation-age threshold is
a PoC policy, not a medical freshness guideline. Historical condition relevance
does not prove current disease status or causation.

The API retains the previously documented local PoC patient-header boundary;
full identity/roles/purpose, persisted workflows, immutable review audit, curated
reference expansion, genuine agent protocols and formal comparative evaluation
remain incomplete. No agent or external service was simulated as implemented.
The requested verification API, invalid-reference/patient-isolation acceptance
and repeatable fixture gates passed. There is no remaining blocker for this
requested slice. The next dependency remains the bounded harness and outstanding
earlier gaps; the complete Milestones 21 and 24 remain incomplete.

Documentation updated: README, `docs/ARCHITECTURE.md`, `docs/GENERATION.md`, new
`docs/EVIDENCE_VERIFICATION.md`, fixture README and this progress record. No
staging, commit, push, history rewrite or primary-source deletion performed.

## Local LLM and GraphRAG synthesis — 2026-11-24

### Scope, dependencies and contracts

The current request implements Milestone 15: a provider-independent LLM boundary,
initial local Ollama transport, and a patient synthesis endpoint connected to
existing GraphRAG. Repository instructions, scope, architecture, plan, progress,
Git state, retrieval/graph/embedding contracts, application composition and tests
were inspected before changes. Existing unrelated and preceding milestone work
was preserved. Official Ollama chat, structured-output, model-list/info and local
configuration documentation was checked before protocol implementation.

The current dependencies are the established canonical SQLite/source model,
patient Neo4j projection, pretrained CPU embeddings, FAISS and GraphRAG. New
additive contracts cover generic model/availability/metrics and clinical draft/
synthesis responses. No new agent, harness, MCP/A2A service, training, workflow
approval or clinical action was introduced. Risks included invented values or
citations, prompt injection, source changes, model-tag changes, unbounded context/
retries, hosted data leakage and falsely successful unavailable inference. Tests
exercise these boundaries, including an actual local LLM and all retrieval services.

### Implemented files and behavior

- `services/generation/.../provider.py` provides an asynchronous generic
  `LLMProvider` protocol, typed `GenerationInput[T]` / `GenerationResult[T]`,
  runtime options, safe errors and conservative context budgeting. Pydantic output
  types and JSON Schemas are caller-supplied; clinical logic does not import the
  concrete Ollama adapter.
- `ollama.py` implements actual `/api/version`, `/api/tags`, `/api/show` and
  schema-constrained `/api/chat` exchange. It checks cached model availability,
  digest, license receipt, context and completion capability; checks the tag again
  after inference; and records real identity, parameters, tokens, durations,
  attempts and latency. There is no model pull or fabricated fallback path.
- Only loopback HTTP origins are allowed, `localhost` is pinned to loopback,
  proxies/redirects are disabled, remote/cloud model metadata is refused and tools
  are not sent. Model requests have a total deadline, a concurrency gate and
  bounded transient retries. Invalid schemas, truncated replies, tool calls,
  wrong identities, duplicate JSON keys and non-finite values fail explicitly.
  Response bodies and input context are bounded before clinical results are served.
- `packages/contracts/.../generation.py` and `src/generation.ts` define additive
  model/status/metrics, grounded findings, candidate, conflict and synthesis
  contracts. Candidates remain `unverified_hypothesis`, `is_diagnosis=false`;
  potential conflicts require review. All output remains review-required/pending.
- `apps/backend/.../generation/{service,prompt}.py` retrieves authorized GraphRAG
  evidence, bounds coverage, keeps both modalities when present, separates fixed
  instructions from untrusted JSON data and uses prompt version
  `clinical-synthesis-excerpts-1.0.0`. Native schemas bind quotes to exact supplied
  evidence IDs. Independent validation rechecks source quotations, modality
  coverage, source-backed candidate labels, actual context-gap codes and review
  status. A fresh canonical snapshot rejects source changes during inference.
- Factual content is extractive: complete source sentences or canonical supplied
  structured values, including units/ranges and explicit zero/false. No new
  medical value or free-form unsupported clinical assertion is accepted. The
  small default packet allows one summary, two observations and one candidate/
  potential conflict; this is a partial review packet, not a whole-chart summary.
- The model generates a validated `ClinicalSynthesisDraft` with per-finding
  source IDs. The server forms the sorted unique aggregate supporting-ID list
  from verified citations. This removes redundant LLM bookkeeping without adding
  an assertion or accepting an unsupported citation. Output is transient and
  never overwrites observed clinical records or simulates a clinician approval.
- `generation/routes.py` exposes `GET /api/v1/llm/status` and
  `POST /api/v1/patients/{patient_id}/synthesis`. The existing patient-scope gate
  runs before retrieval/model access. Model/retrieval unavailability returns 503,
  context overflow 413, timeout 504, source races 409 and unverified output 502.
  Errors do not contain provider bodies, raw prompts or clinical text.
- Composition/configuration and `.env.example` add model/digest/license, context,
  bytes, output, timeout, retry, CPU and evidence limits. The optional empty
  digest is normalized to no configured pin; actual digests are still verified
  and recorded. The new typed generation workspace is declared in root/backend
  manifests and `uv.lock`. Runtime dependencies use existing pinned HTTPX2 2.13.1
  (BSD-3-Clause), Pydantic 2.14.4 (MIT) and shared contracts; no GPU/training stack
  or paid API dependency was added.

### Real installed services and model

The local machine initially had no reachable Ollama or cached generative model.
The official portable Windows runtime **0.40.18** was downloaded inside `var/`,
verified against archive SHA-256
`ca97292ac1e9acc77fcf473bb2741fa6acd12e3798f261b419680068b7cc4c16`, and only CPU
runtime/notices were extracted (optional accelerator directories skipped). The
approximately 1.72 GB archive remains ignored local setup data. Startup binds
`127.0.0.1:11434`, disables cloud features and request-body debugging, and confines
configuration/keys/model files to ignored workspace paths. The server reported
CPU compute and cloud disabled.

An explicit model pull cached **qwen2.5:0.5b**, about 398 MB, **494.03M** parameters,
**Q4_K_M**, **Apache-2.0**. Actual model digest:
`a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`.
The model reports a 32,768-token capability; requests use 16,384 context, 1,536
maximum output, temperature 0, seed 42, two CPU threads and `num_gpu=0`.
Model/runtime/license receipts are returned from real API checks. Only model
setup contacted the external release/model registry; no patient content was sent.
The small general language model has no demonstrated clinical validity.

### Exact verification and observed outcomes

Commands ran from the repository root using the prepared `.venv` and Windows
activation helper. Local setup/verification scripts and results are under ignored
`var/`; committed pytest gates reproduce the relevant application behavior.

| Command | Actual outcome |
| --- | --- |
| `uv lock --offline` | Initial refresh could not resolve uncached cross-platform torch metadata; no dependency pin was weakened. |
| `uv lock`; `uv sync --all-packages --frozen` | Online metadata refresh resolved 84 packages; installed the new generation workspace and rebuilt the editable backend. Existing HTTPX2/Pydantic versions were reused. |
| `python var/setup_ollama.py`; portable `ollama.exe serve`; explicit `POST /api/pull` for `qwen2.5:0.5b` | Official archive checksum passed; CPU runtime installed; local cloud-disabled server started; explicit model pull returned actual success. No model pull occurs in application/tests. |
| `python -m pytest services/generation/tests -q --basetemp var/test-tmp/llm-provider-first` | **20 passed in 1.84 s**: structured protocol/metadata, retries, total timeout, malformed/duplicate/non-finite output, truncation, tools, missing model, cloud/endpoint denial and response bounds. Explicitly isolated transports do not satisfy model acceptance. |
| `python -m pytest services/generation/tests apps/backend/tests/test_generation.py -q --basetemp var/test-tmp/generation-focused` | **30 passed in 38.99 s**, including source/value/citation rejection, source races, review boundary, scope errors and logging privacy. |
| Same focused tests with `--basetemp var/test-tmp/generation-final-focused` | **30 passed in 32.77 s** after deterministic supporting-ID composition. |
| `python -m pytest services/generation/tests apps/backend/tests/test_generation.py -q --basetemp var/test-tmp/generation-identity-final` | **32 passed in 36.95 s**. Final additional regressions verify a model digest changing during generation is rejected and the example environment's empty optional digest is accepted. |
| `$env:MAGE_MED_RUN_NEO4J_SMOKE='1'; $env:MAGE_MED_RUN_EMBEDDING_MODEL='1'; $env:MAGE_MED_RUN_OLLAMA_SMOKE='1'; python -m pytest -q --basetemp var/test-tmp/generation-all` | **182 passed in 407.27 s**, with no skipped/deselected gates. Includes the genuine local synthesis API test and all real Neo4j/embedding/GraphRAG gates; the two final regressions above were added afterward and passed separately. |
| `ruff format --check .`; `ruff check .`; `mypy` | Passed: 118 Python files; 58 application/workspace source files passed strict mypy. |
| `npm run format:check`; `npm run lint`; `npm run typecheck`; `npm test`; `npm run build` | All passed; 2 Vitest tests, frontend production build and shared-contract TypeScript build passed. |
| `python -m alembic -c apps/backend/alembic.ini check` | No new upgrade operations; existing revision 0006 remains current. No generation migration or clinical-record mutation required. |
| Real Uvicorn on port 8000; `python var/verify_synthesis.py` | First request hit the actual 180-second deadline and returned explicit 504. A subsequent valid-JSON attempt omitted notes and was rejected with 502; another had inconsistent redundant aggregate IDs and was rejected. No mock answer substituted for any failure. The final bounded schema plus deterministic citation aggregation produced actual HTTP **200**. |
| Secondary real Uvicorn on port 18003 with `MAGE_MED_LLM_MODEL=mage-med-intentionally-missing:local`; actual status/synthesis HTTP requests | Status reported `unavailable` / `model_not_available`; synthesis returned **503**, no answer, one actual attempt and 69.00 ms provider time. Result: ignored `var/synthesis-unavailable-http.json`. The temporary secondary process was stopped. |
| `python -m mage_med_backend.cli graph-sync --patient-id 9441a0a3-466d-5e01-9b73-6bfdd016ec69` after tests | Refreshed the normal synthetic development projection: 15 nodes, 25 relationships, 3 source-coded concepts, 2 source artifacts; one allergy remains explicitly outside the existing graph schema. SQLite clinical records were not changed. |
| `uv sync --all-packages --frozen --offline`; final real HTTP readiness/model/embedding status checks; `git diff --check` | 78 installed packages checked in 92 ms. Backend readiness **200**, actual LLM `available`, embedding model `loaded`; diff whitespace check passed. |

The successful HTTP run used the existing synthetic patient's real GraphRAG
results and genuine local Qwen inference. It supplied four evidence items,
explicitly omitted four, and returned three verified supporting IDs, both
modalities, no candidate diagnosis and one potential conflict pending review.
Actual provider latency was **109,018.04 ms**, **one attempt**, **1,647 prompt
tokens**, **623 completion tokens**, and **13,360 bounded input bytes**. Ollama
reported **108,818,481,300 ns** total duration and **49,422,600 ns** model load
duration. These are warm local observations, not a latency promise or clinical
performance result. The exact synthetic response is ignored
`var/synthesis-http-result.json`; prompts/excerpts were not put in general logs.

The committed genuine synthesis API gate independently passed using a newly
imported synthetic case, real Neo4j/FAISS/embeddings and the same local Ollama
model. With two evidence items it measured **57,056.92 ms**, one attempt,
**1,323 prompt tokens**, **363 completion tokens**, **10,484 input bytes** and
pending clinician review. It checked both modalities, source IDs and every
supplied structured value/note quote. Its metadata-only report is
`var/test-tmp/generation-all/test_real_local_llm_synthesize0/synthesis-live-report.json`.
Different context sizes/cache conditions make these observations unsuitable for
an unqualified performance comparison. No clinical accuracy metric was fabricated.

### Safety, limits and next dependency

All exercised records are explicitly synthetic. No real patient data, arbitrary
LLM-generated ground truth, model training, diagnosis, order, prescription or
automatic review approval was introduced. Individual citations are validated
against supplied sources, and the optional hypothesis field cannot promote a
candidate to a diagnosis. Retrieved text remains untrusted. The source-excerpt
policy prevents invented values but cannot establish clinical correctness of the
original source or prove that a model-selected pair is actually contradictory.
No free-form medical explanation is claimed. The system can abstain with an empty
candidate/conflict list or reject a model that cannot satisfy the source contract.

The new API remains within the existing local PoC patient-header boundary; full
identity/roles/purpose controls, persisted workflow artifacts, immutable review
audit and authenticated review transitions remain later milestones. Reference
corpus/graph curation and formal clinical/retrieval evaluations remain incomplete.
No MCP, A2A, specialized agent or harness is represented as implemented here.
The next planned dependency is Milestone 16's bounded Agent Harness, while
preserving those previously recorded scope gaps.

Documentation updated: README, `.env.example`, `docs/ARCHITECTURE.md`, new
`docs/GENERATION.md` and this progress record. No commit, push, staging, history
rewrite or primary-source deletion was performed.
Acceptance is satisfied: a configured actual local model generated validated,
evidence-referenced JSON for a synthetic two-modality case; missing models return
explicit errors. The main backend remains on loopback port 8000, with Neo4j and
SQLite healthy, cached embeddings loaded and local Ollama available on 11434.

## Hybrid GraphRAG retrieval — 2026-11-24

### Requested scope, dependencies and contracts

This implements the requested patient retrieval slice of Milestone 14, with
vector-only and graph-only configurations needed for later comparison. It reuses
the existing structured/text ingestion, canonical SQLite models and source
endpoints, patient graph projection, cached Sentence Transformers provider and
persisted FAISS service. The original reference-corpus/stance/evaluation portions
of the broader plan are not represented as implemented by this patient slice.

Repository instructions, scope/architecture/implementation plan/progress, Git
state, graph models/repository/projection and embedding/text services were
inspected before editing. Existing uncommitted work was preserved. The primary
risks were cross-patient graph paths, post-top-k temporal filtering, stale vector
or graph projections, source changes during external reads, incompatible scores
and fabricated fallback success. The test plan covered deterministic fusion,
baseline dispatch, privacy-safe API errors/logs, temporal precision/unknown time,
real two-patient isolation, source verification and genuine Neo4j/model/FAISS
acceptance. Version-sensitive Neo4j path functions and Python query timeout were
verified against official documentation; sources are linked in `RETRIEVAL.md`.

### Implemented files and behavior

- `packages/contracts/.../retrieval.py` and `src/retrieval.ts` define additive
  versioned query/filter/configuration, evidence/source, relationship,
  contribution, per-method availability and response contracts. Modes are
  `vector_only`, `graph_only`, `hybrid`. Every result carries a stable evidence
  ID, exact text or structured fact, patient/encounter, one of the two modalities,
  clinical timestamp/basis, recorded/import times, source/checksums, synthetic
  status, assertion class, retrieval methods/scores and graph metadata if used.
- `services/retrieval/.../fusion.py` implements deterministic Unicode query
  processing, BM25 keyword scoring, precision-aware UTC temporal predicates,
  stable ranking/deduplication and configurable weighted reciprocal rank fusion.
  Raw scores, normalized scores, ranks and channel contributions remain visible;
  retrieval scores are explicitly not clinical probabilities.
- `apps/backend/.../retrieval/store.py` resolves a bounded, explicit SQLite
  patient snapshot, validates source/import/encounter linkage and chunk
  hashes/offsets, and returns structured records and note chunks without an LLM.
  Date filtering uses clinical/authored time with explicit unknown-time policy;
  recorded/import times are not substituted. Snapshot hashes detect changes
  during graph/model operations and reject inconsistent responses for retry.
- `retrieval/service.py` combines structured token coverage, scoped BM25,
  verified semantic search and actual Neo4j expansion. It limits each candidate
  stream, merges repeated canonical evidence IDs, preserves separate conflicting
  sources, and reports missing/stale/degraded channels without substitute output.
  Graph-only never invokes embeddings; vector-only never invokes Neo4j. Both
  necessarily read SQLite for context and verification; graph seed discovery
  uses deterministic lexical matching rather than an LLM.
- `retrieval/graph.py` verifies actual graph nodes/edges against the established
  public deterministic SQLite projection builder. It rejects stale values,
  wrong scope, foreign endpoints/provenance, disconnected paths and unsupported
  relationships. Out-of-window clinical fact nodes do not contribute evidence
  or returned path metadata. Encounters may be context containers. Shared
  terminology identities/codes and patient-owned mappings remain distinct.
- `services/knowledge_graph/.../repository.py` adds the allowlisted read-only
  `expand_retrieval` query with one/two-hop validation, explicit scoped nodes and
  edges, parameterized seed IDs, result limits and an actual `neo4j.Query`
  timeout. `schema.py`'s driver protocol now also types that supported query
  object; no graph schema change or arbitrary query endpoint was introduced.
- The embedding domain search accepts bounded eligible-source IDs and a
  candidate limit, preserving the existing API defaults. It filters source
  eligibility before top-k truncation, avoiding lost in-window note matches.
  Native FAISS scores and source IDs remain unchanged.
- `retrieval/routes.py` exposes
  `POST /api/v1/patients/{patient_id}/retrieval`; composition owns/closes the
  official graph driver. Configuration and `.env.example` add patient scan and
  graph timeout limits. All request-dependent logic remains outside routes.
  Existing source/chunk endpoints resolve returned provenance/content links.
- New tests cover fusion/query/temporal contracts, dispatch, duplicate removal,
  graph/source rejection, actual scope denial, source changes during retrieval,
  missing model/index/graph, stale vector projections, source URLs and request
  log privacy. The fixture helper gains an optional dataset namespace so real
  acceptance uses distinct synthetic patients without overwriting local patient
  graph IDs. Unit providers are explicitly nonsemantic simulations; only the
  real integration test satisfies GraphRAG acceptance.

### Exercised services and actual verification

The live test imports two different synthetic patients with overlapping codes,
projects both through real Neo4j, embeds imported note chunks using the cached
pretrained CPU model, persists FAISS and executes all three retrieval modes.
It verifies that every result and relationship belongs to the selected patient,
that dates satisfy the requested clinical window, and that hybrid results contain
structured facts, note text and verified graph relationships with all four
method contributions. It records actual IDs/counts/timings, not clinical quality
or a superiority claim.

| Command | Actual outcome |
| --- | --- |
| `python -m pytest apps/backend/tests/test_retrieval.py services/retrieval/tests/test_fusion.py -q --basetemp var/test-tmp/graphrag-first` | Initial run: 15 passed, one temporal test failed because its abbreviation did not lexically seed the structured observation in the isolated one-hop graph double. The test now uses the actual source code. |
| Focused retrieval/API/model/graph run under `var/test-tmp/graphrag-focused` with both real-service flags enabled | 17 passed, one live isolation test failed: its second identical-file import replayed the first patient. The fixture was corrected to use a distinct synthetic patient/source file and assert different patient UUIDs before graph writes. |
| `$env:MAGE_MED_RUN_NEO4J_SMOKE='1'; $env:MAGE_MED_RUN_EMBEDDING_MODEL='1'; python -m pytest apps/backend/tests/test_retrieval_live.py -q --basetemp var/test-tmp/graphrag-live-final` | **1 passed in 49.17 s**, using real Neo4j, cached pretrained inference, FAISS and SQLite. All three modes, both modalities, graph relationships, source verification, temporal correctness and two-patient isolation passed. |
| `ruff format .`; `ruff check . --fix`; `mypy` | Passed: 105 Python files formatted/checked, 50 application/workspace source files passed strict mypy. |
| `npm run format:check`; `npm run lint`; `npm run typecheck`; `npm test`; `npm run build` | All passed; 2 Vitest tests; frontend production build and shared TypeScript-contract build passed. |
| `python -m alembic -c apps/backend/alembic.ini check` | No new upgrade operations detected; existing revision 0006 remains current. No SQLite or Neo4j migration is needed. |
| `$env:MAGE_MED_RUN_NEO4J_SMOKE='1'; $env:MAGE_MED_RUN_EMBEDDING_MODEL='1'; python -m pytest -q --basetemp var/test-tmp/graphrag-all` | **151 passed in 313.63 s**, with no skips/deselections. Includes actual pretrained embeddings, actual Neo4j and the real two-patient hybrid comparison gate. |
| `python -m mage_med_backend.cli graph-sync --patient-id 9441a0a3-466d-5e01-9b73-6bfdd016ec69` | Refreshed the existing local synthetic patient's projection after tests: 15 nodes, 25 relationships, 3 source-coded concepts and 2 source artifacts; one canonical allergy remains explicitly unprojected by the established graph schema. No SQLite clinical data changed. |
| `python -m uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log`; `python var/verify_graphrag.py` | Actual restarted HTTP backend passed all three modes, source/provenance and individual chunk URL checks, clinical date filtering and scope denial (403). Readiness returned 200. Actual hybrid returned 8 distinct evidence items with all four contributions and zero rejected paths. Local helper/result are ignored verification artifacts; equivalent model/graph/API gates are committed tests. |
| `git diff --check` | Passed; no files were staged or committed. |

### Recorded comparison

For the fixed synthetic query and clinical window, the successful real-service
test measured the following. These are sequential local observations with a
loaded CPU model, not a benchmark or evidence of better clinical retrieval.

| Mode | Verified evidence count | Actual elapsed ms |
| --- | --- | --- |
| Vector-only | 6 | 247.85 |
| Graph-only | 9 | 1,350.32 |
| Hybrid | 10 | 575.54 |

Hybrid candidate counts before fusion were structured 2, keyword 5, vector 6 and
graph 9. No graph paths were rejected in that run. The actual comparison artifact
is under ignored
`var/test-tmp/graphrag-live-final/test_real_hybrid_retrieval_and0/graphrag-comparison.json`.
No evaluation-framework result, clinical accuracy or superiority was fabricated.

The normal development DB retains its five legacy chunks, whereas the live test
imports the newer structure-aware fixture with seven chunks. Its real HTTP
comparison therefore returned vector-only 4, graph-only 7 and hybrid 8 eligible
items for the same date/query. Actual elapsed times were 31,421.11 ms (vector,
including a cold process model load), 2,743.99 ms (graph) and 463.04 ms (hybrid
after warmup). These differing run conditions must not be used as a performance
comparison. The local result is `var/graphrag-http-acceptance.json`.

### Safety, limitations and next dependency

Only committed synthetic FHIR and explicitly fictional narrative fixtures were
used. No real patient data, new clinical facts, training/fine-tuning, model
generation, prescribing or treatment action was introduced. Results remain
`pending_clinician_review`. Source verification means operational source and
projection consistency, not clinical confirmation. Clinical assertion class,
units, explicit missing values, original note wording and uncertainty are kept.

Supporting/contradicting arrays remain explicitly unassessed rather than
classifying similarity or an ownership edge as agreement. Stale/missing groups
contain sanitized diagnostic codes, not foreign identifiers or negative clinical
conclusions. Full stance assessment, curated reference-corpus/graph expansion and
formal baseline/hybrid evaluations remain incomplete. Full identity/role/purpose
authorization and workflow audit retain the previously documented PoC gaps.
The graph timeout applies to the expansion query; driver connection/retry behavior
and cold model loading affect total wall time. Large patient scopes fail at the
configured cap instead of silently searching an arbitrary prefix.

Documentation updated: README, `.env.example`, `docs/ARCHITECTURE.md`,
`docs/GRAPH_SYNC.md`, new `docs/RETRIEVAL.md` and this record. No dependency or
lockfile change, model download, source-data deletion, staging, commit or push
was required. Next dependencies remain reference-corpus completion and formal
evaluation before broader reference GraphRAG or clinical-performance claims.
The requested patient acceptance is satisfied: structured clinical facts, linked
note chunks and verified graph relationships are retrievable together with valid
source references. The updated backend remains available on loopback port 8000,
with SQLite/Neo4j healthy and the actual pretrained model loaded.

## Pretrained embeddings and FAISS — 2026-11-24

### Scope and dependencies

The current request implements Milestone 12 and explicitly extends its original
reference-only scope to imported clinical-note chunks. The established ingestion
services, canonical SQLite text/chunk IDs, provenance, patient reads and migration
boundaries are reused. A minimal separate licensed reference-document store is a
necessary dependency for document/evidence embedding. It does not complete
Milestone 11's curated corpus and Neo4j reference projection. No hybrid retriever,
agent, inference LLM, MCP/A2A service or evaluation baseline is prebuilt.

Before implementation, the repository instructions, scope/architecture/plan/
progress, existing text ingestion, canonical models, routes, migrations, tests
and Git state were inspected. Existing unrelated and prior text-ingestion work
was retained. The affected contracts are additive embedding Pydantic/TypeScript
schemas, embedding APIs, model/index configuration, SQLite migration 0006 and a
new retrieval workspace package. Principal risks were silent model downloads,
truncated long documents, stale/mismatched index mappings, scope leakage and
fabricated success. Tests cover those risks with both isolated failure-path
providers and real pretrained inference.

### Implemented behavior and files

- `services/retrieval/.../embedding.py`: replaceable typed provider protocol;
  explicit safe-weight download/cache with SHA-256 receipt; lazy verified local
  CPU model loading; bounded batched inference; evaluation/inference mode; actual
  load/encoding timings; input validation and explicit unavailable exceptions.
  Every token is covered by tokenizer overflow windows; normalized window
  vectors are token-count-weighted and normalized again. No training or
  fine-tuning is performed. Runtime/test inference never downloads a model.
- Default model: `sentence-transformers/all-MiniLM-L6-v2`, immutable revision
  `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, Apache-2.0, general English semantic
  similarity, CPU, 384 dimensions, 256-token windows, float32/L2 normalization.
  Its preprocessing version is `token-window-weighted-mean-l2-v1`. This is not a
  clinically validated model. Official model/runtime/tokenizer/FAISS sources are
  linked in `docs/EMBEDDINGS.md`.
- `services/retrieval/.../index.py`: real CPU FAISS `IndexFlatIP`, immutable
  versioned artifacts, atomic publication and SHA-256/type/dimension/count
  verification before native deserialization. Patient and reference namespaces
  are physically separate. Scores are native cosine similarities, explicitly
  not clinical probabilities. Stable source IDs break equal-score ties.
- `apps/backend/.../embeddings/{service,routes}.py`: SQLite-owned source selection,
  ordered chunk/document mapping and source fingerprints; idempotent builds;
  source rechecks under a writer transaction after inference; bounded source
  counts; stale/corrupt/model/runtime mismatch rejection; exact source-span
  search responses. Explicit `?rebuild=true` creates a fresh generation while
  preserving earlier artifacts and metadata. Cross-scope reads return 404 and
  the established optional patient-scope header rejects mismatches with 403.
- Document/evidence ingestion requires explicit source ID, corpus/version,
  title, publisher, locator, license and synthetic declaration. It reuses
  structure-aware normalization/chunking, retains original/cleaned offsets and
  hashes, and supports either chunks or a whole-document vector. Identical
  imports reuse IDs; conflicting versions reject. Canonical tuple serialization
  prevents identity collisions involving delimiter characters. Reference text
  is stored separately and is never synthesized from patient records.
- Migration `0006_embeddings.py` and `persistence/models.py`: additive
  `reference_documents`, `reference_chunks`, and `embedding_indexes` tables with
  intentional unique keys, indexes and foreign keys. SQLite stores source
  mappings/manifests, model/runtime revisions, content checksums, provenance and
  measured timings. Existing patient records and text chunks are unchanged.
- `packages/contracts/.../embeddings.py`, `src/embeddings.ts`, configuration,
  `.env.example`, composition root and CLI expose the actual service and status.
  `cache-embedding-model` is the only model-download path. API model startup is
  lazy; missing/corrupt weights return 503 and create no false success row/vector.
- Access middleware uses route templates instead of patient/index identifiers.
  Logging restores application loggers disabled by Alembic configuration and
  disables Uvicorn's raw-path access logger. Tests verify query text, patient IDs
  and index IDs are absent from application request logs.
- Direct dependencies are pinned in `services/retrieval/pyproject.toml` and
  `uv.lock`: Sentence Transformers 6.3.0, FAISS CPU 1.16.0, Hugging Face Hub 2.4.0,
  NumPy 2.3.5 and PyTorch 2.10.0. The installed Windows torch is `2.10.0+cpu` from
  the explicit official CPU wheel index; no CUDA stack was installed. Dependency
  licenses and operational requirements are documented in `docs/EMBEDDINGS.md`.

### Exercised APIs and services

- `GET /api/v1/embeddings/status` reports unavailable/cached-not-loaded/loaded,
  offline inference and disabled training.
- Patient index build/get/search routes are under
  `/api/v1/patients/{patient_id}/embeddings`; reference import/build/get/search
  routes are under `/api/v1/embeddings/reference`. Full paths and request shapes
  are documented in `docs/EMBEDDINGS.md` and generated OpenAPI.
- New unit/API tests explicitly label their isolated non-semantic test provider;
  it is never used for acceptance. The three opt-in model tests use genuine
  safetensors weights, including an initial load with socket connections denied,
  real note and reference embeddings, long multi-window documents, normalized
  reproducible vectors and FAISS reopening with semantic source-span retrieval.
- Live HTTP acceptance used the real loopback Uvicorn backend and existing local
  synthetic patient: 5 notes/chunks plus the unchanged structured records.
  It generated 5 genuine 384-dimensional vectors, retrieved the fictional
  penicillin-negation chunk first, then stopped and independently restarted the
  backend process. The restarted process loaded the stored manifest/FAISS and
  returned the same top-three source IDs and scores within `1e-6`.

### Exact verification and actual outcomes

Commands were run from the repository root using the prepared `.venv`; the
Windows helper `. .\var\activate.ps1` supplies uv/node/npm paths. Network access
was used for locked dependencies and the explicit pretrained-weight download,
never for patient content or inference.

| Command | Actual outcome |
| --- | --- |
| `uv lock`; `uv sync --all-packages --frozen` | Resolved 83 workspace/platform packages; installed the retrieval workspace and CPU dependencies successfully. |
| `python -m mage_med_backend.cli cache-embedding-model` | Downloaded the pinned safe-weight snapshot and wrote/verified the local SHA-256 receipt; no patient input was accessed. |
| `python -m pytest apps/backend/tests/test_embeddings_model.py apps/backend/tests/test_embeddings_api.py -q` with `MAGE_MED_RUN_EMBEDDING_MODEL=1` | Early runs exposed whitespace query validation, then an unsupported tokenizer API in the installed Transformers version. Both were fixed; no fake vectors masked failures. The corrected run passed 5 tests in 42.20 s. |
| `ruff format .`; `ruff check . --fix`; `mypy` | Passed; all 43 application/workspace source files checked by configured strict mypy. Heavy third-party type graphs are skipped at adapter imports, with runtime vector validation and real-model tests retained. |
| `$env:MAGE_MED_RUN_EMBEDDING_MODEL='1'; python -m pytest -m 'not neo4j_smoke' -q --basetemp var/test-tmp/embeddings-release` | **126 passed, 3 Neo4j tests deselected**, 262.82 s. Includes all three genuine-model tests and migrations. |
| `ruff format --check .`; `ruff check .`; `mypy`; then `python -m pytest apps/backend/tests/test_embeddings.py apps/backend/tests/test_embeddings_api.py apps/backend/tests/test_embeddings_model.py services/retrieval/tests -q --basetemp var/test-tmp/embedding-last-regression` with model opt-in | **25 passed**, 110.16 s; checks passed for 93 Python files and 43 typed source files. This final run includes the additional delimiter-collision regression after the broad suite, plus all three genuine-model tests. |
| `$env:MAGE_MED_RUN_NEO4J_SMOKE='1'; python -m pytest -m neo4j_smoke -q --basetemp var/test-tmp/embedding-neo4j` | **3 passed, 127 deselected**, 26.93 s against the actual local Neo4j process; no connectivity mock. |
| `npm run format:check`; `npm run lint`; `npm run typecheck`; `npm test`; `npm run build` | All passed; 2 Vitest tests passed; frontend Vite production build and shared-contract TypeScript build passed. |
| `python var/prepare_embeddings.py` | Took a SQLite backup, applied migration 0006 to the existing development DB and ran Alembic drift check: no new upgrade operations. Verified all 5 existing chunk IDs/text/version values unchanged. Backup/report are under ignored `var/setup/`. |
| `python -m uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log`; `python var/verify_embeddings.py build`; process restart; `python var/verify_embeddings.py reload` | Real HTTP/model/SQLite/FAISS acceptance passed before and after an independent backend restart. Result: ignored `var/embedding-http-acceptance.json`. Helpers/results are local verification artifacts; equivalent reproducible model gates are committed pytest tests. |
| `git diff --check` | Passed. No staging, commit, push or source-data deletion performed. |
| `uv sync --all-packages --frozen --offline` | Final reproducibility check passed: 77 installed packages checked in 693 ms. |
| Final read-only HTTP `GET /api/v1/embeddings/status` and `GET /api/v1/health/ready` | Actual model state `loaded`; readiness HTTP 200, `healthy`, with real SQLite and Neo4j. |

### Measured latency

These are actual local observations, not performance guarantees or clinical
metrics. Index metadata records installed ST 6.3.0, Transformers 5.24.0, torch
2.10.0+cpu, NumPy 2.3.5, FAISS CPU 1.16.0 and HF Hub 2.4.0; inference used two CPU
threads and batch size 16.

| Observation | Measured value |
| --- | --- |
| Genuine test model cold load | 30,115.70 ms |
| Genuine test encoding, three short texts / repeated call | 443.78 / 54.72 ms |
| Genuine test seven imported note-chunk vectors / query | 207.33 / 37.76 ms |
| Live HTTP model cold load | 38,730.60 ms |
| Live HTTP encoding, five existing chunks / warm query | 595.04 / 55.14 ms |
| First query encoding after independent restart | 505.07 ms; separate cold loading also occurred |
| Live semantic top-one cosine | 0.55331838; synthetic negation fixture, not clinical confidence |

The genuine tests verified repeated embeddings within `1e-6`, unit norms,
multi-window long-document coverage and preserved note/document/source IDs.
Detailed test latency artifacts remain under ignored `var/test-tmp/`.

### Safety, limitations and next dependency

All exercised patient records and reference plumbing fixtures are explicitly
synthetic. No real patient data, trained/fine-tuned model, LLM-generated clinical
ground truth, diagnosis or treatment action was introduced. Embeddings are
representations, not another modality. Results remain pending clinician review.
The installed model and FAISS were available and actually run. Neo4j was also
available and passed its separate smoke gates. Ollama, MCP/A2A, agents and MLflow
are outside this slice and were not run or represented as implemented.

The general-language embedding model has no demonstrated clinical validity;
semantic retrieval can miss negation or rank unsupported assertions. Exact text
is preserved for review. The reference importer is intentionally small and does
not replace Milestone 11's curated/licensed corpus or graph work. Full identity,
role/purpose authorization and immutable workflow audit remain the previously
recorded PoC gaps. Offline tests skip explicitly without model opt-in and fail if
opt-in requests unavailable weights. Index files are trusted local projections,
not an arbitrary upload format. Automatic orphan-artifact cleanup is absent;
crashes may leave unreferenced directories that are not served.

Documentation updated: README, `.env.example`, `docs/ARCHITECTURE.md`,
`docs/EMBEDDINGS.md` and this progress record. The backend remains running on
loopback port 8000 with the migrated SQLite DB, loaded genuine model and verified
persisted patient index. The next dependency is completing the reference corpus
and reference graph work before claiming the later baseline/hybrid milestones.
The requested clinical-note embedding/reload/retrieval acceptance is satisfied.

## Clinical text ingestion extension — 2026-11-24

The requested scope revisits Milestone 7: validate and ingest TXT/CSV/JSON notes,
link them to established structured-data patients, normalize and split text,
preserve provenance, store versioned chunks in SQLite, and expose scoped note
and individual-chunk reads. Existing FHIR ingestion, graph projection and the
earlier setup work are preserved. No later retrieval/agent/model milestone was
started, and no dependency was added or lockfile regenerated.

### Implemented behavior and files

- `services/ingestion/.../clinical_text.py` rejects ambiguous duplicate IDs/JSON
  fields/CSV columns, malformed rows, invalid encoding/NUL content, and empty
  documents. Anonymous note IDs derive from note input fields rather than an
  upload-local `note-0`, preventing unrelated TXT files from overwriting each
  other. Explicit source IDs remain preferred for versioned updates.
- New `text_structure.py` provides deterministic section recognition,
  paragraph/sentence spans, structure-aware bounded chunking, and an original
  character-offset map through NFC, CRLF and whitespace cleanup. Chunks stay
  within sections; they prefer paragraph, sentence, then whitespace boundaries,
  with a hard size limit for long tokens/sentences. Configured overlap is a
  maximum. Source words, negation, uncertainty and numbers are not interpreted.
- The existing `ClinicalTextService` prevalidates the entire upload atomically.
  Missing/nonexistent patient or encounter references now reject unless the
  caller explicitly sets `allow_unlinked=true` / `--allow-unlinked`. Invalid
  UUIDs and mismatched existing patient/encounter pairs always reject. Unlinked
  outcomes retain requested references, issues and explicit authorization.
  Existing linked notes cannot be reassigned to another patient or unlinked.
- Importer/transformation version is `1.1.0`; the chunker is
  `structure-1.0.0`. Request fingerprints bind metadata, dataset/version,
  synthetic status, linkage policy and transformation settings. Identical file
  bytes with conflicting metadata reject rather than replay another scope's
  import. Legacy TXT replay additionally checks persisted metadata. Stable
  same-request replays return the original manifest and chunk IDs.
- Shared Pydantic/TypeScript contracts add chunk version, explicit offset basis,
  original note offsets, a scoped individual-chunk response, and full note
  dataset/import/source provenance. Every retrieved note has an actual timestamp
  with an explicit basis: source-authored UTC time when supplied, otherwise actual
  ingestion time. Missing clinical/authored time is not invented.
- Migration `0005_text_structure` and canonical SQLAlchemy models add original
  offsets and chunker version. Existing chunk IDs/text remain untouched,
  explicitly `legacy-characters-1` with unavailable original offsets. Both
  direct-text and FHIR note imports store new chunk metadata. No startup-created
  tables or automatic destructive reprocessing were introduced.
- CLI and bounded upload APIs accept explicit unlinked policy and TXT note IDs.
  `ClinicalDataService` owns note/chunk retrieval; routes remain thin. Note lists
  now include dataset/source note identity and synthetic status. Existing note
  and clinical-context reads also enforce the optional patient-scope header.

### Exposed API contracts

- `POST /api/v1/import/text` — existing TXT/CSV/JSON upload, strict linkage by
  default; optional `allow_unlinked` and TXT `note_id` form fields.
- `GET /api/v1/patients/{patient_id}/notes` — bounded/filterable note listing.
- `GET /api/v1/patients/{patient_id}/notes/{note_id}` — original/cleaned content,
  dataset/import provenance, synthetic declaration and persisted chunks.
- `GET /api/v1/patients/{patient_id}/notes/{note_id}/chunks/{chunk_id}` — one
  persisted chunk with source/dataset identity, transformation version and
  cleaned/original offsets. Wrong patient, wrong note, unknown or superseded
  chunk IDs return 404; a mismatched `X-Patient-Scope` returns 403.
- The existing clinical-context endpoint proves that a patient has both
  structured records and linked unstructured notes.

### Actual verification

| Command | Observed outcome |
| --- | --- |
| `.\.venv\Scripts\python.exe -m pytest apps/backend/tests/test_clinical_text_service.py apps/backend/tests/test_clinical_text_api.py apps/backend/tests/test_migrations.py services/ingestion/tests -q --basetemp var/test-tmp/text-focused-1` | 20 passed in 19.24 seconds. |
| `.\.venv\Scripts\python.exe -m pytest services/ingestion/tests/test_text_structure.py -q` | Initial run: 13 passed and one test expectation failed (the test literal was 147,000 characters, not 140,000); corrected the expectation. |
| `.\.venv\Scripts\python.exe -m pytest services/ingestion/tests/test_text_structure.py apps/backend/tests/test_clinical_text_service.py apps/backend/tests/test_text_chunks_api.py apps/backend/tests/test_migrations.py -q --basetemp var/test-tmp/text-focused-2` | 38 passed in 66.26 seconds. Covers all three formats, strict/unlinked linkage, empty files, 152 KiB notes, overlong tokens, duplicate metadata, offsets, patient/note isolation and nonempty migration. |
| `.\.venv\Scripts\python.exe -m pytest -m 'not neo4j_smoke' -q --basetemp var/test-tmp/text-all-1` | 101 passed, 3 Neo4j tests deselected, in 147.09 seconds before the final legacy-TXT regression was added. |
| `.\.venv\Scripts\python.exe -m pytest -m 'not neo4j_smoke' -q --basetemp var/test-tmp/text-all-final` | **102 passed, 3 Neo4j tests deselected**, in 154.54 seconds. Includes final legacy replay metadata checks, changed-note provenance, blocked patient reassignment, and chunk denial for another existing patient. |
| `.\.venv\Scripts\ruff.exe format --check .`; `.\.venv\Scripts\ruff.exe check .`; `.\.venv\Scripts\mypy.exe` | Passed: 79 formatted Python files; all lint checks; strict typing over 36 source files. An intermediate mypy run caught reuse of an integer variable for a regex match; fixed with distinct names. |
| `npm.cmd run format`; `npm.cmd run format:check`; `npm.cmd run lint`; `npm.cmd run typecheck`; `npm.cmd test`; `npm.cmd run build` | Each passed using the previously installed local toolchain: formatting, ESLint, TypeScript, 2 Vitest tests, contracts build and Vite production build. |
| `$env:MAGE_MED_DATABASE_URL='sqlite:///./var/text-ingestion-extension-demo.db'; .\.venv\Scripts\python.exe -m alembic -c apps/backend/alembic.ini upgrade head` | Fresh real SQLite database upgraded through all five migrations. |
| With that database, `.\.venv\Scripts\python.exe -m uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 18001 --no-access-log`; `.\.venv\Scripts\python.exe var/verify_text_ingestion.py` | Real HTTP process check passed with committed synthetic fixtures: FHIR plus 4 direct notes; 5 linked notes total; all 6 direct-note chunks retrieved and hashes/offsets verified; duplicate HTTP 200; nonexistent patient HTTP 422; explicit unlinked HTTP 201. Local result is `var/text-ingestion-live-result.json`. No connectivity mock or LLM was used for this check. |
| `.\.venv\Scripts\python.exe -m alembic -c apps/backend/alembic.ini upgrade head`; `.\.venv\Scripts\python.exe -m alembic -c apps/backend/alembic.ini check` | Applied `0005_text_structure` to the existing local development database after a Python `sqlite3.Connection.backup`; no schema drift detected. A before/after query verified all 5 existing chunk IDs/text values were unchanged and marked `legacy-characters-1`. |
| With the demo database, `.\.venv\Scripts\python.exe -m mage_med_backend.cli import-text data/synthetic/clinical_text/synthetic_notes.csv --dataset-id synthetic-cli-unlinked --synthetic --synthetic-seed 20261123`, then the same command with `--allow-unlinked` twice | Strict command rejected the missing patient; explicit unlinked import succeeded, retained the opt-in, and the second identical command replayed the same import. Reports are under ignored `var/text-ingestion-cli-result.json`. |

Versioned regression coverage is in `services/ingestion/tests/test_text_structure.py`,
`apps/backend/tests/test_clinical_text_service.py`,
`apps/backend/tests/test_text_chunks_api.py`, and the updated migration test.
The existing structured/FHIR regressions run in the full Python gate. The live
check's helper/result/database are local ignored artifacts; the equivalent
three-format API/SQLite acceptance tests are versioned and reproducible.

### Safety, limitations, and next dependency

Only explicit synthetic fixtures were used. No model, external clinical search,
training, generated clinical assertion, medical finding, or clinician approval
was produced. Original inputs, source hashes, import metadata and uncertainty in
the text remain source-linked. Splitting and heading recognition are heuristics,
not a clinical language-understanding claim. Original offsets refer to decoded
note text, not JSON/CSV file byte positions. Legacy offsets stay unavailable.

Authentication and purpose-of-use authorization remain deferred; APIs retain
the trusted local synthetic-data PoC boundary. No unscoped endpoint exposes
unlinked documents. No Neo4j/MCP/A2A/model/evaluation integration gate is claimed
by these text-ingestion tests; the unchanged live-Neo4j tests are deselected in
the unit gate. Earlier Milestone 4/8 gaps and later milestones remain open.

Updated README, architecture, clinical-data-access, clinical-text-ingestion and
dataset guidance describe the intentional stricter linkage contract and migration.
This slice does not advance the reference-corpus milestone or alter graph semantics.
The temporary port-18001 demo process was stopped; its synthetic database and
result remain under ignored `var/`. The existing backend was restarted on
loopback port 8000 using the migrated local database.
Read-only HTTP checks on the restarted backend verified legacy chunk retrieval,
five linked notes and the unchanged structured observation; frontend-proxied
readiness returned HTTP 200 with both SQLite and Neo4j available. Final
`git diff --check` passed; no files were staged or committed.

## Earlier Windows setup and repository review — 2026-11-24

The preceding request was repository familiarization and local setup only. No new
implementation milestone was started. The source, tests, migrations, fixtures,
manifests, README, CI/build configuration, lockfile metadata, and project documents
were reviewed. Milestone 10 remains the latest implemented slice; the recorded
Milestone 4 and 8 gaps and all later feature limitations remain open.

### Installed environment

- Created `.venv` with CPython **3.11.18**, matching the CI Python minor version,
  and installed all **47** applicable locked Python packages, including the four
  editable workspace packages. `uv.lock` still describes 49 packages across its
  supported platforms/versions; it was not regenerated.
- Installed repository-local uv **0.13.9**, Node **24.22.3**, and the declared npm
  **11.16.0**. `npm ci` installed 156 packages and audited 165 packages, reporting
  zero vulnerabilities. Application dependency pins and both lockfiles are
  unchanged.
- Docker, Compose, and GNU Make are unavailable on this Windows machine. Used
  the official Windows ZIP distribution of **Neo4j Community 2026.10.1** with
  **Eclipse Temurin JRE 21.0.13.1+2**, all under ignored `var/tools/`. Each Node,
  Java, and Neo4j download was checked against its publisher's SHA-256 checksum.
  This follows the [official Windows ZIP installation path](https://neo4j.com/docs/operations-manual/current/installation/windows/).
  No Windows service, global PATH change, or Docker installation was introduced.
- Neo4j listens on loopback, uses a 256–512 MiB heap and 256 MiB page cache, and
  has usage reporting disabled. The existing local demonstration credentials
  from `.env.example` are used.
- Created ignored `.env`, `var/activate.ps1`, caches, tools, runtime databases,
  and import/sync reports under `var/setup/`. The optional clinical-text import
  root is left unset, rather than treating an empty path as the current directory.

### Checkout correction

The initial Windows checkout used CRLF because `core.autocrlf=true`. This broke
all five synthetic fixture byte checksums and the frontend Prettier gate.
Restoring LF produced the exact committed fixture hashes; no manifest was
rewritten. Other tracked text files were likewise normalized only after checking
their content against the committed Git blobs. Added `.gitattributes` with
`* text=auto eol=lf` to preserve reproducible checkout bytes. Existing checksum
tests exercise the regression. The only intentional versioned additions/edits
are `.gitattributes` and this setup ledger; application logic is unchanged.

### Commands and observed outcomes

Commands below ran from the repository root in PowerShell. The local activation
helper supplies tool paths and repository-local uv/npm caches.

| Command | Actual result |
| --- | --- |
| `python -m venv var/bootstrap-env` | Created the isolated uv bootstrap environment using the pre-existing Python 3.14.7. |
| `.\var\bootstrap-env\Scripts\python.exe -m pip install --cache-dir var/cache/pip uv` | Initial sandbox network attempt failed; approved network retry installed uv 0.13.9. |
| `.\var\bootstrap-env\Scripts\uv.exe python install 3.11 --no-bin` | Installed CPython 3.11.18 beneath `var/python`, with `UV_PYTHON_INSTALL_DIR` and `UV_CACHE_DIR` set to repository-local paths. |
| `.\var\bootstrap-env\Scripts\uv.exe sync --all-packages --frozen` | Created `.venv`; installed 47 locked packages successfully. |
| `npm.cmd install --global --prefix var/tools/npm-11.16.0 --cache var/cache/npm npm@11.16.0` | Installed npm locally; the `--global` prefix is inside this repository. |
| `npm.cmd ci --cache var/cache/npm --no-fund` | Passed: 156 packages installed; audit reported zero vulnerabilities. |
| `.\.venv\Scripts\python.exe -m alembic -c apps/backend/alembic.ini upgrade head` | Passed: new `var/mage_med.db` upgraded through `0004_clinical_text`. |
| `.\.venv\Scripts\python.exe -m alembic -c apps/backend/alembic.ini check` | Passed: no new upgrade operations detected, including after fixture import. |
| `.\.venv\Scripts\python.exe -m pytest -m 'not neo4j_smoke' -q --basetemp var/test-tmp/setup-unit` | Initial run: 30 passed, 38 setup errors because the supplied temporary parent directory did not exist, and 2 checksum failures caused by CRLF. |
| `.\.venv\Scripts\python.exe -m pytest -m 'not neo4j_smoke' -q --basetemp var/test-tmp/setup-unit-final` | After creating the parent and restoring fixture bytes: **70 passed, 3 live tests deselected**, in 99.44 seconds. |
| `.\.venv\Scripts\ruff.exe format --check .` | Passed: 75 files already formatted. |
| `.\.venv\Scripts\ruff.exe check .` | Passed: all checks passed. |
| `.\.venv\Scripts\mypy.exe` | Passed: no issues in 35 source files. |
| `npm.cmd run format:check` | Initial CRLF checkout failed; after restoring LF, both workspaces passed. |
| `npm.cmd run lint`; `npm.cmd run typecheck`; `npm.cmd test`; `npm.cmd run build` | Each passed: ESLint, TypeScript, **2 Vitest tests**, contracts build, and Vite production build. |
| `& "$env:NEO4J_HOME/bin/neo4j-admin.bat" dbms set-initial-password mage-med-local`; `& "$env:NEO4J_HOME/bin/neo4j.bat" console` | Initialized the new local graph credentials and started the real pinned graph process. |
| `$env:MAGE_MED_RUN_NEO4J_SMOKE='1'; .\.venv\Scripts\python.exe -m pytest -m neo4j_smoke tests/smoke/test_backend_neo4j.py services/knowledge_graph/tests/test_repository_live.py apps/backend/tests/test_graph_sync_live.py -q --basetemp var/test-tmp/setup-live` | **3 passed** in 42.94 seconds against real Neo4j; schema, scope denial, rebuild, provenance, and backend readiness were exercised. |
| `.\.venv\Scripts\python.exe -m uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 18000 --no-access-log`; `$env:MAGE_MED_BACKEND_URL='http://127.0.0.1:18000'; npm.cmd --workspace @mage-med/frontend run test:smoke` | Real backend started; **1 frontend-client smoke test passed** against SQLite and Neo4j. Temporary port-18000 process was subsequently stopped. |
| `.\.venv\Scripts\python.exe -m pytest tests/test_synthetic_fhir_fixtures.py tests/test_synthetic_clinical_text_fixtures.py -q` | After the checkout rule: **5 passed** in 0.19 seconds. |
| `uv.exe pip check` | Passed: all 47 installed packages are compatible. |

The following actual CLI commands were each executed twice, with JSON reports
saved under ignored `var/setup/`:

```powershell
.\.venv\Scripts\python.exe -m mage_med_backend.cli import-fhir data/synthetic/fhir/r4/synthetic_patient_bundle.json --dataset-id mage-med-synthetic-r4 --dataset-version 1 --synthetic-seed 20261123
.\.venv\Scripts\python.exe -m mage_med_backend.cli import-text data/synthetic/clinical_text/synthetic_notes.json --dataset-id mage-med-synthetic-clinical-text --dataset-version 1.0.0 --synthetic --synthetic-seed 20261123
.\.venv\Scripts\python.exe -m mage_med_backend.cli graph-sync --rebuild
```

FHIR imported seven resources; direct text imported four linked notes. Both
replays returned `idempotent_replay=true`. SQLite contains one patient, one
encounter, one observation, five notes, five chunks, and two import manifests.
Both graph rebuilds reported one patient, 15 nodes, 25 relationships, three
concepts, two source artifacts, and one explicitly skipped allergy.

### Running and resuming this local workspace

Initialize a PowerShell session using a process-only execution policy:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
. .\var\activate.ps1
```

In separate initialized terminals, the verified development commands are:

```powershell
& "$env:NEO4J_HOME/bin/neo4j.bat" console
python.exe -m uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
npm.cmd --workspace @mage-med/frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

The three processes were left running at handoff. Actual HTTP requests returned
200 for backend liveness/readiness, the frontend HTML at
`http://127.0.0.1:5173/`, and readiness through the frontend `/api` proxy. Both
SQLite and Neo4j reported available. The activation helper and portable tools are
local ignored artifacts, not a new bootstrap script distributed with the repo.

Only committed synthetic inputs were imported. No real data, training, inference,
clinical approvals, or clinical output was introduced. Ollama, MLflow, embedding
weights, FAISS, MCP, and A2A were not installed or exercised because their owning
features are unimplemented. `make check`, `make smoke`, and Docker Compose were
not run; their individual applicable quality/live gates were executed directly.
The environment is ready for the user's next instruction; milestone statuses
have not been advanced by this setup work.

Final `git diff --check` passed, and `git diff --name-only` lists only this
progress document (the new `.gitattributes` is untracked). Git status still
reports the LF-normalized files as modified after both `git update-index
--refresh` and a `--really-refresh` attempt; their content diffs are empty and
the checked hashes match the committed blobs. No files were staged or committed.

## Prior implementation prompt scope

Synchronize canonical normalized FHIR and clinical-text records from SQLite into
Neo4j without making Neo4j authoritative. Build deterministic patient/encounter/
fact projections with source provenance, safe rebuild, source-supplied terminology
only, fixed patient-scoped read queries, a CLI, deterministic tests, and a live
Neo4j acceptance gate. Do not invoke an LLM or accept arbitrary Cypher.

## Implemented for Milestone 10

- Added `GraphSyncService`, which reads only canonical SQLAlchemy models and
  projects Patient, Encounter, Observation, Condition, Medication, and
  ClinicalNote nodes. Canonical UUIDs, original FHIR type/ID, source locator,
  assertion class, event/recorded/import time, and source terminology are
  preserved. Narrative text is not copied into Neo4j.
- Encounter-linked facts use Patient → Encounter → fact. Facts without an
  encounter use Patient → fact. A patient/encounter ownership mismatch aborts
  synchronization rather than guessing or creating a cross-patient edge.
- Every patient-scoped node has a deterministic `DERIVED_FROM` relation to a
  SourceArtifact. Direct clinical-text notes and FHIR `DocumentReference` notes
  are both projected with checksums and traceable source metadata.
- Added graph migration `0002_patient_projection` for `HAS_MEDICATION` identity
  and SQLite-projection lookup. Clinical fact nodes also carry the
  `ClinicalAssertion` label; assertion types such as `observed` and `extracted`
  remain explicit properties rather than being upgraded to confirmed facts.
- Added atomic patient and full-dataset replacement. It deletes only the scoped
  derived temporal projection, rebuilds it in one managed write transaction, and
  removes only orphaned SQLite-projection concepts/source nodes. Evidence and
  inference tiers are not erased. Stable UUIDv5 edge/concept IDs make reruns
  idempotent.
- Added source-only terminology projection. `MAPS_TO` exists only when the
  canonical record supplies both code system and code, with
  `mapping_basis=source_supplied_code`. No narrative extraction, synonym mapping,
  disease-to-symptom relation, or causal association is generated.
- Added fixed, parameterized repository reads for patient neighborhood, temporal
  lab facts, condition history, note provenance, and visualization graph JSON.
  Each first proves the canonical patient scope; traversal rejects paths through
  another patient. No arbitrary or natural-language-to-Cypher API exists.
- Added `mage-med graph-sync [--patient-id UUID] [--rebuild]` and
  `docs/GRAPH_SYNC.md`. The report gives actual patient/node/relationship/concept/
  source counts and explicitly counts canonical allergies skipped because the
  approved core graph schema has no Allergy node.

## Milestone 10 verification ledger

Only commands actually executed are recorded.

| Command | Result |
| --- | --- |
| `UV_CACHE_DIR=/tmp/mage-med-uv-cache uv run pytest apps/backend/tests/test_graph_sync.py services/knowledge_graph/tests -m 'not neo4j_smoke' -q` | Passed: 13 deterministic tests and 1 real-service test deselected before the direct-TXT-note case was added. The final focused graph-sync file then passed 2 tests in 2.17 seconds. |
| `docker run --rm --detach --name mage-med-graph-m10 ... neo4j:2026.10.1-community` and `docker exec ... cypher-shell ...` | Passed: the isolated pinned Neo4j returned `ready=1` after two expected connection-refused initialization retries. |
| `MAGE_MED_RUN_NEO4J_SMOKE=1 MAGE_MED_NEO4J_URI=bolt://127.0.0.1:17689 ... uv run pytest services/knowledge_graph/tests/test_repository_live.py apps/backend/tests/test_graph_sync_live.py -m neo4j_smoke -q` | Passed: 2 live tests in 13.66 seconds, covering both schema migrations, full sync twice, exact node stability, every bounded read, note-source checksum, graph JSON, and wrong-patient denial. |
| Fresh SQLite migration/import followed by `... uv run mage-med graph-sync --rebuild` twice against the isolated Neo4j | Passed: both runs reported 1 patient, 10 projected nodes, 17 relationships, 3 concepts, 1 source artifact, and 1 intentionally skipped allergy. A direct count after replay remained exactly 10 projected nodes. |
| `docker stop mage-med-graph-m10` | Passed; the temporary `--rm` container was stopped and auto-removed. |
| `UV_CACHE_DIR=/tmp/mage-med-uv-cache make check` | Passed: Ruff/Prettier formatting, Python/TypeScript lint, strict mypy over 35 source files, TypeScript checks, 70 Python tests with 3 live-Neo4j tests deselected from the unit gate, 2 Vitest tests, contracts build, and Vite production build. |

## Implemented for Milestone 9

- Added four explicit graph tier labels and all requested concrete node and
  relationship enums. `Medication` is documented as the projection of the
  canonical medication-request summary, not proof of administration.
- Added strict Pydantic graph write contracts. Every node and relationship has a
  stable UUID, source artifact, provenance ID, assertion type, verification state,
  and timezone-aware import/creation time. Patient-related elements require an
  explicit patient UUID; date-only or absent clinical event time remains allowed.
- Enforced fixed endpoint combinations for all ten relationship types. Scoped
  relationship Cypher checks both patient endpoints, and an unmatched or
  cross-patient write raises `GraphScopeError` instead of creating an edge.
- Kept Hypothesis and InferenceRun nodes `model_inferred`/`hypothesized`,
  `unverified`, `confirmation_status=nonconfirmed`, and
  `clinically_confirmed=false`. Supporting and contradicting evidence links keep
  the same boundary. Automatically extracted concepts cannot be marked verified.
- `ASSOCIATED_WITH` is always stored with `causal=false`; caller properties cannot
  override identity, tier, patient, provenance, time, confirmation, or causal
  semantics.
- Added migration `0001_multi_tier_graph`: global graph-entity and Patient ID
  uniqueness, migration version uniqueness, relationship-ID uniqueness for every
  allowed type, and indexes for patient/time/source/concept/evidence/inference
  access. Named `IF NOT EXISTS` statements and a migration marker make repeated
  initialization idempotent on Neo4j Community.
- Added `Neo4jGraphRepository` with only `initialize_schema`, typed node/edge
  upserts, and a bounded patient-fact read. It exposes no arbitrary Cypher, label,
  relationship, delete, filesystem, shell, or network operation.
- Extended the real Neo4j smoke path to initialize the schema twice, repeat node
  upserts without duplicates, verify constraints, and deny a Patient A to Patient
  B encounter edge. The temporary pinned container was stopped and auto-removed.
- Added `docs/GRAPH_DESIGN.md` with the Mermaid graph, invariants, schema and
  Community-edition limitations. Updated architecture to exactly four graph tiers.
  SQLite remains operational truth; SQLite-to-Neo4j projection is Milestone 10.

## Milestone 9 verification ledger

Only commands actually executed are recorded.

| Command | Result |
| --- | --- |
| `UV_CACHE_DIR=/tmp/mage-med-uv-cache uv lock` | Initial offline attempt failed because registry metadata for other pinned workspace packages was not cached. Approved network retry passed and resolved the existing 49-package lock after adding the graph package's contract dependency. |
| `UV_CACHE_DIR=/tmp/mage-med-uv-cache uv run pytest services/knowledge_graph/tests -m 'not neo4j_smoke' -q` | Passed: 10 deterministic graph unit tests, 1 real-service test deselected. |
| `docker run --rm --detach --name mage-med-graph-m9 ... neo4j:2026.10.1-community` and `docker exec ... cypher-shell ...` | Passed: isolated pinned Neo4j started clean and returned `ready=1` after two expected connection-refused initialization retries. |
| `MAGE_MED_RUN_NEO4J_SMOKE=1 MAGE_MED_NEO4J_URI=bolt://127.0.0.1:17688 ... uv run pytest services/knowledge_graph/tests/test_repository_live.py -m neo4j_smoke -vv` | Passed: 1 real Neo4j test in 6.29 seconds; schema initialization/reinitialization, duplicate prevention, constraints, and cross-patient denial were exercised. |
| `docker stop mage-med-graph-m9` | Passed; the temporary `--rm` container was stopped and auto-removed. |
| `UV_CACHE_DIR=/tmp/mage-med-uv-cache make check` | Passed: Ruff/Prettier formatting, Python/TypeScript lint, strict mypy over 34 source files, TypeScript checks, 67 Python tests with 2 real-Neo4j tests deselected from the unit gate, 2 Vitest tests, contracts build, and Vite production build. |

## Implemented for the Milestone 8 clinical-access slice

- Added versioned Pydantic read contracts for patient pages/details, timeline
  entries, observation and note pages, source provenance, import diagnostics,
  and structured/human-readable data-quality results.
- Added one read-only `ClinicalDataService` over canonical SQLAlchemy tables.
  FastAPI routes are thin and never query persistence directly. Bounded paging,
  record/encounter/date/code/status/note-type filters, and deterministic ordering
  are implemented.
- The timeline covers encounters, conditions, observations, medication requests,
  allergies, and clinical-note references. It orders by clinical event time,
  labels recorded/import fallback explicitly, and returns event, recorded, and
  imported times separately.
- Observation reads preserve source terminology, quantity, UCUM system/code/unit,
  source text, data-absent reason, and reference ranges. Source absence is
  `missing`; only exact source text `negative`, `not detected`, or `absent` is
  labeled `observed_negative`. No inference is performed.
- Added all requested APIs plus JSON/plain-text data-quality endpoints. Path scope
  is explicit; optional `X-Patient-Scope` mismatches return 403. Source lookup
  requires patient scope, filters mappings/records to that patient, and denies
  raw content for multi-patient artifacts.
- Provenance lookup links normalized IDs to immutable artifact metadata and import
  manifests. It exposes checksum idempotency and duplicate-mapping diagnostics;
  replay-attempt persistence is honestly reported as unavailable (`false`).
- Data-quality reporting covers missing links, ambiguous patient identifiers,
  unsupported FHIR types, empty notes, temporal anomalies, terminology/unit
  omissions, conflicting same-code/same-time observations, and duplicate
  mappings. The CLI command `mage-med data-quality-report` prints the same report.
- Added an end-to-end API regression that imports an extended valid synthetic R4
  Bundle plus a linked TXT note. It proves two encounters, an extra fictional
  patient with an ambiguous identifier, contradictory observations, absent versus
  negative values, full timeline composition, unit/range preservation, note
  linkage, scoped source click-through, and multi-patient raw-source denial.
- Added `docs/CLINICAL_DATA_ACCESS.md` and updated README/architecture. No LLM,
  embedding, graph projection, model output, medical conclusion, or real patient
  data was introduced.

## Clinical-access verification ledger

Only commands actually executed are recorded.

| Command | Result |
| --- | --- |
| `timeout 90s .venv/bin/pytest apps/backend/tests/test_clinical_data_api.py -q` | Passed: 1 end-to-end FHIR + text + access/provenance/data-quality test in 1.67 seconds. |
| `UV_CACHE_DIR=/tmp/mage-med-uv-cache make check` | First run stopped at one Ruff import-order finding in the CLI; fixed mechanically. Final post-scope-isolation run passed Ruff/Prettier formatting, Python/TypeScript lint, strict mypy over 31 source files, TypeScript checks, 58 Python tests with 1 real-Neo4j smoke test deselected, 2 Vitest tests, contracts build, and Vite production build. |
| `MAGE_MED_DATABASE_URL=sqlite:////tmp/mage-med-clinical-access.sqlite ... alembic ... upgrade head; ... mage-med import-fhir ...; ... mage-med data-quality-report --dataset-id mage-med-synthetic-r4` | Passed: fresh SQLite upgraded through `0004_clinical_text`, 7 synthetic R4 resources imported, and the human report returned zero issues for the baseline fixture while explicitly warning that missing data is not a negative finding. |

## Implemented for Milestone 7

- Added explicit TXT, CSV, and JSON parsers with UTF-8, NUL, upload, per-note,
  row-count, metadata, timestamp, and note-type validation. No parser infers a
  patient from filenames or narrative content.
- Extended FHIR `DocumentReference` handling across `subject`,
  `context.encounter`, `date`, `author`, and `content.attachment`. Inline base64
  text and configured-root relative TXT files are supported; arbitrary URLs,
  traversal, symlink escape, missing/non-text/oversized/invalid files are recorded
  unavailable without fabricated text or network access.
- Added canonical original versus cleaned note text, content origin, source label,
  stable chunks, exact character offsets, optional section headings, and hashes.
  Migration `0004_clinical_text` upgrades existing notes and creates the chunk
  table with constraints and cascading note ownership.
- Added atomic/idempotent direct text imports. Canonical patient/encounter UUIDs
  are verified in SQLite; missing mappings stay unlinked, wrong-patient pairs
  clear both links, and a later verified mapping can link the stable note.
- Added `mage-med import-text`, `POST /api/v1/import/text`, patient-scoped note
  retrieval, and a combined clinical-context endpoint returning structured
  source summaries with linked unstructured notes/chunks.
- Added fixed-seed narratives covering consultation, progress, history and
  narrative types plus explicit conflict, negation, and stale-time cases. Every
  fixture says it is fictional synthetic fixture-generator text and not
  clinician-authored; no model generated it.
- Added parser, attachment sandbox, persistence, API, idempotency, mapping
  transition, wrong-patient, cross-modality retrieval, offsets/checksums,
  synthetic-manifest, and migration regression tests.

## Milestone 7 verification ledger

Only commands actually executed are recorded.

| Command | Result |
| --- | --- |
| `UV_CACHE_DIR=/tmp/mage-med-uv uv run pytest services/ingestion/tests apps/backend/tests packages/contracts/tests tests/test_synthetic_fhir_fixtures.py -m 'not neo4j_smoke' -q` | Passed: 53 focused tests in 17.07 seconds before the final fixture/API additions. |
| `UV_CACHE_DIR=/tmp/mage-med-uv make check` | First run stopped at 4 Ruff import-order/unused-import findings; fixed mechanically. Second run stopped at one strict mypy CLI union annotation; fixed without suppression. Final post-documentation run passed formatting, Python/TypeScript lint, strict mypy over 27 source files, TypeScript checks, 57 Python tests with 1 real-Neo4j smoke test deselected, 2 Vitest tests, contracts build, and Vite production build. |
| `sha256sum data/synthetic/clinical_text/*` | Passed; exact hashes are recorded in `data/manifests/synthetic_clinical_text.json` and verified by tests. |
| `MAGE_MED_DATABASE_URL=sqlite:////tmp/mage-med-text-cli-final.sqlite UV_CACHE_DIR=/tmp/mage-med-uv uv run alembic -c apps/backend/alembic.ini upgrade head` | Passed against a fresh SQLite database through `0004_clinical_text`. |
| `... uv run mage-med import-fhir ... --dataset-id mage-med-synthetic-r4 ...` followed by `... uv run mage-med import-text data/synthetic/clinical_text/synthetic_notes.json --dataset-id mage-med-synthetic-clinical-text --dataset-version 1.0.0 --synthetic --synthetic-seed 20261123` | Passed: FHIR imported 7 resources; text imported 4 linked notes. Repeating the text command returned the same import ID with `idempotent_replay=true`. |
| Python standard-library SQLite read-only count query against the CLI database | Passed: `(1, 1, 5, 5, 2)` for patients, observations, clinical notes, chunks, and manifests—one embedded FHIR note plus four direct notes, with no replay duplicates. |

## Implemented for Milestone 5

- Added the `services/ingestion` workspace package. `fhirclient==4.2.0` performs
  local FHIR 4.0.1 base model parsing for the seven allowed resource types;
  project invariants add deterministic IDs, coding, explicit-reference, scope,
  and provenance checks. Profile/implementation-guide conformance is explicitly
  `not_evaluated` and no certification is claimed.
- Accepts a FHIR R4 Bundle or individual-resource JSON. Bundle parsing retains
  `entry.fullUrl`, resource type/ID, exact resource JSON, and aliases for both
  `urn:uuid` and relative references. Duplicate/ambiguous aliases reject the
  document; unresolved or patient-inconsistent links are unusable, never guessed.
- Normalizes Patient, Encounter, Condition, Observation, MedicationRequest,
  AllergyIntolerance, and embedded-text DocumentReference into canonical
  Pydantic/SQLite records. Observation quantities and reference ranges retain
  source units. Missing optional fields remain absent.
- Added migration `0003_fhir_ingestion`, import validation metadata, exact
  per-resource outcomes, and source-to-normalized mappings containing each
  original resource. The assertion constraints now include the six repository
  instruction classes, including `clinician_rejected`.
- Added a transactional import service with stable UUIDv5 normalized IDs,
  checksum replay, stable updates for changed sources, and rollback. Exact replay
  returns the existing manifest; it creates no duplicate clinical rows. Stable
  identities are dataset-scoped, so equal relative FHIR IDs in unrelated
  datasets do not merge.
- Added `mage-med import-fhir`, `POST /api/v1/import/fhir`, and
  `GET /api/v1/imports/{id}`. Uploads enforce basename/extension/media-type/size
  limits, never persist the supplied filename, and never fetch external URLs.
- Added contract, parser, service, API, migration, sparse-field, rollback,
  bad-reference, unsupported-resource, invalid-coding, idempotency, and
  no-network-content tests. Added exact operational and Synthea guidance in
  `docs/FHIR_INGESTION.md`.

## Milestone 5 verification ledger

Only commands actually executed are recorded here.

| Command | Result |
| --- | --- |
| `UV_CACHE_DIR=/tmp/mage-med-uv uv lock` | Initial sandbox run failed because DNS/network access was blocked. Approved network retry passed and resolved 49 packages, adding exact pins for `fhirclient==4.2.0` and `python-multipart==0.0.20`. |
| `UV_CACHE_DIR=/tmp/mage-med-uv uv sync --all-packages --frozen` | Initial sandbox run failed on package download. Approved network retry passed. A subsequent `--reinstall-package mage-med-ingestion` passed after the new workspace source was added. |
| `UV_CACHE_DIR=/tmp/mage-med-uv uv run pytest services/ingestion/tests apps/backend/tests/test_fhir_import_service.py apps/backend/tests/test_fhir_import_api.py apps/backend/tests/test_migrations.py packages/contracts/tests/test_clinical_schemas.py -q` | Passed: 27 tests in 9.20 seconds. |
| `UV_CACHE_DIR=/tmp/mage-med-uv uv run ruff format .; npm run format` | Passed: Ruff reformatted 9 Python files and Prettier formatted the TypeScript contract; frontend files were unchanged. |
| `UV_CACHE_DIR=/tmp/mage-med-uv make check` | First run stopped at Ruff with 6 findings; fixed upload dependency annotation, import ordering, exports, and one unused import. Second run stopped at strict mypy with 13 narrowing findings; fixed without suppressions. Final post-regression run passed: format checks; Python/TypeScript lint; strict mypy over 23 files; TypeScript checks; 43 Python tests with 1 real-Neo4j smoke test deselected; 2 Vitest tests; contracts build; and Vite production build. |
| `MAGE_MED_DATABASE_URL=sqlite:////tmp/mage-med-fhir-cli-final.sqlite UV_CACHE_DIR=/tmp/mage-med-uv uv run alembic -c apps/backend/alembic.ini upgrade head` | Passed against a new database through `0003_fhir_ingestion`. |
| `MAGE_MED_DATABASE_URL=sqlite:////tmp/mage-med-fhir-cli-final.sqlite UV_CACHE_DIR=/tmp/mage-med-uv uv run mage-med import-fhir data/synthetic/fhir/r4/synthetic_patient_bundle.json --dataset-id mage-med-synthetic-r4 --dataset-version 1 --synthetic-seed 20261123` | First run passed with 7 imported resources, FHIR 4.0.1, `fhirclient` 4.2.0, and profile conformance `not_evaluated`. Second identical run returned the same import ID with `idempotent_replay=true`. |
| `sqlite3 /tmp/mage-med-fhir-cli-20261123.sqlite ...` | Not run: the `sqlite3` CLI is unavailable (`command not found`). The equivalent read-only query via Python's standard `sqlite3` module passed and returned `(1, 1, 7, 1, 1, 1)` for manifests, artifacts, mappings, patients, encounters, and observations. |
| `rg -n -i "(orthanc|pacs|dicom|kubernetes|kafka|postgres|fhir server)" ...` | Passed scope audit: matches occur only in repository exclusions or statements that no FHIR server is required. A network-client scan found no fetch/client calls in the importer. |

## Implemented for Milestone 3

- Added canonical schema version `1.0.0` Pydantic contracts for `Patient`,
  `Encounter`, `Condition`, `Observation`, `MedicationRequestSummary`, `Allergy`,
  `ClinicalNote`, `SourceArtifact`, `ClinicalAssertion`, and `ImportManifest`.
- Restricted modality to exactly `structured_clinical_data` and
  `unstructured_clinical_text`; FHIR R4 is a source format, not a modality.
- Added stable UUID IDs, source artifact/resource locators, patient/encounter
  links, event/recorded/import times, provenance/run metadata, assertion types,
  verification/lifecycle state, and assertion-type-aware confidence validation.
- Added SQLAlchemy models and Alembic revision
  `0002_canonical_clinical_model` with required source-artifact and import-manifest
  foreign keys, patient and encounter scope, indexes, enum/check constraints, and
  immutable source rows.
- Added TypeScript boundary types for the schema version, two modalities,
  assertion types, source references, provenance, and common clinical facts.
- Added a fixed-seed generator and committed FHIR R4 collection Bundles covering
  linked Patient, Encounter, Condition, Observation with UCUM unit/reference
  range, MedicationRequest, AllergyIntolerance, and embedded-text
  DocumentReference. Every resource is tagged `SYNTHETIC`.
- Added an intentionally unresolved `Observation.subject` fixture and a dataset
  manifest with SHA-256 checksums and expected validation outcomes.
- Documented how pinned local Synthea FHIR R4 output can later enter the same
  canonical model without requiring a FHIR server or real patient data.

## Current verification ledger

Only commands actually executed are recorded here.

| Command | Result |
| --- | --- |
| `UV_CACHE_DIR=/tmp/mage-med-uv uv run pytest packages/contracts/tests tests/test_synthetic_fhir_fixtures.py apps/backend/tests/test_migrations.py apps/backend/tests/test_persistence_models.py -q` | First two runs blocked at collection because `scripts` was not on pytest's import path; fixed with package marker and explicit project `pythonpath`. Third run found one missing assertion modality in test setup; corrected. Final focused run passed: 12 tests. |
| `UV_CACHE_DIR=/tmp/mage-med-uv uv run ruff format .; npm run format` | Passed: Ruff reformatted 5 Python files; Prettier formatted the TypeScript contract and confirmed frontend files. |
| `UV_CACHE_DIR=/tmp/mage-med-uv make check` | First run reached lint and reported seven `datetime.UTC` modernization findings; fixed mechanically. Second run reached mypy and reported the schema constant was typed as `str` instead of `Literal`; corrected. Third and final post-documentation runs passed formatting, Python/TypeScript lint, strict mypy (15 source files), TypeScript checks, 18 Python tests with 1 real-Neo4j smoke test deselected, 2 Vitest tests, contracts build, and Vite production build. |
| `sha256sum data/synthetic/fhir/r4/*.json` | Passed after final fixture generation: valid bundle `00fe9b4d...ebcdf`; deliberate invalid-reference bundle `0632ba2d...9f6e`. Full hashes are in the dataset manifest and verified by tests. |
| `alembic upgrade head; alembic check` against fresh temporary SQLite databases | First drift check correctly detected SQLite enum-reflection differences and two ORM index declarations missing relative to the migration. Metadata/comparison rules were corrected. The second fresh-database run passed: upgraded through `0002_canonical_clinical_model` and reported `No new upgrade operations detected.` |

## Prior Milestone 2 scope

Create a lean modular monorepo foundation with exact-pinned Python and TypeScript dependencies, FastAPI and React applications, shared health/error contracts, SQLite/Alembic wiring, real Neo4j readiness, one-service infrastructure, quality automation, CI, and a live frontend-to-backend-to-Neo4j smoke test. Do not pre-build ingestion, retrieval, agent, MCP, A2A, model, evaluation, or clinical functionality.

## Implemented in Milestone 2

- Added uv workspace packages for `apps/backend`, `packages/contracts`, and `services/knowledge_graph`; unused service/data modules were not created.
- Added an npm workspace for `apps/frontend` and the TypeScript side of `packages/contracts`.
- Implemented typed FastAPI settings, structured JSON logging, safe request-ID propagation, CORS, structured error envelopes, liveness, and readiness APIs.
- Implemented real SQLAlchemy/SQLite and official Neo4j driver readiness queries. Readiness returns HTTP 503 and an `unavailable` component when Neo4j cannot be reached.
- Added an Alembic baseline migration. It creates only Alembic version state; domain tables remain deferred to their owning milestone.
- Added a routed React/TypeScript/Vite/Tailwind application shell and system-status page using the real backend readiness API.
- Added unit tests for health/error behavior, SQLite connectivity, migration execution, Neo4j fixed-query behavior, and frontend response validation.
- Added a live smoke test that imports the frontend API client, starts a real backend process, and requires SQLite plus a real Neo4j query to pass.
- Added exact direct dependency pins, `uv.lock`, `package-lock.json`, `.env.example`, clinical/model-aware `.gitignore`, Make targets, README, one-service Neo4j Compose file, and GitHub Actions quality/smoke jobs.
- Documented optional local Ollama and MLflow 3.18.0 setup without adding either to application startup.

## Milestone 2 verification ledger

Only commands actually executed are recorded here.

| Command | Result |
| --- | --- |
| `UV_CACHE_DIR=/tmp/mage-med-uv uv lock` | Passed: resolved 42 packages under Python 3.11.15 and wrote `uv.lock` |
| `npm install --ignore-scripts` | Initial run failed correctly because TypeScript 7.0.2 violated `typescript-eslint`'s `<6.1` peer constraint; TypeScript was corrected to exact-pinned 6.0.3, then install passed and wrote `package-lock.json` |
| `UV_CACHE_DIR=/tmp/mage-med-uv uv sync --all-packages --frozen --offline` | Passed: checked 39 installed packages without network resolution |
| `npm ci --ignore-scripts --offline` | Passed: installed 156 packages; npm audit reported 0 vulnerabilities |
| `MAGE_MED_DATABASE_URL=sqlite:////tmp/mage-med-milestone2.db UV_CACHE_DIR=/tmp/mage-med-uv uv run alembic -c apps/backend/alembic.ini upgrade head` | Passed: upgraded an empty SQLite database to `0001_baseline` |
| `UV_CACHE_DIR=/tmp/mage-med-uv make check` | Passed: Ruff format (25 files), Ruff lint, ESLint, strict mypy (12 source files), TypeScript checks, 7 Python unit tests, 2 Vitest tests, contracts build, and Vite production build |
| `make neo4j-up` | Blocked in this environment: Docker CLI 29.1.3 is installed but the Docker Compose plugin is absent (`unknown shorthand flag: 'f'`) |
| `ruby -e '...YAML.load_file("infrastructure/compose.yaml")...'` | Passed: Compose YAML parses and contains exactly one service using pinned image `neo4j:2026.10.1-community` |
| `UV_CACHE_DIR=/tmp/mage-med-uv make smoke` with no Neo4j | Failed as designed after reaching the real backend: frontend received `not_ready`, SQLite `available`, and Neo4j `unavailable` |
| `docker run --rm --detach --name mage-med-smoke-neo4j --env NEO4J_AUTH=neo4j/mage-med-local --publish 127.0.0.1:17687:7687 neo4j:2026.10.1-community` | Passed after pulling the exact image; isolated local container started |
| `docker exec mage-med-smoke-neo4j cypher-shell -u neo4j -p mage-med-local 'RETURN 1 AS ready'` | Passed: returned `ready` = `1` after one expected initialization retry |
| `MAGE_MED_NEO4J_URI=bolt://127.0.0.1:17687 UV_CACHE_DIR=/tmp/mage-med-uv make smoke` | Passed: 1 live frontend-client Vitest and 1 independent backend-to-Neo4j pytest passed |
| `docker stop mage-med-smoke-neo4j` | Passed: temporary `--rm` container stopped and was auto-removed; no smoke container remains |

## Safety and data status

- No real patient records, reference corpus, medical findings, citations, agent
  output, or model output were added or generated. Committed patient-like content
  is deterministic fictional test data labeled `SYNTHETIC` in every resource and
  in its manifest.
- Health responses contain only component state, application version, sanitized detail, and opaque request IDs.
- Logs exclude request bodies, clinical content, connection credentials, and raw exception messages returned to clients.
- The frontend labels the application as a clinician-supervised research PoC and presents no diagnosis, recommendation, approval, metric, or clinical action.
- Ollama was detected locally but no model was selected, downloaded, or invoked. MLflow was not installed or invoked.

## Known limitations

- The local Docker installation lacks the Compose plugin, so `make neo4j-up` could not be executed here. The same pinned Neo4j image and credentials were exercised successfully through an isolated `docker run`, and CI defines a real Neo4j service.
- Current Starlette's synchronous `TestClient` and this sandbox's Python 3.11 event-loop thread-executor path hung even for a bare FastAPI app. Tests use current `httpx2` asynchronous ASGI transport and explicit lifespan instead; live uvicorn smoke coverage verifies the process boundary.
- Readiness still performs only two bounded constant connectivity checks. The graph
  schema/repository now exists, but automatic SQLite projection, agent workflow,
  review workflow, authentication, and reference retrieval do not. SQLite remains
  migration-owned and is not created during startup.
- The committed FHIR fixtures are checked for the supported R4 resource shapes,
  required fields, deterministic generation, and local reference resolution.
  `fhirclient==4.2.0` now performs local base-model structural validation. A full
  HL7 validator with profiles, implementation guides, and terminology services
  was not installed or run; comprehensive conformance is not claimed.
- The upload API is bounded and local-only but authentication and purpose-based
  authorization have not yet been implemented. It must remain on a trusted local
  development interface and must not be used with real patient data.
- Remote `DocumentReference` URLs are never resolved. Relative local TXT paths
  work only under an explicitly configured import root; without it they remain
  unavailable. Other local document formats are deferred.
- Patient UUID scope is enforced for the new read APIs, but user authentication,
  roles, and purpose-of-use authorization are later milestones. The API remains a
  trusted local synthetic-data PoC. Raw multi-patient source artifacts are denied.
- Data-quality contradiction detection is deliberately narrow: it flags differing
  source values for the same patient, terminology key, and event time. It does not
  decide which observation is clinically correct.
- The repository environment exposes an empty `.git` mount rather than a usable Git worktree, so Git status/diff verification was unavailable.

## Next milestone readiness

The requested Milestone 10 projection passes deterministic, real-Neo4j, CLI
replay, wrong-patient, and repository-wide quality gates. Milestone 11 can ingest
the separately governed reference corpus without changing SQLite's role as the
clinical source of truth. Full Milestone 8 still needs a committed canonical
multi-patient longitudinal dataset manifest and one documented from-empty-state
two-modality import command; that earlier gap remains explicit. The graph does
not project allergies because Allergy is absent from the approved core graph
schema, and the sync report makes that omission explicit. Persisted stale-
projection state/background scheduling, Milestone 6 optional structured CSV/JSON
adapters, FAISS, reference retrieval, agents, MCP, A2A, models, and evaluation
remain unimplemented.

## Milestone history

| Milestone | Status | Evidence |
| --- | --- | --- |
| 1 — Final scope and architecture documentation | Complete | Scope, architecture, 25 milestones, terminology, and exclusion checks passed |
| 2 — Reproducible repository and quality scaffold | Complete | Full quality gate and real frontend → backend → SQLite/Neo4j smoke passed |
| 3 — Shared contracts and domain vocabulary | Complete | Canonical versioned Pydantic/TypeScript contracts and validation tests pass |
| 4 — SQLite operational persistence | In progress | FHIR-owned transactions, idempotency, rollback, constraints, and migrations pass; general repositories/audit/patient-scope acceptance remain deferred |
| 5 — FHIR R4 local Bundle ingestion | Complete for requested scope | Real local parser/normalizer, CLI/API, SQLite mapping, regression suite, full quality gate, and actual CLI replay pass |
| 6 — Optional structured CSV/JSON adapters | Not started | Optional milestone was not required by the current request |
| 7 — Unstructured clinical text ingestion | Complete for requested scope | Four input paths, safe local attachment handling, chunks, cross-modality retrieval, actual CLI replay, and full quality gate pass |
| 8 — Synthetic dataset and import pipeline | In progress | Common patient access, two-modality timeline, scoped provenance, integrity reporting, and multi-patient regression pass; committed combined dataset workflow remains |
| 9 — Neo4j multi-tier schema and safe access | Complete for requested scope | Four tiers, constraints/indexes, typed safe repository, nonconfirmed semantics, deterministic tests, and clean real-Neo4j gate pass |
| 10 — SQLite-to-Neo4j patient projection | Complete for requested scope | Atomic canonical projection, source-only terminology, traceability, bounded scoped reads, CLI replay, and real Neo4j acceptance gate pass |
| 11–25 | Not started | See `docs/IMPLEMENTATION_PLAN.md` |
