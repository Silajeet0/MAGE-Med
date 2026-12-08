# External dataset validation — 2026-12-08

Study: **external-dataset-integration-v1**, separate from the original R8/R9
study. Synthetic integration testing does not establish clinical validity.
No real patient data, model training, hosted patient inference, automatic
approval, full-cohort import or full reference ingestion was performed.

## Source audit and metadata

The supplied `data/raw/synthea` contains **5,002 original artifacts**: 111 patient
FHIR transaction Bundles, two batch provider catalogs, 18 CSVs, one generator
metadata JSON and 4,870 standalone text exports. The latter comprise 111 notes,
111 longitudinal text files and 4,648 encounter text files. Primary patient input
is FHIR. Every original file was hashed; controlled-run integrity checks reported
zero changed Synthea files and zero changed supplied reference files.

The [versioned manifest](../data/manifests/synthea/v1/manifest.json) records exact
source checksums, generator metadata, counts, classification and unavailable
fields. Metadata supplies seed **43**, clinician seed **1796718660252**,
reference date **2026-12-01**, end date **2026-12-08**, Massachusetts, modules `*`,
10-year history setting, Java17.0.12 and version string `master-branch-latest`.
No generator Git commit, full properties file, source download URL or export
license accompanied the data; they remain unknown. The upstream software's
license URL is recorded separately from any export-license attestation.

The two provider catalogs contain Organization285/Location286 and
Practitioner285/PractitionerRole285. They are inventoried and preserved, not
imported as clinical patient records.

| Resource in patient Bundles | Entire supplied cohort | Selected/imported 10 |
| --- | ---: | ---: |
| Patient | 111 | 10 |
| Encounter | 4,648 | 878 |
| Condition | 3,326 | 611 |
| Observation, all categories | 28,149 | 10,783 |
| Laboratory-category subset of Observation | 14,785 | 7,850 |
| MedicationRequest | 2,179 | 872 |
| AllergyIntolerance | 165 | 22 |
| DocumentReference / embedded notes | 4,648 | 878 |

The selected observations include **7,850 laboratory-category resources**; the
remainder include vital signs and questionnaire panels. Counts are resource
occurrences, not independent findings, active diagnoses or current prescriptions.
The deterministic selection covers resource kinds, gender, birth decades and
Bundle sizes; it intentionally includes a particularly large longitudinal chart
and is not a random epidemiological sample.

## Linkage, missingness and duplicates

All 4,648 DocumentReference attachments declare `text/plain; charset=utf-8` and
contain valid base64 UTF-8 data. No linked attachment URL was needed for this
cohort. The inventory verified 66,504 explicit patient links and 62,813 encounter
links across patient Bundles; there were zero core patient-link failures,
cross-patient findings or ambiguous Bundle-local aliases. It counted 313,988
Bundle-local reference occurrences and 107,888 other references. The latter
category includes external/contained/other-domain references and is **not** a
claim that all are invalid. Full profiles, terminology bindings and unsupported
resource-domain reference semantics were not validated.

CSV patients match all111 FHIR patient IDs with zero extras or duplicates.
Encounter/condition/medication/allergy CSV row counts match corresponding FHIR
resource counts; all supplementary CSV patient IDs resolve to this cohort.
Observation CSV has48,070 rows versus28,149 FHIR Observation resources. Expanding
FHIR components yields44,803 rows: all44,803 match CSV by patient, encounter,
first source code and UTC effective time, with no unmatched expanded FHIR rows.
The3,267 CSV-only rows are exactly1,089 each with codesQOLS/DALY/QALY; they have
no FHIR counterpart and remain supplementary, unimported exports. This comparison
does not prove value equivalence or clinical meaning. No CSV records were imported.
There are6,826 repeated business-identifier occurrences, all in the unsupported
ExplanationOfBenefit domain; no patient identity was merged using them.

Eighty-eight patients have no AllergyIntolerance and four have no MedicationRequest
resource. All111 have Encounter/Condition/Observation/DocumentReference. Missing
allergy resources do not establish absence of allergies. Standalone text was
inventoried after embedded notes; none was independently imported. There were no
byte-identical standalone/embedded matches, which does not establish distinct
clinical content. Avoiding the standalone exports prevents duplicate/unlinked
ingestion without inferring identity from a filename.

