# Local operational MLflow — recovery R6

R8 dated execution/results are in [EVALUATION_RESULTS.md](EVALUATION_RESULTS.md)
and [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md). The new A-G study
reuses this local client with a fresh study-tracking.sqlite/artifact directory,
302 actual study runs and two real governed execution runs plus one explicit
synthetic-test review run. A separate2.0.2 analysis records302 derived rows for
a graph diagnostic correction; these are not new experimental samples. It
retains source-study hashes and original run references. Old studies/runtime
stores are not reset. Only fixed public labels,numeric metrics,hashed case IDs
and typed allowlisted recipes enter study telemetry; private source/draft
receipts stay outside it. Production and raw-study generation settings remain
distinct; use runtime lineage for production prompt/workflow versions.

Routine API workflows extend the existing evaluation tracking boundary. There is
one local MLflow implementation, no autologging, formal model registry, training,
hosted inference, collector or new monitoring service. Evaluation experiments
and their `record(...)` interface remain supported and are not renamed or reset.

`mage_med_backend.operations.mlflow.local_client` is the shared destination
boundary extracted from the earlier evaluation tracker: telemetry/system metrics
off before SDK import, explicit local SQLite URI, clinical databases rejected
before migration, local file artifact locations only. Evaluation and runtime use
the same official MLflow Skinny 3.18.0 client. The backend now declares that
already-locked dependency directly; no package versions changed.

## Configuration and delivery

Apply migrations explicitly before starting the API:

```bash
uv sync --all-packages --frozen
.venv/bin/python -m alembic -c apps/backend/alembic.ini upgrade head
.venv/bin/python -m uvicorn mage_med_backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

`.env.example` documents:

```dotenv
MAGE_MED_RUNTIME_TRACKING_ENABLED=true
MAGE_MED_RUNTIME_MLFLOW_DATABASE=var/mlflow/workflows.db
MAGE_MED_RUNTIME_MLFLOW_ARTIFACTS=var/mlflow/artifacts
```

SQLite migration `0010_workflow_tracking` adds delivery state and request links,
with foreign keys to the existing workflow store. A tracking marker commits in
the same transaction as each workflow checkpoint. The clinical ledger and
artifacts remain authoritative; no clinical source is copied into these tables.

One application worker projects settled executions in bounded batches of at most
16. MLflow writes run off the API event loop. Each dirty workflow revision or new
linked mutation request gets at most one automatic attempt. A newly committed
HTTP association invalidates an in-progress snapshot so the final response's
request ID is eventually included. Status reads do not generate delivery work.
Pending delivery survives restart. There is no unbounded tracking retry loop.

An MLflow write failure persists `degraded` and the fixed
`mlflow_unavailable_or_write_failed` category, retaining any partially created run
ID. Projection failures use `tracking_projection_unavailable`. A failure cannot
approve an artifact or roll back clinical execution. Fix the destination before
a subsequent workflow mutation; an unchanged failed delivery is not silently
retried on every poll/restart. Disabled tracking is explicitly `disabled`.
Historical workflows without a delivery record are `not_recorded`, not claimed
as newly tracked. No historical backfill occurs automatically.

## Metadata and lifecycle

Experiment `mage-med-runtime-workflows` contains separate execution and review
runs. `AWAITING_REVIEW` terminates the computational execution run as MLflow
`FINISHED`, with `review_state=pending`; it is not approval. A later authenticated
review creates a distinct review run with `execution_run_id`, including across
an API restart. Workflow state, review outcome and MLflow delivery status are
separate. A software-test rejection has workflow `FAILED/review_rejected`, a
successful review delivery and an explicitly rejected artifact. Dependency
failures remain failed executions with a dependency category, never success.

Actual metadata includes:

- workflow/definition/policy/capability/tool-contract fingerprints and versions;
- dataset manifest fingerprints and safe numeric dataset versions; exact
  reference corpus/version, manifest fingerprint and expected graph schema versions;
- used index IDs bound into a configuration fingerprint, actual index schema/type,
  embedding model/revision/dimensions/normalization/preprocessing;
- actual returned LLM identity/digest/provider, prompt version/hash, structured
  output schema version/hash, context counts/settings and retrieval configuration;
- measured stage/model durations, actual reported tokens and generation attempts;
- actual agent/MCP/A2A counts, failures/retries/timeouts, source correspondence
  counts, verification outcomes, workflow state and review decision.

Unknown model labels are represented by identity digests rather than exporting
arbitrary model-supplied strings. Known public model names are allowlisted.
Missing/invalid model digests are `unavailable`. Metadata for a failed generation
that never returned an identity/usage receipt remains absent; no configured
model or invented tokens replace it. Detailed failure codes remain in the
restricted workflow ledger; generic exports use categories and hashes.

`lineage.json` is a typed allowlisted projection. It contains no patient ID,
source IDs/spans, notes, clinical question, prompt body, model answer, review
comment, names, username, credentials or secrets. Citation/source correspondence
counts do not measure clinical accuracy or medical entailment. Hashes are
correlation/integrity aids, not a claim of formal de-identification.

## Inspecting a run

The Knowledge & Operations page shows actual execution/review MLflow run IDs and
tracking state for the selected authorized run. The existing local account and
patient-grant policy protects the lineage API. Use the installed Skinny client;
a full MLflow UI installation is not required:

```python
from pathlib import Path
from mage_med_backend.operations.mlflow import local_client

