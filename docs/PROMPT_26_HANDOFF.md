# Prompt 26 handoff - 2026-12-08

## Stop instruction and checkout

The user stopped further implementation and testing because the Codex usage
limit is nearly exhausted. Work will continue on another machine/account.
Only handoff documentation and read-only status inspection followed that request.
Do not start experiments, import more patients, approve packets, commit or push
until the user explicitly resumes work. Preserve the entire working tree.

HEAD is `15ccabee98231a2611b5e06f91caee818b523b1c`; changes are uncommitted,
including untracked source files. A draft importer/inventory and four modified
files already existed at session entry; the combined changes must be preserved.
No implementation restart or original R8/R9 evaluation replay occurred.

Read AGENTS.md, this document, PROGRESS.md, HANDOFF.md,
EXTERNAL_DATASET_INTEGRATION.md and DATASET_VALIDATION_REPORT.md first.
The latter report predates the last frontend/graph fixes in a few paragraphs:
final frontend tests are **18**, and final UI inspection **v6 passed**. The
saved receipts and `data/manifests/synthea/v1/validation_summary.json` contain
those final facts. Editorial consolidation of that older report remains pending.

## Completed parts of Prompt 26

- Audited actual parser, importer, CLI/API, graph, vector and reference-package
  code. FHIR normalizes Patient, Encounter, Condition, Observation,
  MedicationRequest, AllergyIntolerance and DocumentReference. Bundle entries
  are read locally; transaction verbs are not executed. Notes support the
  established TXT/CSV/JSON and embedded/safe-local DocumentReference paths.
- Inventoried and checksummed all **5,002 supplied Synthea files**, plus two
  supplied reference XMLs. Raw artifacts were not changed or replaced.
- Inspected all patient JSON inventories and validated ten representative
  patients using the actual importer, initially in a temporary dry-run store.
- Implemented/reused a configurable, resumable batch CLI: directories, patient
  limit, dry-run, progress, per-file errors, dataset binding, manifests,
  idempotency, graph synchronization, genuine embeddings/index checks and timings.
- Added bounded compatibility fixes for untagged synthetic provenance,
  Bundle-local Medication coding and coded/component-only Observation values.
  Panels are lossless labeled JSON in value_text, bounded at 16,384 characters;
  importer/transformation version is 1.1.0. No SQLite migration was added.
- Imported ten patients into an isolated SQLite database, synchronized their
  real Neo4j projections and built/reloaded/queried genuine patient FAISS indexes.
  Replay reused all ten imports and all ten patient indexes.
- Compared CSV patient identifiers and supplementary row counts without importing
  CSV records. Every expanded FHIR observation occurrence matches a CSV row by
  patient, encounter, first source code and UTC time. Remaining CSV-only rows
  are QOLS/DALY/QALY exports, not independently imported clinical records.
- Inspected embedded notes before standalone text. Standalone text was not
  imported without explicit identity mapping, preventing duplicate/unlinked notes.
- Ranked whole-population conditions, medications and laboratory concepts and
  produced a 60-candidate reference-acquisition/coverage report.
- Executed genuine patient-only and reference-enabled clinical workflows using
  MCP, independent A2A, all three roles, local Qwen and deterministic verification.
  Source resolution, MLflow SDK readback and correlated traces were checked.
- Final real Chrome inspection passed graph rendering, node/source inspection,
  reference-path highlighting, tier/relationship/time filters, expansion, zoom,
  four routes, named controls and the 390px/no-overflow check. No packet approval
  or new inference occurred during the final inspection.
- Preserved original demo data and historical evaluations. Recorded exact
  commands, failed attempts, limitations and repeat/full-import instructions.

## Actual ingestion and population status

The supplied cohort has **111 synthetic patients**. Only **10** were imported;
the remaining **101 were not imported**. There are no real patients in this study.

| Isolated SQLite content | Actual count |
| --- | ---: |
| Patients | 10 |
| Encounters | 878 |
| Conditions | 611 |
| Observations | 10,783 |
| Laboratory-category subset of observations | 7,850 |
| Medication requests | 872 |
| Allergies | 22 |
| Embedded clinical notes | 878 |
| Note chunks | 1,862 |
| Normalized clinical records, including notes | 14,054 |
| Original resource mappings | 23,716 |
| Patient source artifacts / import manifests | 10 / 10 |
| Existing curated reference documents / chunks | 5 / 49 |

