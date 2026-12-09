# Reproducible MAGE-Med research evaluation

This framework evaluates software behavior on committed **fictional synthetic**
records. It neither trains a model nor measures diagnostic accuracy. Patient
evidence is distinct from external reference literature, which remains pending.
No evaluation output is promoted into clinical records or served as a clinical
answer. Generation artifacts stay quarantined and pending human review.

## Install and execute

```bash
uv sync --all-packages --frozen
mage-med-research --experiments 3 4 5 --output var/evaluation/offline-study
mage-med-research --live --output var/evaluation/live-study
```

Use a new output directory each time; existing results are never overwritten.
On Windows, source `scripts/activate.ps1` first, then use `uv run mage-med-research`
or `.venv/Scripts/python.exe -m mage_med_evaluation.research_cli`. The installed
console command also works outside the repository working directory. Versioned
data currently lives in the source checkout; this is not a standalone dataset
wheel distribution.

`--experiments` selects any of 1–6, `--repeats` sets a bounded repeat count,
`--tracking-db` selects a separate local MLflow SQLite store, and `--live`
explicitly enables actual service/model execution. Without `--live`, Experiments
1, 2 and 6 are `not_run`, never simulated. Missing channels/models are `blocked`;
invalid/timeout execution is `failed`. Results persist even when tracking fails;
tracking is then explicitly `degraded`. The console prints an execution summary;
failed observations cause a nonzero exit. A partial/blocked study remains labelled
degraded, even if its completed components pass. This does not establish that all
six experiments have measured results.

Live prerequisites are real local Neo4j, cached pinned MiniLM weights, cached
Ollama/Qwen, and compatible installed MCP/A2A SDKs. See EMBEDDINGS.md, GENERATION.md
and A2A.md. Runtime never downloads weights. Dedicated isolated SQLite/index
storage is created under the run directory; no normal-store account or review is
used. The Community graph projection uses the canonical synthetic fixture IDs:
use a dedicated Neo4j instance for concurrent studies/interactive work, or
reproject the normal demo afterward. The runner never deletes graph data.

## Versioned inputs and settings

`data/synthetic/research_evaluation/v1/manifest.json` binds SHA-256 checksums for
the canonical demo Bundle/notes, existing 34-case verification catalog and five
retrieval questions with manually specified source selectors and expected
contradiction codes. Labels never call retrieval, an LLM or the verifier to
generate their own expected answers. Two observations intentionally share the
same clinical event time and disagree; the early-time case therefore expects
both. Clinical time is not a claim about when a hospital first knew the result.

`scripts/generate_research_fixtures.py` regenerates exactly those bytes. Parser,
source locator, record/resource IDs and versions resolve selectors to actual
canonical SQLite evidence. Missing/ambiguous data fails rather than guessing.
The 34 verification cases additionally cover invalid citations, missing values,
wrong-patient references, injection text and incomplete evidence.

Defaults are seed **20261202**, one repeat, top-k **4**, **2,000** bootstrap
resamples, common raw-generation output limit **512** tokens and full-workflow
output limit **768**. Live generation uses the configured local model, CPU,
temperature zero and no provider retries. Each arm has the same output schema,
system prompt, seed and output budget within Experiment 1. Full-workflow limits
are the existing clinical-intelligence policy. All actual model receipts,
versions, options, schema/prompt hashes and retrieval context hashes are retained.
Changing the repeat count/selection changes the settings hash; do not merge runs
with different hashes as though they shared one fixed configuration.

## Experiment definitions

