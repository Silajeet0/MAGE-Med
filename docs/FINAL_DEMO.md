# Final demonstration and viva runbook

For a fresh clone, start with [STARTUP_AND_DEMO_GUIDE.md](STARTUP_AND_DEMO_GUIDE.md).
It supplies the full chronological installation, configuration, account/data
setup and complete UI/API/CLI tour. This older runbook retains the short
presentation and historical release-profile procedure; its dated success
receipts do not guarantee a new or expanded-data workflow will succeed.

Use fictional fixtures only. Structural expectations below are acceptance
conditions, not prerecorded clinical answers. Current actual execution receipts,
latencies and any blockers are in FINAL_RELEASE_REPORT.md. R8 plots are historical
measurements, clearly labeled when displayed. Nothing here authorizes a real
clinical action or describes the system as clinically validated.

## Preparation before the 5-10 minute presentation

Run installation/model preparation and checks before the presentation window;
cold CPU startup and generation can exceed ten minutes under memory pressure.
Do not claim a measured presentation-time guarantee. From a root PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
. ./scripts/activate.ps1
uv sync --all-packages --frozen
npm.cmd ci
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Cached models are required. If genuinely missing, explicitly run
`uv run mage-med cache-embedding-model` and `ollama pull qwen2.5:0.5b` beforehand;
the demo/tests never download weights or replace unavailable inference.
Use `ollama serve` in a separate local shell with cloud disabled and existing
cache. `ollama list` and the authenticated model API must show the actual
configured model. The original machine needed an approved out-of-sandbox owned
Ollama launch because its sandbox could not read the cached manifest; it reused
the same cache. This is not evidence of missing/corrupt weights.

### Disposable native graph, independent of operator data

The following creates a **new synthetic-only** loopback instance, not the
operator7687 graph. Existing native Neo4j2026.10.1/Java21 must be installed and
`NEO4J_HOME`/`JAVA_HOME` available (activation discovers repository-local tools).
Ensure27687/27474 are free; if an existing test instance is running, identify it
and use its known disposable configuration or stop only that owned instance.
Never delete/reuse an operator data directory.

```powershell
$demoGraphRoot=Join-Path (Get-Location).Path ('var/demo-graph/'+[guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path (Join-Path $demoGraphRoot 'conf') | Out-Null
$demoGraphConfig=(Get-Content infrastructure/neo4j-demo.conf.example -Raw).Replace('__DATA_ROOT__',$demoGraphRoot.Replace('\','/'))
Set-Content -LiteralPath (Join-Path $demoGraphRoot 'conf/neo4j.conf') -Value $demoGraphConfig -Encoding ASCII
$env:NEO4J_CONF=Join-Path $demoGraphRoot 'conf'
Start-Process -FilePath (Join-Path $env:NEO4J_HOME 'bin/neo4j.bat') -ArgumentList 'console' -WindowStyle Hidden -RedirectStandardOutput (Join-Path $demoGraphRoot 'stdout.log') -RedirectStandardError (Join-Path $demoGraphRoot 'stderr.log')
$env:MAGE_MED_NEO4J_URI='bolt://127.0.0.1:27687'
$env:MAGE_MED_RELEASE_ISOLATED_GRAPH='1'
```

Wait for the actual Bolt/HTTP started messages. This committed template matches
the bounded native configuration used for R9; authentication is disabled only
for this disposable loopback synthetic graph. It is not a deployment template
for real patient data. SQLite/application/MCP/A2A authorization stays enforced.

### Manual interactive data and application setup

Use a fresh local SQLite/index/tracking scope. Existing model caches are reused;
operator SQLite, indexes, pending reviews and historical evaluation data remain.

```powershell
$demoRoot=Join-Path (Get-Location).Path ('var/interactive-demo/'+[guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $demoRoot | Out-Null
$env:MAGE_MED_DATABASE_URL='sqlite:///'+(Join-Path $demoRoot 'app.sqlite')
$env:MAGE_MED_EMBEDDING_INDEX_ROOT=Join-Path $demoRoot 'indexes'
$env:MAGE_MED_RUNTIME_MLFLOW_DATABASE=Join-Path $demoRoot 'mlflow.db'
$env:MAGE_MED_RUNTIME_MLFLOW_ARTIFACTS=Join-Path $demoRoot 'mlflow-artifacts'
$env:MAGE_MED_MCP_TIMEOUT_SECONDS='120'
$env:MAGE_MED_A2A_TIMEOUT_SECONDS='180'
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
python -c "from mage_med_backend.demo import prepare,load_case; from mage_med_backend.config import Settings; print(prepare(Settings(),load_case()))"
$demoCase=Get-Content data/synthetic/clinical_demo/v1/manifest.json -Raw | ConvertFrom-Json
uv run mage-med import-reference-corpus data/reference/medlineplus-diabetes/1.0.0/manifest.json
uv run mage-med index-reference-corpus medlineplus-diabetes 1.0.0
uv run mage-med reference-graph-sync medlineplus-diabetes 1.0.0 --patient-id $demoCase.patient_id
uv run mage-med create-user --username demo-clinician --role Clinician --patient-id $demoCase.patient_id
python -m scripts.start_local --output (Join-Path $demoRoot 'session')
```