Store: `data/processed/synthea/cohort.sqlite`, Alembic0010. Last saved integrity:
quick_check `ok`; foreign-key violations 0; encounter/patient mismatches 0;
non-synthetic clinical rows 0; duplicate note source IDs 0.

**9,662 selected unsupported resource entries remain preserved raw, not
normalized**: Procedure, DiagnosticReport, Claim, ExplanationOfBenefit,
SupplyDelivery, Immunization, Medication, MedicationAdministration, ImagingStudy,
Device, CarePlan, CareTeam and original FHIR Provenance. The Medication dependency
can still supply validated coding to MedicationRequest. These omissions are
explicit limitations, not completed clinical-domain adapters.

Full-cohort observations: 28,149 resources, including 14,785 laboratory-category
resources; component expansion gives 44,803 occurrences, all matched to CSV.
CSV has another 3,267 rows: 1,089 each for QOLS, DALY and QALY. All 111 patient IDs
match CSV. Repeated business identifiers (6,826 occurrences) are confined to
ExplanationOfBenefit; ambiguous Bundle-local aliases were zero.

## Neo4j and FAISS

- Real isolated Neo4j readback: **14,453 nodes**, including three schema-migration
  nodes, and **41,753 relationships**. Clinical nodes include 10 Patient,
  878 Encounter, 611 Condition, 10,783 Observation, 872 Medication and 878
  ClinicalNote. Other nodes include 349 ClinicalConcept, 15 SourceArtifact,
  five EvidenceDocument and 49 EvidenceChunk.
- All 14,032 patient-tier nodes have source/provenance/ingestion properties;
  all 14,022 non-Patient nodes also have clinical event times. Patient birth
  dates remain separate. Cross-patient patient-tier edges: zero.
- Allergy nodes are not in the existing graph schema; all 22 allergies remain
  in SQLite/evidence. The inference graph tier remains unpopulated.
- The original 256MiB graph heap hit the 179.2MiB transaction-memory ceiling on
  the largest selected chart. Preserved-data restart with **512MiB max heap**
  passed all ten projections; atomic replacement/limits were retained.
- **10 patient indexes / 1,862 genuine normalized 384d MiniLM vectors**;
  patient FAISS payload totals **2,860,482 bytes**, excluding manifests/SQLite.
  One separate reference index has 49 vectors. Total embedding-index rows: 11.
- Index root: `data/processed/synthea/indexes`. Production patient vectors remain
  note-only; structured facts contribute through structured/keyword/graph channels.
- View-only fixes retain validated saved reference paths within the existing
  80-node budget and prevent overlapping UI polls. They do not alter clinical
  retrieval ranking, graph contents, authorization or model budgets.

## Workflows, failures and review boundary

Three workflows executed on two distinct imported patients, with one additional
created-but-unexecuted record. Do not count these as four independent clinical
experiments or a clinical evaluation.

| Workflow | Actual state |
| --- | --- |
| `9fcf1110-b74a-5aa7-abe4-0eafce461010` | FAILED, no_vector_evidence; 74.04s; five MCP calls, no A2A task or model call |
| `2c4a60c7-ecfd-5d46-9589-92e77673fe0d` | AWAITING_REVIEW; patient-only; 204.00s total, 126.37s inference |
| `2b82af17-cb6e-5816-ab2f-0bde294228fd` | PENDING/not_run; browser history false-positive prevented start |
| `5d14a746-92e5-5e23-83f2-4beb168dd2a6` | AWAITING_REVIEW; narrative-focused reference follow-up; 194.48s total, 84.09s inference |

Each successful case used all three roles, six real MCP calls and one independent
A2A task. The mixed package has both patient modalities, four public chunks and
12 reference paths. Patient-only/reference source-link checks numbered 36/38
(checks can repeat the same source URL); source fingerprints were unchanged.
Trace events: 71/74, each with one correlated trace/workflow ID. Local MLflow
execution runs `592cf46ceecf4ce1bb405e9ab52e3cd5` and
`eb40b4c2f1034d64ae10dae4e76ce9cc` read back FINISHED. Tracking completion is not
clinical acceptance. **No approval was performed.**

