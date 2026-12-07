# MAGE-Med: Governed integration of patient and reference evidence

Research-project report draft, 2026-12-05. This draft describes an academic
Proof of Concept (PoC), not a clinically validated system. Author, institution,
supervisor and submission metadata should be supplied by the project owner.
R8 measurements below are the preserved study; current R9 engineering receipts
and release status are reported separately in FINAL_RELEASE_REPORT.md.

## 1. Abstract

MAGE-Med integrates structured clinical records and unstructured clinical text
with separately governed biomedical reference knowledge. Local FHIR R4 import,
SQLite provenance, Neo4j projections, pretrained MiniLM embeddings, FAISS,
hybrid retrieval and local Ollama inference feed a bounded three-role workflow.
Real MCP tool calls and an independent A2A Evidence service operate under
server-owned authorization. Deterministic checks and explicit human review
constrain publication of research packets. A versioned synthetic study executed
302 observations across seven experiments using one fictional patient and
dependent software fixtures. Patient recall was 0.65/0.40/0.50 for vector,
graph and hybrid retrieval; reference recall was 1.00/0.25/0.75. Six raw drafts
had zero strict-supported claims, while two separately governed workflows
reached review readiness. Five paired A2A requests preserved output, with mean
transport overhead 154.04 ms. These measurements support bounded integration
and expose retrieval/generation limitations. They establish neither diagnostic
accuracy nor clinical benefit, general security or algorithmic superiority.

## 2. Introduction

Clinical records combine coded observations and longitudinal narratives. Their
exchange format, source ownership and clinical interpretation are different
concerns. A useful research workbench must retain these distinctions when
retrieving records and public biomedical information. MAGE-Med investigates
whether an inspectable local integration can preserve source identity, bounded
execution and review state across storage, model and protocol boundaries.

## 3. Problem statement

The engineering problem is to assemble an authorized evidence packet from
heterogeneous clinical representations without treating similar text as a
patient finding or public reference knowledge as part of the patient's chart.
Model output must remain attributable to exact sources. Missing information,
conflicts, failed dependencies and unresolved applicability must remain visible.
The project does not attempt to solve autonomous diagnosis or treatment.

## 4. Motivation

Disconnected demonstrations can conceal whether a tool used real data, whether
an agent communicated over an actual protocol or whether an apparent approval
was persisted. A local synthetic PoC makes these boundaries observable without
requiring hospital infrastructure or sending clinical content to hosted models.
The motivation is research reproducibility and engineering transparency rather
than a presumption that additional agents or graphs improve clinical decisions.

## 5. Objectives

1. Preserve structured and textual provenance through local ingestion.
2. Keep patient records and versioned reference evidence distinguishable.
3. Compare real vector, graph and hybrid retrieval under declared budgets.
4. Exercise exactly three bounded roles over genuine MCP and A2A.
5. Verify source correspondence, enforce authenticated review and record lineage.
6. Export measured failures and limitations alongside successful executions.

## 6. Related work

Lewis et al. combine retrieval with generation for knowledge-intensive tasks
[1]. That work motivates external evidence access; its benchmark results do not
establish performance for this clinical PoC. Reimers and Gurevych study sentence
representations suitable for similarity search [2]; MAGE-Med integrates a
published pretrained sentence encoder rather than training a clinical model.
Cormack et al. study reciprocal-rank aggregation [3], the basis for the project's
explicit weighted rank-fusion contributions.

Edge et al.'s original Graph RAG work builds graph indexes and community
summaries for corpus-level questions [4]. MAGE-Med instead uses canonical
patient projections, curated public concepts and fixed bounded traversals; it
does not reproduce their algorithm or benchmark. HL7 defines FHIR as a health
information exchange standard [5]. MCP and A2A specify distinct tool and
agent-interoperability boundaries [6,7]. These are implementation foundations,
not independent evidence that a clinical application is safe or correct.

## 7. Research gap and claim boundary

This project addresses a local integration and reproducibility question:
how can separately authorized patient/reference evidence, models, protocols and
review decisions be made inspectable in one small research system? The cited
works are a focused foundation, not a systematic review proving an unmet global
research gap. Architectural combination alone does not establish academic
novelty. Experimentally supported observations are listed in Sections 21-23;
clinical usefulness remains prospective and unmeasured.

## 8. Proposed methodology

The methodology combines versioned synthetic source fixtures, canonical import,
rebuildable projections, explicit evidence contracts and bounded workflows.
Software annotations select known source identities and exact public text spans
before retrieval. Paired ablations reuse candidates or input tasks where
possible. Measurements distinguish execution success, source identity,
copy-based correspondence, rejection coverage and clinical interpretation.

