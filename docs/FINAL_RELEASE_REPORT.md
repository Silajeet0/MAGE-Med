# R9 final engineering audit and academic release preparation

Date: **2026-12-05**, original Windows machine. Entry commit:
`e67fae6a60ffa7f207fbb76d02f272d30b75b0aa` (owner-committed R8 work), clean
entry checkout. R9 is a focused integration/release-preparation milestone;
the original 25 prompts and complete R8 comparative study were not rerun.

**Release conclusion:** the documented local synthetic-data academic PoC passed
its essential engineering/demo gates. This is a prepared release candidate,
not a published/tagged release, clinical validation or production deployment.
No commit, tag, push or external publication is authorized/performed here.
Review/version the proposed R9 scope before distributing a release archive.

## A. Final architecture

Exactly two patient modalities: structured clinical records and unstructured
clinical text, exchanged through local FHIR R4 JSON and supported text adapters.
Curated concepts and public reference evidence remain separate supporting
knowledge. SQLite is canonical; Neo4j and separate patient/reference FAISS
indexes are versioned rebuildable projections. Cached pretrained MiniLM and
local Ollama synthesis operate through approved adapters.

Exactly three roles run under one bounded harness: Context, independent A2A
Medical Evidence and Verification. One genuine MCP server is mounted inside
FastAPI. Authenticated React/Cytoscape renders backend evidence, graph, trace
and review state. Local MLflow and persisted content-free correlation extend
the canonical ledger. [ARCHITECTURE.md](ARCHITECTURE.md) gives diagrams, data
flow, service/storage boundaries and actual deployment addresses.

## B. Implemented capabilities and source audit

The audit inspected current modules/contracts, real tests and the dated R0-R8
ledger. A module's presence alone did not establish completion. Production
generation uses the real local provider, source-backed agents are explicitly
deterministic, and protocol integrations use official SDKs. Declared unit
providers/fault fixtures were not counted as real-model demonstration evidence.
No disguised clinical-output stub or production direct-call A2A fallback was
identified in the inspected paths. This is a bounded audit, not a proof that
every possible defect or attack is absent.

| Required capability | Classification | Source/contract and actual evidence |
| --- | --- | --- |
| Local FHIR R4 ingestion | COMPLETE AND VERIFIED | Ingestion parser + backend import/CLI, FhirImportReport; current parser/API/replay/provenance tests and fresh real demo import |
| Clinical text and DocumentReference | COMPLETE AND VERIFIED | Canonical note/chunk/link contracts and import services; TXT/CSV/JSON/safe-link tests, embedded FHIR text plus linked notes in demo |
| SQLite and migrations | COMPLETE AND VERIFIED | Backend persistence/Alembic through 0010; migration/constraint tests, fresh upgrades, quick_check/FKs and no-drift readback |
| Patient graph projection | COMPLETE AND VERIFIED | GraphSyncService, typed Neo4j models/repository; current real graph/rebuild/isolation tests |
| Curated concepts/reference corpus | COMPLETE AND VERIFIED | ReferenceCorpusService and versioned NLM manifests; five real attributed documents/49 chunks, exact hashes/offsets/licenses |
| Reference graph and bridges | COMPLETE AND VERIFIED | ReferenceGraphService/ReferenceGraphRepository; real97-node/447-relationship public projection, eight patient bridges and actual paths |
| Actual pretrained embeddings/FAISS | COMPLETE AND VERIFIED | Cached pinned MiniLM/EmbeddingService/index manifests; actual offline vector/index/reload/network-denial gates and fresh demo builds |
| Patient/reference GraphRAG | COMPLETE AND VERIFIED | Separate retrieval contracts/services, scope/time/source checks; real vector/graph/hybrid and expansion gates, mixed demo evidence |
| Evidence-level fusion | COMPLETE AND VERIFIED | Shared weighted RRF, stable IDs/contributions and separated evidence package; source-checked actual graph contributions |
| Local LLM synthesis | COMPLETE AND VERIFIED | Real Ollama adapter/model digest/prompt/schema; live tests and two real release synthesis cases, not canned output |
| Three specialized roles | COMPLETE AND VERIFIED | Agent registry/contracts, harness composition, independent Evidence executor; exactly three role executions per actual workflow |
| Custom bounded harness | COMPLETE AND VERIFIED | State/policy/budget/retry/timeout/cancellation/idempotency gates; current component/security tests and actual controlled workflow |
| Genuine MCP | COMPLETE AND VERIFIED | Official SDK Streamable HTTP, five typed read-only tools, independent authorization; current real protocol tests and six server calls per demo workflow |
| Genuine independent A2A | COMPLETE AND VERIFIED | Official SDK Card/task/continuation/artifact/ownership; current process/protocol/failure tests and actual reference delegation |
| Deterministic verification | COMPLETE AND VERIFIED | Canonical patient/reference resolvers/verifiers and repeat checkpoints; current corruption/scope/value/unit tests and demo source reports |
| Authenticated human review | COMPLETE AND VERIFIED | Real sessions/current grants/audited transitions; UI main approval persisted, case A pending, restricted case denied |
| Dashboard with backend data | COMPLETE AND VERIFIED | Existing four routes/shared wire types; real Chrome source/timeline/evidence/navigation and persisted review checks |
| Interactive graph/execution visualization | COMPLETE AND VERIFIED | Bounded GraphExploreRequest/Cytoscape and operational spans; actual node/edge/path/filter/zoom/scope/trace interactions |
| MLflow/MLOps/LLMOps/AgentOps | COMPLETE AND VERIFIED | Shared local-only client, model/prompt/corpus/workflow lineage and delivery state; actual execution/review SDK readbacks and privacy/outage tests |
| Correlated traces | COMPLETE AND VERIFIED | Request/workflow/trace/MCP/A2A/inference/verification/review projections; actual 75/74-event traces and linked tracking |
| Comparative evaluation | COMPLETE AND VERIFIED | R8 CLI/contracts/metrics/source labels; preserved302 measured observations, separately derived diagnostic correction, current sanity/unit checks |
| Documented startup/reproduction | COMPLETE AND VERIFIED | Frozen dependencies, fresh native graph/SQLite, consolidated owned API/A2A/UI startup and cleanup, actual complete demo |
| Critical access/failure boundaries | COMPLETE AND VERIFIED | Current auth/isolation/policy/protocol/fault tests; real HTTP403 case and pending-review incomplete case |

