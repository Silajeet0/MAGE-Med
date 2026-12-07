# MAGE-Med handoff - R9, 2026-12-05

**R9 local engineering verification and academic release preparation passed.
Stop after R9. No commit/tag/push/publication/deployment.** The next action is
owner review/authorization of the prepared candidate scope, not another recovery
milestone or clinical validation. Read FINAL_RELEASE_REPORT.md, FINAL_DEMO.md,
EVALUATION_RESULTS.md and FAILURE_ANALYSIS.md before further work.

## Checkout and architecture

Entry main e67fae6a60ffa7f207fbb76d02f272d30b75b0aa was clean and includes R8.
R9 source/docs/export changes are prepared for review; preserve their diff/index
and all private receipts. Original25 prompts/full R8 study were not replayed.
Two patient modalities only; FHIR R4 exchange; SQLite0010 canonical; Neo4j/FAISS
projections; three bounded roles, one MCP server, independent A2A Evidence; local
MiniLM/Ollama, canonical verification, explicit authenticated review and safe
MLflow/traces. Inference graph tier remains unpopulated; allergy graph omitted
while SQLite/evidence retains it. No clinical actions/training/new modality.

## Actual current evidence

R9 component suite592 passed/22 deselected,1452.76s; real live group22 passed/
596 deselected,674.91s. Focused post-fix startup/release tests 19 passed/16.50s;
counts overlap, do not sum them or mix historical counts. Frontend16 tests/types/
lint/format/build passed. Ruff/format299 files and strict mypy143 sources/four
release scripts passed; locks unchanged140 resolved/133 installed compatible.
Fresh 0010 upgrade/quick_check/FKs/Alembic drift pass. Remaining warnings:Vite
bundle762.90kB/239.21kB gzip, MLflow SQLAlchemy noload deprecation, Torch unused
distributed-redirect platform note. Exact commands/exits/JUnit in final report
and ignored var/r9-20261205. No skipped live dependency disguised as success.

Real Chrome report:
var/browser-smoke/b9f84c26-548b-4f25-9eb9-b7780acfa7c0/report.json.
Main30527e92-60fa-5ed3-8b12-bcc7737ac42c reached review then explicit authenticated
UI APPROVE/COMPLETED;19 steps/seven tools/six MCP/one A2A/three roles,12 patient
items/four references/twelve paths. Inference90.98s/execution152.00s. Actual
MLflow execution54a8596fa32542cda4ca5e1a895a7bcd and review
ff64db6ccd1a47b09e43a1daa400284c read back;75 trace events.
Incomplete case990674d2-1fa0-5e8b-a46b-d285f24dcdae remains AWAITING_REVIEW,
three missing entries/one indeterminate, no automatic approval; execution88.93s,
inference67.52s; MLflow0b49da3487184dcb9ba7dcf567e8b97f. Restricted actual
Clinician cross-patient read403, workflow count unchanged. Sources unchanged.
UI four routes, actual graph 75 nodes/163 edges, path/source/filter/zoom/isolation,
390px/named controls and inspected screenshots passed. No clinical adjudication.

## Small fixes and reproducible startup

Windows venv wrapper termination could leave the actual TCP server alive. The
small backend demo.worker change starts CPython's base executable with its venv
launcher contract, retaining the same prefix/packages while owning the realPID.
No privileged process-tree killing in final code. Real PID/prefix/package/closed-
socket regression plus current actual startup/demo pass. Earlier cleanup/test-
import/blocked-termination failures remain recorded; do not relabel them as passes.

scripts.start_local consolidates owned API/MCP, A2A, Vite; refuses occupied ports,
generates matched process-only keys if absent and stops only its children. It
does not reset data/migrate/download models or claim full readiness from health.
Bounded fresh startup18000/19001/15173 passed and all ports closed. Native graph
template infrastructure/neo4j-demo.conf.example and FINAL_DEMO.md reproduce a
separate synthetic-only loopback graph 27687/27474. Never aim cleanup/rebuild tests
at operator7687. Existing optional Compose ports now bind loopback.

Activate via process-only policy bypass and scripts/activate.ps1. Verified
Python3.11.18, Node24.22.3/npm11.16.0, Java21/Neo4j2026.10.1, Ollama0.40.18.
Current owned API/A2A/UI/browser workers exited; disposable native graph and local
Ollama remain session services. Recheck next session; not boot-persistent. Initial
sandbox model-manifest access required approved owned Ollama restoration outside
the sandbox using the same cache/profile, no weights downloaded/replaced. Never
print/commit credentials or private .env/setup files.

## Preservation, research and release

All 3608 recorded files and 27 complete operator tables unchanged; R9 creates fresh
SQLite/index/MLflow/accounts. Historical R8 remains302 measured observations,
separate302 derived rows are not new samples. Patient recall.65/.40/.50 and
reference 1/.25/.75 favor vectors; raw strict support remains0, matched coverage 0.
Original111 observations, failed generations/blocked imaging, zero-groundedness
audit, interrupted pilot/dependence/cold-start limits preserved. Safe public
aggregates/charts/checksums now live docs/results/r8-2.0.2; private raw receipts
stay ignored. Ten payload hashes/302-row correction sanity pass.

Owner selected MIT; source LICENSE added, other data/model/package attribution
preserved. Technical docs, current capability ledger and academic28-section
report/paper/viva/demo are prepared. No academic novelty, clinical accuracy,
general security or hospital readiness is asserted. Source additions must stay
in the reviewed release scope; Git staging is not a commit/publication. Use fresh
store/output IDs for new demonstrations; do not rewrite paused/historical evidence.
