# MAGE-Med PoC Architecture

## 1. Architectural goals

The architecture supports a local-first, reproducible, source-grounded clinical decision-support PoC using exactly two patient-data modalities. It prioritizes provenance, patient isolation, bounded agent behavior, genuine MCP/A2A interoperability, explicit degraded states, and clinician review over infrastructure breadth.

Current recovery status, 2026-12-03: R4 adds distinct reference GraphRAG; R5 adds
reference-enabled A2A/MCP/local synthesis and canonical verification while
retaining patient-only mode. The dated implementation section at the end and
PROGRESS.md supersede earlier statements that these reference paths are pending.

## 2. System context

```mermaid
flowchart LR
    Clinician[Clinician or researcher] -->|authenticated local session| UI[React + TypeScript workbench]
    UI -->|typed HTTP API| API[FastAPI application]
    Files[Local input files<br/>FHIR R4 JSON, TXT, CSV, JSON] -->|explicit import| API
    API --> Harness[Custom bounded Agent Harness]
    API --> SQLite[(SQLite operational store)]
    Harness --> MCPClient[MCP client]
    MCPClient <-->|genuine MCP protocol| MCP[One Clinical Context MCP server]
    MCP --> SQLite
    Harness --> SDA[Clinical Context Agent]
    Harness --> CTA[Verification Agent]
    Harness <-->|genuine A2A tasks/artifacts| EA[Independent Medical Evidence Agent]
    MCP --> GraphRAG[Hybrid GraphRAG]
    GraphRAG --> Neo4j[(Neo4j multi-tier KG)]
    GraphRAG --> FAISS[(FAISS reference index)]
    SDA --> Harness
    CTA --> Harness
    Harness --> Ollama[Local Ollama-compatible LLM]
    Harness --> SQLite
    API --> MLflow[MLflow tracking]
    API -. privacy-safe correlation .-> Trace[Lightweight tracing]
    Harness -. privacy-safe correlation .-> Trace
    MCP -. privacy-safe correlation .-> Trace
    EA -. privacy-safe correlation .-> Trace
```

The reference corpus feeding Neo4j and FAISS is separate from patient inputs. No patient text is sent to a hosted service by default.

## 3. Two modalities and derived artifacts

```mermaid
flowchart TD
    FHIR[FHIR R4 JSON Bundle] --> Classifier{Classify by clinical content}
    CSVJSON[Optional CSV or JSON] --> Structured[Structured clinical data]
    TXT[TXT, CSV, or JSON notes] --> Text[Unstructured clinical text]
    Classifier -->|Patient, Encounter, Condition,<br/>Observation, MedicationRequest, AllergyIntolerance| Structured
    Classifier -->|DocumentReference text| Text
    Structured --> Normalized[(SQLite normalized records)]
    Text --> Documents[(SQLite documents and locators)]
    Normalized --> PatientKG[Neo4j patient tier projection]
    Documents --> PatientKG
    Corpus[External literature, terminology,<br/>biomedical knowledge] --> Reference[Reference knowledge corpus]
    Reference --> ReferenceKG[Neo4j reference tiers]
    Reference --> Embeddings[Pretrained transformer embeddings]
    Embeddings --> Vector[FAISS index]
```

The supported medication representation is a normalized `MedicationRequest`
summary. Local FHIR ingestion also accepts `DocumentReference`; its embedded
text is unstructured clinical text, not a third modality. FHIR is a format; the
reference corpus is not a patient modality; Neo4j and FAISS contents are derived
projections.

## 4. Component responsibilities

### 4.1 Frontend

The React/Vite/Tailwind workbench provides patient selection, longitudinal timeline, note/source views, evidence inspection, graph/provenance exploration, agent/tool trace, service status, and explicit accept/reject review. It consumes real backend contracts and must render loading, empty, invalid, unauthorized, unavailable, degraded, and contradictory states. It never fabricates metrics or approval state.

Milestone 22 implements exactly four routes: Overview, Patient Explorer, Clinical
Assistant, and Knowledge & Operations. Local login gates all four; bearer sessions
stay in memory. A typed `/api/v1` client combines shared domain contracts with
clinical read DTOs generated from local OpenAPI. Resource keys/abort handling
isolate patient, run and filter responses. React escapes all source/model text.
The UI submits APPROVE, REJECT or REQUEST_REVISION with comments and reloads
backend state/history; a revision creates a new linked run. Original generated
artifacts remain inspectable. The graph inspector uses bounded actual JSON,
with spatial layout deferred. MCP status requires an authorized workflow call;
registration or Card discovery is never presented as successful execution.
See [dashboard setup and browser verification](DASHBOARD.md).

### 4.2 FastAPI application

FastAPI is the external application boundary. It validates Pydantic contracts, authenticates local users, enforces patient and purpose scope, coordinates imports and workflows, serves read models, and records review actions. Route handlers remain thin; domain services own validation, storage, retrieval, and workflow behavior.

The implemented common clinical-data domain service assembles patient-scoped
longitudinal read models from canonical SQLite tables. It covers encounters,
conditions, observations, medication requests, allergies, and note references;
preserves source terminology, units, event/recorded/import times and provenance;
and supplies bounded filters and paging. Clinical event time controls ordering,
with explicit recorded/import fallback labels. Source `dataAbsentReason` remains
missing data and is never rewritten as a negative finding. See
`docs/CLINICAL_DATA_ACCESS.md` for the operational contract.

### 4.3 SQLite operational store

