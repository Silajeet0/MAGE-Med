# MAGE-Med: A Multi-Tier Knowledge-Graph and Agentic AI Framework for Evidence-Grounded Clinical Decision Support

Conference-style research draft, 2026-12-05. Author/affiliation and venue format
remain for the project owner. This is a software PoC study using synthetic
records, not a clinically validated decision-support intervention.

## Abstract

We present MAGE-Med, a local research framework connecting structured records
and clinical text with separately authorized public reference knowledge.
FHIR R4 ingestion, canonical SQLite provenance, Neo4j projections and FAISS
retrieval support a bounded three-role workflow with genuine MCP and independent
A2A communication. Local pretrained embeddings and Ollama generation produce
source-checked packets requiring authenticated review. A versioned study
executed 302 observations across retrieval, knowledge contribution, temporal,
verification, harness, transport and complete-workflow experiments. Vector
retrieval exceeded graph/hybrid recall on the narrow synthetic labels. Six raw
drafts contained ten claims with zero strict source support; matched verification
rejected all ten. Five direct/A2A pairs preserved output with 154.04 ms mean
overhead, while two separately governed workflows reached review readiness.
The contribution is inspectable integration and reproducible positive/negative
engineering evidence. Dependence, limited labels and absent clinical ground
truth preclude diagnostic-accuracy or clinical-benefit claims.

## 1. Introduction

A clinical information workbench must distinguish what was recorded about a
patient from what public medical text states. Similarity, a valid source ID and
a clinician's acceptance of a research packet answer different questions.
MAGE-Med investigates these boundaries through exactly two patient modalities:
structured records and unstructured clinical text. Reference knowledge is
supporting information, not another patient modality. All development/demo
records are fictional; clinical autonomy, model training and hospital deployment
are outside scope.

The project asks whether real local components can be joined reproducibly,
which retrieval/verification trade-offs appear under controlled synthetic
conditions, and whether protocol delegation preserves a bounded capability.
It does not assume that graphs or multiple roles improve medical interpretation.

## 2. Related work

Retrieval-augmented generation provides an external-evidence foundation [1];
pretrained sentence embeddings enable efficient similarity search [2]. Rank
fusion aggregates retrieval channels [3]. Graph-based summarization of broad
corpora is studied by Edge et al. [4]. MAGE-Med's fixed source-checked traversals
are a different algorithm/workload and do not reproduce their benchmark.
FHIR, MCP and A2A provide exchange and interoperability standards [5-7]. None
of these standards establishes clinical correctness. This focused comparison
does not constitute a systematic novelty assessment.

## 3. Proposed architecture

React/TypeScript renders authenticated FastAPI read models, evidence, traces and
reviews. Local FHIR Bundles and linked notes normalize into SQLite with stable
dataset-scoped identity, immutable source artifacts, provenance and explicit
clinical/recorded/import times. Exact replay does not duplicate records.
Neo4j provides temporal-patient, biomedical-concept and reference/provenance
projections. The fourth, nonconfirmed-inference tier is schema-defined but not
populated by the application; packets and reviews remain in SQLite. FAISS keeps
patient-note and reference scopes separate.

The Clinical Context Agent reads authorized history/notes through five
allowlisted MCP tools. The Medical Evidence Agent runs independently over A2A,
requesting approved MCP context through the harness. The Verification Agent uses
deterministic canonical-source checks. The harness alone owns policy, routing,
budgets, deadlines, retries, cancellation and review gates; composition and local
generation are bounded operations, not a fourth agent. A reference delegation
receives public catalog-derived queries, separate from chart/notes. Opaque signed
scope IDs remain local ownership information, not formally anonymized data.

## 4. Methodology

Patient GraphRAG fuses structured, lexical, graph and vector contributions.
Reference retrieval independently uses public vectors, concepts, lexical scores
and checked concept-to-evidence paths. Equal top-k and declared channel limits
make mode comparisons inspectable. A graph result requires an actual graph
contribution, and a vector result is never relabeled as a path. Time eligibility
precedes truncation; evidence retains source identity, exact spans and rank scores.