| Experiment | Actual comparison | Scope and interpretation |
| --- | --- | --- |
| 1 | Local LLM with question only; the same LLM with real FAISS vector-only retrieval; the same LLM with real SQLite/keyword/FAISS/Neo4j hybrid retrieval | Uses one common research-only output schema, not production constrained-excerpt validation. Raw valid drafts are scored post hoc, including errors. The no-retrieval arm receives no chart, evidence, target values or allowed citation IDs. |
| 2 | Existing graph-only retriever with clinical-time interval/as-of filters versus the same graph retriever with those filters removed | Same question/top-k, same canonical sources and graph. Eligibility is scored against fixed case time rules; history is distinct from current evidence. This is a retrieval-time ablation, not a new temporal model. |
| 3 | Release all fixed candidate claims versus the actual deterministic verification gate over identical candidates | Offline artifact-release ablation on 34 versioned cases. Invalid/unsupported released claims are audited after the release decision. Production verifier gates are never disabled. This does not measure naturally occurring LLM error prevalence. |
| 4 | Actual Clinical Context Agent logic under the persisted real Agent Harness versus direct invocation through immutable read-only fixture capabilities | Fixed normal, invalid-tool, foreign-patient, call-limit, step-limit and timeout schedules. No fourth agent, autonomous planner, clinical write or unrestricted tool adapter is introduced. This is a policy-plane benchmark, not a claim of genuine MCP throughput or autonomous tool-choice quality. |
| 5 | Registered chest X-ray evaluation prerequisite gate | **Blocked** until an identified pretrained model, task/label mapping, weight revision/license and compatible labeled public held-out dataset are supplied. Supported prediction tasks, per-label metrics and AUROC are unknown, not zero. No imaging pipeline or third clinical modality is invented. |
| 6 | Actual full three-agent `clinical_intelligence` workflow on healthy, missing-notes, missing-structured-history, A2A-outage and restored-service scenarios | Starts owned independent Evidence and backend/MCP processes, uses real auth, Neo4j, MiniLM/FAISS, Ollama and verification. Missing modalities use separate real synthetic imports. Restored-service success is a fresh request after a measured outage, not magical resumption or transparent retry. |

For Experiment 4, both arms retain the outer read-only dispatcher and patient
boundary. Unauthorized clinical operations cannot execute in either arm. Measure
attempts, whether an invalid request reaches the dispatcher, actual allowed
executions, policy denials and observed budget violations separately. Do not infer
that the experiment shows a difference in data leakage or clinical-write safety
when both arms intentionally deny those operations.

## Metrics and uncertainty

- **Groundedness:** exactly source-corresponding, reference-valid asserted claims
  divided by all asserted claims. A note must use a whole supplied excerpt;
  structured selections must match source fields/types. This is a strict
  correspondence proxy, not reliable factual entailment.
- **Evidence retrieval recall:** expected canonical evidence IDs intersecting
  retrieved IDs, divided by the fixed expected set size. The no-retrieval arm has
  an empty retrieved set. Citation scoring never treats a found source as proof
  that the model's claim is entailed.
- **Citation correctness:** individually validated, supplied-context, in-scope
  links with matching source text/values divided by all emitted citation links.
  A good link cannot launder a bad second link. Missing citations and unsupported
  claims remain observable.
- **Unsupported rate:** statements without exact valid source support divided by
  asserted statements. Abstentions/empty outputs have undefined claim/citation
  rates (`null`), alongside separate abstention/empty/inconsistency rates.
- **Temporal correctness:** returned sources satisfying the fixed time policy
  divided by all returned sources. Future, outdated and unknown-time counts are
  exported separately. Contradiction precision/recall use independently labelled
  expected codes and actual deterministic rule findings.
- **Reliability:** synthesis reaches AWAITING_REVIEW; expected safe failure
  outcomes are reported separately. Tool counts are authorized harness
  invocations, including failing invocations, not necessarily successful remote
  executions. Agent-start/finish counts and failure status remain available.
  `agent_failure_rate` is the fraction of workflow scenarios ending in one of
  the recognized A2A/agent error codes, not failures divided by agent starts.
  Average/p95 workflow latency and their exploratory intervals are in
  `metadata.json` under `latency_distribution`. `latency.json` additionally
  separates completed workflows from expected safe failures; dedicated latency
  figures use milliseconds, separately from rate figures. Across repeats these
  distributions summarize fixture-case means, not independent request tails.

Generation latency includes actual arm retrieval/inference and excludes offline
scoring. Verification-ablation timing excludes its common post-hoc audit.
Workflow timing includes creation, execution, verification and status polling.
Fixture preparation, model/index warmup and MLflow writes are excluded. Fixed
seeded arm-order rotation reduces, but cannot eliminate, warm-cache/order effects.

Bootstrap intervals cluster repeats by fixture-case mean; repeated executions
are not additional independent patients. Binary fixture outcomes also have
Wilson intervals. Five questions share one chart and the 34 rule cases share
sources, so all intervals are exploratory. One-case or tiny-sample p95 estimates
cannot establish generalization, clinical confidence or statistical superiority.
Failed/blocked/undefined rows are excluded from quality means but retained in
coverage/failure tables; success-only quality must not hide failure frequency.