## C. Verified capabilities and acceptance mapping

The twenty final acceptance criteria are met within the stated local synthetic
scope: architecture/ingestion/text/corpus/projections/retrieval/real models,
MCP/A2A, harness/verification/review, backend UI/interactive graph, operational
tracking, actual research results, documented fresh startup, scoped security,
complete demonstration and accurate academic drafts. Fresh execution evidence
below supports this conclusion; historical success alone was insufficient.
Completeness is deliberately bounded by Sections D-F.

## D. Deferred functionality and classification boundaries

| Capability/assessment | Classification | Practical limit |
| --- | --- | --- |
| Inference-tier application projection | PARTIAL | Four-tier schema/validation exists; application graph populates three tiers. Packets/reviews live in SQLite; no invented inference nodes. |
| Allergy graph projection | MISSING, optional graph extension | Allergy data are ingested and available in SQLite/timeline/evidence; approved graph labels omit Allergy. |
| Full FHIR profiles/IG/terminology conformance | PARTIAL | Base structure/project invariants only; not a full FHIR validator/certification. |
| Independent semantic/applicability adjudication | PARTIAL | Source checks and human-review interface work; no independent clinical entailment oracle/clinical ground truth. |
| Optional structured CSV/JSON adapters | MISSING, optional | Mandatory local FHIR path is verified; no extra adapter milestone was replayed. |
| Accessibility beyond automated subset | PARTIAL | Named controls/landmarks/keyboard/mobile checks; no full manual screen-reader/contrast certification. |
| Teammate's ignored R6/R7 raw archives | BLOCKED historically | Not present on this machine; not reconstructed. Current fresh tests/demo independently verify relevant behavior. |
| Other-machine/OS clean install | IMPLEMENTED BUT UNVERIFIED for that environment | Locks/setup instructions exist; actual fresh-store/cached-model verification is Windows on this machine, not an untested OS claim. |
| Optional Docker boot profile | IMPLEMENTED BUT UNVERIFIED in R9 runtime | Existing service is optional; port bindings were restricted to loopback. Native Neo4j was actually exercised. |
| DICOM/PACS/Orthanc/X-ray, mandatory FHIR server, training/fine-tuning, PostgreSQL, Kubernetes, hospital deployment, autonomous diagnosis/treatment | OUT OF SCOPE | Not required, restored or introduced. Historical blocked imaging stays archived. |