SQLite stores normalized structured records, document metadata/text locators, import manifests, provenance, users/roles for the PoC, workflows, agent artifacts, review state, audit events, and projection/index metadata. Migrations, foreign keys, transactions, and indexes are required. It is the operational source of truth; derived Neo4j and FAISS state must be rebuildable.

### 4.4 Neo4j multi-tier knowledge graph

Neo4j stores exactly four logically separated tiers:

- **temporal patient-fact tier:** authorized patient identity, facts, notes, and temporal relationships;
- **biomedical concept tier:** terminology and concept links;
- **evidence/reference/provenance tier:** literature/guideline documents, chunks, source artifacts, and provenance links;
- **nonconfirmed hypothesis/inference tier:** generated propositions and inference-run metadata, never confirmed clinical facts.

Every clinical node or relationship has a stable ID, tier, patient scope where applicable, source locator, assertion class, temporal metadata, and creation provenance. Only allowlisted parameterized queries are available to application services and agents.

The implemented repository applies named idempotent Community-compatible
constraints and indexes, validates node/edge invariants with Pydantic, and uses
fixed parameterized templates. `ASSOCIATED_WITH` explicitly records
`causal=false`; hypotheses and supporting/contradicting evidence edges remain
nonconfirmed and unverified. See `docs/GRAPH_DESIGN.md` for labels, relations,
migration behavior, and current projection limitations.

The implemented canonical graph synchronizer reads normalized SQLite records and
atomically replaces only the derived temporal patient projection. Stable canonical
UUIDs are reused; ownership follows Patient → Encounter → fact when a verified
encounter link exists, otherwise Patient → fact. Every fact links to its immutable
SourceArtifact. Direct `MAPS_TO` edges reproduce only source-supplied terminology
system/code pairs. No narrative concept extraction or inferred biomedical
association occurs. Fixed patient-scoped queries provide neighborhood, labs,
conditions, note provenance, and visualization JSON. See `docs/GRAPH_SYNC.md`.

### 4.5 FAISS and embeddings

A pinned pretrained Sentence Transformers model embeds reference documents/chunks
and, as explicitly requested for this slice, imported clinical-note chunks.
Patient indexes live under `patient/<patient-id>/<index-id>`; reference indexes
live under `reference/<corpus-scope-hash>/<index-id>`. Their SQLite source tables,
scope checks and manifests are distinct. Patient records never enter a reference
index. This extends the original reference-only indexing plan within the user's
requested patient-note scope; it does not add a patient-data modality.

The default is CPU-only `sentence-transformers/all-MiniLM-L6-v2`, pinned to an
immutable revision, Apache-2.0 licensed, producing 384-dimensional normalized
vectors. An explicit setup command caches safe weights and checksums; inference
loads only verified local files, with no remote code or automatic download.
Long inputs use bounded tokenizer overflow windows and a length-weighted mean
of normalized window vectors, then final L2 normalization. The model is never
trained or fine-tuned. A typed provider interface permits later replacement.

FAISS `IndexFlatIP` artifacts are immutable projections. SQLite owns manifests,
ordered source mappings, source/document checksums, offsets, model/runtime and
preprocessing versions, CPU settings, and measured inference/load timings.
Publication rechecks source freshness in a SQLite writer transaction. Readers
verify trusted manifest/file checksums before FAISS deserialization and reject
missing, corrupt, stale or incompatible projections. Explicit rebuild creates a
new generation and preserves earlier artifacts. Query results contain exact
stored spans and cosine similarity, not clinical probabilities, and remain
pending clinician review. See [embedding operations](EMBEDDINGS.md).

### 4.6 Hybrid GraphRAG

Hybrid GraphRAG combines:

1. structured constraints and temporal patient concepts authorized for the workflow;
2. allowlisted Neo4j traversal through reference concepts/evidence;
3. FAISS vector retrieval over the reference corpus;
4. deterministic rank fusion and source-aware filtering;
5. explicit supporting, contradicting, missing, and stale evidence groups.

Retrieval scores retain their native meaning and are never presented as clinical probabilities. Every result resolves to a canonical structured fact or an exact stored text span.

The implemented patient retrieval slice additionally uses bounded BM25 keyword
matching and explicitly separate `vector_only`, `graph_only` and `hybrid` modes.
It returns canonical structured facts or exact note chunks with native channel
scores, normalized scores, weighted RRF contributions and verified Neo4j path
metadata. Temporal/encounter eligibility precedes channel truncation. Canonical
source snapshots are rechecked after external reads; missing/stale projections
produce explicit degraded/unavailable states. No LLM answer or clinical stance
is inferred. Supporting/contradicting groups remain explicitly unassessed;
curated reference expansion is still a separate incomplete dependency. See
[retrieval contracts and operations](RETRIEVAL.md).

### 4.7 Local generation

An adapter talks to an explicitly configured local Ollama-compatible endpoint. It performs capability/availability checks and records model identity, parameters, prompt/schema version, latency, and outcome. Outputs must conform to Pydantic schemas and cite only supplied source IDs. If inference is unavailable or invalid, the workflow reports that state without canned replacement output.

The Milestone 15 implementation uses a provider-independent async interface,
loopback-only Ollama, model/digest checks, a total deadline/retry budget and
Pydantic-validated JSON. Patient synthesis consumes authorized GraphRAG evidence
as untrusted data and verifies exact note excerpts or canonical source values.
Per-finding citations are checked and aggregate supporting IDs are composed
deterministically. Candidates remain source-backed unverified hypotheses; all
results require clinician review and never become observed facts automatically.
See [generation contracts and operations](GENERATION.md).