The initial short reference question failed despite vector-channel availability
because no vector candidate survived the bounded fused result set. The gate was
not removed. One narrative-focused follow-up passed; preserve that adaptive
history and do not claim general workflow reliability or superiority.

Private receipts: `data/processed/synthea/workflow-v1`, `workflow-v2`,
`workflow-v3`, and `ui-inspection-v1` through `ui-inspection-v6`.
The final UI receipt is **ui-inspection-v6/report.json: passed**, new workflows 0,
review action none. Earlier UI attempts exposed history/trace selection, cold
Vite readiness, polling overlap, crowded reference nodes and expansion-readiness
issues; their failures were retained. Screenshots were actually inspected.

## Actual verification already completed

Do not rerun these now. Counts overlap and must not be summed.

| Command/group | Actual result |
| --- | --- |
| `python -m pytest apps/backend/tests/test_graph_sync.py apps/backend/tests/test_fhir_import_service.py apps/backend/tests/test_fhir_import_api.py apps/backend/tests/test_clinical_text_service.py apps/backend/tests/test_synthea_compatibility.py services/ingestion/tests packages/contracts/tests/test_clinical_schemas.py tests/test_dataset_inventory.py tests/test_reference_catalog_audit.py -q --tb=short --junitxml data/processed/synthea/final-focused-tests.xml` | 106 passed, 229.70s; no skips/failures |
| `python -m pytest apps/backend/tests/test_synthea_compatibility.py tests/test_dataset_inventory.py -q --tb=short --junitxml data/processed/synthea/boundary-regressions.xml` | 14 passed, 19.39s; overlapping group, two added boundary cases |
| `python -m pytest apps/backend/tests/test_graph_explorer.py -m 'not neo4j_smoke' -q --tb=short --junitxml data/processed/synthea/graph-view-regressions.xml` | 7 passed, 2 live-cleanup gates deselected; 1.87s; real cohort UI verified separately |
| `ruff check .`, `ruff format --check .` | Passed; 311 Python files formatted at final check |
| `mypy` | Passed, 144 source files |
| `mypy scripts/ingest_synthea.py scripts/audit_reference_coverage.py scripts/validate_external_dataset.py` | Passed, three scripts |
| `npm.cmd run format:check`, `lint`, `typecheck`, `test`, `build` | Final 18 tests/five files passed, 2.19s; all commands passed; retained bundle warning, 762.97kB/239.24kB gzip |
| `node node_modules/prettier/bin/prettier.cjs --check scripts/dashboard_browser_smoke.mjs` | Passed |
| `uv lock --check --offline`, `uv pip check` | 140 resolved / 133 installed compatible; locks/dependencies unchanged |
| Controlled batch dry-run and replay | Ten validated; final replay reused all ten imports/indexes, no degraded/unattempted files |
| Final real Chrome UI inspection | Passed, v6; existing packet remains AWAITING_REVIEW |
| Historical preservation | 3,782 original files and 27 complete operator tables unchanged; historical results/demo/reference Git diff zero |
| Final raw integrity | 5,004 original Synthea/reference files unchanged; saved check at 2026-12-08 10:48:35 UTC |

The last background metadata/final-integrity command completed with exit0; its
output was retrieved read-only after the stop request. No new test was started.

## All created or modified repository files

Combined modified tracked files (not all changes originated in this session):

```text
.gitignore
README.md
apps/backend/src/mage_med_backend/graph_explorer.py
apps/backend/src/mage_med_backend/graph_sync.py
apps/backend/src/mage_med_backend/importing/service.py
apps/backend/tests/test_graph_explorer.py
apps/backend/tests/test_graph_sync.py
apps/frontend/src/workbench/ui.tsx
apps/frontend/src/workbench/ui.test.tsx
docs/ARCHITECTURE.md
docs/FHIR_INGESTION.md
docs/GRAPHRAG.md
docs/HANDOFF.md
docs/IMPLEMENTATION_PLAN.md
docs/PROGRESS.md
docs/REFERENCE_CORPUS.md
packages/contracts/src/mage_med_contracts/clinical.py
scripts/dashboard_browser_smoke.mjs
services/ingestion/src/mage_med_ingestion/normalization.py
services/ingestion/src/mage_med_ingestion/validation.py
```

New/untracked repository files to transfer with the working tree:

