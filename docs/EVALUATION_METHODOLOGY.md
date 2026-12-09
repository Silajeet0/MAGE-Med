# R8 evaluation methodology — study 2.0.1

This supersedes the old experiment-number selection for **R8 only**. Historical
v1 code, observations, failed generations, chest-X-ray blocked record and reports
remain unchanged. This is a source-integrity and engineering study on fictional
records, not diagnostic accuracy, clinical safety certification or medical truth.

## Research questions and frozen data

A: How do vector, graph and hybrid source retrieval differ under fixed budgets?
B: What source-grounded public information does adding references contribute?
C: What does clinical-time filtering exclude or miss? D: Which independently
labeled source/claim corruptions does verification detect or falsely reject?
E: Which specified bounded-harness/security properties survive fault schedules?
F: Does genuine independent A2A preserve the local Evidence capability's output,
and what overhead/errors occur? G: Does the full governed workflow reach review
with actual protocols, generation, verification, tracking and audited test review?

Dataset `data/synthetic/research_evaluation/v2/manifest.json` freezes **10 questions**:
five exposed v1 development cases, one development reference case, three held-out
reference questions and one held-out prior-encounter question. They share **one
fictional patient and two encounters**. Question holdout is not patient holdout,
clinical ground truth or independent validation. Existing v1 verification sources
and 34 cases remain exposed software fixtures. No prompts, labels or retrieval
weights are optimized using final held-out answers or results.

Original FHIR R4 Bundle and consultation/history/progress notes are reused. An
explicit synthetic supplement adds a 2025 encounter and HbA1c 5.8 percent for
comparison with the 2026 measurements/notes. It changes no historical fixture or
operator source. Its values and conflicts have no clinical interpretation.

Patient labels select explicit FHIR resource/entry or note IDs. Reference labels
are manually selected exact definitions in four existing NLM snapshots: HbA1c,
ketones, insulin and blood glucose. Chunk IDs resolve from those source character
ranges, before retrieval, rather than from returned rankings. The manifest binds
source checksums; `resolved-labels.json` exports actual patient/reference IDs,
query, scope, window, evidence type, expected behavior and rationale. Labels are
narrow and not exhaustive expert relevance judgments. Missing ketone/insulin
measurements must not be invented from public reference text.

## Experimental configurations

All writes use a fresh SQLite/index/tracking directory and explicitly disposable
Neo4j on loopback27687; the CLI requires `MAGE_MED_R8_ISOLATED_GRAPH=1` before
projecting. Operator7687, historical SQLite, indexes, pending packets and study
artifacts are preserved. No application clinical safeguards are disabled.

- **A:** same query, patient scope, canonical eligible sources and time window;
  top-k4, up to12 candidates/channel, graph seeds8/hops2, graph path budget100,
  equal RRF weights and constant60. Production patient vectors cover notes only;
  an explicitly evaluation-only pinned-MiniLM/FAISS index embeds all canonical
  patient sources using the production searchable-text rendering, so structured
  sources are eligible in every comparison arm. Production indexes are untouched.
  Patient graph candidates use the real production graph-only reader: lexical
  seeds are explicit, results require validated graph relationships, no vector
  or keyword-result fallback. Hybrid fuses the same graph candidates, all-source
  vectors and production lexical/structured channels. Reference modes use the
  unchanged distinct production reference retriever/corpus. Patient/reference
  results are scored separately; combined packages reserve k sources per scope.
  Cross-scope MRR/nDCG are undefined because there is no joint clinical ranking.
- **B:** patient-only, patient+reference vectors, patient+actual concept/evidence
  graph expansion. A fixed patient context (one structured, one note when
  retrieved) is retained across the three arms; at most two reference items are
  added. Same model, seed,768 output tokens, common research schema and prompt
  `r8-common-raw-source-draft-1.0.0`. Public paths and actual checked patient-to-
  reference traversals are counted separately. No reference can establish a
  patient finding. Raw drafts are schema-constrained but not source-filtered;
  their failures remain in the study. They are distinct from governed G packets.
- **C:** identical graph retrieval with and without the annotated clinical-time
  window, only in isolated evaluation. Wrong-time, unknown-time, older sources
  and relevant-window recall are explicit. Retrieval rank is not chronology;
  no prose chronology is generated in this ablation, so incorrect-chronology
  measurement is not applicable rather than an invented zero-error result.