MiniLM uses pinned cached 384-dimensional normalized CPU embeddings; Qwen2.5:0.5b
performs local synthesis without training. Model identity, prompt/schema,
parameters, source versions and failure states are recorded. Exact source/value
verification limits publication but does not adjudicate medical entailment.
AWAITING_REVIEW requires an explicit authenticated backend action; acceptance
does not create a confirmed diagnosis or clinical order. Content-free traces and
local MLflow correlate actual execution and review.

## 5. Experimental setup

R8 fixes source manifests, seed 20261204, model revisions/digests, prompts,
schemas and retrieval settings. Ten questions share one fictional patient/two
encounters; four nominal question holdouts were exposed during a pilot. Gold
identities derive from source-authored patient selectors and public quotation
spans, not returned rankings. Labels are narrow and nonexhaustive. The reference
corpus contains five attributed NLM medical-test documents and 49 chunks.
Patient vector comparison uses an explicitly evaluation-only all-canonical-source
index so structured evidence is eligible; production vectors remain note-based.

Experiments compare (A) vector/graph/hybrid retrieval, (B) patient-only versus
reference-augmented packages/synthesis, (C) time filtering, (D) matched raw/verified
candidates, (E) contained harness safeguards, (F) direct/A2A execution and
(G) complete governed workflows. Failed/blocked attempts and undefined metrics
remain explicit. Descriptive paired comparisons preserve dependence; no
population confidence interval or forced significance test is reported.

The Windows CPU environment had eight logical CPUs and approximately 5.94 GiB
physical RAM, Python 3.11.18, CPU Torch 2.10.0 and FAISS 1.16.0. Complete
settings, lock/model/source hashes and sample denominators are available in
EVALUATION_METHODOLOGY.md and the versioned exports. R9 adds engineering
integration/release verification; it does not provide a tuned replacement study.

## 6. Measured results

| R8 comparison | Vector | Graph | Hybrid | Questions per arm |
| --- | ---: | ---: | ---: | ---: |
| Patient P@4 | .325 | .175 | .250 | 10 |
| Patient recall@4 | .650 | .400 | .500 | 10 |
| Patient nDCG@4 | .515 | .282 | .455 | 10 |
| Reference recall@4 | 1.000 | .250 | .750 | 4 |
| Reference nDCG@4 | .908 | .125 | .608 | 4 |

Returned source validity was 1.0, independently of relevance. In two knowledge
questions, vector reference augmentation raised retrieved-package recall from
.10 to .30; graph expansion produced real paths but did not improve gold recall.
All six raw drafts passed their output schema, yet all ten claims failed strict
source correspondence. Four drafts combined asserted claims with abstention.
Reference augmentation did not demonstrate better generated interpretation.

Five matched direct/A2A transport pairs succeeded with identical capability
outputs. Mean durations were 8.81/162.85 ms, medians 7.96/154.16 ms and mean
paired overhead 154.04 ms. Four fault probes failed safely and are not successful
syntheses. Two separately governed workflows reached review readiness with six
MCP calls and one A2A task each, actual local generation and MLflow readback.
They took 177.84/134.66 seconds; different questions/cache states prevent a
controlled cold/warm comparison. Small samples do not support a p95 estimate.

A separately dated R9 engineering audit passed 592 component tests,22 real
live gates and 19 focused startup regressions, plus a reviewed real-browser case,
an incomplete-information case retained for review and a real403 isolation
denial. FINAL_RELEASE_REPORT.md records exact current receipts and limitations.
These are integration checks, not a new optimized or independent R8 comparison.

## 7. Ablations and failure analysis

Temporal filtering reduced case-mean wrong-window evidence from .4583 to zero
on six paired questions, with relevant-window recall .0833 versus .5833.
Incorrect prose chronology was not measured in that retrieval-only experiment.
Verification detected all 17 patient and nine reference corruptions, with zero
false rejections among 19 software controls. Matched checking of B rejected
all ten generated claims: accepted coverage zero. This is conservative source
filtering, not a measured improvement in clinical accuracy.

Across six contained harness schedules, execution-limit violations were zero
with controls versus .5 without selected safeguards. Immutable read-only outer
containment remained; zero unauthorized executed operations is not universal
security. The selected security/protocol regression suite passed 95 cases.

