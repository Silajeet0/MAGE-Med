# Focused expanded-data evaluation — 2026-12-09

This study reuses the R8 ranked-source metrics, descriptive summaries, MLflow
allowlist/exporter, all-source FAISS baseline, patient GraphRAG adapter,
deterministic EvidenceVerifier, ProtocolSession and reliability scenarios.
The additive adapter is `mage_med_evaluation.focused`; it introduces no new
agent, protocol, inference provider, database migration or evaluation platform.
Historical studies retain their original files and metric definitions.

## Frozen subset and limits

Three previously imported Synthea charts represent smaller (358 evidence
items), medium (474) and larger (925) histories within the ten-chart imported
cohort. The raw supplied population is larger; this is a purposive software
sample, not a representative clinical population. The questions concern gingival
disease, essential hypertension and prediabetes. Both actual structured records
and linked note chunks are present in every selected chart. The isolated SQLite
backup retains ten patients; only the selected three enter retrieval evaluation,
and the workflow test account receives only the smaller chart's grant.

The adapter extracts three English MedlinePlus health topics (266, 34, 5784) and
three English MeSH descriptors (D010510, D006973, D011236) from the supplied XML,
using the existing safe parser and immutable package publisher. Reference data
remain separate public knowledge; no additional patient modality is introduced.

`manifest.json` freezes source/database hashes, code/lock hashes, source
fingerprints, corpus versions, questions, labels and settings before execution.
Patient relevance uses exact terminology-display or note-term containment;
reference relevance uses corresponding-document chunk membership. These are
**silver source-mention targets**, without clinician relevance, entailment or
reference-applicability annotation. No retrieval result, verifier or LLM creates
its own expected labels. Selection uses chart size and source availability;
there are no held-out patients, clinical outcomes or independently curated gold
answers. Six reference documents provide topic coverage, not corpus completeness.

Execution uses one repeat, patient top-k 4, channel limit 12, reference top-k 4
per corpus, three questions, 18 explicit verifier probes, five paired A2A
comparisons and at most five full workflows initially. The existing workflow
and tool deadlines remain enforced. There is no parameter search, model
training, automatic weight download or automatic clinician approval.

## Comparisons

- A / modalities: structured-only, text-only and combined patient retrieval under
  the same hybrid fusion. The same both-modality target set measures coverage;
  `relevant_evidence_recall` additionally uses the eligible modality's target
  set. Filtering happens before vector ranking/final fusion. The production
  graph channel still uses its bounded initial candidate pool; this is a
  retrieval candidate ablation, not reingestion or a model-level modality study.
- A / retrieval: vector-only, graph-only and hybrid over identical canonical
  patient sources. The reused R8 vector baseline embeds all source types for
  fairness; production patient vectors remain note-only. Graph seeds remain
  lexical; graph results are never replaced with keyword results on failure.
- B: identical patient hybrid results versus those results plus separately
  scoped reference retrieval. Both arms reserve four patient and four results
  per reference corpus (12 slots); unused reference slots remain empty in the
  patient-only arm. Cross-corpus MRR/NDCG are undefined. Added reference coverage
  has extra retrieval cost and does not demonstrate better clinical answers.
- D: matched release/gate probes derived from real selected canonical sources:
  exact fact, exact quote, deliberately wrong field, corrupted quote, foreign
  patient and missing citation. Corruptions are explicitly labelled test inputs,
  never ingested clinical facts or fabricated model outputs. Raw release is an
  offline ablation; production gates stay enabled.
- F/G: existing genuine independent A2A versus direct bounded role execution;
  two full reference workflows (MedlinePlus and MeSH), then healthy patient-only,
  deliberately unavailable A2A and restored-service workflows. Protocol/runtime
  traces and MLflow lineage establish which boundaries actually executed.
  Recovery is a fresh request after outage, not transparent task resumption.

## Reusable commands

Run from the repository root in the locked `.venv`; cached pinned MiniLM and
Ollama/Qwen must already exist. Activate the environment first on Windows and
use `python` instead of `.venv/bin/python`. Sources must already exist at the
paths in the adapter; this study does not import the full population/catalog.
Use a **new** output directory for a new study. Preparation stages the six
immutable patient-index files needed by the selected charts, checking source
and destination hashes. The helper can also repair an interrupted staging step:
`python -m scripts.stage_focused_indexes --output <study-directory>`. It refuses
conflicting destination files and preserves originals.

```bash
.venv/bin/python -m mage_med_evaluation.focused --help
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 MAGE_MED_NEO4J_URI=bolt://127.0.0.1:39687 .venv/bin/python -m mage_med_evaluation.focused --prepare --output var/evaluation/focused-expanded-20261209-batched
```

Runtime MLflow environment variables below are required to keep the reused
patient-reliability helper separate from operator tracking. On PowerShell, set
`$env:MAGE_MED_RUNTIME_MLFLOW_DATABASE` and
`$env:MAGE_MED_RUNTIME_MLFLOW_ARTIFACTS` to absolute paths within the study, and
set the remaining environment variables before invoking `python`.

Start a dedicated empty graph on loopback39687, using the already pinned image:

```bash
docker run --detach --name mage-med-focused-evaluation-batched-20261209 --env NEO4J_AUTH=neo4j/mage-med-local --env NEO4J_server_memory_heap_initial__size=128m --env NEO4J_server_memory_heap_max__size=512m --env NEO4J_server_memory_pagecache_size=64m --publish 127.0.0.1:39687:7687 --publish 127.0.0.1:39474:7474 neo4j:2026.10.1-community
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 MAGE_MED_NEO4J_URI=bolt://127.0.0.1:39687 MAGE_MED_RUNTIME_MLFLOW_DATABASE="$PWD/var/evaluation/focused-expanded-20261209-batched/patient-runtime.sqlite" MAGE_MED_RUNTIME_MLFLOW_ARTIFACTS="$PWD/var/evaluation/focused-expanded-20261209-batched/patient-runtime-artifacts" .venv/bin/python -m mage_med_evaluation.focused --output var/evaluation/focused-expanded-20261209-batched
```