The requested deterministic verification slice now resolves current canonical
sources independently of client-supplied text, checks citation/record identity,
patient scope, hashes, time and duplicate claims, and reports missing data and
potential conflicts. Synthesis includes this report; standalone verification is
read-only. Reference integrity is distinct from factual entailment, which always
requires human review. Versioned synthetic cases evaluate those software gates,
without claiming clinical accuracy or a completed agent workflow. See
[verification and reproducible evaluations](EVIDENCE_VERIFICATION.md).

## 5. Agent topology and permissions

```mermaid
flowchart TB
    Request[Scoped workflow request] --> Gate[Deterministic policy gate]
    Gate --> Harness[Bounded Agent Harness state machine]
    Harness -->|authorized read tools| MCPClient[MCP client]
    MCPClient -->|real MCP| ContextServer[Single Clinical Context MCP server]
    ContextServer -->|recheck patient and operation scope| Store[(SQLite)]
    Harness --> StructuredAgent[1. Clinical Context Agent]
    Harness <-->|genuine A2A| EvidenceAgent[2. Independent Medical Evidence Agent]
    Harness --> TextAgent[3. Verification Agent]
    ContextServer --> Retrieval[Bounded patient hybrid retrieval]
    StructuredAgent --> Validate[Schema + provenance validation]
    TextAgent --> Validate
    EvidenceAgent -->|structured artifact| Validate
    Validate --> Verify[Citation and policy verification]
    Verify --> Compose[Deterministic packet composition<br/>and optional local LLM draft]
    Compose --> Pending[Pending clinician review]
    Pending -->|authenticated explicit action| Audit[Accepted or rejected + audit]
```

The custom harness is an explicit state machine with limits for steps, wall time, retries, tokens, retrieved items, and tool calls. It owns cancellation, idempotency, correlation IDs, artifact validation, verification, and review transitions. It is not an agent.

Milestone 16 implements this control plane in `services/agent_harness`, with
application-owned SQLite and canonical-verifier adapters. The current
`source_review` workflow performs deterministic structured/note reads and
verification checkpoints, then pauses for authenticated review. It does not
pretend to invoke agents or protocols. Milestone 18 adds the user-revised three
roles with exactly three independent workflows and `three_agent_review` v2.0.0;
see [SPECIALIZED_AGENTS.md](SPECIALIZED_AGENTS.md) and the explicit scope/version
decision in [ADR 001](ADR_001_THREE_AGENT_REVISION.md). A private local bearer credential, explicit patient scope and
fixed research-review purpose gate every harness API. See [AGENT_HARNESS.md](AGENT_HARNESS.md).

Agents cannot access databases, filesystems, networks, models, or tools except through harness-provided bounded adapters. They cannot spawn agents, grant permission, mutate clinical source records, approve output, prescribe, order, or issue a final diagnosis.

All three roles run under the harness; Medical Evidence now delegates to an
independently started A2A service. Clinical Context reads structured
facts and note chunks over genuine MCP, preserving exact chronology and text.
Medical Evidence invokes graph and hybrid MCP tools; its corpus is explicitly
patient records/notes, not external literature. Verification invokes one local
read-only deterministic verifier capability. Agent outputs are typed, bounded,
source-linked pending artifacts. The harness re-verifies canonical reports and
checks output consistency before review. No LLM is needed for this slice.
Medical Evidence/combined workflows are v3.0.0; the local roles remain v2.0.0.
See [A2A.md](A2A.md) and [ADR 002](ADR_002_A2A_PATIENT_EVIDENCE.md).

## 6. MCP boundary

There is exactly one MCP server: the Clinical Context MCP server, implemented
with official `mcp==2.3.0` Streamable HTTP at `/mcp` in the existing backend.
Its five versioned typed tools are `get_patient_summary`,
`get_patient_observations`, `get_patient_notes`,
`query_patient_knowledge_graph` and `search_clinical_evidence`. They use real
SQLite clinical services and the existing graph/hybrid retriever; no arbitrary
database query or write operation is exposed. The SDK owns protocol negotiation,
transport and dispatch; Pydantic validates advertised input/output contracts.

The harness authorizes before invocation; the server independently authenticates and rechecks patient, purpose, and operation scope. The server exposes no arbitrary SQL/Cypher, general filesystem or network access, shell execution, mutation, prescribing, ordering, or approval tools. Acceptance requires SDK-based discovery and invocation over the real protocol, including denial and unavailable-server cases.

Milestone 17 adds the harness's official SDK client and `mcp_source_review`
workflow. Five real tool calls alternate with canonical evidence checkpoints
and pause for review. Short-lived out-of-band signed workflow credentials bind
patient, tool permissions, purpose, deadline and trace UUID. The server rechecks
the active persisted workflow and current step/agent grants independently;
MCP request `_meta` carries the same trace UUID. This local capability scheme
does not simulate OAuth discovery or an identity provider. SDK/server tracing
does not export patient payloads; protocol events enter the existing immutable
content-free ledger. No direct-call fallback satisfies or replaces MCP.
Real socket tests and a separate CLI process prove discovery/invocation,
schema/scope denial, timeout and server unavailability. See [MCP.md](MCP.md).

## 7. A2A boundary

