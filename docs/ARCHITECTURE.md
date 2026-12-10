# MAGE-Med implemented PoC architecture

Release documentation, 2026-12-05. This is the agreed two-patient-modality local
research architecture; historical implementation stages remain in PROGRESS.md,
RECONCILIATION_AUDIT.md and the ADRs. Acceptance requires actual evidence in
FINAL_RELEASE_REPORT.md, not this component description alone.

## Component and deployment boundaries

```mermaid
flowchart LR
  U[Authenticated reviewer] --> UI[React / TypeScript / Cytoscape]
  UI --> API[FastAPI + Pydantic]
  F[Local FHIR R4 and clinical text] --> API
  API --> DB[(SQLite canonical ledger)]
  API --> H[Bounded Agent Harness]
  H --> C[Clinical Context Agent]
  H --> V[Verification Agent]
  H <-->|real A2A tasks / artifacts| E[Independent Medical Evidence Agent]
  H <-->|real MCP Streamable HTTP| MCP[One MCP server mounted in API]
  MCP --> DB
  MCP --> R[Patient and reference GraphRAG]
  R --> KG[(Neo4j projections)]
  R --> IX[(Separate patient / reference FAISS)]
  B[Curated public corpus] --> DB
  DB --> KG
  DB --> IX
  H --> L[Local Ollama synthesis]
  H --> DB
  API --> M[Local MLflow SQLite / file artifacts]
  API -. safe correlation .-> T[Persisted operational traces]
  H -. safe correlation .-> T
```

| Process/boundary                  | Responsibility                                                                                    | Default local address                            |
| --------------------------------- | ------------------------------------------------------------------------------------------------- | ------------------------------------------------ |
| Vite frontend                     | Four backend-connected routes, graph/evidence/execution/review UI                                 | 127.0.0.1:5173                                   |
| FastAPI backend                   | Accounts/grants, imports, read APIs, harness/adapters, MCP mount, operational delivery            | 127.0.0.1:8000; MCP /mcp                         |
| Independent A2A service           | Same Medical Evidence role, SDK Card/tasks/status/artifacts, no independent clinical/model client | 127.0.0.1:9001                                   |
| Neo4j Community                   | Rebuildable scoped temporal/concept/reference projections                                         | Bolt7687, HTTP7474; separate test ports          |
| Ollama                            | Local inference with recorded model identity/settings/failure                                     | 127.0.0.1:11434                                  |
| SQLite / FAISS / MLflow artifacts | Local files under configured paths                                                                | No separate database/MLflow HTTP server required |

Native Neo4j/Ollama or the existing optional Neo4j Compose service may be used.
`scripts/start_local.py` orchestrates only owned API/A2A/UI processes; it does
not replace service implementations or reset external stores. Disposable tests
use independent data paths and graph27687/27474. No Kubernetes, Kafka, Postgres,
mandatory FHIR server, imaging pipeline, training or hosted patient inference.

## Inputs, persistence and provenance

Prompt26(2026-12-08) adds an operator batch over the existing ingestion,
projection and embedding services, with immutable `data/raw` sources, isolated
`data/processed/synthea/cohort.sqlite`/indexes and versioned manifests. It does
not add a modality, agent, database technology or protocol. Coded/component
Observation JSON uses the existing bounded text-value field; trusted Synthea
metadata supplies synthetic classification. See EXTERNAL_DATASET_INTEGRATION.md.
UI resource polling permits one in-flight refresh per resource to avoid
overloading local services when larger charts take longer than a poll interval.

FHIR R4 is an exchange format. Structured Patient, Encounter, Condition,
Observation, MedicationRequest and AllergyIntolerance resources form modality
one; TXT/CSV/JSON or DocumentReference clinical text forms modality two.
Explicit references and dataset-scoped IDs determine linkage, never filenames.
SQLite owns immutable source artifacts, normalized records/notes/chunks,
manifest/resource mappings, provenance, local accounts/tokens, workflows,
artifacts, audit, review and projection/tracking metadata. Alembic0010 is the
current head; foreign keys and migrations govern schema changes.

Imports are transactional and exact-checksum idempotent. Changed input preserves
old immutable artifacts while retaining stable logical identities. Values,
units, source terminology, original/cleaned text and event/recorded/import times
remain distinct. A source observation, extracted assertion, model hypothesis
and explicit packet review are never conflated. See FHIR_INGESTION.md,
CLINICAL_TEXT_INGESTION.md and CLINICAL_DATA_ACCESS.md.

## Knowledge and retrieval

Four logical Neo4j tiers represent patient facts, biomedical concepts,
reference/provenance and nonconfirmed hypotheses/inference. The application
currently populates the first three; packets/reviews are persisted in SQLite
and the graph's fourth tier is explicitly empty. Allergies are available in
SQLite/evidence, not projected into an absent graph node type. Source-checked
fixed queries enforce patient/corpus scope, version/provenance and bounded
traversal. Public concept associations remain noncausal/unverified.