A first run refuses a nonempty graph; subsequent runs validate the study binding.
Use the same output, graph and source paths on resume:

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 MAGE_MED_NEO4J_URI=bolt://127.0.0.1:39687 MAGE_MED_RUNTIME_MLFLOW_DATABASE="$PWD/var/evaluation/focused-expanded-20261209-batched/patient-runtime.sqlite" MAGE_MED_RUNTIME_MLFLOW_ARTIFACTS="$PWD/var/evaluation/focused-expanded-20261209-batched/patient-runtime-artifacts" .venv/bin/python -m mage_med_evaluation.focused --output var/evaluation/focused-expanded-20261209-batched --resume
```

Completed task receipts, including failures, are skipped. `--resume
--retry-unavailable` explicitly permits one additional attempt for failed/blocked
tasks; prior attempts stay intact and remain in the attempted denominators.
A maximum of two task directories includes interrupted attempts. Code, lock or
input changes require a new study directory; do not edit frozen hashes. An OS
lock prevents concurrent writers. MLflow progress is checkpointed per recorded
observation. A process interruption between MLflow creation and checkpoint can
leave an orphan run; the runner does not claim transactional exactly-once
tracking. Source/output/graph paths are local bindings, not portable provenance.

The adapter writes the existing JSON/CSV summaries and PNG charts, per-task
source receipts, model/index identities, private protocol traces, local MLflow
SQLite/artifacts, and historical-preservation hash inventories. Failed or blocked
rows remain explicit; no success replaces an unavailable channel or inference.
MLflow receives only allowlisted metrics/counts/statuses and hashed identities.
Raw synthetic spans, queries, patient IDs and credentials remain outside MLflow.
Generated drafts remain pending clinician review. No review endpoint is invoked.

## Interpretation limits

One question per chart and one repeat permit descriptive comparisons only.
Fixed arm order, shared warm caches and prebuilt indexes affect latency; index
construction, initial model loading and MLflow writes are outside retrieval
latency. MedlinePlus/MeSH have no curated biomedical relationship edges; paths
can reflect concepts/provenance and literal candidate patient mentions only.
Graph channel participation is measured from recorded retrieval contributions,
not invented path edges. No p95 is reported for fewer than 20 observations of a
single homogeneous arm. Latencies are summarized separately by experiment and arm; heterogeneous
probe/retrieval/workflow timings are never pooled for a tail estimate. Exact excerpt checks are source
correspondence tests, not clinical truth/semantic entailment. The verifier probes
measure known deterministic corruptions, not naturally occurring model errors.
This study cannot establish superiority, diagnostic accuracy, clinical safety,
clinical validation or performance on unseen patients.

Actual results and unresolved failures are appended to `EVALUATION_RESULTS.md`;
previous R8/R9 findings remain historical measurements.

## Recorded precondition failure and remaining scenarios

In the measured run, the first reference workflow failed at creation (HTTP 409),
so the reused batch helper stopped before the other four workflow scenarios.
Their bounded continuation command is below. It requires that recorded failure,
refuses an existing continuation directory, runs at most four additional
workflows, and preserves partial scenario receipts. It uses the existing
ProtocolSession/reliability helpers and does not repeat the five A2A pairs or
retrieval/verifier trials. The study-local runtime tracking variables above are
required for this command as well.

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 MAGE_MED_NEO4J_URI=bolt://127.0.0.1:39687 MAGE_MED_RUNTIME_MLFLOW_DATABASE="$PWD/var/evaluation/focused-expanded-20261209-batched/patient-runtime.sqlite" MAGE_MED_RUNTIME_MLFLOW_ARTIFACTS="$PWD/var/evaluation/focused-expanded-20261209-batched/patient-runtime-artifacts" .venv/bin/python -m scripts.finish_focused_workflows --output var/evaluation/focused-expanded-20261209-batched
```

Then run the documented `--resume` command to aggregate and track the additional
receipts. A later completed resume was verified to preserve all 84 run IDs/task
results and execute no new trials. CLI exit 1 reflects the study's degraded
outcome, not a failure to persist results. The continuation deliberately refuses
a second execution; it has no silent retry loop. Interrupted continuation
receipts can be exported with main `--resume`; remaining work requires a new
explicit bounded execution decision rather than overwriting them.

Local corrected run: `var/evaluation/focused-expanded-20261209-batched`.
Earlier failed setup run: `var/evaluation/focused-expanded-20261209` (44 tracked
observations, including 8 setup blockers). The corrected study preserves an
interrupted preparation directory and the report snapshot before continuation.
`executed-source.zip` binds 148 executed source/script files plus lock/config;
`workflow-followup-source.zip` and its invocation receipt retain the continuation
code. `verification-audit.json` records MLflow readback and completed resume;
`historical-additions.json` distinguishes new regression artifacts from modified
history. The inherited R8 recipe's raw-draft prompt field is unused here: no raw
LLM draft experiment or production synthesis reached inference.

The owned containers are stopped and retained. To inspect/resume the corrected
study later, start `mage-med-focused-evaluation-batched-20261209` and keep the
other graph on the same port stopped. Restarting the failed setup container
would expose a different preserved graph; never mix it into the corrected
study's binding. No further experiment is requested by these reproduction notes.
