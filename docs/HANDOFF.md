# MAGE-Med handoff — startup/demo guide, 2026-12-09

The latest request was a complete repository startup/feature guide. Documentation
is written and example-checked; no new live demo or experiment was run. Read
`docs/STARTUP_AND_DEMO_GUIDE.md`: 26 chronological steps from prerequisites/clone
through locked setup, isolated data/accounts/services, every UI route and API/
CLI capability family, optional raw datasets, tracking/evaluation, shutdown and
restart. README and FINAL_DEMO link it. Configuration, migrations, actual
synthetic imports/replays/adapters/local FHIR text passed temporary-directory
checks;21 Python blocks compile,19 request schemas/15 OpenAPI routes checked;
CLI help and guide formatting pass. Source behavior/dependencies are unchanged.

The preceding focused evaluation is finished with degraded outcomes below.
Do not automatically rerun experiments, loosen clinical policies, import the
full population/catalog, commit, release or deploy. The guide documents expected
live behavior and actual known failures separately; it does not claim a fresh
successful end-to-end demonstration.

## Architecture and code

Architecture remains unchanged: two patient modalities, SQLite0010 operational
source, rebuildable Neo4j/FAISS, three agents, one MCP server, independent A2A,
local pretrained MiniLM/Ollama, deterministic gates and authenticated review.
No new dependency, agent, protocol, migration, training or hosted inference.

Read AGENTS.md, PROGRESS.md, FOCUSED_EVALUATION.md and the appended section of
EVALUATION_RESULTS.md. Existing R8/R9 results retain their original definitions.
Important additions:

- `services/evaluation/.../focused.py`: existing R8 backend/metrics/exporter/
  tracking/protocol adapters over a frozen expanded subset; task checkpoints,
  two-attempt cap including interrupted directories, code/source hashes, lock,
  batched all-source encoder and per-arm descriptive latency.
- Existing `r8_backend.py`: optional modality filtering before ranking/fusion.
  `r8_protocols.py`: explicit reference scope/question, worker corpus allowlist,
  unique accounts and portable subprocess flag. `reliability.py`: optional
  question/as-of; original defaults retained. Existing exports/tracking policy:
  distinct focused namespace and fixed additional arm labels.
- `scripts/stage_focused_indexes.py`: immutable selected-index staging after
  SQLite backup, checksum/replay/conflict checks; used by preparation.
- `scripts/finish_focused_workflows.py`: only four previously skipped workflows
  after a recorded first-reference precondition failure. Refuses repeat output;
  handles reference failure independently of patient reliability scenarios.
- `services/evaluation/tests/test_focused.py`: seven regressions; unit doubles
  are not counted as real protocol evidence.

## Actual study and results

Three existing synthetic charts (358/474/925 evidence items), one question each,
one repeat; three English MedlinePlus topics and three MeSH descriptors from
supplied XML. Silver term-mention/document-membership labels lack clinician
relevance/entailment review. No held-out patients or clinical accuracy measures.

Mean recall: structured 0.388889, text 0.555556, combined 0.888889;
vector 0.888889, graph 0.611111, hybrid 0.888889. Vector/hybrid mean retrieval
latency 691.456/2149.018ms with prebuilt indexes. Joint patient/reference target
recall 0.262963/0.751852 with extra reference slots/work. No hybrid superiority.
Verifier rejected 12/12 injected faults and 0/6 valid probes. A2A paired trials
completed/matched 5/5; observed overhead 123.190ms; four fault checks handled.

Both reference workflows were blocked at creation: first HTTP 409 without saved
domain code, second `no_reference_concepts`. Literal catalog matches in the
workflow chart are zero for both corpora. Healthy and restored-service patient
workflows FAILED `empty_patient_graph`; deliberate outage FAILED
`a2a_unavailable` as expected. Sixteen actual MCP calls and two A2A task IDs
were observed; healthy/recovery tasks were cancelled after INPUT_REQUIRED.
Only Clinical Context completed. No Verification Agent completion, LLM synthesis,
review packet or approval. Qwen availability was read; inference not reached.
MiniLM revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 genuinely encoded/searched.

Corrected output: `var/evaluation/focused-expanded-20261209-batched`.
84 observations: 82 executed measurements, 2 blocked entries. `run` describes
experiment execution, not successful workflow completion. All84 study MLflow
runs/tags/metrics and three FAILED patient-runtime runs were read back. Completed
resume kept task hashes/run IDs unchanged with zero new trials. Public numeric
exports/checksums: `docs/evaluation/focused-expanded-20261209/`.

Earlier setup study `var/evaluation/focused-expanded-20261209` retains 44 tracked
observations (36 verifier arms,8 setup blockers): absent copied indexes, then
encoder request >128. Both were fixed in the adapter without changing labels or
settings. Corrected study retains one interrupted preparation directory, original
failure receipts and the report snapshot before the four remaining scenarios.
Exact source archives and private receipts remain ignored/local.

## Verification, preservation and dependencies

Final evaluation suite:46 passed/46.51s, one existing SQLAlchemy loader warning.
Ruff format/lint 29 files and focused strict mypy 7 files passed. Global mypy
still fails the unchanged `r8_runner.py:82` Linux `ctypes.windll` finding
(147 sources checked). Frontend unchanged; checks not rerun. Git diff check passed.

512 pre-existing historical files retain identical hashes; zero removals.
Existing research CLI tests added 328 safe files to their shared
`var/evaluation/mlflow-artifacts` root, so strict inventory equality remains
false; the detailed audit distinguishes additions from modified history.
Another 30 cohort/operator files and frozen XML/database hashes are unchanged.
All files are retained. No real patient data or historical result replacement.

Both owned Neo4j containers are stopped, data retained:
`mage-med-focused-evaluation-20261209` (failed setup) and
`mage-med-focused-evaluation-batched-20261209` (corrected study). Same port39687;
start only the appropriate container if explicitly inspecting/resuming later.
Owned API/A2A workers exited. Runtime MLflow environment variables must point
inside the study when using the reused patient reliability helper; commands are
in FOCUSED_EVALUATION.md. Frozen code/input changes require a fresh study output.
No next milestone started. Future troubleshooting of catalog matching and
workflow graph-query integration requires a new user request; do not loosen
source gates to make an evaluation pass.