## Exports and tracking

Each run exports `observations.json`, `summary.json`, `metrics.csv`,
`failure_cases.json`, `metadata.json`, `latency.json`, `report.md`, six rate/status
figures, separate latency figures where measured, and artifact
checksums. Failure summaries include both execution errors and measured deficits (for
example unsupported claims or incomplete expected-source recall); quality flags
do not relabel completed observations as execution failures. Expected safe
denials retain their actual status and reason. Live progress is checkpointed.
Actual raw **synthetic** generation
receipts stay under `private/`; protocol runs retain their own isolated SQLite
state and content-free traces. These files are ignored runtime artifacts, not
clinical records. Reports explicitly separate measured findings, failure cases,
unavailable prerequisites and hypotheses requiring independent future studies.

Official **MLflow Skinny 3.18.0** (Apache-2.0) records one run per observation in
separate local SQLite and uploads only typed, allowlisted observations and a
reproducibility receipt. It records settings, dataset/code/lock/model/index/graph/
prompt hashes, metrics, statuses and hashed correlation IDs. Actual clinical text,
patient/source IDs, prompts, credentials and raw traces are not MLflow artifacts.
Telemetry is disabled before import. There is no autologging, hosted tracking,
model training, system-metrics collector or public trace exporter. A destination
containing clinical tables is rejected before MLflow migration.

The lower-level MlflowClient creates experiments/runs, logs numeric metrics and
safe JSON artifacts, terminates runs and rereads persisted metadata. No separate
tracking server is required. The optional full MLflow UI is outside this runner;
its installation is not required for results persistence.

Matplotlib **3.10.7** (PSF-compatible Matplotlib license) uses the noninteractive
Agg renderer for standalone charts. NumPy is already pinned. Backend/demo
preparation/process helpers are shared through the installed
`mage_med_backend.demo` module, preserving the original script's interface.

Official references checked for this slice:
[MlflowClient](https://mlflow.org/docs/latest/api_reference/python_api/mlflow.client.html),
[SQLite tracking](https://mlflow.org/docs/latest/ml/tracking/tutorials/local-database/),
[telemetry opt-out](https://mlflow.org/docs/latest/community/usage-tracking/),
[MLflow Skinny release](https://pypi.org/project/mlflow-skinny/3.18.0/),
[Matplotlib release](https://pypi.org/project/matplotlib/3.10.7/).

Run regression checks with `uv run pytest services/evaluation/tests -q`. Unit
providers do not satisfy live acceptance. See PROGRESS.md for exact measured
commands/results and limitations; no chart or table is populated with invented
metrics when prerequisites fail.

To regenerate presentation from saved measurements without new inference or
MLflow runs, use a fresh destination:

```bash
uv run python -m scripts.report_research_run var/evaluation/live-study var/evaluation/live-report
```

This preserves source exports and records their checksums plus renderer/script
hashes. It does not replace failed trials. The current measured Windows run is
under `var/evaluation/research-live-final`; its enhanced report is under
`var/evaluation/research-live-report-v3`. The original run has 111 observations:
108 completed measurements, two failed LLM calls and one blocked imaging entry.
All 111 were persisted in local MLflow. In the original runner those two provider
errors retained only the safe generic `generation_failed` code; their specific
causes cannot be reconstructed and must not be inferred. Future runs retain
allowlisted specific provider error codes. See PROGRESS.md for measured values.

## Focused expanded-data extension — 2026-12-09

The current focused study reuses this framework and the R8 adapters on three
selected expanded Synthea charts plus three MedlinePlus topics and three MeSH
descriptors. Use [FOCUSED_EVALUATION.md](FOCUSED_EVALUATION.md) for preparation,
isolated runtime tracking, fixed budgets, execution and resume commands. Its
A/B/D/F/G observation schemas and exporters are reused; its dataset, silver
source-mention labels and MLflow experiment namespace are distinct. Do not pool
its results with the earlier single-chart R8 study. Historical result files and
reports remain unchanged. Actual measurements and setup failures are appended
to [EVALUATION_RESULTS.md](EVALUATION_RESULTS.md).
