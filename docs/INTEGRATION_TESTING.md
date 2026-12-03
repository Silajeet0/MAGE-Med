# Integration, robustness and performance testing

This is a synthetic research-PoC validation profile for the two supported patient
modalities: structured records and clinical text. DICOM, image corruption,
chest-image inference and missing imaging are **not applicable** to this
application. No imaging capability or third modality is implied by a skipped
test. The separate chest-X-ray research entry remains blocked, as documented in
RESEARCH_EVALUATION.md.

## Reproduce the gates

Use the pinned environment (`uv sync --all-packages --frozen`, `npm ci`) and
explicitly cached MiniLM and Ollama weights. Source `scripts/activate.ps1` on
Windows. Do not edit application or test modules while a suite is running.

Start a **separate Neo4j test instance**, not the interactive application's graph:
live tests rebuild projections and clean up test nodes. Configure its own data,
logs, run and import directories, loopback Bolt/HTTP ports, disabled fleet
discovery/telemetry, and an operator-provisioned test password. `NEO4J_CONF` selects
the isolated configuration; the normal instance and operational SQLite are kept.
The current Windows run uses Bolt **17687**, HTTP **17474**, and ignored
`var/integration/robustness-20261202/neo4j/`. Neo4j's official CLI help and current
[directory configuration](https://neo4j.com/docs/operations-manual/current/configuration/file-locations/)
were checked. No container or extra distributed infrastructure is required.

```bash
# Ordinary component, protocol, authorization and failure-path regression.
uv run pytest -m 'not neo4j_smoke and not embedding_model and not ollama_smoke' -q \
  --junitxml var/integration/core-junit.xml --basetemp var/test-tmp/core

# In a separate shell, target only the isolated graph, then explicitly opt in.
# Set MAGE_MED_NEO4J_URI, USERNAME and PASSWORD to that instance.
# Set MAGE_MED_RUN_NEO4J_SMOKE=1, MAGE_MED_RUN_EMBEDDING_MODEL=1,
# MAGE_MED_RUN_OLLAMA_SMOKE=1. No weights are downloaded by these gates.
uv run pytest -m 'neo4j_smoke or embedding_model or ollama_smoke' -q \
  --junitxml var/integration/live-junit.xml --basetemp var/test-tmp/live

npm run format:check
npm run lint
npm run typecheck
npm test
npm run build
uv run python -m scripts.browser_dashboard_smoke

# Run after graph-cleanup tests and other model workloads finish.
uv run python -m scripts.benchmark_system --repeats 10 --workflows \
  --output var/integration/new-system-baseline
```

Use a fresh directory for each run. On PowerShell, use one line or backticks
instead of Bash backslash continuation, and set process variables with `$env:`.
The current live settings are CPU inference, seed **20261202** and **768** output
tokens. Service/model absence is an explicit failure, blocked channel or degraded
state; it is never substituted with canned outputs. Ordinary isolated unit tests
use declared test providers where appropriate. Genuine acceptance gates require
actual Neo4j, pretrained CPU weights, FAISS, official MCP/A2A transports and local
Ollama. The browser additionally exercises real local account authorization.

## Coverage map

| Category | Exercised checks | Main test locations |
| --- | --- | --- |
| FHIR | Valid/invalid Bundles, missing/ill-typed fields, duplicate resource aliases/imports, invalid event times, linkage and idempotency | ingestion `test_validation.py`; backend `test_fhir_import_service.py`, `test_fhir_import_api.py`; synthetic fixture tests |
| Clinical text | Empty/long/duplicate notes, missing patient/encounter links, offsets, unsafe attachments and provenance | ingestion clinical-text/structure tests; backend clinical-text/chunk tests |
| Graph | Duplicate projection, concepts, contradictory source assertions, scope denial and event-time queries | backend graph-sync and retrieval live tests; knowledge-graph repository tests |
| GraphRAG | Missing/stale channels, empty vectors/results, contradictory evidence, source changes, cross-patient provenance and invalid citations | retrieval tests; generation/verification tests; genuine hybrid and model gates |
| Inference | Offline cached CPU embeddings, reproducibility, missing weights, index reload and serialization, unavailable local LLM, response/queue deadlines and malformed JSON | embedding-model live tests; generation/ollama tests; full workflow probes |
| Agents | Permission/step/token budgets, timeout/cancellation, invalid result schemas, wrong scope/trace, A2A unavailability and signed-task rejection | harness, specialized-agent, MCP and A2A protocol tests |
| Workflows | Full review packet, inconsistent source histories, missing notes/history/labs, missing LLM, required review, real rejection/revision state transitions | intelligence/review/auth tests; browser; seven-case robustness profile |
| Frontend | Four routes, actual notes/timeline/graph/workflow, error/empty states, evidence anchors, patient switching and delayed-response isolation | frontend unit tests; actual Chrome script |
| Security | Unauthorized API/MCP calls, account grant revocation, patient isolation, untrusted source text and restricted clinical operations | real-account API tests; MCP/A2A security; harness and verifier tests; browser 401/403 probes |

Prompt-injection checks prove bounded parsing, schema and authorization behavior
on the tested cases; they do not establish universal LLM jailbreak resistance.
No prescribing, ordering or clinical-intervention capability is added for testing.

## Additional reproducible robustness profile

`benchmark_system --workflows` uses the genuine existing reliability runner with
an explicitly versioned **system-robustness-1.0.1** profile: healthy, missing notes,
missing structured history, A2A outage, restored A2A service, missing structured
laboratory observations, and unavailable Ollama. The original research default
five-case profile and its identifiers remain unchanged.

The initial 1.0.0 robustness attempt is retained under `system-probes/`: two
launches failed before worker logs were created, and the missing-lab case safely
stopped with `empty_patient_graph`. It queried the deliberately removed lab
concept. Version 1.0.1 uses fresh, distinct ports for each case and asks the
missing-lab case about available condition history plus missing laboratory
records. Its expected missingness flag is unchanged. It is a separately labeled
fixture correction, not replacement of the original failed observations.

Missing-data variants are distinct genuine imports, not clinical-record deletion.
The missing-lab case retains structured nonlab history and an explicitly synthetic
neutral note; it must expose `no_imported_records:observation_count`. Labs are a
structured subdomain, not an additional modality. Unavailable services use bound,
non-listening loopback ports for deterministic real connection failures. Recovery
is a fresh request after restoration. Successful generation stops at
AWAITING_REVIEW. The separate browser sends an explicit automated research-test
review to its isolated account/store; it is not human clinical validation.

The Chrome test delays an authentic backend note response before switching
patients. It does not replace the response with fixture data. It also checks a
restricted account's actual 401/403 responses and filtered patient listing,
resolved evidence anchors, mobile overflow and accessible control names.

## Measurements and interpretation

The baseline exports `baseline.json` and `baseline.csv`: actual setup time,
per-request latency, SQL statement counts, mean/p95, sample count, versions and
embedding revision/settings. It samples canonical SQLite snapshots, genuine CPU
encoding, vector-only, graph-only and hybrid reads. Warm serial samples of one
fictional chart are not a throughput/capacity test or population tail-latency
estimate. Cold projection setup and full workflow latency are separate measures.

Workflow receipts preserve real states, trace hashes, tool/agent counts and
expected outcomes; local MLflow records the typed workflow observations with a
distinct robustness-profile suite hash. No clinical text, credentials or raw
traces are sent to hosted services. Runtime artifacts and weights stay ignored.

Current findings and exact outcomes are recorded in PROGRESS.md and the ignored
run directory. Never reinterpret a skipped/deselected/unavailable gate as passed.
The final post-fix component run is `final-baseline/baseline.json`; the separate
seven-workflow run is `system-probes-v101/baseline.json`. Both are retained under
`var/integration/robustness-20261202/`, with `summary.json` and a performance chart.
Different runs show material latency variation; they are observations, not a
controlled before/after speed comparison.

## Corrections and remaining limits

The original small-chart snapshot used 60 SQL statements per call. Keeping source
and encounter objects strongly referenced for one SQLite read transaction reduces
this to 20, with an identical source fingerprint. This follows SQLAlchemy's
documented [session referencing behavior](https://docs.sqlalchemy.org/en/21/orm/session_state_management.html#session-referencing-behavior).
The cache never survives a request; tests verify bounded growth and visibility of
source changes on the next snapshot. This is a query-count reduction, not a claim
that LLM-dominated workflow latency improved by the same percentage.

Graph views formerly followed shared concept provenance to foreign sources and
used a shared node's last-imported source identifier. Patient source/mapping and
relationship filters now prevent those paths and choose provenance from the
requesting patient's own mappings. Root nodes also deduplicate. A genuine
legacy-query replay on two explicitly distinct patients returned five foreign
source references; the fixed repository returned zero. Tests also cover a shared
Bundle containing a concept belonging only to the other patient, and real-account
graph API access/denial. No stored graph IDs or public DTO shape changed.

Owned worker startup rejects occupied listeners before launch, limits readiness
to loopback HTTP, validates bounded startup deadlines and returns explicit safe
errors. Fresh per-case ports avoid reusing a closing worker's endpoint. The
preflight check is not an OS-level atomic port-ownership guarantee; a competing
process can still race a subsequent bind. It never kills an unrelated listener.

Research receipt generation previously labeled the main workflow as 1.0.0 while
its actual registered/wire version was 1.1.0. New receipts use the same version
constant as registration, and unknown versions default to null. Historical
exports are preserved: their actual workflow states/receipts remain authoritative;
the old metadata label is an erratum, not a different executed workflow or a
change to past numerical results. No clinical wire contract or migration changed.

Small dependent synthetic charts, a small CPU LLM and source-correspondence
verification do not establish clinical validity, factual entailment, universal
prompt-injection resistance or production capacity. Earlier comparative baseline
draft failures remain documented; integration success does not resolve them.
Application-wide MLflow/tracing roadmap gates and reference-corpus research
remain distinct from this validation of the implemented patient-evidence scope.