## 9. Complete system architecture

The React/TypeScript workbench calls authenticated FastAPI routes. SQLite owns
normalized records, immutable sources, accounts, grants, workflows, audit and
review state. Neo4j holds scoped graph projections; FAISS holds separately
versioned patient-note and public-reference indexes. The harness invokes the
single MCP server mounted in FastAPI and delegates Medical Evidence to a
separate A2A process. Ollama performs local synthesis; MLflow stores safe
operational/evaluation metadata. See ARCHITECTURE.md for the component diagram,
deployment map and data flow. No separate FHIR server is required.

## 10. FHIR-based data interoperability

Local UTF-8 R4 JSON Bundles support Patient, Encounter, Condition, Observation,
MedicationRequest, AllergyIntolerance and DocumentReference. Explicit Bundle or
known source references resolve identities. Dataset-scoped stable IDs prevent
unrelated equal resource IDs from merging. Source artifacts and import manifests
retain exact input, checksums, locators and parser versions. Exact replay is
idempotent; changed content retains history. Validation covers base structure
and project invariants, not full implementation-guide or terminology conformance.
FHIR is the exchange format, not a third modality [5].

## 11. Two-modality clinical evidence integration

Structured observations retain source values, units, terminology and event times.
Notes retain original and cleaned text, bounded chunks, exact offsets and
patient/encounter links. FHIR DocumentReference can carry text or safely link
local TXT under an explicit root. Remote fetches, unsafe paths and ambiguous
identity mappings are rejected or reported unavailable. Both modalities feed
one patient-scoped evidence contract without silently changing uncertainty,
negation, missingness or clinical values.

## 12. Multi-tier temporal Knowledge Graph

Four logical tiers represent patient facts, biomedical concepts,
reference/evidence/provenance and nonconfirmed hypotheses/inferences. The first
three have demonstrable application projections. Tier four is schema-defined;
generated packets/reviews are currently persisted in SQLite, so an empty tier
four in the graph must not be presented as missing inferred patient findings.
Allergies remain available in SQLite/evidence even though the patient graph
projection omits them. Event, recorded and ingestion times remain distinct.
Public concept associations are source-attributed, unverified and noncausal.

## 13. Hybrid GraphRAG

Patient retrieval combines structured matching, lexical scores, actual graph
traversal and note-vector search. Reference retrieval separately combines
public vectors, lexical/concept matching and source-checked concept-to-chunk/
document paths. Weighted reciprocal rank fusion retains channel rank, score
and contribution [3]. Temporal eligibility precedes truncation; source hashes,
scope and graph properties are independently checked. Retrieval similarity is
not a clinical probability. R8's vector comparison uses a labeled evaluation-
only all-canonical-patient-source index to equalize source eligibility; production
patient vectors remain note-based. See GRAPHRAG.md for exact modes and limits.

## 14. Pretrained model integration

