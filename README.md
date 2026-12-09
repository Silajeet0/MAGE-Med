# MAGE-Med

MAGE-Med is a local, clinician-supervised research Proof of Concept for organizing
**structured clinical records and unstructured clinical text** into source-linked
review packets. Local FHIR R4 is the exchange format. Curated biomedical concepts
and public reference evidence are separate supporting knowledge, not a third
patient modality. There is no model training or autonomous clinical action.

R8 measured results, including weak retrieval/raw-generation findings, are in
[EVALUATION_RESULTS.md](docs/EVALUATION_RESULTS.md). Current engineering/demo
verification, exact test outcomes and release limitations are in
[FINAL_RELEASE_REPORT.md](docs/FINAL_RELEASE_REPORT.md). These reports do not
establish clinical validity, diagnostic accuracy or hospital readiness.

## Start here: a complete first-run demonstration

Follow the [self-contained startup and feature guide](docs/STARTUP_AND_DEMO_GUIDE.md)
for installation from a fresh clone, isolated configuration, real model/data
preparation, accounts, service launch, every UI route, API/CLI examples, optional
Synthea/MedlinePlus/MeSH ingestion, and shutdown/restart. It uses committed
synthetic fixtures for the main demonstration and explicitly records current
workflow limitations. No prior operator database or private dataset is needed.

## Architecture and features

React/TypeScript/Vite/Tailwind calls authenticated FastAPI/Pydantic APIs. SQLite
owns clinical sources, provenance, accounts, workflows and reviews. Neo4j holds
bounded patient/concept/reference projections; FAISS stores separate patient-note
and reference indexes. Pinned local MiniLM embeddings and Ollama synthesis feed
exactly three roles: Clinical Context, independent Medical Evidence over A2A,
and Verification. A custom harness owns scope, budgets, tool access and review;
the single genuine MCP server is mounted at the backend's `/mcp`.

The dashboard provides patient timeline/notes, source/evidence inspection,
interactive Cytoscape graph, actual agent/tool execution and explicit review.
Local MLflow and content-free traces join requests, workflows, MCP/A2A,
retrieval, generation, verification and review. [Architecture](docs/ARCHITECTURE.md)
and [security/limitations](docs/SECURITY_AND_LIMITATIONS.md) define the boundaries.

## Requirements and locked installation

Use Python3.11+, uv, Node24+ and npm11, Neo4j Community and Ollama with cached
models. The verified Windows machine uses Python3.11.18, Node24.22.3,
Neo4j2026.10.1/Java21 and Ollama0.40.18, CPU inference and about5.94GiB physical
RAM. This is an observed environment, not a measured minimum capacity guarantee.
Chrome is required for the browser smoke. Docker is optional if using the
existing Compose Neo4j service; native Neo4j is supported without containers.

From the repository root on Windows:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
. ./scripts/activate.ps1
uv sync --all-packages --frozen
npm.cmd ci
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -m alembic -c apps/backend/alembic.ini upgrade head
```

Activation reuses repository-local tools when present; otherwise install the
above prerequisites and use `uv run`/system Node. Do not overwrite an existing
`.env`, database or model cache. Both lockfiles are required. `--offline` may be
added only when package caches are populated. For Bash use `uv sync`, `npm ci`
and `uv run alembic -c apps/backend/alembic.ini upgrade head`.

## Models and environment

Download weights explicitly once, if missing:

```powershell
uv run mage-med cache-embedding-model
ollama pull qwen2.5:0.5b
```

Runtime/tests do not silently download or replace models. MiniLM uses revision
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`,384 normalized dimensions. Model
licenses, preprocessing and cache/index validation are in [EMBEDDINGS.md](docs/EMBEDDINGS.md)
and [GENERATION.md](docs/GENERATION.md). Record the actual Ollama digest; use
`MAGE_MED_LLM_MODEL_DIGEST` to pin it. No hosted inference or training is needed.

`.env.example` documents the database, graph/model endpoints, model/cache/index
paths, corpus allowlist, protocol keys/budgets and local tracking paths. Account
passwords are prompted by `mage-med create-user`; there is no default user.
The retired harness bearer does not authenticate HTTP. Independently launched
API/A2A processes need their separate matching private signing keys. The
consolidated starter can generate matching process-only keys when absent.

## Service startup

Start the configured native Neo4j instance and local Ollama first. The existing
optional container alternative is `docker compose -f infrastructure/compose.yaml up -d neo4j`;
use its configured credentials and preserve its volume. On native Windows,
activate the installed Java/Neo4j tools and set `NEO4J_CONF` to the intended
configuration before `Start-Process ... neo4j.bat console -WindowStyle Hidden`.
Never point tests at the operator graph. [FINAL_DEMO.md](docs/FINAL_DEMO.md)
contains a complete fresh disposable native configuration/launch sequence.

In a separate activated shell run `ollama serve` with cloud disabled and the
existing model cache. Then launch owned application services together:

```powershell
python -m scripts.start_local
```

This starts FastAPI/MCP8000, independent A2A9001 and Vite5173. It refuses occupied
ports, prints actual storage connectivity and stops only its children on Ctrl+C.
It does not reset data, migrate implicitly, download weights or start a second
MCP server. `--output <fresh-dir>` records logs; distinct ports are configurable.
For separate terminals use `python -m uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log`,
`python -m mage_med_a2a_evidence_agent.main` and `npm.cmd run dev --workspace @mage-med/frontend -- --host 127.0.0.1`.
Open http://127.0.0.1:5173 and log in with a provisioned account.

## Dataset import and reference preparation