Pretrained normalized384d MiniLM/FAISS projections separate patient notes from
public corpus chunks. Readers validate cache/model/source/index manifests and
checksums; missing/stale/corrupt indexes fail honestly. No automatic model
download occurs at inference. Patient GraphRAG fuses structured, lexical, graph
and vector channels; reference GraphRAG separately fuses public vector,
lexical, concept and graph channels. RRF retains ranks and scores; evidence
packages preserve distinct source categories and real paths. R8's all-source
patient-vector baseline is evaluation-only, not a production index migration.
KNOWLEDGE_GRAPH.md and GRAPHRAG.md give exact boundaries.

## Governed intelligence and protocols

Exactly three roles are registered: Clinical Context, Medical Evidence and
Verification. The harness is the sole orchestrator; source-preserving local
roles, schema-constrained local LLM synthesis and deterministic packet
composition are separate bounded operations. The harness owns grants,
allowlists, context minimization, steps/tools/tokens, timeouts/retries,
cancellation, idempotency and independent verification checkpoints.

The one official MCP server exposes five read-only tools. Both endpoints
authorize independently. Medical Evidence uses genuine independent A2A Card,
task/INPUT_REQUIRED/continuation/status/artifact exchange. Patient mode requests
its fixed graph/evidence tools. Reference mode requests evidence search using
public catalog-derived labels, receives bounded public results and cannot
establish patient findings. Opaque signed ownership IDs remain local; no formal
de-identification is claimed. There is no production direct-call fallback on
A2A/MCP failure. ADR001, ADR002 and reference ADR003 record the accepted revision;
the separately named local-auth ADR003 governs accounts.

`clinical_intelligence`1.1.0 retains patient-only behavior;
`clinical_intelligence_reference`1.0.0 adds separately authorized reference
evidence and mixed local synthesis. Current production reference prompt is
`clinical-reference-synthesis-1.2.0`. Raw research drafts use a different
versioned prompt/schema and must not be pooled with governed production output.

## Verification, state and human review

```mermaid
stateDiagram-v2
  [*] --> PENDING
  PENDING --> RUNNING: authorized start
  RUNNING --> VERIFYING: persist bounded result
  VERIFYING --> RUNNING: checkpoint / next step
  VERIFYING --> AWAITING_REVIEW: source gates pass
  AWAITING_REVIEW --> COMPLETED: authenticated accept + fresh checks
  AWAITING_REVIEW --> FAILED: reject / changed sources
  RUNNING --> FAILED: policy / budget / dependency / validation failure
  VERIFYING --> FAILED: failed checkpoint
  RUNNING --> CANCELLED: cancellation
  PENDING --> CANCELLED: cancellation
  AWAITING_REVIEW --> CANCELLED: cancellation
```

Canonical verifiers check patient/corpus identity, versions/hashes, exact spans,
values/units, time and narrow conflicts. Factual entailment/applicability still
requires human review. A packet is never self-approved; current grants/sources
are checked again on explicit authenticated acceptance. COMPLETED means packet
acceptance, not a confirmed diagnosis, prescription or source mutation. Exactly
the existing states/contracts are preserved. See AGENT_HARNESS.md and MCP_A2A.md.

## Dashboard, operations and limits

Timeline, notes and sources come from authorized backend read models. Cytoscape
shows actual bounded nodes/edges with tier/provenance filters, zoom, expansion,
saved retrieval and cross-tier paths. Individual patient relationships are not
invented into full routes. Agent execution renders persisted events/spans, not
hidden model reasoning or simulated activity. Review is an audited API mutation.

The canonical ledger correlates request/workflow/trace, agent, MCP call, A2A
task/message, retrieval/index, inference, verification and review identifiers.
Shared local-only MLflow records actual numeric outcomes and typed safe
configuration, excluding clinical text, prompts and credentials. Delivery
degradation is distinct from computational workflow success. Application health
does not attest models, indices, protocols or complete synthesis. MLOPS.md and
OBSERVABILITY.md define versioning, status and timing semantics.

The PoC has no clinical validation, enterprise identity/HA, general semantic
entailment oracle or production deployment claim. R8's dependent synthetic
study found vectors better than graph/hybrid on narrow labels and zero strict
support in raw drafts. These negative findings and failed/blocked history remain
in EVALUATION_RESULTS.md and FAILURE_ANALYSIS.md. R9 current verification and
remaining corrective actions belong to FINAL_RELEASE_REPORT.md.

## Clinician readability correction — 2026-12-10

Patient prompt `clinical-synthesis-excerpts-1.1.0` and reference prompt
`clinical-reference-synthesis-1.2.0` retain exact-source-only generation. Both
select bounded authorized context using query-term coverage before existing
retrieval scores, reserving available modalities and preferring clinical records
over encounter metadata on equal term coverage. Known standalone synthetic
fixture labels are omitted only from new generation choices. Original source
text, offsets, scores, stored packets and legacy verification options remain.

The workbench separately shows recorded patient facts, source dates, labeled
structured fields and exact note excerpts. Headlines render supplied names,
values, comparators and units without conversion or clinical interpretation;
original quotes/metadata remain expandable. Warning labels explain technical
codes. Persisted FAILED/review_revision_requested and FAILED/review_rejected
are presented as Revision requested/Packet rejected; the stored state and audit
contract are unchanged. A revised run links its predecessor but does not receive
review comments as model editing instructions. Full clinical assessment and
factual entailment still require clinician review.
