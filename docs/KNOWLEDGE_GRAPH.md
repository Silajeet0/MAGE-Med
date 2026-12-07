# Multi-tier knowledge graph - implemented release scope

SQLite is canonical. Neo4j is a versioned, rebuildable projection; FAISS is a
separate vector projection. This overview links the detailed contracts in
[GRAPH_DESIGN.md](GRAPH_DESIGN.md), [GRAPH_SYNC.md](GRAPH_SYNC.md) and
[REFERENCE_CORPUS.md](REFERENCE_CORPUS.md), rather than defining a new schema.

## Tiers and actual population

| Tier | Allowed node kinds | Application state |
| --- | --- | --- |
| Temporal patient facts | Patient, Encounter, Condition, Observation, Medication, ClinicalNote | Source-grounded patient projection |
| Biomedical concepts | ClinicalConcept | Source-supplied terminology and versioned public glossary |
| Reference/evidence/provenance | EvidenceDocument, EvidenceChunk, SourceArtifact | Patient provenance plus actual public corpus projection |
| Nonconfirmed inference | Hypothesis, InferenceRun | Schema/validation implemented; application projection not populated |

The current UI explicitly shows an empty inference tier. Generated packets and
review decisions are persisted in SQLite, not invented as Neo4j facts.
Allergies remain in SQLite/timeline/evidence; the graph projection does not have
an Allergy node kind. Medication nodes summarize source MedicationRequest, not
administration or an instruction to prescribe.

```mermaid
flowchart LR
  P[Patient] -->|HAS_ENCOUNTER| E[Encounter]
  E -->|HAS_OBSERVATION / HAS_CONDITION / HAS_MEDICATION / HAS_NOTE| F[Scoped fact or note]
  F -->|DERIVED_FROM| S[Patient source artifact]
  F -->|MAPS_TO or source-checked mention| C[Biomedical concept]
  C -->|ASSOCIATED_WITH, causal=false| C2[Public concept]
  R[Reference chunk] -->|MENTIONS_CONCEPT| C2
  R -->|DERIVED_FROM| D[Reference document]
  D -->|DERIVED_FROM| A[Public source artifact]
```

## Schema and temporal properties

Graph contracts live in `services/knowledge_graph/.../models.py`; repository
templates and reference traversal live in `repository.py` and `reference.py`.
Every node retains stable ID, kind/tier/schema version, source artifact,
provenance, ingestion time, assertion class and verification state. Patient
nodes/edges retain patient scope. Facts preserve event and recorded times;
missing event time is not silently replaced with import time in the graph.
Relationships retain their own stable ID and provenance. Actual patient retrieval
stores individual relationships, not a guarantee of a complete connected path.

Versioned idempotent graph migrations are `0001_multi_tier_graph`,
`0002_patient_projection` and `0003_reference_projection`. Community-compatible
constraints/indexes cover identity, patient/event/source and reference scope;
Pydantic validates invariants that are not Community property constraints.

## Concepts, reference evidence and provenance

The real corpus is five NLM medical-test documents/49 chunks, 38 glossary
concepts and four source-attributed associations. Local glossary IDs are not
invented SNOMED/LOINC codes. Reference projection includes corpus/document
versions, exact source spans, offsets, checksums, license/attribution and curation
state. Public concepts do not carry patient observations. Literal patient
mentions create bounded provenance-bearing bridges, not disease diagnoses,
causal links or expert-negation/applicability judgments. ASSOCIATED_WITH is
always noncausal; candidate associations remain unverified.

## Scope, traversal and rebuild

Only allowlisted parameterized query templates execute. Patient ownership is
checked on scoped nodes/edges; public concept sharing cannot expand into another
patient. Source validation compares returned graph properties with canonical
SQLite projections. Clinical/user text never becomes arbitrary Cypher.
Per-patient/per-corpus synchronization is transactional. Rebuilding a patient
projection removes its derived reference bridges, requiring a reference resync;
it does not edit original clinical records. Destructive tests use a disposable
instance, never the operator's graph or existing evaluation projections.

## Inspection and evidence

The authenticated explorer endpoint and Cytoscape UI use real backend nodes,
edges, provenance and checked paths. Limits include 200 nodes, 600 edges, 160
paths and bounded expansion; truncation is visible. Patient, public reference,
saved retrieval and cross-tier paths have separate meanings. Zoom/filter/source
navigation and patient switching are exercised by the Chrome smoke driver.
Actual R9 receipts are in FINAL_RELEASE_REPORT.md. Source correspondence and
graph association remain different from medical entailment. R8 retrieval
comparisons in EVALUATION_RESULTS.md found vectors superior on the given narrow
labels; graph presence is not evidence of retrieval-quality improvement.