## Controlled SQLite import and compatibility fixes

Final controlled manifest:
`data/manifests/local/synthea/5977d6a1-9564-4e32-b2a4-d50077f7812c.json`.
Isolated store: `data/processed/synthea/cohort.sqlite`, Alembic0010.

**10 patients,14,054 normalized records,878 notes,1,862 note chunks** persisted.
There are10 source artifacts,10 import manifests and23,716 original resource
mappings. Quick-check is `ok`, foreign-key violations0, encounter/patient
mismatches0, non-synthetic clinical rows0 and duplicate note source IDs0.
The final replay reused all10 imports and all10 indexes, with no unusable or
unavailable supported resources. Demo/operator storage was not targeted.

Small compatibility changes: explicit trusted Synthea synthetic declaration;
Bundle-local validated Medication coding resolution; labeled lossless JSON for
Observation.valueCodeableConcept and component-only panels. The text bound grew
to16,384 characters for the supplied larger panels; no values were truncated or
converted into invented scalar readings. Original JSON/IDs/units/clinical times
remain resolvable. Importer/transformation1.1.0 marks the change. No SQLite or
protocol migration was needed. Source artifacts are retained for a projection
session to prevent repeatedly decoding large Bundles; a regression checks fresh
reads in the next independent session.

Explicitly unsupported selected resources remain preserved, **9,662 total**:

| Domain | Selected count |
| --- | ---: |
| Procedure | 2,918 |
| DiagnosticReport | 2,197 |
| Claim | 1,750 |
| ExplanationOfBenefit | 1,750 |
| SupplyDelivery | 399 |
| Immunization | 160 |
| Medication | 108 |
| MedicationAdministration | 108 |
| ImagingStudy | 102 |
| Device | 80 |
| CarePlan | 40 |
| CareTeam | 40 |
| Provenance | 10 |

Unsupported Medication can still provide validated local coding to an imported
MedicationRequest. Unsupported procedure/report/immunization/administration
information is **not** available as normalized patient evidence. Original FHIR
Provenance is retained; application provenance separately traces imported facts.
No imaging workflow or new clinical domain was introduced.

## Graph, vectors and measured costs

The initial256MiB one-chart graph profile could not project the largest chart:
`Neo.TransientError.General.MemoryPoolOutOfMemoryError`,179.2MiB transaction limit.
It did not partially commit that patient's projection. A bounded diagnostic
reproduced that failure in166.09s. The owned isolated graph was restarted with
preserved data and a512MiB maximum heap; the final10-patient retry passed.
Limits and atomic patient replacement were retained. Allergies remain in SQLite
and evidence; the established graph schema deliberately omits allergy nodes.

Real Neo4j readback after patient/reference projection: **14,453 nodes**
(including3 schema-migration nodes) and**41,753 relationships**. Node kinds:
Patient10, Encounter878, Condition611, Observation10,783, Medication872,
ClinicalNote878, ClinicalConcept349, SourceArtifact15, EvidenceDocument5 and
EvidenceChunk49. Relationship kinds: HAS_ENCOUNTER878, HAS_CONDITION611,
HAS_OBSERVATION10,783, HAS_MEDICATION872, HAS_NOTE878, MAPS_TO12,266,
DERIVED_FROM15,099, MENTIONS_CONCEPT362 and ASSOCIATED_WITH4.
The existing public corpus projection contributes97 nodes/447 relationships and
60 source-checked patient bridges. Shared concept/source nodes explain why
per-patient projection counts must not be summed as global distinct counts.
All14,032 patient-tier nodes have source/provenance/ingestion properties; all
14,022 non-Patient nodes also have clinical event times. Patient birth dates are
separate properties rather than fabricated event times. Cross-patient
patient-tier edges0. The inference tier remains unpopulated.

