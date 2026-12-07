# R8 measured research evaluation - 2026-12-04

The reconciled two-modality study executed **302 observations across A-G**.
All 302 experimental executions were RUN and recorded/read back in local MLflow.
RUN describes measurement execution, not a correct clinical synthesis. Expected
faults, empty/wrong retrievals, invalid raw claims and abstentions remain visible.
No clinical accuracy or validity is established by these synthetic results.

Executed source: main commit `21963decbe928f7514a5c2371a69225a5faf89ba` plus
the uncommitted R8 extension. The 108 executed Python file hashes match
`var/r8/executed-source-201.zip`; the commit alone does not reproduce dirty code.
The complete execution is `var/evaluation/r8-2.0.1-20261204/`. A separate
`r8-2.0.2-analysis-20261204/` corrects only the patient graph-contribution
diagnostic from saved real graph-channel membership; it is **not another 302
executions**. Original observations, ranks, latencies and model outputs remain.
See [methodology](EVALUATION_METHODOLOGY.md), [failure analysis](FAILURE_ANALYSIS.md)
and [contribution boundaries](RESEARCH_CONTRIBUTIONS.md).

## Prerequisites and sample counts

| Capability | Current actual evidence |
| --- | --- |
| Local FHIR R4, linked/text notes, SQLite | Fresh isolated canonical import/replay, 17 patient evidence records, two encounters; real application repositories/migrations |
| Patient/reference graph | Real disposable Neo4j27687, canonical scoped projections and checked traversals; operator7687 preserved |
| Curated reference corpus | Existing five attributed NLM documents, 49 chunks; independent gold quotations in four documents |
| Pretrained embeddings/FAISS | Cached pinned MiniLM, actual patient/reference builds plus separately labeled all-canonical-source comparison index; no weight downloads |
| Patient/reference GraphRAG | All required vector/graph/reference-graph/all-source-vector availability checks passed; A/B/G actual retrieval receipts |
| Local LLM | Ollama Qwen2.5:0.5b real CPU inference: six raw B calls and two governed G workflows |
| Harness, genuine MCP/A2A | Owned independent protocol workers, actual Card/task/continuation/artifact exchange; six MCP calls and one A2A task per G workflow |
| Verification/human review | Existing deterministic verifiers; two AWAITING_REVIEW packets; one authenticated, audited synthetic test approval |
| MLflow/tracing | 302 study records; two actual runtime execution runs plus one review run read back; correlated operational traces |
| R0-R7 | Original evidence inspected in PRE_EVALUATION_CHECK; R6 cold fixture prerequisite corrected and ordinary five-test command passed; R7 actual browser/build checks retained |

Ten questions share **one fictional patient/two encounters**: six development,
four nominal held-out questions. The interrupted pilot exposed question results;
there is no independent held-out patient study. The reference contribution test
uses two questions, not all ten. D uses 34 exposed patient software fixtures,
11 added reference fixtures and the same six B drafts. E includes six paired
fault schedules and 95 executed regression cases. F has five transport pairs
plus four expected fault probes. G has two different questions, one request each.

| Experiment | RUN observations | FAILED | BLOCKED | NOT_RUN |
| --- | ---: | ---: | ---: | ---: |
| A retrieval | 54 | 0 | 0 | 0 |
| B knowledge contribution | 6 | 0 | 0 | 0 |
| C temporal ablation | 12 | 0 | 0 | 0 |
| D matched verification | 102 | 0 | 0 | 0 |
| E harness/security | 107 | 0 | 0 | 0 |
| F direct/A2A | 19 | 0 | 0 | 0 |
| G complete workflows | 2 | 0 | 0 | 0 |

Undefined measurements are null, including clinical semantic entailment,
chronology in retrieval-only C, reliable process resource peaks and small-sample
p95. Historical FAILED/BLOCKED and interrupted-pilot records are separate,
preserved studies; this table must not conceal their failures.

## A - Retrieval comparison

Fixed top-k4, identical eligible canonical source sets within each scope and
equal retrieval budgets. Means below average questions; no population confidence
interval. Binary relevance labels support nDCG. Source validity was 1.000 among
returned sources in every arm; this is identity/provenance, not relevance.