```text
apps/backend/src/mage_med_backend/dataset_inventory.py
apps/backend/tests/test_synthea_compatibility.py
scripts/audit_reference_coverage.py
scripts/ingest_synthea.py
scripts/validate_external_dataset.py
tests/test_dataset_inventory.py
tests/test_reference_catalog_audit.py
docs/BIOMEDICAL_REFERENCE_ACQUISITION.md
docs/DATASET_VALIDATION_REPORT.md
docs/EXTERNAL_DATASET_INTEGRATION.md
docs/PROMPT_26_HANDOFF.md
data/manifests/synthea/v1/manifest.json
data/manifests/synthea/v1/validation_summary.json
```

Generated local artifacts also require deliberate transfer: all of
`data/processed/synthea/` and `data/manifests/local/synthea/`. They are Git-ignored.
The processed tree contains databases/indexes, run reports, XML catalog audit,
CSV comparisons, integrity receipts, JUnit, traces, MLflow, screenshots, logs,
Neo4j configuration and `debug_observations.py` (a local diagnostic, not a CLI).
`source-snapshot-v1.zip` preserves 18 changed code files (67,528 bytes); it is not
a substitute for the full working tree/docs or an attestation of every earlier
development revision. Final implementation hashes are in validation_summary.json.

## Running and interrupted processes

Read-only process snapshot after the stop request found:

- Java PIDs **5100 and 6876**, started around 09:44 UTC: isolated Neo4j restart
  launched for this task, last configured Bolt27687/HTTP27474, 512MiB max heap.
- Ollama PID **17660**, started 09:14:55 UTC, last configured localhost11434.
- Java PID **11740**, started 08:30 UTC, predates this work; do not terminate it
  as part of dataset cleanup.
- No Python or Node processes were present in that snapshot. Owned API/A2A/Vite
  validator processes finished their cleanup. Browser cleanup is recorded by the
  completed runners; unrelated user Chrome processes were not terminated.

These are process observations, not a fresh service-health test. Nothing was
stopped or restarted after the user's stop instruction. PIDs are machine-local.
Earlier interrupted importer/catalog/browser attempts remain documented in local
receipts; the PENDING workflow above is a database record, not a running worker.

## Partial, pending and intentionally unrun work

1. **New-machine portability is unverified.** Do not assume copying source alone
   transfers ignored data, indexes, model caches or historical studies. Do not
   copy a running Neo4j store as ordinary files; prefer rebuilding a separate
   graph projection from the transferred SQLite or a fresh controlled import.
2. **Absolute operational paths need care.** dataset.json binds output to the
   original absolute source_root. The validator also derives the SQLite location
   from a saved manifest's absolute output_dir. On a different root, do not
   blindly edit provenance or delete those safeguards. A fresh isolated output
   and new run manifests are the safe existing command path; a reviewed portable
   resume/path adapter is pending if continuing the transferred store in place.
3. **Raw reference ingestion is not implemented/completed.** MedlinePlus XML has
   1,017 English topics/2,033 total; MeSH has 31,110 descriptors. They were audited,
   not converted to new clinical evidence. Existing five-document/49-chunk corpus
   was reused. New health-topic/MeSH inputs need curated exact spans, metadata,
   permission evidence and scoped license adapters. Literature was absent.
4. **Full remaining cohort is not run.** The executable command is documented;
   do not run it automatically. Unsupported domains, note-only patient vectors,
   missing allergy records, source license/version gaps and query-dependent
   vector-result failure remain limitations.
5. **MIMIC was not supplied.** No MIMIC/NDJSON integration or compatibility result
   is claimed; it is not a mandatory dependency.
6. Finish editorial alignment of DATASET_VALIDATION_REPORT.md with final UI v6,
   graph-view regression and final 18 frontend tests. No new experiments are
   needed merely to correct that document from saved receipts.

## Required datasets and dependencies on the next machine

Transfer immutable `data/raw/synthea/` (fhir, csv, metadata, notes, text,
text_encounters) and `data/raw/reference/` (MedlinePlus/MeSH XML; literature empty).
Preserve `data/synthetic/`, `data/reference/medlineplus-diabetes/1.0.0`, public
manifests, ignored detailed manifests and the processed cohort/study receipts.
For historical preservation, also retain original `var/evaluation/`, operator
SQLite/tracking stores, `var/embedding_indexes/`, and `docs/results/`. Do not
overwrite them with the external cohort. Transfer credentials only through the
operator's private process; never commit .env or tokens.