All1,862 note chunks have genuine cached MiniLM384d normalized embeddings in
10 independent patient FAISS indexes. Total FAISS payload is**2,860,482 bytes**,
excluding manifests/SQLite. Each index was persisted, reloaded, source-mapping
checked and queried using actual pretrained inference. Replay reused the same
index IDs. Structured facts use the existing structured/keyword/graph channels;
production vectors remain note-only. Retrieval scores are not clinical probabilities.

| Measurement | Observed value and scope |
| --- | --- |
| Successful dry-run total |202.02s, includes complete-source inventory/hash validation and temporary store |
| Dry-run normalization/persistence |116.73s summed over ten selected files |
| First durable graph/index pass |1000.14s;9 complete/one graph-degraded, preserved as failed receipt |
| Initial genuine index construction |462.63s summed;345.96s provider inference; includes initial model load/serialization/checks |
| Successful replay total |377.58s, all ten imports and indexes reused |
| Successful replay graph synchronization |232.09s summed; individual charts3.28–89.24s |
| Replay vector-query latency |First process query50.38s including cold model load; remaining nine0.055–1.203s |

These are observed single-machine operations, not an independent throughput
benchmark, population estimate or p95. Concurrent focused checks and cache/order
effects influenced timing. The source/corpus fingerprints, pinned model revision
and exact per-file timings are in local run/index manifests.

## Reference coverage and workflow gates

The existing unchanged R2/R3 corpus has5 attributed NLM medical-test documents,
49 chunks,38 glossary concepts and4 unverified noncausal associations. It is
concentrated on diabetes/laboratory context and does not establish coverage of
this cohort's prevalent dental, respiratory, medication or social topics.

The supplied XML contains1,017 English MedlinePlus topic records (2,033 total
English/Spanish) and31,110 MeSH descriptors. Both files were checksummed and
inspected offline. Literature is absent. The separate
[acquisition report](BIOMEDICAL_REFERENCE_ACQUISITION.md) ranks60 concept candidates
from all111 patients and lists actual catalog matches. These are lexical
candidates requiring review, not accepted clinical mappings; even a plausible
title match is not evidence of topic coverage. New reference ingestion remains
`not_run`: raw XML does not satisfy the existing corpus-package/license contract.
No biomedical relation, citation or guideline statement was invented.

### Genuine integrated execution

Exactly **three workflows executed on two distinct imported patients**. A fourth
created record never started because of the browser-history defect and remains
explicitly PENDING/not_run. These are integration observations, not independent
clinical samples or a new retrieval-quality comparison.

| Case | Actual result | Persisted creation-to-terminal interval | Inference |
| --- | --- | ---: | --- |
| Initial reference question, Clemente source chart | FAILED, no_vector_evidence;5 MCP calls, no A2A task or model call |74.04s |not_run |
| Patient-only history, Ariane source chart |AWAITING_REVIEW;6 MCP calls,1 genuine A2A task, all3 roles |204.00s |126.37s,1 attempt,1524/672 input/output tokens |
| Browser follow-up record |PENDING, never started; retained as not_run |not_applicable |not_run |
| Reference follow-up emphasizing consultation history, same Clemente chart |AWAITING_REVIEW;6 MCP calls,1 genuine A2A task, all3 roles |194.48s |84.09s,1 attempt,1231/504 tokens |

The first failure is substantive: the vector channel was available but none of
its candidates survived the bounded fused result set. The harness correctly
refused to continue. No gate, ranking weight or corpus was weakened to make that
question pass. One explicit narrative-focused follow-up reached review; this
adaptive check does not erase the failure or show general workflow reliability.
The patient-only evidence uses the unchanged generic history question.

Successful workflow IDs:
`2c4a60c7-ecfd-5d46-9589-92e77673fe0d` and
`5d14a746-92e5-5e23-83f2-4beb168dd2a6`. Patient-only source links36 and reference
source links38 resolved; both source fingerprints stayed unchanged. The mixed
package has both patient modalities, four genuine public chunks and12 reference
paths; deterministic reference integrity passed and missing information remained.
Both packets remain pending review; there was **no approval action**.

