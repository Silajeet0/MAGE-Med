# Reusable local dataset ingestion

This source-specific delivery extends the existing import services. It supports
only Synthea FHIR R4 with embedded/locally linked clinical notes, MedlinePlus
health-topic XML, and English MeSH descriptor XML. It adds no agent, clinical
action, model training, hosted inference, protocol, or storage architecture.

## Complete command (PowerShell compatible)

From the repository root, use the installed locked Python environment
(`. ./scripts/activate.ps1` on Windows). The pinned pretrained MiniLM weights must
already be cached in `MAGE_MED_EMBEDDING_CACHE_ROOT` (default
`var/embedding_models`). Ingestion never downloads models or data. Set
`HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` for explicit offline operation.

Start a **dedicated empty** Neo4j database before the first import; the example
uses Bolt port **38687**, separate from historical/operator and verification
graphs. Configure its credentials/database with the existing `MAGE_MED_NEO4J_*`
environment variables. Use the pinned existing Neo4j image/native setup and
sufficient memory; the earlier 256 MiB demo profile was too small for some supplied
charts. The command refuses a nonempty graph on the first connection for a new
output. Subsequent imports reuse that same dedicated graph and output binding.

Place source files at:

```text
data/raw/synthea/fhir/**/*.json
data/raw/synthea/<relative locally linked TXT paths>
data/raw/synthea/metadata/*.json
data/raw/reference/medlineplus/**/*.xml
data/raw/reference/mesh/**/*.xml
```

Then run this one command for all supported records:

```powershell
python -m scripts.ingest_datasets --graph-uri bolt://127.0.0.1:38687
```

The supplied Synthea metadata provides seed 43. If an export has no unambiguous
seed, append `--synthetic-seed <actual-generation-seed>`; never invent a seed.
All three source directories must contain supported inputs. Use `--source-root`
for another directory with this layout and `--output-dir` for a new isolated
output. Default output is `data/processed/datasets/`; it does not adopt or modify
`var/mage_med.db` or `data/processed/synthea/cohort.sqlite`. Source/output/graph
bindings must match on resume. Paths are local bindings, not portable provenance
that should be edited after moving a dataset.

## What the command does

1. Recursively discovers FHIR JSON and the two XML source types; hashes them and
   their linked-note/metadata dependencies. Reports `new`, `changed`, or
   `unchanged` against the prior inventory. Conflicting duplicate identities,
   unsafe source paths, malformed supported resources, and invalid XML fail.
2. Reuses `parse_fhir_json` and `LocalTextAttachmentResolver`. Originals are
   untouched; linked notes become immutable local snapshots in a derived Bundle.
   Receipts map original URLs/checksums to the prepared artifact. Resource IDs
   remain dataset-scoped. Changed/reverted sources have a nonclinical Meta
   revision extension so historical checksum replay cannot mask a reversion.
3. Extracts MedlinePlus titles, supplied aliases, summaries and assigned MeSH
   descriptors, and MeSH preferred labels, preferred-concept terms and scope
   notes. HTML is reduced to plain text; scripts/images/linked vendor content
   are excluded. External DTDs/links are never fetched; entity declarations and
   non-UTF-8 XML are rejected. Missing summaries remain missing.
4. Publishes checksum-versioned reference packages in deterministic groups of at
   most 20 documents, respecting existing contract bounds. Each includes extracted
   text, retained XML fragments, upstream record checksums, permission evidence,
   attribution, source URLs, extraction version and exact concept spans. English
   records only; at most 20 bounded supplied synonyms per concept. Full selected
   XML records retain omitted fields. Dates/releases are not inferred.
5. Applies existing Alembic migrations through `0010_workflow_tracking` and calls
   `FhirImportService` and `ReferenceCorpusService` for canonical SQLite writes.
   Supported-resource import failures retain their canonical report/ID and stop
   graph/index publication. Existing unsupported FHIR domains remain explicit
   resource outcomes, not new normalized clinical facts.
6. Calls `GraphSyncService` and `ReferenceGraphService` for the patient, reference,
   concept and provenance tiers. Patient-to-concept links use the existing literal
   mention policy with `candidate` curation and source offsets. They establish
   neither clinical findings nor terminology equivalence. No biomedical
   `MAPS_TO`/`ASSOCIATED_WITH` relationships are fabricated from XML hierarchy,
   titles, lexical similarity or topic links. Those XML fields remain available
   in the retained original record.