## E. Known limitations and warnings

The R8 questions share one fictional patient; nominal held-out questions were
exposed in a pilot. Labels are narrow, the public corpus is small, concept
associations are unverified/noncausal, and source matching is not medical truth.
The small general-purpose CPU model has poor raw generation grounding. Graph/
hybrid retrieval did not outperform vectors under these labels. Coverage and
indeterminate applicability remain visible. No clinical accuracy, universal
security, population uncertainty or GraphRAG-superiority claim is warranted.

Current warnings: the unchanged frontend bundle is 762.90kB/239.21kB gzip and
exceeds Vite's500kB warning threshold; the broad suite reported an upstream
SQLAlchemy `noload` deprecation from MLflow; Torch notes that its distributed
redirect helper is unsupported on Windows/Mac (not used for this CPU inference).
No warning was converted into a fabricated pass or vendor code rewrite.

## F. Remaining blockers and release status

No essential integration/test/demo dependency remains blocked in the verified
local cached-model profile. There is no claim that stopped test workers are
boot-persistent services: owned API/A2A/Vite/browser workers exited; the native
disposable graph and restored local Ollama remain session services. Recheck
availability before a viva. Reproduction on another machine remains a new gate.

The owner selected **MIT** for project source in this session; LICENSE was added.
Dataset/corpus/model/third-party licenses remain distinct. Source licensing is
not a clinical/regulatory approval. Review and explicitly authorize the proposed
commit/tag/archive before external distribution. No commit/push/tag/release was
performed; this is preparation, not a published version or hospital deployment.

## G. Actual current test results

All commands run from the root after process-only PowerShell activation. Receipts
are under `var/r9-20261205/`; test counts overlap across invocations and are
**not a combined independent-case total**. Historical R0-R8 receipts stay dated
separately. The broad/live passes preceded the localized worker-spawn fix;
focused regressions, consolidated startup and the complete browser demo exercised
the fix. No clinical/retrieval/model implementation was rewritten.

| Command/gate | Exit | Actual result | Receipt |
| --- | ---: | --- | --- |
| `uv sync --all-packages --frozen --offline` | 0 |133 installed packages checked; existing lock reused | baseline/tool output |
| `npm.cmd ci --offline --no-audit --no-fund` | 0 |157 locked packages installed | npm-ci.log |
| `python -m pytest -m "not neo4j_smoke and not embedding_model and not ollama_smoke" -q --tb=short --show-capture=no --basetemp var/r9-20261205/unit-tmp --junitxml var/r9-20261205/unit.xml` | 0 |592 passed,22 deselected,0 skipped/failed;1452.76s; one vendor warning | unit.xml/log |
| `python -m pytest -m "neo4j_smoke or embedding_model or ollama_smoke" -q --tb=short --show-capture=no --basetemp var/r9-20261205/live-tmp --junitxml var/r9-20261205/live.xml` | 0 |22 passed,596 deselected,0 skipped/failed;674.91s | live.xml/log |
| `python -m pytest tests/test_service_startup.py tests/test_release_tools.py -q --tb=short --show-capture=no --basetemp var/r9-20261205/final-focused-tmp --junitxml var/r9-20261205/final-focused.xml` | 0 |19 passed,16.50s, including actual PID/venv/package/port-close proof; overlaps broad startup tests | final-focused.xml/log |
| `npm.cmd run format:check`, `lint`, `typecheck`, `test`, `build` | 0 each |16 tests/five files,3.51s; types/build pass; retained size warning | frontend-exits.json and per-gate logs |
| `ruff check .`, `ruff format --check .` | 0 | Current final source passes;299 formatted Python files at check time | lint-verified.log / format-verified.log |
| `mypy` | 0 |143 application/service source files | types-verified.log |
| `mypy scripts/start_local.py scripts/release_audit.py scripts/release_demo_checks.py scripts/export_release_results.py` | 0 | Four release scripts | release-types-final.log |
| `uv lock --check --offline`, `uv pip check` | 0 |140 resolved;133 compatible installed | lock-final.log / dependencies-final.log |
| Fresh Alembic upgrade and `python -m alembic -c apps/backend/alembic.ini check` against the isolated demo | 0 |0010; no new upgrade operations; quick_check ok/zero FK violations | startup-migrations.log / migration-drift.log |
| Consolidated starter, fresh store, three owned services | 0 | App/UI/Card available, SQLite/Neo4j healthy; all three ports closed after bounded exit | startup-verified.log / startup-readback.json |
| Real Chrome release profile | 0 | Main review plus cases A/B; four routes, real graph/source/evidence, scope and 390px checks | browser-exit.json; Section H |
| R8 export/metric sanity | 0 |302 original/302 derived rows,30 recomputed diagnostics, ten public payload hashes, zero new experimental samples | evaluation-sanity.json |
| Read-only preservation/hygiene | 0 |3608 files and 27 complete operator tables unchanged; no forbidden candidate paths | preservation-result.json |