The original study's 108 RUN/two FAILED/one BLOCKED observations remain intact,
including blocked imaging outside the mandatory architecture. Re-scoring all
13 saved raw drafts reproduced strict-zero results: 38 of 53 links were invalid
in context and 15 valid IDs failed excerpt matching. A shorter correct subspan
could be rejected by strict matching without being medically false. Failed
provider bodies were not retained, limiting causal diagnosis. Newly discovered
temporal/graph diagnostic defects were separately versioned without erasing
history; the 302 derived correction rows are not additional samples.

## 8. Discussion

These measurements support narrow claims about reproducible integration,
source/policy enforcement and bounded transport consistency. They show that
actual graph participation does not imply higher relevance and that structured
JSON does not establish grounded generation. Reference retrieval can add public
information beyond the chart while model attribution and applicability remain
unreliable. Governed production packets use their own prompt/schema/checkpoints;
their successful execution is not a randomized comparison against raw drafts.

## 9. Limitations

One synthetic chart, dependent/exposed questions, limited source labels, a small
patient-education corpus, unverified concept associations and a small CPU model
restrict generalization. Exact-copy metrics lack independent clinical entailment
assessment. Patient fact preservation is undefined where no relevant cited fact
exists and must not be described as success. Latency is resource/cache/order
dependent. Tier four and allergy graph projection have the stated limits.
Security tests cover specified paths, not all attacks. There is no prospective
clinical ground truth, diagnostic accuracy, patient outcome study, regulatory
clearance or evidence of hospital readiness. Independent multi-patient/expert
annotation and genuinely held-out evaluation are future work.

## 10. Conclusion

MAGE-Med joins separate patient/reference evidence, real local inference and
protocols with bounded execution, source verification and explicit review.
The study preserves weak retrieval/generation outcomes alongside working
engineering paths. Reproducible integration is the supported contribution;
academic novelty and clinical validity require further independent evidence.

## References

Primary publication metadata and standards were checked on 2026-12-05; full
bibliographic titles are in ACADEMIC_REPORT.md.

1. Lewis et al., NeurIPS 2020. [Publisher paper](https://papers.nips.cc/paper/2020/file/6b493230205f780e1bc26945df7481e5-Paper.pdf).
2. Reimers and Gurevych, EMNLP-IJCNLP 2019. [ACL D19-1410](https://aclanthology.org/D19-1410/).
3. Cormack et al., SIGIR 2009. [DOI 10.1145/1571941.1572114](https://doi.org/10.1145/1571941.1572114).
4. Edge et al., original eight-author version, 2024. [arXiv:2404.16130v1](https://arxiv.org/abs/2404.16130v1).
5. HL7, FHIR R4/4.0.1. [Overview](https://hl7.org/fhir/R4/overview.html).
6. Model Context Protocol. [2025-11-25 transport specification](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports).
7. A2A Project. [Official specification](https://a2a-protocol.org/latest/specification/).
8. NLM MedlinePlus sources/permission: [local versioned corpus and attribution](REFERENCE_CORPUS.md).

## Later focused expanded-data measurements — 2026-12-09

A separate three-chart/six-reference software study reused the established
framework. Mean source-target recall was 0.389 structured-only,0.556 text-only
and 0.889 combined. Vector-only and hybrid tied at 0.889; graph-only reached0.611.
Reference augmentation raised joint target coverage from 0.263 to0.752 with
additional retrieval slots/work. Twelve injected verifier faults were rejected,
with no rejection among six valid probes. Five isolated A2A trials matched their
local counterparts, but expanded-data workflow acceptance failed: both reference
creation attempts were blocked, and both non-outage patient workflows ended
`empty_patient_graph`. The deliberate A2A outage was handled as expected.

These are descriptive silver source-mention results on a purposive synthetic
subset, without independent clinical relevance annotation, held-out patient
evaluation, successful three-agent synthesis or clinical validation. They do not
replace or pool with the R8 findings above. Full measured latency, preserved
failures, MLflow readback and limitations are in the separate
[results addendum](EVALUATION_RESULTS.md#focused-expanded-data-study--2026-12-09).