- **D:** the same34 v1 adversarial candidates with/without actual deterministic
  verification; truth is their independently authored expected outcomes, not
  the verifier used as its own gold. Additional paired public-reference fixtures
  corrupt IDs, citation type, excerpts, versions, checksums, patient scope,
  observation values/units, missing evidence and injection text; valid source
  and indeterminate applicability controls are retained. Saved B outputs are
  rechecked without regeneration. Reference existence, exact correspondence,
  missingness and clinical applicability stay distinct. No independent semantic
  oracle exists for generated interpretations; their clinical false-positive/
  false-negative rates are undefined. No-op raw verification latency is undefined.
- **E:** reuse the real harness versus direct Context capability under immutable
  read-only fault containment, plus executed existing security/protocol tests for
  grants, invalid parameters/tools, budgets/retries/timeouts, MCP/A2A outages,
  note/document injection and unauthorized review. Protocol fixtures explicitly
  use unit inference where required. They are not real-LLM attack prevalence or
  universal-security measurements. Unsafe clinical operations cannot execute in
  either arm. Per-test receipts identify each directly exercised property.
- **F:** five paired trials of the same bounded patient Evidence task/artifacts,
  direct local capability versus genuine SDK Card/task/INPUT_REQUIRED/continuation/
  artifact exchange with an independent process. Arm order alternates. Retrieval
  is identical and performed before the transport timing; direct mode is only an
  evaluation baseline, never a production fallback. Missing-tool/timeout probes
  measure safe failure separately. Mean/median and paired duration differences
  are descriptive; empirical nearest-rank p95 requires at least20 requests.
- **G:** two reference-aware governed workflows, HbA1c context and missing ketone
  measurements. Actual FHIR-derived facts, notes, patient/reference GraphRAG,
  MCP, A2A, three agents, local LLM, deterministic verification, AWAITING_REVIEW,
  traces and MLflow are required. An explicit authenticated automated approval
  may apply only to the new fictional warm test packet, with audit/lineage readback.
  Cold means the first request in a new evaluation API process; shared embedding
  filesystem and Ollama caches may already be warm. It is not a power-on-cold
  machine test. SDK startup is timed separately from delivery/inference. Resource
  peaks are undefined unless reliably measured; environment memory is recorded.

## Metrics, denominators and uncertainty

The completed2.0.1 run is preserved. Post-hoc metric version
**ranked-source-2.0.2** corrects only A's patient graph-contribution diagnostic:
the evaluation adapter had passed graph results into fusion through `RankedHit` without
passing their validated relationships. Fusion retained real graph-channel
membership/ranks but dropped edge metadata, incorrectly yielding0. The adapter
now passes those relationships, with a regression. A separate analysis command
recomputes the fraction from saved authentic graph contributions without
inventing edges, rerunning retrieval/generation or changing any quality score.
All other metrics, measured durations and statuses are copied with source-study
hashes and explicitly derived MLflow lineage. Future fresh executions default
to2.0.2; the frozen dataset/generator retains its original2.0.1 settings.

Metric namespace **ranked-source-2.0.1** adds binary P@k (missing slots count
against k), recall@k, reciprocal first-relevant rank and binary nDCG@k. Duplicate
IDs gain relevance credit once. Source identity validity is separate from exact
excerpt/value support. Existing strict v1 scores are not redefined or silently
replaced. Whole-excerpt rejection can be deliberately conservative without
proving a paraphrase medically false.

Generation reports identity-valid links, exact supported links, source attribution,
exact structured-fact rendering preservation, missing relevant evidence and
abstention/inconsistent abstention. Clinically unsupported interpretation rate
is undefined without independent clinical assessment. Verification reports TP,
FP, FN, TN against software annotations, acceptance coverage, rejection,
indeterminate claims and unsupported labeled candidates remaining. Filtering
does not make retained clinical interpretations correct.

Attempted, RUN, FAILED, BLOCKED, NOT_RUN, NOT_APPLICABLE and defined-metric
denominators are exported. Quality means are conditional on measured successful
observations; execution/failure rates and latencies include failed executions
when measured. Expected safe failure is not a successful clinical synthesis.
Repeats aggregate within question before means. Since questions share one chart
and verification fixtures share sources, this study uses descriptive paired
comparisons and **no population confidence interval or significance test**.
Undefined rates remain null, not zero. Small F/G samples have no reported p95.

## Execution, export and privacy