Live gates explicitly enabled `MAGE_MED_RUN_NEO4J_SMOKE=1`,
`MAGE_MED_REFERENCE_TEST_GRAPH=1`, `MAGE_MED_RUN_EMBEDDING_MODEL=1` and
`MAGE_MED_RUN_OLLAMA_SMOKE=1`, targeting only graph 27687 with cached/offline
weights. MCP/A2A limits were120/180 seconds. No unavailable live gate was silently
skipped or substituted. The unit group uses explicitly declared test providers
where appropriate; genuine models/protocol workflows are separate evidence.

### Defects and failed attempts retained

An additional focused run exposed a Windows venv-launcher orphan:16 passed/
one failed socket-close check. A process-tree termination attempt did not close the owned processes in
this environment (15 passed/two failed with cleanup timeouts); it was removed. The final small fix launches
the actual interpreter with CPython's venv-launcher environment contract, so
Popen owns the server PID and handle-based cleanup works without broad process
enumeration. A new real-child regression proves identical venv/Pydantic context,
actual owned PID and closed socket. Its development run had one missing test
import (17 passed/one failed); the import was corrected. All receipts remain in
release-tools-final.*, cleanup-fixed.* and owned-interpreter.*. The final 19-test
pass and real startup/browser checks do not relabel those failures.

The initial Ollama service could not read cached manifests inside the sandbox;
its empty model list was not counted as available inference. Only the owned
service was restored outside that boundary, using the same cache/isolated local
profile. An initial Stop-Process/bind failure was retained. No weights were
deleted/downloaded or model results fabricated. Model digest now matches R8.