Use Python3.11+, uv and existing uv.lock; Node24+/npm11 and package-lock.json;
Neo4j Community/Java21 or the supported existing deployment; local Ollama and
Chrome for browser verification. Observed versions: Python3.11.18, Neo4j2026.10.1,
Ollama0.40.18. Pretrained MiniLM revision
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41` (Apache-2.0, 384 dimensions),
Qwen2.5:0.5b digest
`a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`.
Caches are under `var/embedding_models` and `var/ollama_models` on this machine.
Recreate the environment from locks; a copied Windows .venv is not portable.
Runtime/tests never silently download weights. Generator seed43, reference date
2026-12-01/end2026-12-08 are supplied; generator Git commit, full generation
properties and export-license attestation remain unavailable.

## Exact commands after the user explicitly resumes

Do not execute this section during the stop/handoff turn. From the new repository
root in PowerShell, after transferring data and reviewing local configuration:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
. ./scripts/activate.ps1
uv sync --all-packages --frozen
npm.cmd ci
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
```

Use --offline for package installation only if the corresponding caches exist.
Set up a fresh isolated 512MiB synthetic graph on27687 using the exact native
configuration block in EXTERNAL_DATASET_INTEGRATION.md; do not target operator7687.
Start local Ollama with transferred cached weights separately. For reproducible
ten-patient validation at a different root, use new outputs rather than weakening
the old dataset binding:

```powershell
python -m scripts.ingest_synthea --dataset-dir data/raw/synthea --output-dir data/processed/synthea-transfer-check --manifest-dir data/manifests/local/synthea-transfer-check --patient-limit 10 --dry-run
python -m scripts.ingest_synthea --dataset-dir data/raw/synthea --output-dir data/processed/synthea-transfer-check --manifest-dir data/manifests/local/synthea-transfer-check --patient-limit 10 --graph-uri bolt://127.0.0.1:27687
$importManifest=Get-ChildItem data/manifests/local/synthea-transfer-check/*.json | Sort-Object LastWriteTime -Descending | Select-Object -First 1
$receipt=Get-Content $importManifest.FullName -Raw | ConvertFrom-Json
if ($receipt.status -ne 'passed' -or $receipt.dry_run) { throw 'Controlled import has not passed' }
$env:MAGE_MED_NEO4J_URI='bolt://127.0.0.1:27687'
python -m scripts.audit_reference_coverage --population (Join-Path $receipt.output_dir 'population.json') --reference-dir data/raw/reference --output-dir ('data/processed/reference-audit-'+[guid]::NewGuid().ToString())
python -m scripts.validate_external_dataset --manifest $importManifest.FullName --output-dir ('data/processed/cohort-validation-'+[guid]::NewGuid().ToString()) --browser --reference-question 'Summarize the chief complaint and history of present illness with HbA1c reference context.'
```

Those commands repeat previously exercised capabilities; new-machine outcomes
and exact model output remain unverified until actually run. Inspect existing
receipts first to avoid unnecessary inference. If using a properly restored
original path layout, the read-only inspection command is:

```powershell
python -m scripts.validate_external_dataset --manifest data/manifests/local/synthea/5977d6a1-9564-4e32-b2a4-d50077f7812c.json --output-dir ('data/processed/ui-resume-'+[guid]::NewGuid().ToString()) --browser --inspect-workflow 5d14a746-92e5-5e23-83f2-4beb168dd2a6 --tracking-dir data/processed/synthea/workflow-v3
```

Do not use that old manifest blindly at a different absolute root. Reference
curation is the next substantive unfinished task, not another full evaluation.
After a later deliberate scale-up decision and controlled validation, the
original-layout full-cohort command is:

```powershell
python -m scripts.ingest_synthea --dataset-dir data/raw/synthea --all-patients --graph-uri bolt://127.0.0.1:27687
```

It replays the ten and adds the remaining101; it was **not executed**. For the
fresh transfer-check profile, retain its --output-dir/--manifest-dir flags.
No full raw-reference ingestion command is supplied because no accepted new
curated reference package exists. Keep the clinician-review boundary and all
negative/historical evidence intact.