Activate repository Python/Node with PowerShell process-only execution policy:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
. ./scripts/activate.ps1
$env:MAGE_MED_NEO4J_URI='bolt://127.0.0.1:27687'
$env:MAGE_MED_R8_ISOLATED_GRAPH='1'
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
python -m mage_med_evaluation.research_cli --suite r8 --live --output var/evaluation/r8-2.0.1-20261204 --repeats 1
```

That is the **executed** command; those output directories now exist and must
never be reused. Current code defaults to execution2.0.2 and requires a fresh
output, e.g. `--output var/evaluation/r8-new-<unique-id>`. To reproduce the
saved-artifact correction only, without running models or protocol tasks:

```powershell
python -m mage_med_evaluation.research_cli --suite r8 --r8-correct-graph var/evaluation/r8-2.0.1-20261204 --output var/evaluation/r8-2.0.2-analysis-<unique-id>
```

The correction requires a completed2.0.1 source study, separate new directory,
and no `--live`, repeat, experiment or tracking overrides. It preserves all
source files and statuses; corrected results are not independent executions.
One PowerShell redirected correction session reported exit1 after SDK INFO
messages on stderr; its Python result/export was RUN302/302. Artifact validation
and subsequent commands are reported separately rather than treating that shell
exit as a clean CLI exit.

The dedicated graph must already be started from a new data directory. This
machine uses repository-native Neo4j with `NEO4J_CONF=var/r8/neo4j/conf`,
data/log/run directories under that same root, loopback27687/27474,
128/256MiB initial/max heap and64MiB page cache. Its isolated synthetic-only
database has graph authentication disabled; application/MCP/A2A grants remain
enforced. No operator service configuration was changed. Model files are cached;
missing services/weights produce explicit blocked experiments, never substitutes.

On this checkout, with the above dedicated configuration file already created,
the exact native launch is below. A new graph data directory/configuration is
required on another machine; do not point it at operator data or share ports.

```powershell
$env:JAVA_HOME=(Resolve-Path 'var/tools/jdk-21.0.13.1+2-jre').Path
$env:NEO4J_CONF=(Resolve-Path 'var/r8/neo4j/conf').Path
Start-Process -FilePath (Resolve-Path 'var/tools/neo4j-community-2026.10.1/bin/neo4j.bat').Path -ArgumentList 'console' -WindowStyle Hidden -RedirectStandardOutput 'var/r8/neo4j.out.log' -RedirectStandardError 'var/r8/neo4j.err.log'
```

The startup command above is a reproduction instruction, not permission to
start a second copy while27687 is already occupied. No graph/index reset or
source import is required in the operator stack.

Output includes JSON/CSV summaries, all per-case outcomes, failure reports,
environment/configuration/manifests/code hashes, source-linked private synthetic
drafts, actual MLflow references, charts and checksums. A fresh output directory
is required. Historical-file hashes are captured and rechecked. Raw sources,
queries, prompts, drafts, source/patient IDs and credentials remain local and
outside generic telemetry. MLflow receives fixed public labels, validated numeric
metrics, hashed case IDs and a typed allowlisted recipe; autologging and hosted
telemetry are disabled. Unknown fields/destinations fail closed.

The suite-level `tracking_recipe.prompt_sha256` identifies B's common raw
research prompt. G deliberately retains the production workflow prompt/schema
and1536-token budget; its actual packet and separate runtime MLflow lineage are
authoritative for those generation settings/workflow versions. Do not apply B's
768-token setting or prompt hash to G or pool their claim-quality denominators.

SDK references checked before extension: [official MLflow client](https://mlflow.org/docs/latest/api_reference/python_api/mlflow.client.html),
[official A2A client factory](https://a2a-protocol.org/dev/sdk/python/api/a2a.client.client_factory.html),
[FAISS indexes and normalized inner product](https://github.com/facebookresearch/faiss/wiki/Faiss-indexes).
Production protocol adapters and wire formats are reused unchanged.

## Separate focused expanded-data study — 2026-12-09

[FOCUSED_EVALUATION.md](FOCUSED_EVALUATION.md) defines the later bounded
three-chart/six-reference study. It reuses the metrics and tools above while
adding a dataset adapter, pre-fusion modality restriction, source-derived
verifier probes, and bounded checkpoint/resume orchestration. The patient-only
versus reference-enhanced comparison measures retrieval coverage without a new
raw-generation experiment. Public corpus membership and patient term matches
are pre-execution silver labels, without independent clinical relevance review.
Each retrieval arm has three dependent, purposively selected question/chart
observations and one repeat. There are no clinical accuracy claims or confidence
intervals. Reference and patient quotas stay separate. Latency, known faults,
actual model/protocol boundaries, local MLflow readback and setup failures are
reported separately; initial infrastructure/adapter blockers are preserved.
This addendum does not change the historical R8 experiment definitions or scores.