For supplied Synthea datasets, use the isolated batch procedure in
[EXTERNAL_DATASET_INTEGRATION.md](docs/EXTERNAL_DATASET_INTEGRATION.md).
[DATASET_VALIDATION_REPORT.md](docs/DATASET_VALIDATION_REPORT.md) records the
separate Prompt 26 study and its actual limits; historical R8/R9 results remain.

The self-contained demo uses `data/synthetic/clinical_demo/v1/manifest.json`,
`patient_bundle.json` and `notes.json`. It contains Patient/Encounter/Condition,
two conflicting Observations, MedicationRequest, AllergyIntolerance and embedded
DocumentReference text plus linked additional notes. It is fictional and
source-labeled. The demo preparer migrates a **fresh** SQLite store, imports twice
to check replay, builds a real patient FAISS index and synchronizes the selected
disposable graph. Do not run that fresh-store replay assertion against an
already imported operator case. [FINAL_DEMO.md](docs/FINAL_DEMO.md) gives exact commands.

For ordinary explicit imports use `mage-med import-fhir <local.json>` and
`mage-med import-text <notes.json> --synthetic --synthetic-seed <manifest-seed>`
with the manifest's dataset ID/version. See [FHIR_INGESTION.md](docs/FHIR_INGESTION.md)
and [CLINICAL_TEXT_INGESTION.md](docs/CLINICAL_TEXT_INGESTION.md) for flags and
safe DocumentReference linkage. HTTP administration imports require Admin.

```powershell
uv run mage-med import-reference-corpus data/reference/medlineplus-diabetes/1.0.0/manifest.json
uv run mage-med index-reference-corpus medlineplus-diabetes 1.0.0
uv run mage-med reference-graph-sync medlineplus-diabetes 1.0.0 --patient-id <synthetic-patient-uuid>
uv run mage-med create-user --username demo-clinician --role Clinician --patient-id <synthetic-patient-uuid>
```

The actual corpus has five attributed public NLM documents/49 chunks. It is not
a guideline engine. [REFERENCE_CORPUS.md](docs/REFERENCE_CORPUS.md) records source
dates, licensing and hashes; [KNOWLEDGE_GRAPH.md](docs/KNOWLEDGE_GRAPH.md) explains
the graph and its unpopulated inference tier/allergy-projection limit.

## Demonstration and verification

Follow [FINAL_DEMO.md](docs/FINAL_DEMO.md) for the 5-10 minute presentation after
preparation. The automated isolated real-Chrome release profile is:

```powershell
$env:MAGE_MED_NEO4J_URI='bolt://127.0.0.1:27687'
$env:MAGE_MED_RELEASE_ISOLATED_GRAPH='1'
$env:MAGE_MED_BROWSER_REFERENCE='1'
$env:MAGE_MED_RELEASE_DEMO='1'
$env:MAGE_MED_MCP_TIMEOUT_SECONDS='120'
$env:MAGE_MED_A2A_TIMEOUT_SECONDS='180'
python -m scripts.browser_dashboard_smoke
```

Use only the disposable graph prepared as documented. The runner creates fresh
SQLite/index/tracking/accounts, uses actual pretrained inference/MCP/A2A and
tests UI review, missing information and forbidden access. Raw model wording is
not deterministic demo gold. A dependency failure is a real failed/blocked gate,
not permission to substitute prerecorded output as live.

## Tests and troubleshooting

```powershell
python -m pytest -m "not neo4j_smoke and not embedding_model and not ollama_smoke" -q
ruff check .
ruff format --check .
mypy
npm.cmd run format:check
npm.cmd run lint
npm.cmd run typecheck
npm.cmd test
npm.cmd run build
uv lock --check --offline
uv pip check
```

Explicit real-model/graph gates and exact current results are in
[FINAL_RELEASE_REPORT.md](docs/FINAL_RELEASE_REPORT.md). Do not run graph cleanup
tests against user data or pool historical/current test counts. R8's comparison
CLI is `python -m mage_med_evaluation.research_cli --suite r8 --live --output <fresh-dir>`;
it is not necessary to rerun that study during a presentation.

Health `/api/v1/health/live` proves application availability; `/health/ready`
checks SQLite/Neo4j only. Check model status, actual FAISS/source manifests,
corpus, real MCP/A2A workflow and MLflow lineage separately. HTTP5000 is not a
required MLflow service: runtime uses local SQLite/file tracking.401/403 requires
valid login/grants,503 requires the named dependency,409 can indicate stale
projection/source state. Missing weights, occupied ports, cold startup and
memory pressure are reported honestly; do not weaken safety gates to hide them.

## Research and licensing

[Academic report](docs/ACADEMIC_REPORT.md), [paper draft](docs/RESEARCH_PAPER.md),
[viva preparation](docs/VIVA_PREPARATION.md) and [failure analysis](docs/FAILURE_ANALYSIS.md)
state the claims/limits. Public aggregate plots/tables are under
`docs/results/r8-2.0.2`; private raw receipts remain ignored under `var/`.

Project source is [MIT licensed](LICENSE), selected by the owner for R9.
Dataset/corpus manifests, models and third-party packages retain their own
licenses and attribution. No NLM endorsement or clinical validation is implied.
No commit, push, publication or production deployment is performed by this setup.

For repeatable Synthea, MedlinePlus and MeSH imports, use the [unified dataset ingestion command](docs/DATASET_INGESTION.md).

Focused expanded-data evaluation commands, resume behavior and limitations are
in [docs/FOCUSED_EVALUATION.md](docs/FOCUSED_EVALUATION.md); measured results and
remaining workflow blockers are in [docs/EVALUATION_RESULTS.md](docs/EVALUATION_RESULTS.md).