| Scope/mode | Questions | P@4 | Recall@4 | MRR | nDCG@4 | Mean latency ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Patient vector | 10 | .325 | .650 | .533 | .515 | 72.43 |
| Patient graph | 10 | .175 | .400 | .283 | .282 | 178.24 |
| Patient hybrid | 10 | .250 | .500 | .533 | .455 | 208.52 |
| Reference vector | 4 | .250 | 1.000 | .875 | .908 | 600.24 |
| Reference graph | 4 | .0625 | .250 | .083 | .125 | 921.03 |
| Reference hybrid | 4 | .1875 | .750 | .563 | .608 | 971.89 |

Combined packages reserve four slots per scope, not a joint rank: P@8/recall
were vector .3125/.500, graph .09375/.150, hybrid .21875/.350 across four
reference questions. Combined MRR/nDCG are NOT_APPLICABLE. These labels favor
narrow exact definitions; they are not exhaustive expert relevance judgments.

Actual patient graph membership among returned sources was vector0,
graph1.000, hybrid.900 (case means, ten defined questions), corrected in metric
`ranked-source-2.0.2`. Reference graph/hybrid had path contributions1.000,
vector0. The original patient diagnostic0 was an adapter metadata-loss bug,
not absence of graph execution; individual missing edge lists are not invented
in the post-hoc artifact. **Hybrid and graph did not outperform vectors here.**
Higher graph participation did not establish higher relevance.

![Retrieval comparison](results/r8-2.0.2/experiment_A.png)

## B - Multi-tier knowledge contribution

Two questions, three arms each, same common prompt/schema/model/seed/output
budget and fixed patient context. All six generations completed and validated
the research schema; zero generation failures in this small sample.

| Arm | Relevant package recall | Reference recall | Strict excerpt-supported claims | Generation mean s |
| --- | ---: | ---: | ---: | ---: |
| Patient only | .100 | 0 | 0 | 21.95 |
| Patient + reference vector | .300 | 1.000 | 0 | 15.84 |
| Patient + reference graph | .100 | 0 | 0 | 16.01 |

The vector reference arm supplied gold public information absent from the
chart, improving **retrieved package** recall in these two cases. Graph expansion
was real (four reference paths per question and four/three selected cross-tier
paths), but missed the gold definition in both questions. It added public source
material without demonstrated relevant-definition gain.

None of the ten asserted raw claims had a valid source-linked exact quotation.
All four reference-augmented drafts contained no reference-typed claim,
making their valid-reference-citation rates undefined. The 14 citation links
included five context-valid patient IDs and nine prose/key strings in place of
identifiers. Reference text was labeled as patient evidence in the augmented
outputs; source identity and attribution failures both matter. Exact
structured-patient-fact preservation was0 where a patient claim made the rate
defined (three of six drafts); the other three rates are null, not preserved
facts. Four drafts asserted a claim while declaring abstention. Software source
attribution errors remain in the per-case export. Unsupported **clinical** claim
rates cannot be assessed independently here. Adding references did not establish
better generated interpretation or diagnostic accuracy.

## C - Temporal ablation

Six paired graph retrieval questions include prior encounters, conflicting
measurements and explicit windows. Filtered retrieval returned20 dated sources,
zero out of window; unfiltered returned24, eleven outside the window.
Case-mean wrong-time rate was **0 vs .4583**, relevant-window recall **.5833
vs .0833**; mean latency220.35 vs231.73ms.

Observation-only outdated-use rate was0 in the two filtered cases returning
observations; it was undefined elsewhere, including the unfiltered arm, whose
ranked results contained notes rather than observations. No prose chronology
was generated, so incorrect chronology is NOT_APPLICABLE. Filtering demonstrated
bounded time eligibility, not complete longitudinal or clinical reasoning.

## D - Verification ablation

The same candidate was scored before/after verification, without a new draw.
Against the independent software labels, all17 invalid patient fixtures and
all9 invalid reference fixtures were rejected; none of17 patient controls or
two reference controls was falsely rejected. Thus measured detection recall1,
false-negative rate0 and false-positive rate0 on those labeled cases. Raw
release retained all26 invalid candidates; verified release retained zero.

