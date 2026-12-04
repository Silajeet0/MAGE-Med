# MAGE-Med handoff — 2026-12-04, R7

**R7 verified for the bounded synthetic graph/workflow. Ready for R8.** Stop after R7. R8 final evaluation and R9 release are not implemented.
Do not replay original milestones or Recovery Prompts1–3. Preserve all edits/data.
Branch `main`, HEAD `41b55c890c45a44857656345638407ee6dc5945d`; R6, handoff and R7
changes remain uncommitted. No commit/push/history rewrite was performed.

Read AGENTS.md, POC_SCOPE.md, ARCHITECTURE.md, IMPLEMENTATION_PLAN.md,
PROGRESS.md, RECONCILIATION_AUDIT.md, CAPABILITY_CHECKLIST.md, MLOPS.md,
OBSERVABILITY.md, reference corpus/contracts and ADRs001–003. Earlier stop/next
instructions in dated recovery records are historical. Current acceptance and
negative findings are in PROGRESS.md and the current checklist.

## Architecture and locations

Exactly two patient modalities, three bounded roles, one genuine MCP server/five
read-only tools and independent A2A Medical Evidence service. SQLite0010 remains
canonical; Neo4j/FAISS are rebuildable projections. Local pretrained MiniLM and
Ollama generation; deterministic verification and authenticated human review.
No extra agent, clinical action, hosted patient telemetry or training.

- Existing `operations/{mlflow,projection,service,routes}.py`, SQLite0010,
  middleware and protocol IDs retain R6 runtime MLflow/request/span/review joins.
  Local tracking outage degrades without failing clinical execution. Delayed
  review has a separate linked run. Missing historical tracking is explicit.
- New backend `graph_explorer.py` plus repository `explorer_patient_properties`:
  authenticated patient view, source-checked real graph properties/cross-tier
  traversals and saved retrieval paths. Separate corpus authorization. Limits
  200 nodes/600 edges/160 paths/two hops; saved retrieval paths precede background
  paths when clipped. Shared concept enrichment uses current authorized sources.
- `packages/contracts/src/mage_med_contracts/graph_explorer.py` and generated
  `graph.ts`; regenerate with `.venv/bin/python -m scripts.generate_graph_contracts`
  then repository Prettier. Existing public contracts/migrations remain.
- `workbench/graph.tsx`: pinned MIT Cytoscape.js 3.35.0, real nodes/edges/path highlight,
  zoom/pan/fit, keyboard selectors/search, encounter/time/tier/relation filters,
  bounded expansion/reset/legend. Inspect FHIR/note sources through existing
  authorized APIs; original reference excerpts/title/license/version from corpus.
- `evidence.tsx`, assistant/reference additions distinguish patient observations,
  notes, external references, generated hypotheses, conflicts and missingness.
  Unsupported/indeterminate verification remains explicit; vector results do not
  imply paths or medical entailment. Original review controls/routes remain.
- `execution.tsx` renders actual R6 spans/events/errors/retries/durations and real
  model/corpus/retrieval/tracking metadata; detailed tables remain. No hidden
  reasoning, canned successful stages or clinical accuracy percentages.
- New API regression `test_graph_explorer.py`, frontend `graph.test.tsx`, extended
  real browser smoke opt-in `MAGE_MED_BROWSER_REFERENCE=1`; default patient mode
  retained. Existing auth/source/review/protocol tests preserved.

## Actual acceptance

Graph API/account auth **15 passed/55.37s** using isolated Neo4j27687.
Preserved source/workflow/review/MCP/A2A **20 passed/1 skipped/60.71s**; skipped
five-tool real graph/embedding test lacked opt-in flags, not counted as passed.
Frontend **16 tests**, lint/format/types/build pass; Python Ruff/format and strict
mypy pass (132 typed source files). Bundle warning: 763 kB/239 kB gzip.

Real Chrome passed with actual patient/reference retrieval, independent A2A,
six MCP calls, local Qwen inference and one authenticated synthetic test approval;
workflow `8b0b42f1-25a0-55e2-a65e-8769d22c405c`. Both source fingerprint and audit
review readback were checked. Real graph interactions/filters/sources/paths,
patient isolation, four routes, evidence anchors and execution timeline passed.
Final rendered-view rerun also passed: `560d762a-a0fe-5ac7-9657-2dc1c1d183e4`,
receipt `var/browser-smoke/f15456d4-2ca5-4190-b378-13a935c04692/report.json`;
rendered desktop/390px mobile checks and screenshot inspection recorded in PROGRESS.md. Test approval
is not clinical validation or an operator-case approval.

Operator final read:75 nodes/163 edges/160 paths, with8 saved reference retrieval,
72 patient relationship contributions and80 cross-tier paths after clipping.
All19 canonical source/reference/index/workflow table hashes unchanged.
Existing pending/rejected/failed operator workflows were not submitted or reviewed
again. Backup/private readback receipts: ignored `var/r7/`; never commit them or
print mode600 local credentials. Previous-machine raw evaluation archives remain
absent; committed reports/manifests and negative observations are retained.

Earlier browser driver failures (text casing, transient selector, intentional run
reset) and one service-unavailable resume are retained, not counted as passes.
Exact commands, paths and results are in PROGRESS.md.

## Runtime and limits

Ubuntu26.04.1, Ryzen3 7320U,6.5GiB RAM/6GiB swap; CPU inference. Python3.11.15,
Node24.18.0/npm11.16.0; cached pinned MiniLM384d and Qwen2.5:0.5b, Ollama0.40.19,
Neo4j Community2026.10.2/Java21. Operator services restored on loopback:
Neo4j17687/17474, API/MCP8000, A2A9001, UI5173, Ollama11434. System graph7687
untouched. Final health checks returned200 for API/A2A card/UI/Ollama; A2A
was restarted after its final listener check found it stopped. Session workers
can stop between turns; recheck listeners. Startup
commands remain in CROSS_MACHINE_HANDOFF.md; use existing local configuration.
The isolated test graph27687/27474 was stopped after acceptance; never run
destructive tests on operator data.

Tier4 is not projected: no fabricated hypothesis nodes. Patient retrieval stores
individual edges, not guaranteed complete routes. The bounded patient candidate
view uses the existing three-hop repository scope; truncation is explicit. No
editor, unrestricted ontology browser, layout persistence or exhaustive paging.
Dense fit-to-view labels need zoom/filter/selector inspection.
Source correspondence/association is not causation, clinical applicability or
semantic entailment. Chrome accessibility smoke is not a manual screen-reader or
contrast audit; only390px mobile responsiveness was measured.

Next authorized work can be R8 versioned core evaluation (existing experiments
1 2 3 4 6), then R9 release. Wait for that request. No final release, research
superiority or clinical-validation claim.
