# Versioned biomedical reference corpus — R2/R3

Prompt26 audits supplied MedlinePlus health-topic and MeSH XML separately with
`scripts.audit_reference_coverage`. These are acquisition catalogs, not accepted
reference packages; the five-document corpus below remains unchanged and is
reused in the isolated cohort. New summary/descriptor/literature ingestion needs
the existing exact-span/license contract and appropriately scoped adapters.
See BIOMEDICAL_REFERENCE_ACQUISITION.md and DATASET_VALIDATION_REPORT.md.

This reference knowledge is separate from both patient modalities. It is not a
third modality, a clinical guideline engine, or evidence of medical validity.
Patient retrieval and reference knowledge retain separate source scopes. R4/R5
now connect this unchanged corpus through separately typed retrieval, bounded
MCP/A2A and mixed local synthesis; dated results are in PROGRESS.md and ADR 003.

## Actual corpus and permission

`data/reference/medlineplus-diabetes/1.0.0/manifest.json` binds five actual NLM
MedlinePlus medical-test snapshots to their UTF-8 Markdown, checksums, source
URLs, publisher, attribution, permission evidence and upstream HTML checksums.
Topic selection follows the synthetic case's HbA1c/diabetes history. Synthetic
notes were not used as external medical evidence.

| Document ID | Actual source | Displayed last-update date |
| --- | --- | --- |
| `hba1c` | [Hemoglobin A1C (HbA1c) Test](https://medlineplus.gov/lab-tests/hemoglobin-a1c-hba1c-test/) | 2025-05-20 |
| `blood-glucose` | [Blood Glucose Test](https://medlineplus.gov/lab-tests/blood-glucose-test/) | 2024-12-30 |
| `diabetes-tests` | [Diabetes Tests](https://medlineplus.gov/lab-tests/diabetes-tests/) | 2024-09-30 |
| `insulin` | [Insulin in Blood Test](https://medlineplus.gov/lab-tests/insulin-in-blood-test/) | 2026-09-30 |
| `ketones` | [Ketones in Blood](https://medlineplus.gov/lab-tests/ketones-in-blood/) | 2025-05-20 |

[NLM's reuse policy](https://medlineplus.gov/about/using/usingcontent/) expressly
identifies its medical-test information as public-domain federal-government
content and requests attribution. The package uses the explicit local identifier
`LicenseRef-NLM-Public-Domain`, **not an invented CC0 license**. This additive
allowlist value is restricted to NLM medical-test URLs by the package loader.
The permission record includes the inspected policy URL and downloaded policy
checksum. Source attribution is retained and no NLM endorsement is implied.

Only medical body sections were extracted; navigation, logos, images, links to
third-party works and reference lists were excluded. Medical wording was not
paraphrased or generated. The deterministic extraction retains headings and
paragraphs with whitespace normalization; imported files are the exact preserved
source snapshots against which character offsets resolve. Raw downloaded HTML
is retained locally under the ignored R2/R3 run directory, not redistributed.

**Publication dates are unknown and remain null.** The dates above are explicitly
`source_updated_date`, not publication dates. Document versions are labeled
retrieved snapshots with upstream checksum suffixes, not fabricated publisher
editions. The manifest records the actual retrieval timestamp.

The accepted package has **5 documents, 40,019 source characters, 49 stored
chunks, 38 glossary concepts and 4 source-attributed candidate associations**.
Concepts include laboratory tests, biomarkers, diseases, symptoms and findings
actually mentioned by the documents. Local glossary IDs do not imply SNOMED or
LOINC mappings. No terminology codes/versions were invented to reach a quota.

## Package and stored provenance

The local package has `manifest.json`, `documents/*.md`, `concepts.json`,
`relationships.json` and `licenses/medlineplus-public-domain.txt`. Contracts are
in `mage_med_contracts.reference`; the loader is
`mage_med_ingestion.reference_corpus.load_package`.

- Manifest schema `1.0.0`: stable corpus ID/version, title, curator, retrieval
  timestamp, synthetic flag, bounded document catalog and hashed table files.
- Documents: stable source ID, path/hash, actual title/publisher/source URL,
  nullable publication date, separately supplied last-update date, explicit
  version/basis, permission path/hash/URL, attribution, upstream hash and
  extraction version. TXT and Markdown are UTF-8 plain text inputs.
- Concepts: stable local ID, label, category, literal aliases, optional supplied
  system/code/version, exact document/character span/quote, curator and curation
  state. Categories support Disease, Symptom, ClinicalFinding, LaboratoryTest,
  Biomarker, Medication, ClinicalConcept and TerminologyCode without introducing
  additional patient node types. Codes must themselves occur in the source span.
- Relationships: stable ID, source/target concept IDs, MAPS_TO or ASSOCIATED_WITH,
  exact source document/span/quote, curation state and `causal=false`. Both
  endpoint terms must occur in the cited span. This mechanical correspondence
  check does not establish medical entailment or independent expert curation.

Concept and relationship tables accept JSON arrays or CSV. CSV uses the JSON
field names except that `source.document_id/start_offset/end_offset/quote` are
flattened to `document_id,start_offset,end_offset,quote`; `aliases` is a JSON
array string and `causal` must be literal `false`. Optional code fields use empty
cells for null. Missing/duplicate columns, malformed rows, extra fields, unknown
versions/categories, duplicates, unsupported licenses, unsafe paths, bad hashes,
out-of-range spans and unsupported endpoints fail before writes. There is no
runtime URL fetch or arbitrary filesystem traversal.

All concepts/associations in this initial corpus remain **candidate and
clinically unverified**, even though their exact source spans have been checked.
No simulated clinician approval is attached. ASSOCIATED_WITH never becomes
causation. Existing SUPPORTED_BY semantics for nonconfirmed hypotheses are
preserved; they were not repurposed to assert verified medical facts.

PDF is not an existing reference input adapter and is not needed for these
accessible sources. It is intentionally not added: provide permitted extracted
TXT/Markdown with extraction/page provenance instead. This avoids an unrelated
document/model dependency and does not claim PDF offsets were validated.

SQLite migration **`0009_reference_corpus`** adds only `reference_corpora`,
`reference_concepts`, `reference_relationships`, their foreign keys and indexes.
Existing `reference_documents`/`reference_chunks` and embedding services are
reused. The importer shares their transaction writer, so catalog failure rolls
back documents/chunks too. Original text, document metadata, per-document import
time, cleaned text, chunk IDs/offsets and checksums remain in the original tables;
the full accepted manifest/permission/extraction metadata remains in the corpus
record. Reimport of identical data is idempotent; changed metadata/content at
the same corpus ID/version is rejected. New content requires a new version.

Persisted catalog, document metadata/content, normalization and complete aligned
chunk generation are verified again when loading, before graph projection or
reference traversal. Inputs are not trusted merely because a checksum was once
supplied. SQLite remains operational truth.

## Reference graph and patient isolation

`ReferenceGraphService` uses the existing typed repository through
`ReferenceGraphRepository`. No new graph database or autonomous component is
introduced. The four existing logical tiers and node kinds are preserved.

- EvidenceDocument → SourceArtifact: DERIVED_FROM.
- EvidenceChunk → EvidenceDocument/SourceArtifact: DERIVED_FROM.
- EvidenceChunk → ClinicalConcept: MENTIONS_CONCEPT with an exact original
  document span. Source grounding is lexical and remains unverified clinically.
- Source-attributed concept → concept associations retain their catalog ID,
  source document/span/quote, curator and noncausal status.
- Patient assertion/note → corpus concept: scoped MENTIONS_CONCEPT from an exact
  literal match in authorized canonical structured fields or note text, with
  patient source fingerprint, private provenance and offset basis. This is a
  candidate mention, not an assertion that a condition is present. Negated and
  historical text must still be inspected in its original source.

The navigable cross-tier shape is:

```text
Patient → [Encounter →] Observation/Condition/Medication/ClinicalNote
        → ClinicalConcept ← EvidenceChunk → EvidenceDocument → SourceArtifact
```

Graph migration `0003_reference_projection` adds a corpus-scope index. UUIDv5
identities bind corpus/version/source IDs; source spans and chunk identities are
retained. Per-corpus rebuilds are transactional and do not erase temporal patient
nodes, another corpus/version or another patient's valid bridges. Rebuilding a
patient projection can remove that patient's derived bridges; rerun the explicit
reference sync for that patient afterward. No background repair is simulated.

The read query has a patient-owned prefix and a fixed public-corpus suffix, a
bounded result limit and timeout. Its nodes/relationships are independently
compared to current SQLite-derived expected identities, content and provenance.
Stale/corrupt graph/source data are rejected. It does not expand from a shared
concept into another patient's chart. Service methods refresh existing account
scope under an API principal; ingestion/synchronization require Admin, while the
CLI remains the existing trusted-local-operator boundary.

The old **patient-only** repository queries explicitly exclude the new
`reference_scope` edges. That compatibility guard prevents reference paths from
being mistaken for stale canonical patient projection paths. It does not fuse
reference candidates into GraphRAG: that remains R4. MCP/A2A tools and LLM
synthesis are unchanged; reference evidence is not supplied to them until R5.

## Commands and reproducibility

Use the pinned environment, existing cached weights and a running local Neo4j.
Apply migrations explicitly; never create schema in a request handler.

```powershell
.venv\Scripts\python.exe -m alembic -c apps/backend/alembic.ini upgrade head
.venv\Scripts\python.exe -m mage_med_backend.cli import-reference-corpus data/reference/medlineplus-diabetes/1.0.0/manifest.json
.venv\Scripts\python.exe -m mage_med_backend.cli index-reference-corpus medlineplus-diabetes 1.0.0
.venv\Scripts\python.exe -m mage_med_backend.cli reference-graph-sync medlineplus-diabetes 1.0.0 --patient-id <authorized-patient-UUID>
.venv\Scripts\python.exe -m mage_med_backend.cli reference-paths medlineplus-diabetes 1.0.0 --patient-id <authorized-patient-UUID> --limit 25
```

The index command reuses `EmbeddingService`, separate reference scope,
MiniLM revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, CPU/384 dimensions,
L2 normalization, the current chunker and trusted FAISS manifests. Missing
weights fail; there are no replacement vectors or downloads. Existing generic
reference document/index/search HTTP APIs remain usable with local account
authorization. R4/R5 now add the separate reference resolver/ranker and bounded protocol mode; see GRAPHRAG.md and MCP_A2A.md. The corpus assets and import contracts are unchanged.

Use a fresh isolated database/index root and a separate test Neo4j for tests
that corrupt data, rebuild or clean projections. The explicit live gate is
`MAGE_MED_RUN_NEO4J_SMOKE=1`, plus `MAGE_MED_REFERENCE_TEST_GRAPH=1` for the new
reference graph tests; genuine CPU/index tests require
`MAGE_MED_RUN_EMBEDDING_MODEL=1`. Current exact commands/results and actual graph
counts are recorded in PROGRESS.md and the ignored R2/R3 run receipts.

## Actual acceptance — 2026-12-03

The normal operator store contains 5 documents/49 chunks/38 concepts/4 candidate
associations after migration `0009_reference_corpus`. Reference FAISS has 49
genuine cached CPU vectors; repeated import/index reuse the same IDs/checksum.
The graph contains **97 public corpus nodes, 447 internal edges and 8 scoped
patient bridges (455 total edges)**. A bounded operator query returned **96
source-checked paths**, including the synthetic HbA1c observation through
Hemoglobin A1C to the NLM HbA1c document, exact chunk offsets 903–1689.

The live isolated two-patient graph test also traversed a note and verified
rebuild/version/isolation behavior. R2 tests: 35 passed; broader live graph,
patient retrieval and authorization: 43 passed; final metadata/license tests:
23 passed/1 real-model case deselected (already passed); CLI tests: 7 passed.
These are overlapping suites, not a summed distinct count. Full commands,
actual initial failures/fixes, preservation checks and receipt locations are in
[PROGRESS.md](PROGRESS.md). No full LLM workflow was rerun for R2/R3.

## Limits and next dependency

These five NLM patient-education documents do not constitute comprehensive
guideline coverage or an independently clinically reviewed ontology. Snapshots
may become outdated; publication precision remains unknown. Import/projection
reproducibility and exact-span correspondence do not validate clinical claims.
Original upstream pages may change; retained checksums identify these snapshots.

R4/R5 are now verified for this corpus: separate reference evidence, three
retrieval modes, actual public graph paths, bounded reference A2A/MCP, real local
synthesis and canonical mixed verification. See GRAPHRAG.md,
REFERENCE_EVIDENCE_CONTRACTS.md, MCP_A2A.md and the dated PROGRESS.md results.
The final operator workflow retrieved four chunks with twelve real paths and
reached AWAITING_REVIEW. Reference publication dates remain unknown and no
clinical applicability is automatically confirmed. R6–R9 remain open; no new
corpus population or source update was performed during R4/R5.