The preparer applies actual migrations, imports FHIR and notes twice to prove
idempotency, builds real patient vectors and synchronizes the selected graph.
It is intentionally for a fresh case/store; use ordinary idempotent CLI imports
for an already populated operator case. The reference commands validate real
source/license/checksum manifests. The password is prompted, never committed.
The starter runs owned API/MCP, independent A2A and Vite, logs actual storage
health, and stops only its children on Ctrl+C. It does not autostart/reset
Neo4j/Ollama or certify complete workflow readiness.

## Presentation sequence, approximately 5-10 minutes after preparation

1. **0:00-1:00, scope and availability.** State that data are fictional and
   outputs require review. Show actual API/storage health and separate model,
   corpus and projection status. Do not describe a healthy HTTP endpoint as proof
   of a working LLM/protocol workflow.
2. **1:00-2:00, patient and sources.** Open http://127.0.0.1:5173, log in, select
   the manifest patient. Inspect timeline, encounter, condition, conflicting
   laboratory values, medication/allergy and linked/embedded notes. Open original
   source locators/notes; distinguish event versus import time.
3. **2:00-3:00, actual graph.** Open Knowledge & Operations. Pan/zoom/fit,
   filter tiers, select a patient fact, follow its source and a concept/reference
   path. Explain source-supplied concepts, noncausal public associations and the
   explicitly empty inference tier. Do not present vector similarity as an edge.
4. **3:00-6:00, governed synthesis.** Ask **“Summarize HbA1c with reference
   context.”** Choose the reference-enabled workflow/current corpus version.
   Start it once. Show live actual Context/Medical Evidence/Verification steps,
   MCP events and independent A2A task. Await actual local inference; do not
   promise a particular output. If inference exceeds the window, show its running
   state and label any historical artifact used for explanation.
5. **6:00-8:00, evidence and human review.** Inspect patient versus public
   citations, exact excerpts, graph contributions, contradictions, missing data,
   unsupported/indeterminate findings and applicability limits. At
   AWAITING_REVIEW explicitly approve/reject the fictional test packet through
   the authenticated UI. Show the persisted history; approval is not clinical
   adjudication or a diagnosis.
6. **8:00-10:00, trace and measured research.** Inspect request/workflow/trace,
   MCP call IDs, A2A task, model/prompt and review lineage. Show actual local
   MLflow execution/review run references. Then label the R8 aggregate charts as
   historical measured comparisons: vectors outperform graph/hybrid here, raw
   strict support is zero, and the dataset is one dependent fictional chart.

## Automated complete demonstration and controlled failures

With the disposable graph/model ready, the following reuses the existing real
Chrome smoke and creates fresh SQLite/index/tracking/accounts at random paths:

```powershell
$env:MAGE_MED_NEO4J_URI='bolt://127.0.0.1:27687'
$env:MAGE_MED_RELEASE_ISOLATED_GRAPH='1'
$env:MAGE_MED_BROWSER_REFERENCE='1'
$env:MAGE_MED_RELEASE_DEMO='1'
$env:MAGE_MED_MCP_TIMEOUT_SECONDS='120'
$env:MAGE_MED_A2A_TIMEOUT_SECONDS='180'
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
python -m scripts.browser_dashboard_smoke
```

Release mode refuses an operator/default graph before importing/projecting.
Browser credentials enter Chrome only via stdin; they are not printed/exported.
The script verifies the four routes, backend source navigation, real graph
interaction, mobile390px, scoped access, actual synthesis and explicit test review.
The extended R9 checks save full private synthetic integration/trace/MLflow
readback receipts and two additional controlled scenarios:

- **A, incomplete/conflicting information:** the same fictional chart is asked
  about missing ketone measurements and conflicting HbA1c observations. Actual
  generation/verification must retain missingness and reach AWAITING_REVIEW;
  this case is not automatically approved. Sharing the chart is explicitly
  dependent evidence, not another independent patient or an accuracy study.
- **B, restricted access:** a genuine restricted Clinician session requests
  another synthetic patient's timeline. HTTP403 and unchanged workflow count
  demonstrate denial. No unauthorized clinical operation is executed.

The final report names the actual run directory. Inspect `report.json`,
`release-checks.json`, `release-main-integration.json`, `case-a-integration.json`,
`case-b-result.json`, screenshots and actual local MLflow artifacts. A failed
extra check makes the overall release demo failed even if the main UI succeeded.

## Troubleshooting and honest fallback

- Occupied ports: identify the existing owner; do not kill unrelated services.
  The starter refuses attachment to a pre-existing healthy listener.
- 401/403: login with a real account and matching current patient grant. Old
  HARNESS_API_TOKEN cannot authenticate HTTP. Denial is expected for case B.
- 503/stale projections: inspect the specific graph/model/index/corpus error.
  Rebuild only disposable projections explicitly; never delete operator data.
- Missing model: use the documented explicit cache/install step before the demo;
  the application must not generate canned text.
- Cold/slow CPU: prepare/cache ahead, avoid concurrent model workloads and show
  actual running/failure status. Larger time budgets remain bounded/configured;
  do not remove verification or authorization.
- MLflow pending/degraded: inspect actual lineage/delivery state and local paths.
  A tracking failure is distinct from model failure; HTTP5000 is not mandatory.
- Live dependency failure: disclose the blocked step, then open an explicitly
  labeled **historical** R8/R9 receipt/screenshot or public aggregate plot.
  Historical playback is not a live execution or a new measurement.

For exams, use VIVA_PREPARATION.md. Final functional/release status and exact
current test counts are in FINAL_RELEASE_REPORT.md, not inferred from this script.