7. Calls `EmbeddingService` with the existing pinned CPU Sentence Transformers
   provider to build/reuse separate patient-note and reference FAISS indexes,
   then reloads each artifact through its integrity checks. Structured facts
   remain in structured/keyword/graph retrieval. Patients without note chunks
   report index `not_applicable`; no replacement text/vectors are generated.
8. Atomically saves a per-run receipt after each step. Failed/unavailable steps
   produce nonzero exit status. Rerun the **same command** after interruption or
   dependency repair: canonical transactions and compatible indexes replay;
   graph projections rebuild from SQLite. An OS lock prevents simultaneous writers
   to the same output and releases on process death. All retained corpus versions
   are projected again so rebuilding patient nodes restores their reference links.

## Outputs and use with the workbench

`canonical.sqlite` is the canonical store for this dataset. `sources/` and
`originals/` retain patient source snapshots, `packages/` contains versioned
reference packages, and `indexes/` holds versioned FAISS artifacts.
`runs/<UUID>.json` records source hashes, selection, step outcomes, resource
reports, corpus versions and index/model identities. `source-checksums.json` is
only an inventory baseline; an unchanged hash never substitutes for successful
canonical/graph/index checks. `source-revisions.json` retains source transitions.
Neither removed raw files nor changed snapshots delete historical patients,
source artifacts, corpus versions, indexes or workflow/evaluation artifacts.

Configure the existing backend to use the new store/index root/graph when ready:
`MAGE_MED_DATABASE_URL=sqlite:///data/processed/datasets/canonical.sqlite` and
`MAGE_MED_EMBEDDING_INDEX_ROOT=data/processed/datasets/indexes`, plus the dedicated
Neo4j configuration. Existing account/patient grants and the explicit
`MAGE_MED_REFERENCE_ALLOWED_CORPORA` allowlist still apply. Corpus IDs/versions are
in the receipt; ingestion does not grant clinical access or approve anything.

Permissions are distinct: the existing medical-test-only NLM license scope is
unchanged; new health-topic and MeSH identifiers have their own URL/permission
checks. Local hashed review evidence is in `data/reference/permissions/`.
Health-topic reuse/attribution is described in the
[NLM content policy](https://medlineplus.gov/about/using/usingcontent/) and
[XML documentation](https://medlineplus.gov/xml.html); MeSH attribution,
nonendorsement and version disclosure follow
[NLM MeSH terms](https://www.nlm.nih.gov/databases/download/terms_and_conditions_mesh.html).
The field selections follow the [topic schema](https://medlineplus.gov/xmldescription.html)
and [MeSH XML elements](https://www.nlm.nih.gov/mesh/xml_data_elements.html).

## Verified small subset — 2026-12-08

The verification copied one unchanged supplied Synthea Bundle (598,352 bytes),
MedlinePlus topic 6308 (A1C) and MeSH descriptor D006442 into
`data/processed/dataset-ingestion-verification/raw/`. It did not author replacement
clinical/reference records or import the full cohort/catalog. This command was
executed with `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`:

```powershell
python -m scripts.ingest_datasets --source-root data/processed/dataset-ingestion-verification/raw --output-dir data/processed/dataset-ingestion-verification/output --graph-uri bolt://127.0.0.1:37687 --patient-limit 1 --reference-limit 1 --synthetic-seed 43
```

Initial sandbox execution failed the graph gate because localhost sockets were
denied, while canonical imports and real indexes succeeded; that failed receipt
is preserved (`055a76ca-29eb-44be-a430-6fadf54fb451`). The same command with local
service access resumed successfully (`9ec2ec79-8281-4d96-9826-a752924b3430`), then
replayed successfully (`df21e4ac-0152-4eed-a230-2453cc1f7d94`), 14 passed steps each.

Actual store: 1 patient, 8 encounters, 17 conditions, 92 observations, 8 notes/
11 chunks; 2 reference corpora/documents, 5 reference chunks, 3 concepts,
**0 biomedical catalog relationships**. Neo4j: 195 nodes (including migration
metadata), 436 relationships, 3 candidate patient mentions. Three genuine FAISS
indexes hold 11 patient + 3 MedlinePlus + 2 MeSH vectors. All reload and return
source-scoped search results using MiniLM revision
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`; no LLM inference occurred.

Replay preserved every SQLite table row, complete graph properties/relationships,
and all FAISS payload checksums. The audit is saved locally in
`verification-summary.json`; `retrieval-verification.json` records actual index
queries. Manifests and verification artifacts remain ignored local data.
Full-scale throughput is unmeasured; this remains a sequential administrative
import. Missing services/models fail honestly. This delivery does not rerun
research evaluations or establish clinical coverage/validation.
