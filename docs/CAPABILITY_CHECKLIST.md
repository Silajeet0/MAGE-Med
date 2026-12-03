# Current capability-based implementation checklist

Authority: [2026-12-03 audit](RECONCILIATION_AUDIT.md) plus dated R0–R5
recovery addenda and the user's latest R4/R5 request. This is the **single current
checklist**. Original prompt numbers are historical, not a development restart.

R4 was verified before R5; both have actual model/graph/protocol/workflow
acceptance. **Stop after R5. R6–R9 remain OPEN.** Interactive multi-tier graph
visualization remains R7; this slice extends only the existing evidence inspector.

## Capability assessment

`Fresh` means exercised during the dated R0/R1, R2/R3 or R4/R5 recovery named in its row. `Historical` means actual
prior execution retained and audited, including the focused 2026-12-03 audit;
it does not imply a fresh complete-suite run. `Partial`, `Missing`, `Blocked`
and `Out of scope` identify remaining boundaries. A source row or endpoint name
alone is not verification.

| Capability | Current classification | Evidence / remaining boundary |
| --- | --- | --- |
| Combined working checkout | Fresh inventory; completeness beyond this checkout unknown | Visible history includes both contributors; 20 tracked modified files and 24 individual untracked files at R0 entry. No local merge commits or other local branch. No evidence establishes that inaccessible teammate work is missing or fully synchronized. Preserve all current files. |
| FHIR R4 and reference resolution | Historical verification | Audit exercised parser/import/linkage/rollback; supported local R4 subset, not full profile/IG certification. No mandatory FHIR server. |
| Clinical notes, DocumentReference and aligned chunks | Historical verification | Actual TXT/CSV/JSON, embedded and safe local attachment tests passed; source/offset/hash linkage retained. R0 does not reimport clinical data. |
| SQLite clinical storage and timeline | Fresh R2/R3 migration/preservation; historical domain tests | Additive migration `0009_reference_corpus` applied after backup; all 11 original clinical/import table hashes unchanged. Timeline/account/source history retained. SQLite is embedded. |
| Patient Neo4j projection | Fresh connectivity/authentication and API read; historical rebuild/scope tests | Existing graph reused. Destructive graph tests are not run against operator data. Allergy graph projection remains explicitly omitted; allergies still exist in SQLite and structured retrieval. |
| Biomedical/reference graph | Fresh R3 verified | Actual 97-node corpus projection, 447 internal edges plus 8 scoped patient bridges; source-checked observation/note→concept→NLM document paths, rebuild/version/idempotency and isolation verified. Candidate meanings remain unverified clinically. |
| Genuine pretrained CPU text embeddings | Fresh workflow verification; historical offline/model tests | Real query encoding from the pinned MiniLM/384-dimensional CPU provider in the successful patient workflow; cached weights, no training or image model. |
| FAISS patient and separate reference indexes | Fresh R0 patient and R2/R3 reference verification | Both original patient index metadata hashes unchanged. Actual 49-vector reference index generated with pinned CPU MiniLM, reloaded, searched and reused with stable checksum. Patient documents remain separate. |
| Vector, graph and hybrid patient retrieval | Fresh R4/R5 regression and real patient-only workflow | Original modes and source scope retained; full real patient-only synthesis reached review. Patient vector contributions preserved through mixed packet composition. |
| Ollama model availability/inference | Fresh R4/R5 | Cached Qwen2.5:0.5b actual patient-only and mixed inference; final operator mixed generation 90.95 s / 1,161 input / 544 output tokens, prompt 1.1.0. Earlier invalid drafts rejected and retained; no accuracy/superiority claim. |
| Bounded Agent Harness and exactly three roles | Fresh R5 actual workflow and failure tests | Original patient workflow retained; reference workflow reached AWAITING_REVIEW, 19 steps/7 tools/3 agent finishes/74 events. No fourth agent or clinical action. |
| Genuine MCP | Fresh R5 actual SDK communication | Same five read-only tools; six actual calls in the completed mixed workflow. Evidence tool has distinct signed reference branch; actual malformed/corpus/patient scope denial and service failures tested. |
| Genuine independent A2A | Fresh R5 Card/task/artifact flow | Card 4.0.0/protocol 1.0; real independent process, INPUT_REQUIRED, harness-mediated MCP continuation and validated reference artifact. Patient schema 1.0.0 preserved; reference schema 2.0.0 uses public query, not chart/notes. |
| Deterministic verification and authenticated review | Fresh R5 actual canonical recheck and failure/decision tests | Both source categories resolved, sixteen source checks, same stored review/report identity; review pending, no operator approval. Unit/protocol tests exercise explicit review, invalid/stale sources and denial. Clinical entailment always needs review. |
| React dashboard | Fresh R5 actual Chrome and backend state | Selected actual synthetic patient/run, four reference cards, exact title/excerpt and citation anchor; pending backend state, logout, no decision. Eleven frontend tests and production build pass. R7 graph redesign remains open. |
| Interactive multi-tier graph visualization | Partial | Present view is a node table and graph JSON. Interactive node/link rendering remains R7. |
| Curated biomedical reference corpus | Fresh R2 verified | Five actual permitted NLM medical-test documents, 49 chunks, 38 concepts, 4 candidate associations; versioned manifests, exact spans, metadata/license/duplicate/conflict tests. [Corpus and limits](REFERENCE_CORPUS.md). |
| Reference-aware GraphRAG and reference Evidence mode | Fresh R4/R5 verified for small corpus | Actual vector-only/graph-only/hybrid, public concept paths and separate typed evidence; genuine MCP/A2A, local mixed inference, canonical verifier and inspector. Limitations/failed attempts in PROGRESS; no clinical entailment certification. |
| MLflow evaluation recording | Historical verification | Real local writes/exports/canary checks; not proof of routine API workflow tracking. |
| Runtime MLflow and complete trace correlation | Partial | Existing harness/MCP/A2A events work; general HTTP-to-workflow/retrieval/generation/review join remains R6. |
| Evaluation framework and prior results | Historical verification | Versioned fixtures, real JSON/CSV/chart/report/MLflow output; prior 111 observations include 108 measured, 2 failed, 1 blocked. Negative draft-quality findings are retained. |
| Final evaluation and release | Blocked on remaining reconciliation gates | R8/R9 require curated knowledge, runtime metadata, visualization and actual reproducible acceptance. No final release approval. |
| DICOM/Orthanc/PACS/imaging agents/models, PostgreSQL, training, Kubernetes | Out of scope | No active dependency needs removal. Chest-X-ray experiment 5 is historical context, **not a required two-modality release gate**. |

