# Run the clinical intelligence dashboard

The workbench has four routes: Overview (`/`), Patient Explorer (`/patients`),
Clinical Assistant (`/assistant`), and Knowledge & Operations (`/operations`).
It reads the authenticated local API. There is no mock-data mode or default
account. Review decisions accept or close research packets; they never validate
a diagnosis or alter the source patient record.

## First setup

From the repository root, install the pinned environment and create a private
`.env` from `.env.example` if one does not already exist:

```bash
make bootstrap
make db-upgrade
```

Configure your local Neo4j connection and Ollama model in `.env`. Configure
separate private random `MAGE_MED_MCP_SIGNING_KEY` and
`MAGE_MED_A2A_SIGNING_KEY` values, each at least 32 characters. Share only the A2A
key with the independent Evidence service. HTTP login uses local accounts,
not the legacy `HARNESS_API_TOKEN`. See [account setup](API_AUTH.md).

Start Neo4j using `make neo4j-up` if Docker Compose is available, or your local
Neo4j installation. Start loopback-only Ollama with `OLLAMA_NO_CLOUD=1`.
Explicitly cache models during setup:

```bash
uv run mage-med cache-embedding-model
ollama pull qwen2.5:0.5b
```

These are the only model-download steps. See [embedding requirements](EMBEDDINGS.md)
and [local inference](GENERATION.md) for licenses, resource use and configuration.
For cold CPU execution, set MCP timeout to 120 seconds and A2A timeout to 180
seconds. The main workflow remains bounded and reports failures explicitly.

Import the versioned fictional case and project its graph:

```bash
uv run mage-med import-fhir data/synthetic/clinical_demo/v1/patient_bundle.json --dataset-id mage-med-synthetic-core-demo-v1 --dataset-version 1.0.0 --synthetic-seed 20261123
uv run mage-med import-text data/synthetic/clinical_demo/v1/notes.json --dataset-id mage-med-synthetic-core-demo-notes --dataset-version 1.0.0 --synthetic --synthetic-seed 20261123
uv run mage-med graph-sync --patient-id ab4420ba-b859-5f05-8f5e-3607684b9e9d
uv run mage-med create-user --username local-admin --role Admin
```

Choose your own password at the private terminal prompt. Admin can inspect
imports and prepare indexes. For a reviewer with narrower scope, provision a
Clinician account with `--patient-id ab4420ba-b859-5f05-8f5e-3607684b9e9d`.
No real patient records are needed.

## Start and inspect

In three terminals, from the repository root with the configured environment:

```bash
make backend
```

```bash
uv run mage-med-evidence-agent
```

```bash
make frontend
```

Open **http://127.0.0.1:5173** and sign in. Vite proxies `/api` to the backend
on port 8000; `MAGE_MED_BACKEND_PORT` can select a different port. Production
hosting must likewise route `/api` to FastAPI. An explicitly configured
`VITE_API_BASE_URL` requires the matching backend CORS configuration.

Before the first clinical run, build the patient's real FAISS index. Open
**http://127.0.0.1:8000/docs**, call `POST /api/v1/auth/login` with your Admin
account, use its token in **Authorize**, then execute
`POST /api/v1/patients/ab4420ba-b859-5f05-8f5e-3607684b9e9d/embeddings/indexes`.
This loads cached weights; it does not download them. Keep the token private.

1. In Overview, inspect actual imports and service responses. MCP connectivity
   is established by scoped workflow calls, rather than an unscoped health probe.
2. In Patient Explorer, choose Ada SYNTHETIC-Testpatient. Filter structured facts,
   open encounter-linked original notes, and inspect immutable source metadata.
   Patient name/ID search applies to the current page; pagination is explicit.
3. In Clinical Assistant, ask: “Summarize 4548-4 HbA1c and penicillin history from
   the supplied records.” Start the workflow and wait for its persisted state.
   CPU inference may take minutes. Inspect evidence links, conflict/missingness
   flags, model metadata and original output before an explicit review comment
   and decision. A revision request permits a fresh linked run.
4. In Knowledge & Operations, inspect real graph nodes/links and the selected
   run's agent tasks, authorized MCP calls, A2A events and trace. A spatial graph
   layout is deferred; the JSON inspector is real.

Sessions live only in memory and end on reload. Role/patient restrictions are
also enforced by the backend. Missing notes, graph, index, MCP, A2A or LLM remain
visible as missingness or failures; no substitute synthesis appears.

## Reproduce browser acceptance

With configured Neo4j, cached MiniLM, cached Ollama model and local Chrome:

On Windows, source `scripts/activate.ps1` first. It detects the usual Chrome
installation; alternatively set `MAGE_MED_CHROME_BIN` to its absolute executable
path. The smoke passes this path as a subprocess argument, including paths with
spaces, without shell evaluation. Linux retains `/usr/bin/google-chrome` as its
default.

```bash
uv run python -m scripts.browser_dashboard_smoke
```

The smoke creates isolated SQLite/index storage and a fresh synthetic Admin
account, starts owned API/MCP, A2A and Vite workers on unused ports, and uses real
Chrome through CDP. Credentials enter the browser driver only through stdin.
It opens original notes, starts actual inference, submits an explicitly labeled
automated research-test review, checks immutable history and unchanged sources,
inspects graph/protocol traces, checks accessible names/landmarks and tests
390-pixel layout overflow. Reports and screenshots remain under ignored
`var/browser-smoke/<uuid>/`. This test automatically submits a research decision
only in its isolated synthetic database, never in your normal app database.

Workers owned by the smoke are stopped afterward; Neo4j/Ollama remain externally
managed. Missing prerequisites produce a nonzero exit and an honest report.
No mock or protocol fallback satisfies this test. Run `npm test`,
`npm run typecheck`, `npm run build`, and `make check` for the other gates.
Regenerate clinical read DTOs from local OpenAPI with
`uv run python -m scripts.generate_ui_contracts` after contract changes.
