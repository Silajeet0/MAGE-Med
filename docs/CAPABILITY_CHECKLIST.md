# Current capability-based implementation checklist

Authority: [2026-12-03 audit](RECONCILIATION_AUDIT.md) plus dated R0–R9
recovery addenda and the user's latest R9 request. This is the **single current
checklist**. Original prompt numbers are historical, not a development restart.

R4/R5 were verified before cross-machine restoration and R6. **R6 now has
actual local MLflow, real mixed workflow, persisted stage/request joins and
separate authenticated review acceptance. R7 now has actual scoped Cytoscape/Neo4j/source/path and real Chrome workflow/review acceptance. R8 now has302 measured A-G observations and tracked exports with explicit negative findings; R9 now has current592 component/22 live/19 focused checks and actual reviewed browser/failure cases; stop after R9. Publication/commit remain unauthorized.**
See MLOPS.md, OBSERVABILITY.md and the dated PROGRESS.md results.

## Capability assessment

`Fresh` means exercised during the dated R0/R1, R2/R3, R4/R5 or R6/R7/R8 recovery named in its row. `Historical` means actual
prior execution retained and audited, including the focused 2026-12-03 audit;
it does not imply a fresh complete-suite run. `Partial`, `Missing`, `Blocked`
and `Out of scope` identify remaining boundaries. A source row or endpoint name
alone is not verification.

| Capability | Current classification | Evidence / remaining boundary |
| --- | --- | --- |
| Combined working checkout | Original Windows checkout verified | Clean entry e67fae6 includes owner-committed R8. R9 scope prepared for review;history/private data preserved. No commit/push/tag/publication performed. |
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
| React dashboard | Fresh R5 actual Chrome and backend state | Selected actual synthetic patient/run, four reference cards, exact title/excerpt and citation anchor; pending backend state, logout, no decision. R7 additionally preserves these routes/review and passes16 frontend tests/build plus actual mixed Chrome workflow and synthetic test review. |
| Interactive multi-tier graph visualization | Fresh R7 verified | Actual scoped Cytoscape rendering of three populated tiers, source/edge inspection and real retrieval paths, bounded filters/expansion, keyboard controls, patient switching and empty/degraded/error states. Tier4 is unpopulated, no nodes invented. Existing table/JSON remains. |
| Curated biomedical reference corpus | Fresh R2 verified | Five actual permitted NLM medical-test documents, 49 chunks, 38 concepts, 4 candidate associations; versioned manifests, exact spans, metadata/license/duplicate/conflict tests. [Corpus and limits](REFERENCE_CORPUS.md). |
| Reference-aware GraphRAG and reference Evidence mode | Fresh R4/R5 verified for small corpus | Actual vector-only/graph-only/hybrid, public concept paths and separate typed evidence; genuine MCP/A2A, local mixed inference, canonical verifier and inspector. Limitations/failed attempts in PROGRESS; no clinical entailment certification. |
| MLflow evaluation recording | Historical verification | Real local writes/exports/canary checks; not proof of routine API workflow tracking. |
| Runtime MLflow and trace correlation | Fresh R6 verified for bounded local workflow | Atomic delivery marker, persisted HTTP/stage/protocol/inference/verifier/review joins; actual local MLflow execution and separate review run after restart; canary/privacy/outage/failure tests. No distributed exactly-once or historical backfill claim. |
| Evaluation framework and prior results | Historical verification | Versioned fixtures, real JSON/CSV/chart/report/MLflow output; prior 111 observations include 108 measured, 2 failed, 1 blocked. Negative draft-quality findings are retained. |
| Final evaluation and release | R8 measured;R9 local candidate verified/prepared | R8 negative findings preserved;current source/capability audit,full focused/live/browser/controlled failures and academic drafts in FINAL_RELEASE_REPORT.md. Owner commit/tag/archive authorization remains. |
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
| R6 — runtime MLflow and trace correlation | VERIFIED 2026-12-03; real execution/review MLflow readback and targeted privacy/outage/failure acceptance | Actual API run has joined request/workflow/MCP/A2A/retrieval/generation/review identifiers, executed model/prompt/index/corpus/retriever/policy/tool versions and outcome in local safe metadata. Tracking outage degrades visibly; canary text, clinical identifiers, prompts, spans and secrets excluded from general telemetry. |
| R7 — interactive multi-tier graph visualization | VERIFIED 2026-12-04 for bounded synthetic graph/workflow; actual Neo4j/auth15 tests and real Chrome graph/source/path/scope/review acceptance | Real bounded node/link visualization of available tiers, selectable provenance and source spans; patient isolation on selection/switch, accessible controls and loading/empty/error states. Never invent nodes/edges; current table/JSON remains usable. |
| R8 - final evaluation | VERIFIED 2026-12-04 for documented synthetic research scope | A-G302 actual observations/302 MLflow records; separately derived2.0.2 diagnostic correction preserves originals. Source-supported labels,paired ablations,real MCP/A2A/LLM,denominators/failures/latencies/exports. Vectors exceed graph/hybrid recall here; raw strict support remains0. One dependent patient,no clinical validity. |
| R9 - final engineering/academic release | VERIFIED 2026-12-05 for documented local synthetic profile |592 component/22 actual live/19 focused passes,frontend16,real reviewed Chrome case+incomplete pending+403 denial,actual MLflow/trace/source readback and preservation. MIT owner-approved;docs/paper/viva/demo/public aggregates prepared. No clinical-validation or publication claim. |

Mandatory core evaluation uses the existing selection
`mage-med-research --live --experiments 1 2 3 4 6 --output <fresh-run-directory>`
after R8 dependencies are ready. This is a future execution instruction, **not
a claim that recovery R0–R5 ran final evaluation**. Experiment 5's old blocked record is
preserved and excluded from required release completion.
