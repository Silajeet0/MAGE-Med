# MAGE-Med handoff — 2026-12-02

Read AGENTS.md, architecture, scope, plan and progress before changes. Preserve
all existing uncommitted work, including the user's AGENTS.md addition. No
commit/push/history rewrite or clinical-data deletion was performed.

## Current architecture

SQLite (migration 0008_local_auth) owns normalized sources, accounts, workflows,
immutable artifacts, review history and audit. Neo4j and pretrained MiniLM/FAISS
are rebuildable projections. Exactly three agents: Clinical Context and
Verification locally, Medical Evidence through an independent genuine A2A
service. The bounded harness owns authorized MCP reads, patient GraphRAG, local
Ollama synthesis, deterministic verification and research review transitions.
Reference-literature research, MLflow and clinical validity remain unclaimed.

All clinical HTTP APIs require local account sessions. Provision with
`uv run mage-med create-user` after migration; passwords are private prompts.
There is no default account, public signup or static-bearer HTTP bypass.
Clinician reads/runs/reviews granted patients; Researcher reads/runs granted
synthetic patients and cannot review; Admin manages setup/audit. Passwords use
salted scrypt; opaque expiring session tokens are stored only as hashes. Routes
and services refresh scope independently; MCP also checks current account grants.
See API_AUTH.md and ADR 003.

## Latest frontend slice — Milestone 22

Exactly four routes: Overview `/`, Patient Explorer `/patients`, Clinical
Assistant `/assistant`, Knowledge & Operations `/operations`. Login gates all
four, with in-memory sessions. UI reads actual imports, health, patients,
FHIR-derived timeline, encounter-linked notes, provenance, graph JSON and runs.
The assistant creates/starts `clinical_intelligence`, polls persisted states,
shows evidence-linked output, original generation/model receipt, verifier flags,
uncertainty, review history and real APPROVE/REJECT/REQUEST_REVISION actions.
Revisions create linked new runs. Graph spatial layout is explicitly deferred;
the bounded JSON inspector and agent/MCP/A2A trace are real.

Core locations: `apps/frontend/src/workbench/*`, `api/client.ts`, generated
`api/schema.ts`, `App.tsx`, `components/AppShell.tsx`, `styles.css` and Vite proxy.
Shared domain DTOs remain in `packages/contracts`; clinical read types regenerate
from local OpenAPI with `uv run python -m scripts.generate_ui_contracts`.
All untrusted text renders escaped. Resource keys/abort guards isolate patient,
run and filter responses. A real-browser unbound-fetch bug was fixed with a
receiver regression test. `.env.example` uses same-origin `/api` by default.

See **DASHBOARD.md** for exact model/import/account/index setup, three terminal
startup commands and four-screen walkthrough. Normal UI: `make backend`,
`uv run mage-med-evidence-agent`, `make frontend`, then http://127.0.0.1:5173.
Neo4j, cached MiniLM/FAISS and local cached Ollama are actual prerequisites.
Sources remain inspectable when generation dependencies are unavailable.

## Review semantics and retained work

Review decisions append atomically to the immutable artifact ledger with
reviewer identity, patient/run/review/report IDs, UTC time, comment and artifact
digest. Original model output is preserved. APPROVE completes a research packet
after source reverification; REJECT closes FAILED; REQUEST_REVISION closes the
original and allows a fresh linked run. Identical replay is idempotent; conflicting
replay/invalid transition denies. No decision medically validates a diagnosis or
writes to the patient record. Backend code: auth.py, api_catalog.py,
harness/service.py/store.py/routes.py and services/agent_harness/engine.py.

The earlier genuine Qwen demonstration `177acb3b-f46f-551c-84ac-8e4df4f51c98`
received an authenticated research APPROVE through the API, preserving sources
and original artifacts. Evidence remains in `var/demo-qwen-20261201/`.
`scripts/run_clinical_demo.py` still creates isolated synthetic storage and real
protocol workers, downloads no model, and automatically submits no review.

## Verification and next session

Final `UV_CACHE_DIR=/tmp/mage-med-uv make check` passed: formatting/lint, strict
mypy (99 files), TypeScript, **470 Python passed / 3 skipped / 8 deselected**,
**9 UI tests**, shared contracts and Vite build. Log `var/ui-quality-stable.log`.
Skipped model-cache tests and deselected live gates are not counted as passed.
New client/component tests use explicit doubles; real protocol/browser evidence
is separate. Original auth/MCP tests use real accounts; legacy domain tests keep
their explicit test-only auth fixture, not a production bypass.

Real browser acceptance passed with no doubles: run
`f41d945d-9e43-50bf-b300-672d5f391dcf` reached AWAITING_REVIEW and then
COMPLETED after a browser-submitted research APPROVE; one immutable review event
and unchanged source fingerprint were confirmed. Final report/screenshots:
`var/browser-smoke/8d612721-6689-4ec3-b602-df3eed53d4c8/`. Graph HTTP 200 and
actual graph-table rows, all four routes, named controls/landmarks and 390-pixel
overflow checks passed. Native graph temporal values initially broke the string
API field: the existing scoped JSON query now uses Cypher `toString`.
`test_graph_sync_live.py` validates the real projection against GraphView:
**1 passed in 14.55 s**; graph plus real-account regressions **11 passed in
16.32 s**. Final static checks, 9 UI tests and builds passed again after this
bounded fix. Broad Python checks were not repeated unnecessarily.
Owned test workers and isolated graph/model services were stopped; original host
services were preserved. `uv run python -m scripts.browser_dashboard_smoke` creates an
isolated synthetic database/account, uses Chrome CDP with real dependencies,
submits an explicitly labeled automated research-test review and verifies history
and unchanged sources. Reports/screenshots remain under ignored
`var/browser-smoke/<uuid>/`. Do not edit frontend files during this test: Vite hot
reload may intentionally clear its in-memory session. Prior interrupted runs and
local graph prerequisite failures are recorded honestly in PROGRESS.md.

Next milestone 23 is MLflow/privacy-safe tracking. Do not recreate completed
backend/auth/review/UI functionality. Continue to distinguish patient evidence
from external guidelines, review acceptance from clinical validation, and real
acceptance from isolated unit doubles. Keep model weights, secrets, runtime
artifacts and real records out of Git.
