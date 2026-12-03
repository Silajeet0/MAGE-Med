# MAGE-Med

MAGE-Med is a reproducible, clinician-supervised clinical decision-support research Proof of Concept. The current vertical slice includes the FastAPI/React foundation, canonical clinical contracts and SQLite models, both local ingestion paths, Neo4j, local CPU embeddings/FAISS, hybrid retrieval, grounded local generation, deterministic verification and a bounded custom workflow harness.

It is not a diagnostic system, does not prescribe or order treatment, and is not intended for production hospital use. Committed patient fixtures are explicitly fictional and synthetic; generated artifacts remain local and pending clinician review.

## Repository layout

```text
apps/backend/                 FastAPI composition, SQLite readiness, Alembic
apps/frontend/                Authenticated React/Vite/Tailwind clinical workbench
packages/contracts/           Shared Python and TypeScript health/error contracts
services/ingestion/           Local FHIR R4 parsing and canonical normalization
services/knowledge_graph/     Bounded four-tier Neo4j schema and repository
services/retrieval/           Local pretrained CPU embeddings and isolated FAISS indexes
services/generation/          Provider-independent local Ollama generation
services/verification/        Deterministic source/scope/consistency checks
services/agent_harness/       Bounded workflows, permissions, verification and review
services/mcp/                 One official SDK read-only MCP server/transport boundary
services/evaluation/          Reproducible research experiments, metrics and MLflow
data/synthetic/               Fixed-seed, explicitly synthetic FHIR fixtures
tests/smoke/                  Real backend-to-Neo4j smoke test
infrastructure/compose.yaml   One Neo4j Community service
scripts/smoke.sh              Live frontend → backend → Neo4j verification
docs/                         Scope, architecture, plan, and factual progress
```

The three specialized agents, genuine independent A2A service, account boundary,
review API and four-route workbench are implemented. The research runner compares
retrieval, temporal filtering, verification and harness controls, exercises full
protocol workflows and records actual measurements in local MLflow. Curated
reference research and clinical validation remain unclaimed.

## Prerequisites

