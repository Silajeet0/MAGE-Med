# External dataset integration — Prompt 26

The later [reusable dataset command](DATASET_INGESTION.md) adds source-specific
MedlinePlus/MeSH adapters and complete ingestion. The Prompt 26 commands and
raw-reference limitations below describe that earlier integration only.

This is a separate synthetic integration study, `external-dataset-integration-v1`,
authorized after R9. The original demonstration patients and R8/R9 results remain
historical evidence. See [the validation report](DATASET_VALIDATION_REPORT.md) for
actual outcomes; commands below are operational instructions, not claimed results.
Exactly two patient modalities remain: structured clinical records and clinical
text. Biomedical references are separate supporting knowledge. Nothing here is
clinical validation or authorization to diagnose, prescribe or approve a packet.

## Implemented capabilities audited in code

| Boundary | Actual implementation |
| --- | --- |
| FHIR input | UTF-8 JSON Bundle or individual resource; `parse_fhir_json`, `normalize_document`, `FhirImportService` |
| Normalized resources | Patient, Encounter, Condition, Observation, MedicationRequest, AllergyIntolerance, DocumentReference |
| Bundle types | The parser validates the R4 Bundle shell; it does not enforce a project Bundle-type allowlist. Transaction/collection/batch payload entries are read locally. Transaction HTTP verbs are never executed; there is no FHIR server or transaction-response executor. This export has transaction patient Bundles and two batch provider catalogs. |
| Coding dependency | A valid Bundle-local Medication can supply MedicationRequest.medicationReference coding. Medication itself is explicitly unsupported as a normalized domain. Contained/external Medication resolution is not implemented. |
| Observation values | Quantity, string and explicit dataAbsentReason; added lossless labeled JSON for coded values and component-only panels. Combined scalar/panel representations fail explicitly. Other value choices remain unsupported. |
| Canonical compatibility | Existing optional value_text remains a string; its bound increases from 4,096 to 16,384 characters for panels. SQLite TEXT needs no migration. Existing records remain valid; strict consumers enforcing the former bound must update. Transformation/importer version 1.1.0 identifies the adapter. |
| Clinical text | TXT with explicit metadata, CSV rows and JSON notes through ClinicalTextService; embedded or safely locally linked DocumentReference |
| Attachments | First eligible attachment becomes one note; embedded valid base64 UTF-8 text/*, or relative local .txt beneath an allowlisted root. Not PDF, Binary references, remote URLs, file: URLs, traversal or symlink escape. Multiple attachments are not independent note imports. |
| Linkage | Bundle fullUrl or ResourceType/id, plus unique persisted dataset-scoped mappings. Patient/encounter disagreement fails. Neither filenames nor narrative establish identity. |
| Unsupported resources | Explicit per-resource outcomes; original resource JSON remains in the immutable artifact and source mappings. Their fields are not silently promoted into normalized facts. |
| Idempotency | Dataset-scoped resource identities, exact-checksum import replay, stable note/chunk IDs, immutable source artifacts and versioned FAISS manifests |
| Reference package | CorpusManifest 1.0.0, UTF-8 TXT/Markdown, hashed permission evidence, title/publisher/URL/version/date, exact spans; concept/relationship JSON or CSV |
| Concepts/relations | Typed BiomedicalConcept categories and optional source-supplied terminology; only MAPS_TO/ASSOCIATED_WITH, exact quoted spans, both endpoints grounded, causal=false. No arbitrary ontology/CSV or automatically verified medical relations. |
| Raw reference formats | New audit reads MedlinePlus topic and MeSH descriptor XML catalogs offline for acquisition candidates. Raw XML, NDJSON, PDF and literature URL lists are not accepted by the corpus importer. No fabricated XML-to-guideline conversion. |
| Patient vectors | Existing production index embeds note chunks with pinned pretrained MiniLM. Structured facts contribute via structured/keyword/graph retrieval; the R8 all-source vector baseline is not a production adapter. |

Source locations: `services/ingestion/src/mage_med_ingestion`, backend `importing/`,
`dataset_inventory.py`, `graph_sync.py`, `embeddings/`, `reference/`,
`packages/contracts/src/mage_med_contracts/reference.py` and `clinical.py`.

## Source layout and isolation

All `data/raw/` artifacts are immutable. The supplied Synthea root actually also
has `metadata`, `notes`, `text` and `text_encounters`; they are inventoried as
originals. `clinical_notes/`, CSV and literature directories may be absent/empty.
FHIR is authoritative; CSV is validation only. Standalone notes are not imported
without an explicit patient/encounter map; embedded notes are inspected first.
No replacement dataset is generated.

Batch output is `data/processed/synthea/cohort.sqlite`, `indexes/`, and immutable
per-run receipts under `runs/<UUID>/`. Detailed manifests are under
`data/manifests/local/synthea/<UUID>.json`. A `dataset.json` binding prevents using
the same output for another dataset or adopting an unbound pre-existing database.
Default operator SQLite/index paths are not used. `.gitignore` excludes raw and
processed datasets, private manifests, databases, indexes and credentials.
The versioned public manifest records synthetic classification and file checksums.

## Repeat the controlled import

From repository-root PowerShell, reuse the installed locked environment and cached
weights. Do not overwrite `.env` or download/generate datasets during this run.

```powershell
Set-ExecutionPolicy -Scope Process Bypass
. ./scripts/activate.ps1
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
python -m scripts.ingest_synthea --dataset-dir data/raw/synthea --patient-limit 10 --dry-run
```

Dry-run hashes/inventories the complete supplied cohort, deterministically chooses
up to ten patients covering resource kinds/gender/birth decade/size, migrates a
temporary validation store under processed output and exercises the actual
importer. That temporary database is removed; reports/manifests remain. It performs
no graph/index/model writes and does not import CSV or standalone text. Success
requires every supported resource in the selection to normalize. Unsupported
domains remain itemized, preserved and outside the success claim.

Start/reuse a **known isolated** synthetic Neo4j instance on 27687, never an
operator graph. [FINAL_DEMO.md](FINAL_DEMO.md) documents the native configuration.
For a fresh instance, create a new path under `data/processed/`, populate the
existing template, and launch with the installed Java/Neo4j tools:

```powershell
$integrationGraphRoot=Join-Path (Get-Location).Path ('data/processed/neo4j/'+[guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path (Join-Path $integrationGraphRoot 'conf') | Out-Null
$integrationGraphConfig=(Get-Content infrastructure/neo4j-demo.conf.example -Raw).Replace('__DATA_ROOT__',$integrationGraphRoot.Replace('\','/')).Replace('server.memory.heap.max_size=256m','server.memory.heap.max_size=512m')
Set-Content -LiteralPath (Join-Path $integrationGraphRoot 'conf/neo4j.conf') -Value $integrationGraphConfig -Encoding ASCII
$env:NEO4J_CONF=Join-Path $integrationGraphRoot 'conf'
Start-Process -FilePath (Join-Path $env:NEO4J_HOME 'bin/neo4j.bat') -ArgumentList 'console' -WindowStyle Hidden -RedirectStandardOutput (Join-Path $integrationGraphRoot 'stdout.log') -RedirectStandardError (Join-Path $integrationGraphRoot 'stderr.log')
```

Wait for the actual Bolt-started message. Do not launch a second instance if the
port is occupied. The dataset profile reserves a 512 MiB maximum heap rather than
the smaller one-chart demo's 256 MiB: the largest selected chart exceeded that
demo's default 179.2 MiB transaction-memory ceiling. Preserve the existing graph
data on restart. Never disable transaction limits or split atomic projections to
hide failures. See [Neo4j memory configuration](https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/).
Then import only the controlled selection:

```powershell
python -m scripts.ingest_synthea --dataset-dir data/raw/synthea --patient-limit 10 --graph-uri bolt://127.0.0.1:27687
```

The batch reuses FhirImportService, GraphSyncService and EmbeddingService; it does
not reimplement parsing, projection or embedding. It checks source hashes before
each file and after the run, reports per-file failures, graph/vector outcomes,
timings, genuine source IDs and reload/search results, and saves progress after
each patient. Rerun the same command after a dependency failure: canonical import
replays, projections synchronize by patient and matching indexes are reused.
The command exits nonzero if any selected file or required projection gate fails.
`--skip-graph`/`--skip-index` deliberately leave incomplete/degraded gates. They
are useful for inspection, not proof of completed integration. No automatic retry
loop or full-cohort import occurs.

Default seed comes from supplied metadata (43 here); `--synthetic-seed` is an
explicit fallback, never an invented generation seed. The Synthea-only batch
declares synthetic provenance even though these exports lack synthetic meta tags.
Dataset directory, reference directory, output directory, manifest directory,
dataset ID/version, patient limit, graph URI and maximum file MiB are configurable;
inspect `python -m scripts.ingest_synthea --help` for exact flags.

## Reference audit and genuine workflow verification

Use the successful import's report path, not an interrupted/failed run. Start
the existing local Ollama with its cached model (`ollama serve` in an activated
terminal); no model is trained or fetched by validation.

```powershell
$env:MAGE_MED_NEO4J_URI='bolt://127.0.0.1:27687'
python -m scripts.audit_reference_coverage --population '<successful-run>/population.json' --reference-dir data/raw/reference --output-dir data/processed/synthea/reference-audit-repeat
python -m scripts.validate_external_dataset --manifest '<successful-import-manifest.json>' --output-dir data/processed/synthea/workflow-repeat --browser --reference-question 'Summarize the chief complaint and history of present illness with HbA1c reference context.'
```

The output directories must be new. The workflow validator uses the existing five
licensed reference documents in the isolated cohort store; it does not import
full MedlinePlus/MeSH catalogs. It selects two smaller imported charts, prioritizing
actual diabetes labels for the existing limited corpus. It runs bounded genuine
reference-enabled and patient-only workflows through independent API/MCP/A2A
workers and actual local inference. Browser mode exercises the existing dashboard
and interactive graph; it never approves the new packets. It resolves displayed
patient source URLs locally, checks reference chunk identity/text, source
fingerprints, genuine traces and reference-workflow MLflow SDK readback. Reports
retain failed attempts. Accounts/passwords are generated locally, never printed.

For this supplied dataset, the actual successful import manifest is
`data/manifests/local/synthea/5977d6a1-9564-4e32-b2a4-d50077f7812c.json`; its
population file is
`data/processed/synthea/runs/5977d6a1-9564-4e32-b2a4-d50077f7812c/population.json`.
The original shorter default reference question failed the vector-result gate;
that limitation is preserved in the validation report. The narrative-focused
question above was tested in a bounded follow-up, not used to revise old metrics.
`--reference-only` limits a follow-up to one reference workflow.

To inspect the existing successful reference packet without new inference or a
new workflow, use a fresh output directory and its actual original tracking path:

```powershell
python -m scripts.validate_external_dataset --manifest data/manifests/local/synthea/5977d6a1-9564-4e32-b2a4-d50077f7812c.json --output-dir data/processed/synthea/ui-repeat --browser --inspect-workflow 5d14a746-92e5-5e23-83f2-4beb168dd2a6 --tracking-dir data/processed/synthea/workflow-v3
```

Inspection follows the actual selected run ID in history and traces, keeps it
AWAITING_REVIEW and uses a finite180-second graph wait. The larger chart's initial
graph inspection exceeded the old one-chart45-second browser budget; actual
API durations are retained in local logs. This does not certify fast interaction.

For manual interactive inspection of the two exercised charts, provision a local
account with your own prompted password and start the existing application:

```powershell
$env:MAGE_MED_DATABASE_URL='sqlite:///data/processed/synthea/cohort.sqlite'
$env:MAGE_MED_EMBEDDING_INDEX_ROOT='data/processed/synthea/indexes'
$env:MAGE_MED_RUNTIME_MLFLOW_DATABASE='data/processed/synthea/workflow-v3/mlflow.db'
$env:MAGE_MED_RUNTIME_MLFLOW_ARTIFACTS='data/processed/synthea/workflow-v3/mlflow-artifacts'
mage-med create-user --username synthea-reviewer --role Clinician --patient-id dd04cc6e-a5cf-5501-9642-fe229178aa27 --patient-id 5dbf7677-dedd-5359-890c-b0359da18f26
python -m scripts.start_local --output ('data/processed/synthea/session-'+[guid]::NewGuid().ToString())
```

Use http://127.0.0.1:5173. Neo4j/Ollama must already be available as above.
Add grants using actual patient IDs from the controlled manifest if more charts
are needed. No default password is supplied. Slow polls are serialized per UI
resource; a saved workflow's validated public paths are prioritized within the
existing graph-node budget, rather than being crowded out by the larger chart.
This affects presentation, not clinical retrieval scores or authorization.

The reference audit is catalog inspection, not clinical evidence ingestion. Its
token matches require manual review; a matched title is neither terminology
equivalence nor demonstrated clinical coverage. See the acquisition report.
The existing NLM license identifier is intentionally restricted to medical-test
URLs. Health-topic summaries, MeSH and new literature require source-specific
permission evidence and a reviewed package/adapter; no existing safeguards are
weakened or licenses relabeled. Empty literature does not block Synthea ingestion.

## Existing manual CLI/API equivalents

Set `MAGE_MED_DATABASE_URL` and `MAGE_MED_EMBEDDING_INDEX_ROOT` to the isolated
cohort when using manual commands. Use IDs from its import report, not filenames.

```powershell
mage-med import-fhir '<bundle.json>' --dataset-id '<namespace>' --dataset-version 1 --synthetic-seed 43
mage-med import-text '<explicitly-linked-notes.json>' --dataset-id '<notes-namespace>' --dataset-version 1 --synthetic --synthetic-seed 43
mage-med graph-sync --patient-id '<internal-patient-UUID>'
mage-med graph-sync --patient-id '<internal-patient-UUID>' --rebuild
mage-med import-reference-corpus data/reference/medlineplus-diabetes/1.0.0/manifest.json
mage-med index-reference-corpus medlineplus-diabetes 1.0.0
mage-med reference-graph-sync medlineplus-diabetes 1.0.0 --patient-id '<internal-patient-UUID>'
```

For this untagged Synthea export, prefer the batch's explicit synthetic declaration;
the older individual FHIR CLI infers synthetic status only from resource tags.
Do not independently import CSV representations of these records.

Authenticated Admin uploads: `POST /api/v1/import/fhir`,
`POST /api/v1/import/text` (alias `/api/v1/imports/text`); FHIR reports:
`GET /api/v1/imports/{id}`. Text import returns its report in the POST response;
there is no dedicated text-report GET route.
Patient indexing has **no existing dedicated CLI**: use the batch or authenticated
`POST /api/v1/patients/{patient_id}/embeddings/indexes?rebuild=true`, then
`GET .../embeddings/indexes/{index_id}` and `POST .../embeddings/search`.
Reference index rebuilding also uses `POST /api/v1/embeddings/reference/indexes?rebuild=true`
with explicit reference scope; the reference CLI ordinarily reuses a compatible
index. An auth session and current patient/corpus grants are required.

## Scale-up boundary

Do not start a full cohort while any controlled supported-resource, graph, index
or workflow gate is failed. After reviewing a successful controlled report:

```powershell
python -m scripts.ingest_synthea --dataset-dir data/raw/synthea --all-patients --graph-uri bolt://127.0.0.1:27687
```

This reuses the same namespace/store and safely replays the first ten, then adds
the remaining 101 supplied patients; it is not executed automatically. New corpus
acquisition and full reference ingestion are separate tasks. No MIMIC data was
supplied in the audited raw tree; optional MIMIC/NDJSON inspection is not run and
does not become a dependency. Stop after focused integration verification.