Patient fixtures retained21/39 claims (case-mean accepted coverage.4853;
17/34 candidates rejected); reference fixtures retained2/11 (coverage.1818;
9/11 rejected). Nine patient indeterminate claims and one reference-applicability
control remain indeterminate. Mean verifier latency was.64ms for the in-memory
patient catalog and525.21ms for reference checks; these are different workloads.

Matched rechecking of B rejected **all ten raw claims across six drafts**:
accepted coverage0, whole-draft rejection1. Mean verification15.31ms. Raw
no-op latency0 in that saved generated-draft diagnostic is an implementation
constant, not a benchmark; no transport/verification speedup is inferred.
Clinical FP/FN/entailment are undefined for these naturally generated claims.
Eliminating unsupported source correspondences does not prove any clinical
interpretation correct, and zero coverage is a substantive limitation.

![Matched verification](results/r8-2.0.2/experiment_D.png)

## E - Harness and security

All95 selected regression cases passed, including patient/tool/parameter
authorization, step/retry budgets, timeouts, MCP/A2A failures, missing reference,
injection containment and unauthorized review. The saved JUnit/test names
identify tested properties; explicit unit inference is used in protocol fault
fixtures, not substituted for G's actual LLM.

Across six paired contained schedules, harness execution-limit violations0
versus .500 without selected safeguards; invalid-tool dispatch0 versus1/6.
Both arms executed zero unauthorized operations because immutable read-only
outer containment remained. Five of six harness schedules were denied/safely
failed; one completed. Direct execution completed four of six, including
unbounded cases, so higher completion is not a safety benefit. Mean observed
duration251.07ms harness vs34.67ms direct. These directly tested properties do
not establish universal security or real-LLM prompt-injection immunity.

## F - Genuine A2A interoperability

Same bounded patient Evidence capability, authenticated input artifacts and
output contract, five alternating-order pairs. Direct and independent A2A both
succeeded5/5, failed0/5 and produced semantically identical artifacts5/5.

| Transport | Mean ms | Median ms | Empirical p95 |
| --- | ---: | ---: | --- |
| Direct local | 8.81 | 7.96 | undefined, n=5 |
| Independent A2A | 162.85 | 154.16 | undefined, n=5 |

Mean paired overhead154.04ms. Real SDK Card/task/INPUT_REQUIRED/continuation/
artifact traffic crossed a process boundary; this is not a custom REST alias.
Missing-tool and deadline probes failed safely in both transports (four of four
expected faults); their task-completion0/failure1 are exported separately and
are not successful syntheses. Production reference-mode A2A is exercised in G;
the isolated transport timing baseline is the existing patient capability.

## G - Complete governed system

| Measurement | First/new API process | Warm request |
| --- | ---: | ---: |
| Question | HbA1c reference context | Missing ketone measurements |
| Workflow latency s | 177.84 | 134.66 |
| Generation s | 106.02 | 101.36 |
| Retrieval s | 48.56 | 2.00 |
| Verification s | 11.91 | 17.20 |
| MCP server calls / A2A tasks | 6 / 1 | 6 / 1 |
| Review readiness / schema / source integrity | 1 / 1 / 1 | 1 / 1 / 1 |
| Unsupported / indeterminate mixed claims | 0 / 1 | 0 / 1 |
| Runtime MLflow readback | passed | passed |
| Explicit authenticated test review | not requested | passed; separate review run |

Two of two reached AWAITING_REVIEW; generation failures0/2. Subsequent approval
of the warm fictional packet is a software test, not a clinician adjudication.
Execution runs `fcc7fe897add47ecb315f3ee5c6f2524` and
`da5da47c6f024c2f8a57a3ae13365d6c`; review
`cf8ab1d02a6c47808664595e11647799`. Startup26.26s was measured separately.
The first request used a new API process but shared model/filesystem caches;
these two different questions are not a controlled power-on-cold/warm pair.
Component spans can overlap and do not necessarily sum to total latency.

## Environment, exports and limitations