Real local MLflow execution runs
`592cf46ceecf4ce1bb405e9ab52e3cd5` and
`eb40b4c2f1034d64ae10dae4e76ce9cc` read back FINISHED through the SDK. This is
tracking completion, not clinical acceptance. The corresponding traces contain
71 and74 events. Model is cached Qwen2.5:0.5b/Ollama0.40.18, digest
`a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`;
MiniLM revision remains`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`.
Authenticated restricted listing returned only the granted patient; cross-patient
timeline read403 and unauthenticated listing401 were observed.

Raw case/source/trace/MLflow receipts remain under ignored
`data/processed/synthea/workflow-v1` and `workflow-v3`. The unexecuted browser
case/diagnostic remains in `workflow-v2`; it is not relabeled a model failure.
Browser automation originally matched FAILED in historical rows and later chose
the first old trace. It now follows the actual current workflow ID. An initial
read-only UI inspection hit its45-second graph wait while the authenticated
graph request completed in65.35s; the dataset-only browser budget is bounded at
180 seconds. It does not change workflow authorization, model budgets or graph
contents. The final graph inspection is recorded below; no inference is replayed
by inspection mode.

## Focused verification and preserved history

`python -m pytest apps/backend/tests/test_graph_sync.py apps/backend/tests/test_fhir_import_service.py apps/backend/tests/test_fhir_import_api.py apps/backend/tests/test_clinical_text_service.py apps/backend/tests/test_synthea_compatibility.py services/ingestion/tests packages/contracts/tests/test_clinical_schemas.py tests/test_dataset_inventory.py tests/test_reference_catalog_audit.py -q --tb=short --junitxml data/processed/synthea/final-focused-tests.xml`
passed **106 tests in229.70s**, no skips/failures. Earlier26/11/100/11/17-test
development runs overlap; do not sum them as independent cases.

Ruff/lint and format pass, strict mypy144 application sources and three dataset
scripts pass. JavaScript smoke formatting passes. Frontend format/lint/typecheck,
16 tests and production build pass; retained Vite762.90kB/239.21kB gzip warning.
`uv lock --check --offline` resolved140 packages; `uv pip check` checked133
compatible installed packages. No dependency/lock/model changes.

After adding explicit oversized-panel and existing-database protection cases,
`python -m pytest apps/backend/tests/test_synthea_compatibility.py tests/test_dataset_inventory.py -q --tb=short --junitxml data/processed/synthea/boundary-regressions.xml`
passed14 tests in19.39s. These overlap the106-test group; two additional boundary
cases were added, not108 new independent observations.

Failed dry-runs and interrupted work remain under ignored local manifests: an
entry draft `3acc32ad...`, current first attempt `4c6e50a3...` (ten failures),
coded/panel partial fix `fd3b372b...` (two valid/eight failed), successful dry-run
`a36be46f...`, interrupted initial graph attempt `c1774d4c...`, failed256MiB
integration `51b1d4a2...` and final successful retry `5977d6a1...`. They are not
new independent patients/studies. The first catalog audit was interrupted for
slow repeated tokenization; cached tokenization completed the second audit.
The initial normal Ollama launch failed on profile access; an approved local
launch reused the same cached Qwen digest without downloading weights.

Full remaining-cohort commands and repeat instructions are in
[EXTERNAL_DATASET_INTEGRATION.md](EXTERNAL_DATASET_INTEGRATION.md). Full import
was not run. Optional MIMIC inspection was not run because no MIMIC dataset was
supplied. Clinical interpretation, reference curation/licensing and broader
unsupported FHIR domains remain limitations. Original evaluation artifacts and
demo patients are preserved; the final preservation readback is recorded below.

Preservation readback: `python -m scripts.release_audit --baseline data/processed/synthea/preservation-before.json --compare`
passed:3,782 original files and27 complete operator tables unchanged; no forbidden
source-candidate paths. `git diff --exit-code -- docs/results docs/EVALUATION_RESULTS.md docs/FINAL_RELEASE_REPORT.md data/synthetic data/reference`
also returned0. R8's302 measurements, separate derived analysis and original
negative findings were not rerun or rewritten. Source/version/license/protocol
limitations above remain explicit; no release/commit/push was performed.