The current Medical Evidence service uses official `a2a-sdk==1.3.1` with protocol
1.0 JSON-RPC. SDK route factories serve its Agent Card and dispatch task messages,
GetTask polling and cancellation. The main harness submits a minimal request;
INPUT_REQUIRED asks for exactly graph/hybrid reads, which the harness authorizes
and executes over its existing MCP connection. A continuation carries only those
selected source spans. The independent handler returns a typed A2A artifact and
the harness independently validates canonical sources before review. It never
executes Medical Evidence locally if A2A is unavailable.

Signed, expiring delegation capabilities bind payload hash and patient/workflow/
task/trace/purpose to the workflow deadline. SDK user ownership isolates task
retrieval/cancellation. The remote process receives no clinical database/model
client or MCP signing key. Its SDK task cache is ephemeral; main metadata and
pending artifacts remain durable in SQLite. No distributed infrastructure is
introduced. See [A2A.md](A2A.md) for limits, failure states and real protocol tests.

Reference-only research remains pending the curated corpus and a distinct
non-identifying question contract. Current patient-scoped A2A is not external
medical literature knowledge and does not claim that capability.

It returns structured artifacts containing query interpretation, exact evidence source IDs and spans, ranks/scores, supporting/contradicting groups, limitations, corpus/index versions, and status. Both caller and agent validate scope. A direct Python function or ad hoc REST endpoint does not satisfy this design.

## 8. Workflow and review state

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING: authorized execute
    RUNNING --> VERIFYING: persist step artifact
    VERIFYING --> RUNNING: passed checkpoint, more steps
    VERIFYING --> AWAITING_REVIEW: passed final checkpoint
    AWAITING_REVIEW --> COMPLETED: authenticated accept, fresh sources
    AWAITING_REVIEW --> FAILED: reject or changed/unavailable sources
    PENDING --> FAILED: interrupted control
    RUNNING --> FAILED: policy, budget, timeout or adapter failure
    VERIFYING --> FAILED: evidence verification failure
    PENDING --> CANCELLED
    RUNNING --> CANCELLED
    VERIFYING --> CANCELLED
    AWAITING_REVIEW --> CANCELLED