client = local_client(Path("var/mlflow/workflows.db"), Path("var/mlflow/artifacts"))
run = client.get_run("<execution-or-review-run-ID-from-Operations>")
print(run.info.status, run.data.tags, run.data.params, run.data.metrics)
path = client.download_artifacts(run.info.run_id, "lineage.json", dst_path="/tmp/mage-med-lineage")
```

Only sanitized operational metadata should be printed or exported this way.
Authorized detailed clinical artifacts stay in the existing clinical SQLite
store and patient-scoped APIs, not MLflow. Do not point tracking at that store.

## Actual acceptance and limits

The dated R6 section in PROGRESS.md records real commands, failures and results.
The genuine operator workflow exercised both patient modalities, patient and
reference GraphRAG, MCP, independent A2A, Qwen inference and deterministic source
verification. Its execution run was read back, then a different process handled
an authenticated rejection of that new synthetic software test artifact and
recorded a separate linked review run. No clinical approval was claimed, and
previous user review packets remained untouched.

Dedicated tests use genuine local MLflow/MCP/A2A with explicitly unit inference
to isolate canary/privacy/outage/failure/review behavior. Actual-model acceptance
is the separate operator workflow. Existing evaluation metadata tests still
exercise their original experiments. Previous-machine raw evaluation exports
remain absent as recorded in CROSS_MACHINE_HANDOFF.md; no historical metrics were
recreated. R7 visualization, R8 evaluation and R9 release remain separate work.

This is single-process local delivery, not a multi-worker exactly-once queue.
An interrupted upload retains its run ID and attempt marker; there is no claim
that a partial MLflow write succeeded. Operator correction/replay may be needed.
Expected graph schema versions are recorded from the existing migration catalog;
this is not an additional remote Neo4j schema audit. Filesystem/MLflow performance
can lag the clinical ledger; the UI exposes pending/degraded states.

SDK API reference checked before implementation:
[MlflowClient](https://mlflow.org/docs/latest/api_reference/python_api/mlflow.client.html).
Existing evaluation behavior is described in RESEARCH_EVALUATION.md.

## R9 current operational verification - 2026-12-05

The real reviewed main case and additional pending-review case are recorded in
FINAL_RELEASE_REPORT.md,with current SDK readback of execution and separate
review lineage. Main execution54a8596fa32542cda4ca5e1a895a7bcd,review
ff64db6ccd1a47b09e43a1daa400284c;case A execution
0b49da3487184dcb9ba7dcf567e8b97f. Trace counts75(with review)/74,persisted
actual MCP/A2A/inference/verifier identifiers and source checks were inspected.
These are current integration receipts,not replacements for historical R8
evaluation records or clinical validity. Raw/private synthetic views remain
under ignored var/browser-smoke;safe aggregate research exports remain separate.
