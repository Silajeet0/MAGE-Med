# MAGE-Med handoff - Prompt 26, 2026-12-08

**Paused at the user's explicit request: stop implementation and testing for
usage-limit/account/machine handoff.** Do not resume experiments or imports until
the user explicitly asks. The complete transfer inventory, process snapshot,
completed/partial/pending work and exact resume commands are in
[PROMPT_26_HANDOFF.md](PROMPT_26_HANDOFF.md).

Important portability limits: ignored raw/processed datasets, private manifests,
indexes, model caches and historical receipts will not transfer through Git
alone. dataset.json and the validator's saved output_dir contain absolute paths;
do not blindly edit provenance or remove binding safeguards on another machine.
Use the fresh isolated transfer-check commands in the detailed handoff. Final
saved integrity covers5,004 unchanged raw files,10 patient indexes plus one
reference index, and workflow states2 AWAITING_REVIEW/1 FAILED/1 unexecuted PENDING.
The last metadata command completed; no Python/Node process remained in the
read-only snapshot. Isolated Neo4j Java5100/6876 and Ollama17660 were observed;
pre-existing Java11740 is unrelated. No service was stopped after the stop request.

Prompt 26 authorizes external synthetic dataset integration after R9. Preserve
all R8/R9 results, original demo patients, supplied raw files and failed receipts.
Stop after focused integration; do not import the full cohort, commit or release.
Read DATASET_VALIDATION_REPORT.md and EXTERNAL_DATASET_INTEGRATION.md first.

## Architecture and code

Unchanged: two patient modalities, FHIR R4 exchange, SQLite0010 canonical store,
rebuildable Neo4j/FAISS, exactly three roles, one real MCP and independent A2A,
local MiniLM/Ollama, deterministic source gates and authenticated review.
No training, hosted patient inference, new domain or clinical action.

New scripts.ingest_synthea reuses FhirImportService/GraphSyncService/EmbeddingService
for inventory, representative selection, dry-run, isolated batch import/replay,
source hashes, per-file reports and graph/index verification. Defaults:
data/raw/synthea, data/processed/synthea and data/manifests/local/synthea.
Its dataset.json prevents adopting an unrelated output database.
Backend dataset_inventory.py audits references/notes/CSV/population concepts.
scripts.audit_reference_coverage inspects supplied XML offline; lexical matches
are acquisition candidates, never clinical mappings. scripts.validate_external_dataset
runs bounded genuine workflows/browser inspection with new local accounts.

Small importer changes: explicit trusted synthetic declaration for untagged
Synthea; validated Bundle-local Medication coding; labeled lossless JSON for
coded/component Observation values, bounded at16,384 characters. Schema fields
and SQLite migration remain unchanged; transformation/importer1.1.0 documents
this compatible bound expansion. Source artifact retention is projection-session
local, preventing repeated full-Bundle decoding. Tests cover these boundaries.
The bounded visual selector retains saved, validated reference paths within its
80-node view; graph-view regression7 passed/2 live-cleanup gates deselected.
UI polls serialize slow requests per resource (18 frontend tests pass).
The browser runner now follows the selected run ID in current status/history
and trace selection, supports inspection without starting inference or approval,
and uses separate finite startup/graph waits for the larger cohort.

## Actual data and artifacts

Supplied111 synthetic patients/5,002 originals;10 imported separately:
878 encounters,611 conditions,10,783 observations(7,850 laboratory-category),
872 medication requests,22 allergies,878 embedded notes/1,862 chunks/vectors.
No CSV/standalone note import; no generated replacement dataset.23,716 original
resource mappings include9,662 explicitly unsupported entries, preserved raw.
All expanded44,803 FHIR observation occurrences match CSV;3,267 CSV-only
QOLS/DALY/QALY rows remain supplementary. Missing allergy data stays unknown.

Store:data/processed/synthea/cohort.sqlite; indexes:indexes/ beneath that folder.
Successful controlled manifest:
data/manifests/local/synthea/5977d6a1-9564-4e32-b2a4-d50077f7812c.json.
Public source manifest:data/manifests/synthea/v1/manifest.json.
Raw/processed/private manifests/credentials remain Git-ignored.
Seed43/reference2026-12-01/end2026-12-08 are supplied; generator Git commit,
complete properties and export license were not supplied and remain unknown.

Neo4j14,453 nodes(including3 migration records)/41,753 relationships; all-ten
projection/index replay passes. The isolated graph uses512MiB max heap after
179.2MiB transaction-memory failure with the smaller demo profile. Preserve its
existing data/config under data/processed/synthea/neo4j; never target operator7687.
All1,862 genuine MiniLM vectors persisted/reloaded/queried;10 patient indexes,
2,860,482 FAISS payload bytes. Structured facts remain graph/keyword/structured
retrieval; allergies remain SQLite-only. Inference graph tier stays empty.

## Workflows and verification

Patient-only2c4a60c7-ecfd-5d46-9589-92e77673fe0d and mixed reference
5d14a746-92e5-5e23-83f2-4beb168dd2a6 reached AWAITING_REVIEW. Each used three
roles,6 genuine MCP calls/one A2A task, actual Qwen and deterministic checks.
No approval. Source links36/38 resolved; actual MLflow FINISHED execution IDs
592cf46ceecf4ce1bb405e9ab52e3cd5 and eb40b4c2f1034d64ae10dae4e76ce9cc.
Mixed evidence:4 real public chunks/12 paths. Fingerprints unchanged.

Initial short reference question failed no_vector_evidence despite an available
vector channel; do not remove that gate or hide the failure. A narrative-focused
follow-up passed. One browser-created record2b82af17-cb6e-5816-ab2f-0bde294228fd
never started and remains PENDING/not_run. Three executed workflows/two patients,
not four independent samples. Private receipts:workflow-v1,workflow-v2,workflow-v3
and ui-inspection-* under data/processed/synthea. Final UI inspection ui-inspection-v6 passed four routes, real graph/source/path/
filter/expansion/zoom,390px and named-control checks; new workflows0, approvals0.

Affected suite106 passed/229.70s; additional boundary14 passed/19.39s(overlap).
Ruff/format/mypy144 sources and three scripts pass; frontend18 tests/types/lint/
format/build pass with retained bundle-size warning. Locks unchanged140/133.
3,782 historical files and27 complete operator tables unchanged; public R8
results/demo/reference directories have zero Git diff. See report for commands.

## Remaining boundaries and next session

MedlinePlus XML has1,017 English topics; MeSH31,110 descriptors. Literature/MIMIC
absent. No raw reference ingestion: existing licensed5-document/49-chunk corpus
is reused. New health-topic/MeSH packages need exact spans, permission evidence
and scoped license adapters; acquisition priorities cover60 cohort concepts.
No clinical entailment/coverage or synthetic clinical validation is established.

Activate scripts/activate.ps1; use offline cached weights. Local graph27687 and
Ollama11434 are session services; owned API/A2A/UI/browser workers are closed
when validators finish. Recheck availability. Follow the exact runbook commands;
reuse the isolated cohort for replay, fresh output folders for studies. Do not
rerun historical experiments or assume all111 patients were imported. Full-cohort
command is documented for later deliberate use, not executed here.