Fresh receipt: `var/reconciliation/r0-r1-20261203/operator-smoke.json`, status
`run`, **263.83 s** total including checks/workflow, 12 evidence items and both
patient modalities. This is one cold operator smoke, not a new performance study
or evidence of clinical validity. It preserves missingness, conflict warnings
and pending human review. Source/config preservation is checked independently.

R4/R5 fresh receipts: `var/reconciliation/r4-r5-20261203/`. Final real isolated
workflow passed in 171.60 s; normal operator package holds twelve patient items,
four reference chunks/twelve graph paths, all sources resolved. Model generation
90.95 s is a single observation. Existing source tables/indexes/patient graph
views and old evaluation outputs are unchanged. Earlier failed drafts and
transient operator-checker errors remain documented; none count as successes.

## Reconciliation acceptance checklist

The detailed original acceptance in the audit remains applicable. The following
is the current execution order; no earlier verified implementation is reopened.

| Repair | Current state / dependency | Required acceptance |
| --- | --- | --- |
| R0 — restore operator runtime | VERIFIED 2026-12-03 | Existing stack restored with real authenticated graph/API/index reads and successful genuine patient-only workflow. Preserve source/user work/clinical tables; record environment errors and keep destructive tests isolated. Services are session processes; recheck availability after restart. |
| R1 — reconcile state/documentation | VERIFIED 2026-12-03 | Current checklist, historical/negative results, explicit remaining acceptance, imaging exclusion and exact R2 input requirements. R2 was not implemented during R0/R1. |
| R2 — curated biomedical reference corpus | VERIFIED 2026-12-03, before R3 | Actual permitted five-document corpus with publisher/URL/version/license/hash/exact spans; unknown publication dates explicit. Existing storage/chunk/CPU embedding/FAISS reused; repeat import/index stable; malformed/license/version conflicts tested. No invented literature or patient/reference mixing. |
| R3 — biomedical/reference graph projection | VERIFIED 2026-12-03 | Actual 97-node/447-internal-edge reference projection, scoped patient bridges, 96 operator paths and actual isolated graph rebuild/version/isolation tests. Every returned path source-checked; no medical entailment/causality approval. |
| R4 — reference-aware hybrid GraphRAG | VERIFIED 2026-12-03, before R5; 26 real model/graph tests passed | Distinct versioned reference evidence scope/resolver; actual vector/keyword/graph contributions, source verification and temporal/version rules; vector-only/graph-only/hybrid tests; missing/stale/corrupt sources fail/degrade; patient/reference isolation. |
| R5 — references through A2A, synthesis and verification | VERIFIED 2026-12-03; isolated and operator runs AWAITING_REVIEW, current canonical recheck and Chrome passed | Existing Evidence role exchanges real reference artifacts over genuine A2A with minimized non-identifying request and enforced tools; preserve current patient mode. Source-linked local synthesis/verification and inspector resolve every reference span; exactly three roles, review required. |
| R6 — runtime MLflow and trace correlation | OPEN; next dependency; partial infrastructure exists | Actual API run has joined request/workflow/MCP/A2A/retrieval/generation/review identifiers, executed model/prompt/index/corpus/retriever/policy/tool versions and outcome in local safe metadata. Tracking outage degrades visibly; canary text, clinical identifiers, prompts, spans and secrets excluded from general telemetry. |
| R7 — interactive multi-tier graph visualization | OPEN; after usable R3/R5 graph/API scope | Real bounded node/link visualization of available tiers, selectable provenance and source spans; patient isolation on selection/switch, accessible controls and loading/empty/error states. Never invent nodes/edges; current table/JSON remains usable. |
| R8 — final evaluation | OPEN; after R5/R6 and required UI acceptance | Fixed versioned source labels/settings/seeds/models/corpus and real local services; in-scope baseline/temporal/verifier/harness/reliability comparisons, actual denominators/statuses/latency/uncertainty; tracked exports. Preserve earlier patient-only failures; no fabricated superiority or imaging metrics. |
| R9 — final release | OPEN; after required R2–R8 acceptance | Clean frozen setup and one synthetic case traverse both patient modalities plus separate curated knowledge, real models/GraphRAG/MCP/A2A/verification/review/audit/MLflow/traces. All configured code/security/protocol/UI/build/live gates recorded; service outages honest; license/resource/setup/limitations documented. No clinical actions or clinical-validation claim. |

Mandatory core evaluation uses the existing selection
`mage-med-research --live --experiments 1 2 3 4 6 --output <fresh-run-directory>`
after R8 dependencies are ready. This is a future execution instruction, **not
a claim that recovery R0–R5 ran final evaluation**. Experiment 5's old blocked record is
preserved and excluded from required release completion.