```

Retries are bounded and idempotent. Failures and service unavailability remain visible. No transition automatically accepts a recommendation.

These are the implemented wire states. The earlier conceptual phases (context
gathering and evidence delegation) become bounded registered steps under
`RUNNING`. A rejected packet is `FAILED/review_rejected`; `COMPLETED` means
acceptance of the research packet only. Artifact assertion/review classes do not
become confirmed clinical records. Migration `0007_agent_harness` stores metadata,
separate pending artifacts and append-only traces; atomic revision predicates
prevent stale writers from overwriting cancellation/review. Pending and paused
runs survive process restarts. Interrupted active runs fail after their saved
deadline rather than replay uncertain work. No public preexisting workflow wire
contract was replaced.

## 9. Provenance model

Every import has a manifest and checksum. Each normalized record or document links to its source file/import, FHIR resource and ID when applicable, original locator/content hash, clinical and recorded times, mapping/parser version, and ingestion run. Derived assertions add assertion class, model/agent/prompt version where applicable, supporting source IDs, creation time, and verification/review status.

Reference evidence preserves corpus, document, chunk, publisher/source, version/date, section/page if available, license, checksum, ingestion/chunking/embedding versions, and exact stored span. Citation verification is deterministic against that span.

### 9.1 Canonical clinical model version 1.0.0

Both patient-data import paths normalize into the same Pydantic contract
family before persistence. The contract covers `Patient`, `Encounter`,
`Condition`, laboratory `Observation`, `MedicationRequestSummary`, `Allergy`,
`ClinicalNote`, `ClinicalAssertion`, `SourceArtifact`, and `ImportManifest`.
FHIR R4 is represented only as a `SourceFormat`; modality remains either
`structured_clinical_data` or `unstructured_clinical_text`.

Every normalized clinical fact has a UUID internal ID, exact source artifact and
locator, optional patient/encounter scope, separate event and recorded times,
import time, parser/run provenance, and assertion type. `SourceArtifact` retains
the immutable original JSON or text. FHIR-origin facts additionally retain the
resource type and original resource ID. Date-only clinical times are not coerced
into false timestamp precision.

Assertion type (`observed`, `extracted`, `model_inferred`, `hypothesized`,
`clinician_confirmed`, or `clinician_rejected`) is distinct from verification
and lifecycle status.
Confidence is accepted only for extracted, model-inferred, or hypothesized
assertions. The contract requires `clinician_rejected` assertions to have
rejected verification status and forbids that verification state for other
assertion types. This separation prevents a source fact, model claim, and
clinician decision from being conflated.

SQLite tables mirror these contracts through Alembic revision
`0005_text_structure`. Foreign keys bind normalized records to immutable source
artifacts and patient/encounter context. A source-resource mapping preserves each
FHIR resource JSON, `fullUrl`, source key, normalization outcome, and stable
normalized target. SQLite remains operational truth; no graph projection or
automatic schema creation is introduced by the importer.

### 9.2 Local FHIR R4 importer

The importer is a module used by both the CLI and FastAPI, not an independently
deployed microservice. It parses a local Bundle or individual resource with
`fhirclient==4.2.0` base R4 models, applies project invariants, resolves only
explicit unique references, normalizes through the canonical Pydantic boundary,
and commits artifact, manifest, mappings, and records atomically. Exact checksum
replays are idempotent and stable source identities update without duplication.
Normalized IDs and source keys are scoped by the explicit dataset ID so
unrelated sources that reuse relative FHIR IDs are not merged.
Unsupported and unusable resources remain visible in the report. This validation
does not evaluate profiles, implementation guides, or terminology conformance.
See `docs/FHIR_INGESTION.md` for the operational contract.

### 9.3 Clinical text importer and retrieval

TXT, CSV, JSON, and FHIR `DocumentReference` content normalize into
`ClinicalNote` records in the unstructured clinical-text modality. The source
artifact retains the exact decoded input; notes retain separate original and
deterministically cleaned text. Stable chunks reference exact cleaned-text
character offsets and checksums. Versioned section/paragraph/sentence-aware
chunks additionally retain alignment to decoded original note text. Existing
chunks remain explicitly legacy after migration `0005_text_structure`. Section
headings and punctuation boundaries are deterministic metadata, not model
extraction.

Direct note linkage accepts only existing canonical patient/encounter UUIDs.
Missing/nonexistent mappings reject direct TXT/CSV/JSON imports unless the
caller explicitly enables `allow_unlinked`; requested IDs and that decision are
preserved. Mismatched existing patient/encounter mappings always reject. Note and
individual chunk reads enforce patient/note scope. FHIR linkage uses the same explicit reference resolver as structured
resources. Patient context retrieval is server-scoped by patient UUID and returns
source summaries for structured records plus linked notes/chunks.

FHIR attachment URLs are read only when they are relative `.txt` paths resolving
beneath an explicitly configured local root. Absolute, traversal, symlink escape,
external, missing, non-text, oversized, or invalid-encoding attachments produce
an unavailable outcome with the original resource preserved. No URL fetch or
content execution exists. See `docs/CLINICAL_TEXT_INGESTION.md`.

## 10. Security and privacy model

- Local authentication and role/purpose checks protect imports, patient views, workflows, and review actions.
- Patient scope is enforced in FastAPI, domain repositories, MCP, graph queries, and workflow artifacts.
- Clinical content is excluded from general logs, MLflow parameters/tags, and traces; correlation uses opaque IDs.
- File imports use size/type limits, safe parsing, atomic transactions, allowlisted paths for local `DocumentReference` content, and no arbitrary URL fetching.
- External documents and model/tool results are untrusted. Prompt-injection defenses are enforced by data/tool separation, allowlists, schemas, bounded context, and post-generation verification.
- Secrets are environment-provided and never stored in prompts, artifacts, source control, or telemetry.

This is a PoC security posture, not a compliance certification.

## 11. Deployment and process model

The supported development topology is local processes, optionally coordinated by a minimal local container setup when introduced by a milestone. Required runtime processes for the successful full demonstration are the FastAPI app, frontend, Neo4j, independently running A2A Evidence Agent, MCP server, local Ollama-compatible service, and MLflow tracking. SQLite and FAISS are local artifacts with controlled paths. During component development or an outage, the application must expose an honest unavailable/degraded state rather than substitute generated output.

Every service exposes an actual health/capability status. The UI distinguishes ready, degraded, unavailable, and incompatible states. Ports and paths are configurable. CPU operation is preferred; model resource requirements and downloads must be disclosed.

## 12. Observability and evaluation

Lightweight tracing propagates one correlation ID across API, harness, MCP, A2A, retrieval, generation, and review without recording patient text. Audit events are separate, append-oriented domain records. MLflow tracks actual run configuration, manifests, metrics, artifacts, and outcome status.

The implemented research runner (`mage-med-research`) owns isolated synthetic
SQLite/index artifacts and calls the established ingestion, retrieval, generation,
verification and harness services. Its live reliability arm starts real backend/
MCP and independent A2A workers. Policy ablations use explicitly labeled read-only
fixture capabilities; they do not replace live protocol acceptance. Production
authorization and verification gates are unchanged. No additional agent exists.

Evaluation MLflow uses the official local SQLite client, typed allowlisted
metadata and hash correlations, with telemetry disabled. It never uploads raw
clinical text, prompts, source IDs, credentials or protocol traces. This bounded
tracking integration does not claim global application autologging. Chest X-ray
evaluation is a blocked prerequisite entry, not another patient modality or an
implemented imaging service. See [research evaluation](RESEARCH_EVALUATION.md).

Evaluation compares deterministic structured/vector baselines and the hybrid workflow on versioned synthetic questions and expected source sets. It measures retrieval, citation/provenance coverage, policy behavior, latency, errors, and review-state correctness without converting model confidence into clinical probability.

## 13. Architectural decisions fixed for the PoC

Milestone 21's runnable `clinical_intelligence` v1.1.0 flow is Context (three MCP
reads), workflow graph MCP read, independent A2A Medical Evidence (two approved
MCP reads mediated by the harness), local synthesis on the collected evidence,
Verification Agent and deterministic review-packet composition. Every step
passes a harness verification checkpoint. Synthesis/composition are explicit
bounded operations, not extra agents or disguised read tools. Source tables
remain untouched. See [CLINICAL_WORKFLOW.md](CLINICAL_WORKFLOW.md).

Workflow routes enforce the configured research-reviewer role and server patient
grants, defaulting to synthetic patients only. Nonblocking start/status/result
routes reuse the same persisted state machine. The main profile requires actual
returned graph paths and vector contributions before generation. The versioned
synthetic case and `scripts/run_clinical_demo.py` reproduce real imports, replay,
projections, protocol workers, local synthesis, verification and pending review;
outages produce explicit failures without fabricated output. Existing deterministic
profiles and immutable review artifacts keep their contracts.

1. Exactly two patient modalities; FHIR is a format and the reference corpus is separate.
2. SQLite is operational truth; Neo4j and FAISS are derived, rebuildable stores.
3. Exactly Clinical Context, Medical Evidence and Verification. Medical Evidence runs independently over genuine A2A; reference-only research remains a separate pending corpus/contract dependency.
4. Exactly one read-only clinical-context MCP server.
5. A custom deterministic harness, rather than an autonomous planning framework, owns policy and execution.
6. Local pretrained embeddings and a local Ollama-compatible LLM prevent default patient-data egress.
7. Source-grounded artifacts and explicit clinician review are required; unavailable components fail honestly.
8. The implementation is incremental across the 25 milestones in `IMPLEMENTATION_PLAN.md`; this architecture document does not authorize premature scaffolding.

### Human review history and revision lineage (Milestone 21 extension)

Reviewer decisions are authenticated research-packet actions, never clinical
record mutations or medical validation. APPROVE completes a pending packet after
canonical reverification; REJECT and REQUEST_REVISION close the reviewed run with
separate explicit error/review states. A revision starts a new patient-scoped run
linked by `revision_of`, requiring fresh generation, verification and review.
Original generation artifacts remain immutable across cycles. The existing
append-only SQLite artifact ledger stores decision identity, comment, run/report
IDs, artifact digest and lineage atomically with review state and audit. Comments
are excluded from the content-free trace. No new agent, migration or clinical
write capability is introduced. See CLINICAL_WORKFLOW.md for API and compatibility.

### Local account API boundary (Milestone 21 extension)

The account boundary supersedes earlier descriptions of a single configured
harness HTTP bearer. All clinical routes, including preserved aliases, now use
SQLite-backed local accounts and expiring digest-only opaque sessions. Clinician
and Researcher roles require explicit patient grants; Researchers additionally
require synthetic provenance and cannot review packets. Admin manages imports,
indexes/reference metadata, grants and access audit. Password provisioning is a
trusted operator CLI action with getpass, never public registration. Migration
0008 owns accounts/tokens and an append-only privacy-safe access audit.

Central FastAPI dependencies enforce role/scope before dispatch; decorated
application services independently refresh database permissions and apply scope
within threaded/background calls. Patient listings filter before pagination.
MCP independently verifies current originating account grants alongside its signed
workflow capability. CLI batch entry points remain trusted local operator paths;
A2A retains only bounded delegated spans. No hosted identity provider, clinical
write capability, new agent or infrastructure service is introduced. Detailed
API paths, error/migration compatibility, local setup and limitations are in
[API_AUTH.md](API_AUTH.md).

### Projection read isolation and request-local provenance loading

Graph views and neighborhoods authorize source artifacts through the requesting
patient's own observation provenance, and concepts through that patient's own
mapping edges. Shared concept nodes do not confer access to another patient's
source metadata. Concept provenance in responses comes from the requesting
patient's mappings, including when a legacy shared node stores another source
ID. This is a read-boundary correction; stored IDs and response contracts remain
compatible. Genuine Neo4j tests cover distinct imports and shared Bundles.

Canonical SQLite snapshots retain ORM provenance/encounter references only for
their read transaction to prevent repeated identity-map loads. No patient-data
cache survives the request. See [integration testing](INTEGRATION_TESTING.md)
for measured query counts, scope regressions and cold/warm latency limitations.

### Recovery R2/R3: implemented reference corpus and graph

The 2026-12-03 recovery adds a small actual NLM MedlinePlus diabetes/glycemic-test
corpus, version `medlineplus-diabetes/1.0.0`. It is external reference knowledge,
separate from both patient modalities. Publication dates remain unknown/null;
document snapshot versions, supplied source-update dates, publisher/URLs,
public-domain permission/attribution, original text/checksum and exact spans are
preserved. See [REFERENCE_CORPUS.md](REFERENCE_CORPUS.md) for the implemented
manifest and CSV/JSON concept/relationship contract, sources and commands.

SQLite migration `0009_reference_corpus` adds corpus, concept and relationship
catalogs, reusing existing reference document/chunk storage and transaction
writer. Offline TXT/Markdown input is bounded, path-safe and hash-verified.
Same-version changes are rejected; repeat import is idempotent. Catalog,
document metadata, content and complete aligned chunks are checked on reads.
Existing cached CPU MiniLM and separate FAISS reference scope are reused, with
model revision and corpus version in the persisted index provenance.

`ReferenceGraphService` and `ReferenceGraphRepository` extend the existing
typed Neo4j boundary. Existing node kinds represent EvidenceDocument,
EvidenceChunk, SourceArtifact and ClinicalConcept. Graph schema migration
`0003_reference_projection` adds a corpus-scope index; DERIVED_FROM now also
permits chunk→document, without adding a tier or patient modality. The actual
operator projection has 97 public nodes, 447 internal relationships and eight
scoped patient mention bridges. Public concepts are versioned per corpus, not
implicitly equivalent across corpora or terminology systems.

```text
patient-owned prefix                  public corpus suffix
Patient → [Encounter →] Assertion/Note → Concept ← Chunk → Document → SourceArtifact
```

Every mention/association retains source IDs, exact offsets/hash, curation state
and corpus version. Concept→concept ASSOCIATED_WITH is explicitly noncausal;
MAPS_TO is available only with supplied source provenance. Candidate assertions
are extracted/UNVERIFIED, never automatically clinically confirmed. Literal
patient mentions do not establish disease presence, negation handling or expert
medical entailment. The read service independently checks the entire fixed
path against canonical SQLite-derived nodes/edges. Public sharing never permits
expansion into another patient's records. Current account scope is refreshed
and import/sync is Admin-only; CLI remains trusted local operator access.

Per-corpus rebuilds run transactionally and preserve other versions/patients.
Rebuilding a patient's existing projection removes that patient's derived
reference bridges, which require an explicit reference resync. Stale/corrupt
reference content/graph properties are rejected rather than silently repaired.
The original patient queries exclude `reference_scope` edges: their patient-only
API and vector/graph/hybrid retrieval behavior remain unchanged.

This is source-linked reference projection, **not reference-aware GraphRAG**.
R4 still requires a separate reference evidence contract/resolver and retrieval
fusion. R5 must then integrate that path with A2A, synthesis and verification.
Harness, MCP, A2A, generation and the two-modality enum were not changed here.
Earlier aspirational diagrams describe the target; those R4/R5 paths are still
pending. No new service, autonomous role, PDF parser or model training is added.

### Recovery R4/R5: reference-aware retrieval and clinical workflow

Separate `ReferenceEvidence` schema 1.0.0 carries stable `ref:<chunk UUID>` IDs,
exact corpus/document versions, stored text/offsets/hashes, publisher/URL/license,
publication/update/import/retrieval dates, concept IDs, actual graph paths,
channel contributions, provenance and applicability limits. It has no patient
ID or patient modality. Existing patient evidence remains unchanged; new mixed
synthesis uses `pat:<existing UUID>` aliases without changing patient source IDs.

`ReferenceRetrievalService` reuses existing MiniLM, reference FAISS, BM25, shared
normalization/weighted RRF and the Neo4j repository. Three modes explicitly select
vector-only, graph-only or four-channel hybrid (vector/keyword/concept/graph).
Graph-only/hybrid traverse public concepts, at most one curated association,
chunk, document and source artifact, checking all returned properties against
the canonical R3 projection. Corpus/version allowlisting, source/index integrity,
bounded limits, unique chunk identity and explicit degraded/unavailable channels
are independent of patient access. No vector hit is called a graph path.

The existing MCP server retains its five tool names. The evidence-search input
gains optional reference scope/query/configuration, and a signed corpus grant
bound to the active patient/workflow/purpose/trace. Reference results occupy a
separate collection; patient evidence is empty for that branch. Both endpoints
recheck authorization; the server checks current account grants and exact
server-owned reference request. No SQL/Cypher/write/general-network tool exists.

The independent Medical Evidence Card 4.0.0 / A2A protocol 1.0 retains patient
delegation schema 1.0.0 and adds reference schema 2.0.0. Reference tasks contain
public catalog-derived labels, concept IDs and corpus/configuration, without
chart/notes. Opaque patient/workflow/task/trace IDs remain for signed local task
ownership. INPUT_REQUIRED requests only the existing evidence-search MCP tool;
the harness invokes genuine MCP and resumes the same A2A task with authentic
reference results. The service returns `medical-reference-v1`, and the harness
checks exact source/result equality. No new agent or remote model/store client.

`clinical_intelligence_reference` 1.0.0 registers Context, patient graph, patient
hybrid, reference Evidence over A2A, mixed local synthesis, Verification and review
composition. Original `clinical_intelligence` 1.1.0 remains available. The existing
harness controls all state, scope, permissions, deadlines, tool/token/step budgets,
verification checkpoints and human review; this is an extension, not a new engine.

Mixed context reserves both patient modalities and reference spans. The configured
Ollama provider uses prompt `clinical-reference-synthesis-1.1.0`, constrained exact
quote choices and unconfirmed applicability labels. Contradiction choices are
distinct patient sources flagged by existing deterministic rules, never invented
same-source pairs. Other possible contradictions remain unassessed. The typed
package keeps structured facts, notes, patient graph edges, references, conflicts,
missingness and provenance separate. Pure verification reads cannot erase actual
retrieval contributions during packet composition.

Existing patient verification still checks canonical scope/values/units/time.
`ReferenceVerifier` separately resolves authorized corpus versions, document/chunk
identity, hashes, exact excerpts and real graph paths. Citation types, duplicate
claims, missingness and source consistency are checked; clinical applicability
and semantic entailment require review. The Verification Agent consumes the report
and independent harness gates repeat it, including on approval after a review
pause. Generated content remains in workflow artifacts, never clinical records.

React adds a reference-mode checkbox and source inspector (title/publisher/URL,
exact excerpt, dates/version/hash/offsets, actual path JSON and verification).
Historical patient-only packets remain readable. There is no full graph redesign.
Actual isolated real-model/protocol acceptance and failed attempts are recorded
in PROGRESS.md; runtime-wide MLflow/trace joining remains R6, visualization R7,
final evaluation R8 and release R9. See ADR 003, GRAPHRAG.md, MCP_A2A.md and
REFERENCE_EVIDENCE_CONTRACTS.md for contracts, commands and limitations.

### Recovery R6: routine execution tracking and persisted lineage

`operations/` in the backend extends the existing SQLite execution ledger and
MLflow evaluation boundary. Migration `0010_workflow_tracking` adds
`workflow_tracking` and `workflow_requests`; delivery markers commit atomically
with workflow checkpoints. There is no extra orchestrator, agent, database type,
collector, model registry or inference/training path. Evaluation retains its
existing API/experiments and now shares the extracted local MLflow destination
helper with runtime exports. The backend directly declares the already-pinned
MLflow Skinny dependency; no dependency versions changed.

Request middleware preserves the public validated request-ID echo, introduces a
server-generated opaque execution-request UUID, hashes the caller ID for
operational correlation, and uses the server UUID in generic logs. Successful
scoped workflow mutations join the existing workflow/trace IDs; denied guessed
paths remain unattributed. API/adapter authorization is unchanged and never
trusts correlation IDs as credentials.

Existing MCP `_meta` gains an optional per-call UUID, recorded on both client
and server trace events; the server still independently checks grants, active
workflow, trace and patient/tool/corpus scope. Actual A2A task and message IDs
join the same ledger. Additive nullable trace fields preserve old records.
Typed operational spans project actual agent/tool/MCP/retrieval/generation/
verification timing, parent IDs, outcomes, categories and attempts. Successful
inference uses the existing synthesis run ID and actual returned model receipt;
final verification links its canonical report ID. Detailed clinical artifacts
stay in the restricted operational store, outside generic telemetry.

A bounded local worker exports settled executions to
`mage-med-runtime-workflows` using official MlflowClient. MLflow and artifact
locations are local-only; clinical databases and remote artifact destinations
are rejected. Snapshots contain only allowlisted configuration, public labels,
execution IDs, hashes, measured numeric metrics and explicit status. They omit
patient/source IDs, names, notes, clinical questions, prompts, answers, review
comments and credentials. Unknown model labels are hashed; missing usage or
identity receipts are not replaced with configured defaults.

The execution run finishes at AWAITING_REVIEW with pending review. A later
review—including one after process restart—has a separate MLflow review run
linked to that execution. Rejection, revision requests and failed approval gates
remain distinct; a failed review gate cannot overwrite a successful execution
run. Tracking outages persist degraded delivery without failing the clinical
workflow; no success is fabricated and unchanged failed deliveries are not
retried continuously. Newly linked HTTP mutations invalidate stale snapshots.
This is local single-process delivery, not a distributed exactly-once service.

The existing Knowledge & Operations workbench adds patient-scoped summary and
lineage APIs, sample/window/truncation labels, measured counts, small-sample
percentile abstention and actual MLflow IDs. Existing health/model availability,
graph inspector and trace table remain. Historical untracked runs are explicit;
there is no automatic backfill or simulated activity. Interactive multi-tier
node-link visualization remains R7. See MLOPS.md, OBSERVABILITY.md and the dated
PROGRESS.md evidence for exact fields, commands, failures and actual acceptance.

### Recovery R7: scoped graph, evidence and execution presentation

The existing routes, session/patient scope, assistant, review mutations and
operational APIs remain. Cytoscape.js 3.35.0 (MIT, pinned with npm lock) renders
actual backend elements using a bounded CoSE layout. It adds keyboard-compatible
node/edge selectors, search, zoom/pan/fit, encounter/time/tier/relationship filters,
two-hop expansion, reset and a tier legend. Tier4 is explicitly empty because the
current application does not project persisted hypotheses into Neo4j; generated
hypotheses remain separately labeled in the review packet. No nodes are invented.

Authenticated `POST /api/v1/patients/{patient_id}/graph/explore` is additive to
the existing table/JSON API. `GraphExploreRequest/Response` live in shared Python
contracts; `scripts/generate_graph_contracts.py` generates the TypeScript wire
contracts. Bounds are 200 nodes, 600 edges, 160 paths and two hops, with explicit
truncation. There is no global graph endpoint or arbitrary Cypher. The repository
uses fixed parameterized queries over independently patient-scoped graph IDs.
Current canonical SQLite projections validate actual graph properties and
relationships before display; stale patient data fails with409. Shared terminology
metadata is enriched only from the current patient's authorized source. Missing
patient projection returns an honest empty response; graph outage returns503.

Reference authorization is separate. Existing reference services check real
cross-tier traversals against the current manifest and graph projection.
Document metadata and original character excerpts come from that checked corpus.
Missing/stale reference packages degrade explicitly. Reference documents remain
public context, never patient findings. Patient time filters exclude unknown fact
times and do not interpret reference publication dates as clinical timestamps.
Node/source selection uses existing authorized source/note APIs; raw source
content is requested only on explicit inspection and the existing multi-patient
artifact restriction remains. React escapes source content and public links
require HTTPS.

Saved workflow evidence highlights require actual checked graph relationships.
Patient retrieval currently persists individual relationships, so these are
shown as single-edge contributions rather than an invented connected route.
Reference retrieval paths must match fresh checked paths. Cross-tier paths and
saved retrieval paths have separate labels. Vector-only evidence never creates
an edge. Direction, provenance, assertion and verification status are inspectable;
ASSOCIATED_WITH remains explicitly noncausal. Default views are bounded subsets,
not a complete longitudinal chart or graph editor.

The patient inspector distinguishes structured observations, note excerpts and
external references from generated hypotheses, conflicts and missingness.
Per-claim deterministic results retain unsupported/indeterminate states; citation
existence is not clinical entailment. Source and evidence anchors remain linked.
A compact execution timeline projects R6's actual persisted spans and trace
correlations, including failures, dependency errors and retry attempts. Measured
stage duration determines bar length; no animation predicts success. Missing
stages are not inferred as successful/skipped. Existing detailed trace/lineage
views, counts, latency, tracking state and executed model/corpus/configuration
metadata remain available. No hidden model reasoning or unrestricted tool payload
is added. See PROGRESS.md for actual acceptance and remaining visualization limits.