MiniLM revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` produces normalized
384-dimensional CPU embeddings. Model/index manifests record revision,
preprocessing, scope and checksums. Runtime uses cached weights without silent
downloads. Qwen2.5:0.5b runs locally through Ollama with recorded digest,
parameters, prompt/schema version, latency and actual failure state. There is
no project training or fine-tuning, and neither general-purpose model is
presented as clinically validated. Model availability is a separate gate from
application health.

## 15. Agent Harness

The custom harness owns state, registry, patient/purpose scope, context limits,
tool allowlists, deadlines, retries, cancellation, idempotency and token/tool/
step budgets. Context and Verification are local bounded roles; Medical Evidence
is remote over A2A. Agents cannot enlarge grants, spawn agents, mutate source
records or approve output. Generation and deterministic packet composition are
harness-approved operations, not additional specialized agents. Failure paths
preserve explicit terminal/error states and discard late unauthorized results.

## 16. MCP and A2A

MCP's official SDK provides Streamable HTTP communication to five narrow
read-only tools [6]. Both caller and server recheck authorization. The A2A
service advertises a real Agent Card, enters INPUT_REQUIRED for its approved
tool set, consumes bounded authentic MCP results returned by the harness, and
publishes a typed artifact over the official SDK [7]. Patient and reference
delegations have distinct schemas. Reference questions use public catalog
labels, while opaque local ownership identifiers remain signed; this is not
formal anonymization. No direct Python fallback impersonates A2A in production.

## 17. Evidence verification

The verifier resolves canonical sources rather than trusting supplied evidence
text. Checks include identity, patient/corpus scope, hashes, exact excerpts,
structured values/units, time and conservative conflict rules. Reference
existence and source correspondence are different from semantic entailment or
patient applicability. Applicability can remain indeterminate. Independent
harness checkpoints repeat gates; filtering unsupported claims is not proof
that retained medical interpretations are correct.

## 18. Human-in-the-loop workflow

PENDING progresses through RUNNING and VERIFYING to AWAITING_REVIEW or an explicit
failure/cancellation state. An authenticated authorized user must accept/reject
the packet through a persisted backend mutation. Review rechecks current sources
and grants. COMPLETED means research-packet acceptance, not confirmation of a
diagnosis or permission for a clinical action. Explicit automated synthetic test
approvals demonstrate the software boundary; they are not clinician adjudication.

## 19. MLOps, LLMOps and AgentOps

Without training, model operations still include versioned caches/indexes,
availability checks, reproducible inference configuration and failure records.
LLMOps adds prompt/schema versions, model identity, output validation, bounded
generation and evaluation. AgentOps includes role/workflow/policy versions,
permissions, budgets, actual protocol activity, checkpoints and review lineage.
Local MLflow uses SQLite/file artifacts, not a required HTTP tracking service.
Content-free traces correlate API requests, workflow, MCP calls, A2A tasks,
retrieval, inference, verification and review. They omit raw clinical text,
prompts and credentials. This is lightweight local observability, not enterprise
distributed monitoring or compliance certification.

## 20. Experimental methodology

R8 fixes source manifests, seed, model/revision, prompt, schema and retrieval
settings. Ten questions share one fictional patient/two encounters: six
development and four nominal question holdouts. Pilot exposure and shared
sources prevent independent holdout/patient-population claims. Experiments A-G
cover retrieval, knowledge contribution, temporal filtering, matched verifier
ablation, bounded security schedules, direct/A2A transport and complete workflows.
Actual failed/blocked attempts remain in their study denominators. Quality means
are conditional where defined; null is not silently converted to zero.
Descriptive paired results are reported without forced significance or population
confidence intervals. R9 validates integration and does not rerun the study to
optimize its scores. Exact definitions are in EVALUATION_METHODOLOGY.md.

## 21. Actual results

| R8 measurement | Actual observation | Denominator/meaning |
| --- | --- | --- |
| Patient recall, vector/graph/hybrid | .65 / .40 / .50 | 10 dependent questions per arm |
| Reference recall, vector/graph/hybrid | 1.00 / .25 / .75 | Four questions per arm |
| Added reference vector package recall | .30 vs .10 patient-only | Two questions; retrieved evidence, not interpretation accuracy |
| Raw strict-supported claims | 0 / 10 | Six schema-valid raw drafts |
| Invalid verifier candidates detected | 26 / 26 | 17 patient + nine reference software corruptions |
| Control false rejections | 0 / 19 | 17 patient + two reference controls |
| Actual A2A output consistency | 5 / 5 | Paired bounded patient Evidence tasks |
| Mean paired A2A overhead | 154.04 ms | Five dependent transport trials; no p95 |
| Complete governed review readiness | 2 / 2 | Distinct questions on the same fictional chart |

There were 302 measured observations, all RUN as measurement executions,
including expected faults and invalid raw output. They are not 302 successful
clinical syntheses. Separate metric-2.0.2 tracking contains 302 derived rows,
not additional observations. Corrected patient graph contribution was 1.0 graph,
0.9 hybrid and 0 vector; the correction changes no rank or quality result.
R8 complete workflows took 177.84 and 134.66 seconds; the first used a new API
process but shared system/model caches. Resource peaks were not reliably measured.

R9 engineering verification on2026-12-05 is separate from the R8 experiment:
592 component tests and 22 real live gates passed; post-fix19 focused startup
regressions and the real Chrome release demo passed. The main fictional packet
was explicitly reviewed; an incomplete-information question remained pending and
a restricted cross-patient request returned403. Actual current statuses, timings,
warnings and source preservation are in FINAL_RELEASE_REPORT.md. These checks
add engineering evidence, not independent clinical patients or efficacy metrics.

## 22. Ablation studies

Six paired temporal questions yielded case-mean wrong-window rates 0 filtered
versus .4583 unfiltered and window recall .5833 versus .0833. No prose chronology
was generated in that ablation. Matched verification rejected all ten B claims,
leaving coverage zero; this conservative outcome must accompany rejection-rate
claims. Six contained harness schedules had execution-limit violations zero
with controls versus .5 without selected safeguards. Outer read-only containment
remained in both arms; zero unauthorized executed operations does not prove
universal security. All 95 selected security/protocol regression cases passed.

## 23. Failure analysis

Historical patient-only results retain 111 observations: 108 RUN, two FAILED
generations and one BLOCKED imaging experiment. Imaging is excluded from core
acceptance, not retroactively removed. Read-only rescoring reproduced all 13
saved strict-zero raw drafts. Among 53 links, 38 were invalid in supplied
context and 15 valid IDs failed strict excerpts; one was a shorter verbatim
subspan. The old failed provider bodies were not retained, limiting diagnosis.
No metric bug explains away the original zero. Strict matching can reject
paraphrase without proving medical falsity. R8 found new temporal-denominator
and dropped-graph-metadata defects; versioned corrections preserve originals.
See FAILURE_ANALYSIS.md for denominators, interrupted pilot and comparison limits.

## 24. Security and ethical considerations

Synthetic defaults, least privilege, patient/corpus separation, local inference,
source validation and mandatory review constrain the research boundary. Inputs,
retrieved spans and model output remain untrusted. Injection tests exercise
specific policies, not general model immunity. Local accounts use salted password
hashes and expiring token digests; MCP/A2A use separate bounded capabilities.
The single-machine PoC lacks enterprise identity, TLS deployment, clinical
validation and regulatory approval. Real patient onboarding needs separate
authorization, governance and privacy review. No patient text is sent to external
literature search or hosted models by the default workflow.

## 25. Limitations

One synthetic patient, shared questions/fixtures, narrow gold labels, a small
public patient-education corpus and exposed development data limit external
validity. Concept links do not establish causal or clinically applicable
relations. Copy-based verification lacks a clinical entailment oracle. The
small CPU model has substantial generation/attribution failures. Graph/hybrid
retrieval underperformed vectors under these labels. Timings depend on cache,
order, machine contention and small samples. Tier four remains unprojected in
the application graph; allergy projection is absent. Security tests cover only
specified operations. No diagnostic accuracy, superiority, prospective benefit
or hospital deployment readiness is measured.

## 26. Future work

Within the same clinician-supervised scope, future studies could add independently
annotated multi-patient scenarios, blinded relevance/applicability review,
broader licensed reference coverage and longer transport/reliability sampling.
Any prompt or retrieval tuning should use separate development data, followed
by a genuinely independent evaluation. Clinical benefit requires suitable
clinical ground truth and a separately approved study. These proposals are not
implemented R9 capabilities or evidence of novelty.

## 27. Conclusion

MAGE-Med provides an inspectable local integration of two clinical modalities,
separate reference evidence, real models/protocols and governed review. Measured
results support narrow engineering claims and preserve substantial negative
retrieval/generation findings. The system's research value is reproducible
integration and honest assessment; clinical validity remains unestablished.

## 28. References

Primary sources checked on 2026-12-05. Versions are explicit where publication
metadata changed; these references do not constitute a systematic literature review.

1. Lewis et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. NeurIPS 33. [Publisher paper](https://papers.nips.cc/paper/2020/file/6b493230205f780e1bc26945df7481e5-Paper.pdf).
2. Reimers and Gurevych (2019). *Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks*. EMNLP-IJCNLP, 3982-3992. [ACL/DOI](https://aclanthology.org/D19-1410/).
3. Cormack, Clarke and Büttcher (2009). *Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods*. SIGIR, 758-759. [DOI](https://doi.org/10.1145/1571941.1572114).
4. Edge et al. (2024). *From Local to Global: A Graph RAG Approach to Query-Focused Summarization*. [arXiv:2404.16130v1](https://arxiv.org/abs/2404.16130v1), the original eight-author version; not the later revised author list.
5. HL7. FHIR R4, version 4.0.1. [Permanent overview](https://hl7.org/fhir/R4/overview.html).
6. Model Context Protocol. [Streamable HTTP transport specification, 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports). Runtime SDK version is separately recorded in the lockfile.
7. A2A Project. [Official protocol specification](https://a2a-protocol.org/latest/specification/). This implementation pins SDK 1.3.1 and uses its protocol-1.0 contracts.
8. US National Library of Medicine. MedlinePlus medical-test sources and reuse/attribution records in [REFERENCE_CORPUS.md](REFERENCE_CORPUS.md) and the versioned local corpus manifest. These sources support the reference corpus, not a clinical-validation claim.