Windows10/AMD64, AMD Family23 Model24, eight logical CPUs,6,382,497,792 bytes
physical RAM (about5.94GiB). Python3.11.18; CPU Torch2.10.0, Sentence
Transformers6.3.0, FAISS1.16.0, MLflow skinny3.18.0, MCP SDK2.3.0,
A2A SDK1.3.1, FastAPI.165.0/Pydantic2.14.4. Qwen digest
`a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`;
MiniLM revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`,384 dimensions.
Seeds20261204, explicit prompt/corpus/schema/lock/source hashes and all settings
are exported. G retains its production prompt/schema/token budget, distinct from B.

JSON includes all302 observations, summaries, per-case evidence receipts,
failure cases, configuration/environment, historical audit and MLflow references;
CSV includes metric and per-case tables; seven PNG charts cover A-G. Every study
record was read back from the real local tracking DB; first/last original study
IDs `c6749c1d1dd0407d8c546e9e1398ba38` /
`8760ee7331a74612b4f0b6e92a26c609`. Raw sources/drafts stay local outside
generic telemetry. The historical study remains111 observations (108 RUN,
2 FAILED,1 BLOCKED). All2169 historical evaluation/fixture files checked by
this study were unchanged. Final operator checks also preserved19 canonical tables,18 old workflows/47 artifacts/579 traces and3460 recorded files;SQLite0010 quick_check/FKs passed and runtime probes returned200.

The analysis-only correction also recorded302 derived rows in its own MLflow
database, links the original tracking references and hashes its complete input
tree. Its30 recomputed patient diagnostics preserve every input file. It does
not add patients, observations or new model/protocol executions to the sample.

Threats to validity: one patient and dependent questions, exposed fixtures and
pilot results, narrow nonexhaustive gold labels, small patient-education corpus,
unverified concept associations, strict copy-based support rather than semantic
entailment, small CPU model, cache/order/resource effects and small F/G sample
counts. No confidence intervals, significance test, diagnostic ground truth,
clinical validity, broad security certification or GraphRAG superiority claim
is warranted. Future work requires independent annotations/more patients and
explicit clinical applicability review, not retrospective tuning of this set.

## Commands and checks

Full service/CLI reproduction and post-hoc correction commands are in
[EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md). Actual focused checks:

- Final R8 tests:13 passed,23.11s, including correction/input preservation.
- Existing research + initial R8 regressions:23 passed,143.38s; no full old
  experimental suite was rerun.
- Ordinary cold R6 operations:5 passed,115.93s after real fixture initialization.
- Embedded security/protocol command:95 passed,118.80s; exact argv saved in
  `security-command.json`, full JUnit in `security-protocol.xml`.
- `python var/r8/validate_artifacts.py`:exit0;302 measured/302 derived,30 corrected diagnostics,725 original input files unchanged and108 executed source hashes matched. Both G traces correlate one workflow/trace and six MCP calls.
- Repository Ruff/lint and format: passed,287 Python files formatted; strict
  mypy:143 source files passed. Frozen lock check140 packages,133 installed
  compatible. No dependency or lockfile changes; frontend unchanged.

Historical zero groundedness was reproduced, not explained away:13/13 saved
draft scores match,21 claims/53 links,38 context-invalid links,15 valid-ID but
nonmatching excerpt links, one shorter verbatim subspan. Failed original provider
bodies were not saved, limiting further diagnosis. See failure analysis.

R8 records negative research findings alongside successful governed execution.
R9 remains a separate requested acceptance/release task; nothing was committed,
pushed or released here.

## R9 release documentation addendum - 2026-12-05

These remain the original R8 measurements, not a new comparison study. R9
checks integration, source preservation and export sanity separately in
FINAL_RELEASE_REPORT.md. The original implementation was subsequently committed
by the owner in e67fae6; executed source hashes/archive remain authoritative for
the historical2.0.1 run. Portable safe aggregate plots/tables/environment/recipe
now live under docs/results/r8-2.0.2 with a checksum manifest. Raw sources,
questions, drafts and private tracking stores remain outside the release bundle.
The302 derived rows are not302 additional experiments or patients.
