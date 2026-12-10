# MAGE-Med handoff — clinician readability correction, 2026-12-10

The user reported repeated raw encounter JSON and synthetic disclaimer excerpts
under the clinical summary, plus confusing FAILED states after requesting
revision. The authorized work is a focused correction of existing Milestones
15/21/22. No new milestone, study, migration, model download, commit or deployment.
Read AGENTS.md, PROGRESS.md and the current authority in IMPLEMENTATION_PLAN.md.

## Architecture and implementation

Two patient modalities; SQLite0010 operational source; rebuildable Neo4j/FAISS;
exactly three roles, one MCP server, independent Medical Evidence A2A, local
pretrained embeddings/Ollama, deterministic citation/source gates and explicit
clinician review. No clinical policy or protocol/auth contract was weakened.

- `apps/backend/.../generation/service.py`: `select_evidence` reserves available
  modalities, then uses clinical-question term coverage and existing retrieval
  scores within four authorized sources, with clinical records preferred over
  encounter metadata on equal term coverage. `generation_quotes` ranks verbatim
  sentence choices and excludes known standalone synthetic fixture labels.
  Original sources/scores and `quote_options` for legacy verification stay intact.
- `reference/generation.py` shares selection/quote handling. Prompt versions are
  patient `clinical-synthesis-excerpts-1.1.0` and reference
  `clinical-reference-synthesis-1.2.0`. Public schemas remain compatible. `operations/service.py` preserves both new
  prompt labels in the fixed privacy-safe allowlist, alongside old versions.
- `apps/frontend/src/workbench/clinical-display.tsx`: supplied clinical headlines
  (name/value/comparator/unit), readable structured fields, preserved exact text,
  source dates, plain warning labels, flags for old disclaimer-only excerpts.
- `assistant.tsx`, `evidence.tsx`, `overview.tsx`, `styles.css`: separate recorded
  facts from model-selected excerpts; retain expandable original fields/quotes;
  display Revision requested/Packet rejected for corresponding closed-review
  states. Stored FAILED state/error/audit history remains unchanged. Revised-run
  UI explicitly explains that review comments do not become editing instructions.
- Regressions: `test_generation.py`, `test_reference_workflow.py`,
  `test_operations.py`, frontend `clinical-display.test.tsx`.

## Verification and limits

Final commands/outcomes are in PROGRESS.md. Frontend lint/typecheck/format,
22 tests and production build passed; existing bundle >500kB advisory remains.
Affected Python Ruff and focused strict mypy (2 implementation modules) passed.
Sandbox asyncio/thread wakeups stalled: initial runs interrupted; diagnostic
35s and first outside-sandbox 120s bounds expired. These are not passing runs.
Outside-sandbox four-file suite:54 passed,2 skipped,1 failure (271.48s); the
failure exposed the new prompt label missing from the privacy allowlist, now
corrected. Final generation + reference-protocol regressions:15 passed,1 skipped
(30.80s). A strengthened tie-break fixture initially inherited an encounter type;
corrected to observation and final targeted cases also pass (2/2). Real inference
passed again in the combined run (15 passes, that one fixture failure before
correction); see the exact ledger. Operations rerun:5 passed/38.17s with one existing SQLAlchemy loader warning. Two full-service
E2E gates were skipped; no full live acceptance claim.

One actual cached local qwen2.5:0.5b inference passed with source verification,
clinical excerpts and pending review: `MAGE_MED_RUN_OLLAMA_SMOKE=1 timeout 210s
.venv/bin/pytest apps/backend/tests/test_generation.py -k real_local_model -q`
(1 passed,14 deselected,76.32s). Its temporary synthetic retrieval fixture uses
explicit graph/embedding doubles: this is real inference, not full real GraphRAG
or a rerun of the operator's saved case. No real patient data or saved-run edits.

Generation still selects bounded source excerpts; it is not a complete clinical
assessment. Lexical matching cannot guarantee semantic relevance/complete
coverage. Conflict rules remain potential-only. Do not add free paraphrasing or
loosen source gates to make an output seem more fluent.

## Operator / next session

Restart the backend using the existing launcher and reload the frontend. Saved
packets retain original outputs; presentation changes apply after reload. A new
clinical-question workflow uses the updated selection. Review comments belong
in the review field, not in the clinical question box. Preserve old runs/audit.
No next milestone started. A full browser/live-service rerun of the operator's
patient has not been claimed; the next practical check is the refreshed UI and a
fresh clinical question under the operator's existing configuration.

Startup/feature guide: STARTUP_AND_DEMO_GUIDE.md. Prior focused evaluation remains
unchanged: FOCUSED_EVALUATION.md, EVALUATION_RESULTS.md and
`var/evaluation/focused-expanded-20261209-batched`. Existing expanded-data
`empty_patient_graph` / `no_reference_concepts` blockers and pre-existing Linux
`ctypes.windll` mypy issue in `r8_runner.py:82` remain. Historical artifacts and
owned stopped Neo4j containers are retained. Do not rerun studies or import the
full population/catalog without a new request. See the focused evaluation docs
for measurements, frozen input/source hashes and isolated service configuration.