- Python 3.11 or newer (CI uses 3.11)
- [uv](https://docs.astral.sh/uv/)
- Node.js 24 or newer and npm 11
- Docker with the Compose plugin for real Neo4j readiness and smoke checks

Copy `.env.example` to `.env` and change the local example password when appropriate. Never commit `.env`, clinical data, database files, model weights, or generated indexes.

## Install

```bash
uv sync --all-packages --frozen
npm ci
uv run alembic -c apps/backend/alembic.ini upgrade head
```

Semantic embeddings additionally require one explicit model download:

```bash
uv run mage-med cache-embedding-model
```

This caches the pinned Apache-2.0 `all-MiniLM-L6-v2` model locally. Runtime
inference is offline and CPU-only; missing weights return HTTP 503 without
substitute vectors. Patient-note indexes and licensed reference-document indexes
are stored separately. See [setup, APIs, model details and tests](docs/EMBEDDINGS.md).

Patient-scoped hybrid GraphRAG now combines SQLite facts, Neo4j traversal, FAISS
and keyword search at `POST /api/v1/patients/{patient_id}/retrieval`. It returns
verified source-linked evidence with vector-only, graph-only and hybrid modes,
without an LLM answer. See [retrieval setup and contracts](docs/RETRIEVAL.md).

Local source-grounded synthesis is available at
`POST /api/v1/patients/{patient_id}/synthesis`, with actual model availability at
`GET /api/v1/llm/status`. It validates cited source excerpts and always requires
clinician review. See [model setup, generation contracts and errors](docs/GENERATION.md).

Deterministic evidence checks are available at
`POST /api/v1/patients/{patient_id}/verification` and in synthesis responses.
They check source/citation identity, patient scope, time and missing/duplicate
information while keeping factual entailment subject to human review. The
versioned suite includes 34 synthetic cases; see [verification and evaluation](docs/EVIDENCE_VERIFICATION.md).

The lightweight harness exposes authenticated patient workflows at
`/api/v1/patients/{patient_id}/workflows`. Its deterministic `source_review`
workflow reads both modalities, verifies sources and pauses for human review.
Apply migration `0007_agent_harness` and configure a private
`MAGE_MED_HARNESS_API_TOKEN`; all harness routes also require an explicit matching
`X-Patient-Scope` header. See [harness setup, states, APIs and limits](docs/AGENT_HARNESS.md).

The single genuine MCP server is mounted at `/mcp`, using official `mcp==2.3.0`
Streamable HTTP. Five typed read-only tools connect to existing clinical/GraphRAG
services. The harness's `mcp_source_review` workflow uses actual SDK discovery and
invocation, independently enforced patient/tool permissions, deadlines and
evidence verification. Configure a separate private `MAGE_MED_MCP_SIGNING_KEY`.
Use `uv run mage-med mcp-inspect --patient-id <patient UUID>` against a running
backend to export actual discovered schemas and a content-free execution trace.
See [MCP setup, inspection, protocol tests and local authorization limits](docs/MCP.md).

The harness now registers exactly three specialized roles: **Clinical Context**,
**Medical Evidence** and **Verification**. Each runs independently, and
`three_agent_review` combines all three into a source-linked pending-review
packet over actual MCP/GraphRAG and canonical verification. These deterministic
agents require no LLM; Medical Evidence currently searches patient records/notes,
with external guideline/reference research still pending. See
[agent contracts, limits, API usage and tests](docs/SPECIALIZED_AGENTS.md) and
[the explicit role revision](docs/ADR_001_THREE_AGENT_REVISION.md).

Medical Evidence now runs independently over official A2A protocol 1.0 using
`a2a-sdk==1.3.1`. Start it separately with `uv run mage-med-evidence-agent`.
The main harness discovers its Agent Card, submits/continues real tasks and
validates structured artifacts; Context/Verification remain local. Its bounded
MCP reads still execute under main-harness permissions. Unavailable A2A produces
an error with no local fallback. See [A2A setup, security, traces and tests](docs/A2A.md).

After lockfiles exist, use the reproducible path:

```bash
make bootstrap
make db-upgrade
```

### Windows PowerShell

This workspace also supports native Windows tools without Make or Docker when
the documented local Neo4j and Ollama installations are available. From the root:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
. .\scripts\activate.ps1
uv sync --all-packages --frozen
npm.cmd ci
uv run alembic -c apps/backend/alembic.ini upgrade head
```

The activation script uses the existing `.venv` and repository-local tools under
ignored `var/` when present, with process-local caches and no global PATH edits.
Otherwise install the prerequisites above. In separate activated terminals run
`uv run uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log`,
`uv run mage-med-evidence-agent`, and
`npm.cmd --workspace @mage-med/frontend run dev -- --host 127.0.0.1 --port 5173`.
Configure private signing keys in your ignored `.env`, start actual Neo4j/Ollama,
and provision a local account as described in [DASHBOARD.md](docs/DASHBOARD.md).
Use `VITE_API_BASE_URL=` for the Vite same-origin proxy. Browser acceptance accepts
`MAGE_MED_CHROME_BIN` pointing to a real Chrome executable; activation detects the
usual Windows Chrome path. No service or model availability is simulated.

## Run locally

Start the only required infrastructure container:

```bash
make neo4j-up
```

In separate terminals:

```bash
make backend
make frontend
```

Open `http://127.0.0.1:5173` and sign in with a locally provisioned account.
The four-route workbench displays actual patient sources, workflow/review state,
service responses, graph data and protocol traces. Follow the
[dashboard setup and browser walkthrough](docs/DASHBOARD.md) to import the
synthetic case, create an account, prepare real retrieval and run the assistant.
Unavailable dependencies remain visible; no success or synthesis is simulated.

Backend, frontend, and Neo4j host ports are configurable through the `MAGE_MED_*` variables documented in `.env.example`. The smoke test uses `MAGE_MED_SMOKE_PORT` and defaults to loopback port 18000 to avoid development-server collisions.

## Verification

```bash
make format-check
make lint
make typecheck
make test
make build
make smoke
```

`make smoke` starts a real backend process and invokes the frontend's typed API client. The same backend readiness request executes `SELECT 1` through SQLAlchemy and `RETURN 1 AS ready` through the official Neo4j driver. It then runs an independent Python integration assertion against the same real Neo4j service. The smoke target must fail when Neo4j is unavailable.

The real Neo4j smoke path also applies the idempotent multi-tier schema, verifies
repeat upserts do not duplicate nodes, and proves cross-patient relationship
creation is denied. See [graph design](docs/GRAPH_DESIGN.md). SQLite-to-graph
patient projection is implemented by the Milestone 10 synchronizer.

Milestone 10 now provides the explicit projection command:

```bash
uv run mage-med graph-sync --rebuild
```

It atomically rebuilds the canonical patient projection from SQLite, preserves
source provenance and source-supplied terminology only, and exposes bounded
patient-scoped repository reads. See [graph synchronization](docs/GRAPH_SYNC.md).

## API behavior

- `GET /api/v1/health/live` verifies that the HTTP process can respond.
- `GET /api/v1/health/ready` checks SQLite and Neo4j and returns HTTP 503 if either fails.
- Every response includes `X-Request-ID`; safe caller-provided IDs are propagated.
- Errors use a stable JSON envelope and do not expose connection details or credentials.
- Application access logs are structured JSON and exclude bodies and clinical content.
- Patient reads expose bounded timeline, observation, note, and source-provenance APIs through a common domain service; see [clinical data access](docs/CLINICAL_DATA_ACCESS.md).

## Local FHIR R4 import

Apply migrations and import the deterministic synthetic Bundle:

```bash
make db-upgrade
uv run mage-med import-fhir data/synthetic/fhir/r4/synthetic_patient_bundle.json \
  --dataset-id mage-med-synthetic-r4 --dataset-version 1 \
  --synthetic-seed 20261123
```

The same service is exposed as `POST /api/v1/import/fhir`; status is available at
`GET /api/v1/imports/{id}`. Imports require local JSON, use bounded uploads, make
no network fetches, preserve original resources and mappings, and report
unusable/unsupported entries. Validation covers FHIR R4 base model structure and
project invariants, not full profile conformance or certification. See
[FHIR ingestion](docs/FHIR_INGESTION.md) for exact behavior and a Synthea example.

## Clinical text import and retrieval

TXT, CSV, JSON, and embedded or allowlisted-local FHIR `DocumentReference` text
enter the unstructured clinical-text modality. The importer preserves original
and cleaned text, verified patient/encounter links, source metadata, and exact
chunk offsets/checksums. It does not fetch URLs or infer identity.

```bash
uv run mage-med import-text data/synthetic/clinical_text/synthetic_notes.json \
  --dataset-id mage-med-synthetic-clinical-text --dataset-version 1.0.0 \
  --synthetic --synthetic-seed 20261123
```

Import the FHIR fixture first with dataset ID `mage-med-synthetic-r4` to establish
the patient UUIDs used by these notes. Missing/nonexistent patient links reject
by default; use `--allow-unlinked` only for intentionally unlinked documents.
Patient notes, their original/cleaned content and individual versioned chunks are
available through patient-scoped APIs. New chunks carry source offsets into both
cleaned and original note text. Apply migration `0005_text_structure` before
running this version; it preserves existing chunks as explicitly legacy.

See [clinical text ingestion](docs/CLINICAL_TEXT_INGESTION.md) for schemas,
configured-root rules, limits, timestamp semantics, and retrieval APIs.

## Local Ollama and research evaluation

The main `clinical_intelligence` workflow now connects patient history and notes,
the three agents, real MCP/A2A, GraphRAG, local synthesis and deterministic
verification into a persisted clinician-review packet. See
[clinical workflow](docs/CLINICAL_WORKFLOW.md) for prerequisites, authenticated
requests, limits and explicit failure states. It always pauses for review.

After the documented Neo4j/Ollama and cached-embedding setup, run the integrated
fictional case with `uv run python -m scripts.run_clinical_demo`. It creates an
isolated SQLite database, proves import replay, builds real projections, starts
owned backend/MCP and independent A2A workers, and saves the pending packet and
trace under `var/demo-runs/`. The runner uses no test doubles and exits nonzero
for blocked services or failed workflow/verification. The API also supports
nonblocking `start`, `status` and `result`; workflow access requires the configured
research-reviewer role and server patient grants (synthetic-only by default).

Local Ollama generation is implemented and checks actual model availability.
The deterministic `source_review` harness workflow can run without a model.

- `ollama serve` exposes the local generation service. Model weights require an explicit setup step; missing/unavailable models return errors without substitute answers. See [generation setup](docs/GENERATION.md).
- The evaluation runner uses pinned MLflow Skinny with a separate local SQLite store and allowlisted, content-free artifacts. A tracking server is unnecessary; general application-wide MLflow instrumentation remains a separate milestone gate.

Run fixed synthetic experiments with:

```bash
uv run mage-med-research --experiments 3 4 5 --output var/evaluation/offline-study
uv run mage-med-research --live --output var/evaluation/live-study
```

Use a fresh output directory. The live command requires real Neo4j, cached local
embeddings and Ollama; it starts isolated backend/MCP and independent A2A workers.
Exports include JSON, CSV, charts, failure summaries and exploratory uncertainty
intervals. Failed model calls remain failures. The chest X-ray experiment is
blocked because no compatible identified model and labeled dataset are present.
See [definitions, baseline settings and reproducible commands](docs/RESEARCH_EVALUATION.md)
and [actual execution results](docs/PROGRESS.md). No models are trained.

## Scope references

For real integration gates, browser patient isolation, service-outage probes and
CPU/read-query baselines, see [system testing](docs/INTEGRATION_TESTING.md).
`uv run python -m scripts.benchmark_system --repeats 10 --workflows --output <new-directory>`
exports actual measurements and a bounded seven-case synthetic workflow profile.
Use a separate Neo4j test instance; live tests rebuild/clean test projections.
DICOM and image-inference testing are not applicable to the current application.

- [PoC scope](docs/POC_SCOPE.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Implementation plan](docs/IMPLEMENTATION_PLAN.md)
- [Progress and actual verification](docs/PROGRESS.md)

## Authenticated local API

All clinical `/api/v1` routes now require a local account session with server-side
role/patient grants. Provision accounts with `uv run mage-med create-user` after
`alembic upgrade head`; passwords are prompted, and no default credentials exist.
Use `/api/v1/auth/login` for an expiring bearer session. Clinician, Researcher and
Admin permissions, typed API catalog, migration, demo and test compatibility are
in [API_AUTH.md](docs/API_AUTH.md). Public health probes remain content-free.
The previous configured harness token is no longer a server authentication path.