Worker behavior follows the pinned
[CPython path/venv implementation](https://raw.githubusercontent.com/python/cpython/v3.11.18/Modules/getpath.py);
the final implementation does not require privileged process-tree killing.

## H. Actual live integration and 20-step demonstration

Receipt root:
`var/browser-smoke/b9f84c26-548b-4f25-9eb9-b7780acfa7c0/`.
`report.json`, `release-checks.json`, full integration JSON and screenshots are
private local synthetic artifacts. Actual Chrome screenshots were inspected.
They are not prerecorded substitutes for execution.

1. Fresh owned backend/MCP, independent A2A and Vite started after native graph/
   cached-model readiness. No operator data path was reused.
2. The committed case imported Patient, Encounter, Condition, two Observations,
   MedicationRequest, AllergyIntolerance and embedded DocumentReference plus
   additional linked notes. Exact replay was verified.
3. Actual NLM corpus imported:five documents/49 chunks with existing attribution.
4. SQLite0010, actual patient/reference MiniLM/FAISS builds and graph synchronization
   passed. The public graph projection had97 nodes/447 relationships/eight bridges.
5-8. Chrome opened the dashboard, selected the fictional patient, navigated real
   timeline/source/note evidence and exercised Cytoscape graph/tier/path/zoom/
   provenance/patient-isolation controls. The bounded view showed75 nodes/163
   edges, three populated tiers and explicitly empty inference tier.
9-14. The HbA1c reference-context question ran the actual harness/three roles,
   six MCP server calls, independent A2A and local Qwen synthesis. The package
   contained12 patient items/four reference chunks/twelve reference paths.
15-17. Canonical source checks passed, missing information and applicability
   remained visible, and the workflow reached AWAITING_REVIEW.
18. An explicit authenticated UI APPROVE action completed the fictional research
   packet and persisted its history; no source fact was promoted/changed.
19-20. Trace/provenance and actual execution/review MLflow records were inspected
   and SDK-read back as FINISHED. All original demo clinical sources stayed
   fingerprint-identical after both synthesis cases and denial.

| Observation | Main browser case | Additional case A |
| --- | --- | --- |
| Scenario | HbA1c/reference synthesis | Missing ketones + conflicting observations |
| Final state | COMPLETED after explicit test review | AWAITING_REVIEW; no auto-approval |
| Workflow |30527e92-60fa-5ed3-8b12-bcc7737ac42c |990674d2-1fa0-5e8b-a46b-d285f24dcdae |
| Trace |e0b38728-50b2-4833-9c6f-13c479cc0df3 |01599303-b43e-4db8-906e-ff690bbd23ba |
| MCP / A2A / roles |6 / 1 / 3 |6 / 1 / 3 |
| Computational execution s |152.00 |88.93 |
| Provider inference s |90.98 |67.52 |
| Attempts / input-output tokens |1 /1161-544 |1 /1176-559 |
| Missing-information entries |3 |3 |
| Mixed unsupported / indeterminate |0 / 1 |0 / 1 |
| Actual trace events |75 including review |74 |

Main MLflow execution `54a8596fa32542cda4ca5e1a895a7bcd`, separate review
`ff64db6ccd1a47b09e43a1daa400284c`; case A execution
`0b49da3487184dcb9ba7dcf567e8b97f`. Case A's outer measurement93.11s includes
observation/tracking overhead; it is not the 88.93s computational interval.
These are different questions/cache states, not an independent cold/warm
benchmark or evidence of clinical accuracy. Indeterminate meaning is retained.

**Case B:** a real restricted Clinician session requested the other synthetic
patient's timeline. HTTP403 was observed; workflow count stayed unchanged. No
unauthorized clinical operation executed. This is a directly observed denial,
not a mocked UI state. Both synthesis questions share one fictional chart;
the second patient is only an isolation fixture, not clinical evaluation data.

## I. Evaluation summary and historical preservation

R8 remains302 measured observations. Patient recall was .65 vector/.40 graph/
.50 hybrid; reference 1/.25/.75. Six raw drafts/ten claims had zero strict support,
and matched verification rejected all ten (coverage 0). Source/vector references
added relevant public information without demonstrated better interpretation.
The two separately governed R8 workflows reached review. Source correspondence
is not medical entailment; no clinical ground truth or superiority is inferred.

Original111 observations (108 RUN/two FAILED/one BLOCKED), raw strict-zero
findings, patient-only comparisons, dependent fixtures, failed provider calls,
cold-start limits and blocked imaging remain. The interrupted2.0.0 pilot is
preserved. The 2.0.2 analysis recomputes30 graph diagnostics without changing
ranks/quality/latencies or creating new samples. Ten safe public aggregate
payloads now have a checksum manifest under `docs/results/r8-2.0.2`; raw
queries/drafts/sources/private tracking stores remain ignored. See
EVALUATION_RESULTS.md, EVALUATION_METHODOLOGY.md and FAILURE_ANALYSIS.md.

## J. Dataset and model prerequisites

Use committed clinical_demo/v1 and its checksum/seed/source manifest; the R8
v2 annotations and older adversarial fixtures remain versioned separately.
Reference corpus/version is `medlineplus-diabetes@1.0.0`, not live internet
retrieval. Cached MiniLM revision is
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`,384 normalized dimensions.
Actual Qwen digest:
`a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`.
Only explicit setup may download weights; all current inference used local cache.

Current environment:Windows10/AMD64, AMD Family23 Model24, eight logical CPUs,
approximately 5.94GiB physical RAM; Python3.11.18, uv0.13.9, Node24.22.3/npm11.16.0,
Neo4j2026.10.1/Java21, Ollama0.40.18, CPU Torch2.10.0, Sentence Transformers6.3.0,
FAISS1.16.0, MLflow Skinny3.18.0, MCP SDK2.3.0, A2A SDK1.3.1,
FastAPI0.165.0/Pydantic2.14.4. No measured minimum hardware or resource-peak
guarantee is inferred from this machine.

## K. Security and release hygiene

Current grants/roles, patient and corpus isolation, source checks, bounded tools/
agents, explicit review and local-only inference/tracking remain. No default
account, static HTTP bearer bypass, arbitrary SQL/Cypher/write tool or autonomous
clinical action was introduced. Canonical ledger state and model artifacts stay
distinct from clinical confirmation. Threats, tested boundaries and remaining
limits are in SECURITY_AND_LIMITATIONS.md and API_AUTH.md.

`.env`, credentials, databases, indexes, weights and browser profiles remain
ignored. Dataset/corpus licenses and attribution were preserved; MIT was added
for project source with owner authorization. The release-audit inventory found
no forbidden source-candidate paths; it is not a universal content/secret scanner.
The optional Compose port bindings now explicitly use loopback, without adding
containers. Native disposable configuration and data directories are separate
from the operator graph. All 27 complete operator table hashes and 3608 recorded
source/index/evaluation files remained unchanged.

## L. Reproduction and proposed commit scope

README.md documents requirements, locked install, models, imports, startup and
tests. FINAL_DEMO.md gives the exact new native synthetic graph configuration,
fresh-store preparation and service/browser commands. The consolidated starter
does not treat health as full-workflow proof. Use fresh output directories,
never cleanup tests on operator data. Local MLflow needs no HTTP5000 service.

Proposed R9 commit scope: the small Windows owned-interpreter/cleanup fix and
regression; consolidated startup/release audit/export/demo checks; synthetic
native graph template and loopback-only optional Compose binding; MIT license;
current technical/academic/demo/viva/handoff/audit documents; safe aggregate
R8 export bundle. No dependency/lock/model/clinical fixture changes, private
receipts, patient data, credentials, databases or downloaded weights belong.
Source additions must be included/versioned in the reviewed release scope;
Git staging is preparation, not a commit or publication.

Suggested owner checklist before an external release:

- Review staged/working-tree diff and source inventory; verify all required new files are included.
- Keep the original failed/blocked/pilot/private receipts and public export manifest intact.
- Review project-source MIT notice and all separate data/model/dependency attribution.
- Confirm manuscript author/affiliation/submission metadata and scoped engineering claims.
- Recheck local services/model/corpus before presentation; reproduce fresh setup on another machine if claiming that environment.
- Explicitly authorize a commit and candidate tag/archive; no automated push/publication/deployment is part of R9.

## M. Demonstration and academic material

FINAL_DEMO.md gives the 5-10 minute presentation after preparation and honest
historical fallback. VIVA_PREPARATION.md answers implementation-specific examiner
questions. ACADEMIC_REPORT.md covers all 28 requested report sections;
RESEARCH_PAPER.md is the concise conference-style draft. Related-work references
were checked against primary publications/standards, including the explicit
original2024 Graph RAG version. No invented author, citation, clinical validity
or architectural-novelty claim is added. Anonymous manuscript metadata remains
for the owner, not fabricated project affiliations.

## N. Readiness conclusion and smallest next action

**R9 engineering verification and academic release preparation passed for the
documented local synthetic PoC. Stop after R9.** No essential engineering
criterion remains blocked. Keep the partial/out-of-scope boundaries explicit.
The smallest remaining release action is owner review/authorization of the
prepared source/document/export scope for commit/tag/archive. No clinical use,
publication, push or deployment is implied by this readiness conclusion.

Final release-tool refinement excludes backend credentials from the frontend proxy environment; its canary regression is included in the final 19-test group. A later startup check exposed a two-second HTTP timeout shorter than the storage connectivity budget. The bounded storage probe now allows 15 seconds; the failed startup-final.log and successful startup-verified.log are both retained. The real browser demo exercised the process-ownership fix; final environment-only reduction and readiness timing were subsequently verified by focused/startup checks without rerunning model experiments. Safe current verification metadata is exported under docs/results/r9-20261205, without raw sources, questions, drafts or credentials.

Release packaging preserves checksum-bound CSV bytes through a scoped .gitattributes override; Git would otherwise normalize their CRLF delimiters and invalidate the preserved-study hash on checkout. Staged payload hashes are checked against the manifest; numerical results and original study files are unchanged. New R9 source/documents/exports are tracked in the index for owner review; HEAD remains e67fae6 and no commit/tag/push was performed.
