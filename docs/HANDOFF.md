# MAGE-Med handoff — 2026-12-03 (R4/R5)

Read AGENTS.md, POC_SCOPE.md, ARCHITECTURE.md, PROGRESS.md,
RECONCILIATION_AUDIT.md, CAPABILITY_CHECKLIST.md and ADR 003. R4 was accepted
before R5; both are now verified for the bounded synthetic case and small NLM
corpus. **Stop after R5; R6 is next.** Preserve the substantial dirty/untracked
combined checkout. Do not replay original prompts or rewrite verified services.

## Architecture and important code

Exactly two patient modalities, three agent roles and five read-only MCP tool
names. SQLite 0009 is canonical; Neo4j/FAISS are rebuildable projections. Context
and Verification remain local; Medical Evidence runs independently over genuine
A2A. Harness controls all scope, tools, budgets, verification and review. No
clinical orders, diagnosis promotion, clinical-record writes or automatic approval.

- Patient workflow remains `clinical_intelligence` 1.1.0. Opt-in
  `clinical_intelligence_reference` 1.0.0 is registered by backend HarnessService.
- Reference contracts: `packages/contracts/src/mage_med_contracts/reference_evidence.py`
  and `reference_workflow.py`; original patient IDs/contracts retained.
- Backend `reference/{retrieval,routes,generation,prompt,verification}.py`:
  independent corpus authorization, real vector/BM25/concept/graph fusion,
  canonical resolver, bounded mixed local synthesis and deterministic verification.
- Graph: `services/knowledge_graph/src/mage_med_knowledge_graph/reference.py`.
  Public paths never traverse another patient's nodes; patient-only queries
  exclude reference edges. Patient rebuild removes derived reference bridges:
  explicit resync is needed.
- Protocol/control: existing backend `harness/`, services `agent_harness/`,
  `mcp/`, `a2a_evidence_agent/`. Same MCP evidence-search tool accepts an optional
  exact signed corpus request. Card 4.0.0/protocol 1.0 supports patient delegation
  schema 1.0.0 and reference 2.0.0. Reference task contains public catalog labels,
  configuration and opaque scope IDs, no chart/notes. Harness mediates actual
  MCP at INPUT_REQUIRED and validates the returned artifact against those results.
- UI: `apps/frontend/src/workbench/reference.tsx`; checkbox in assistant,
  exact-source/version/path/review inspector. Full interactive graph remains R7.
- Tracked tests: backend `test_reference_retrieval.py`, `test_reference_workflow.py`,
  existing patient/protocol/auth/harness tests; frontend `reference.test.tsx`.

## Fresh verification and receipts

`var/reconciliation/r4-r5-20261203/` contains actual JUnit, model outputs,
mode responses, preservation checks and browser reports; it is ignored local
synthetic runtime output, not general telemetry.

R0–R3 prerequisites were rechecked: 5 actual permitted NLM documents, 49 chunks,
38 concepts, 4 candidate associations; 49 genuine MiniLM reference vectors;
97 public graph nodes, 447 internal edges plus 8 scoped bridges, 96 actual
cross-tier paths. Corpus assets were not modified. Unknown publication dates
remain null; associations and applicability remain clinically unverified.

R4 real Neo4j/cached-model suite **26 passed**: all modes returned four items,
graph-only eight paths, hybrid eighteen; vector-only has no graph paths.
Final focused backend **44 passed / 3 explicitly deselected live gates**, new reference live gates passed separately; existing auth graph gate retains
R2/R3 verification. Earlier broad regression **222 passed / 2 failed /
3 skipped**; failed legacy hash expectations corrected and harness coverage
rerun. Unit-inference protocol/failure/review run **30 passed**. Counts overlap.

Actual final isolated reference workflow **1 passed, 171.60 s** with real models,
MCP and independent A2A; actual patient-only regression also reached review.
Normal operator reference workflow: **AWAITING_REVIEW**, 19 steps, 7 tools,
74 events, three agents, six MCP calls, one A2A completion; twelve patient items,
four NLM chunks and twelve actual graph paths. Qwen2.5:0.5b actual inference
90.95 s, 1,161 input/544 output tokens, prompt `clinical-reference-synthesis-1.1.0`.
Current-code canonical recheck preserved report identity and all sixteen sources.
Real Chrome displayed exact excerpts/titles/citation anchors. No review decision.

Ruff lint/format, strict mypy (124 source files), frontend type/lint/11 tests/build/
format checks passed. Exact commands and all failed attempts are in PROGRESS.md.
Early prompt-1.0 drafts were rejected for citations/self-contradiction. Prompt
1.1 constrains distinct known-rule pairs; verifier still rejects unsupported
claims. A separate cross-rule-group bug was reproduced and fixed with regression.
Small-model output can still fail; no guaranteed answer or clinical accuracy claim.

## Runtime and preservation

Activate installed tools with Process/Bypass then `. .\scripts\activate.ps1`.
Normal ports: UI5173, API/MCP8000, A2A9001, Neo4j7687/7474, Ollama11434.
Startup/API shapes and authorization are in MCP_A2A.md. Recheck current port
owners and active workflows before restarting; services are session processes.
Use isolated SQLite/graph/index roots for destructive tests, never operator data.
The owned isolated graph17687 was stopped; normal services remain available.

Reuse existing Neo4j config/auth and offline MiniLM cache. Ollama uses existing
`var/ollama_models`, process-local operator home, cloud off. No dependencies or
weights were installed. Private `.env` and `var/setup/local-admin-credentials.json`
must never be printed/committed. Original eleven clinical/import table hashes,
two patient indexes and two patient-only graph views remain unchanged, as do
private settings, corpus assets, unrelated user work and historical evaluations.
The original operator workflow is still pending; do not rerun/approve it blindly.

## Next dependency and limits

R6 runtime MLflow/general trace joins is OPEN: existing transport correlations
are proven but do not satisfy runtime-wide tracking. R7 interactive graph,
R8 final evaluation and R9 release remain OPEN with exact checklist acceptance.
No work on these was authorized in this slice. Corpus is patient education,
not comprehensive guidelines; entailment/applicability always need review.
Cold graph/source reads and a transient status-GET disconnect occurred; the
same workflow completed without model resubmission. Preserve failures/latencies.

Retain earlier negative study: 111 observations, 108 measured / 2 failed /
1 blocked, zero strict draft citation/source correspondence. Historical 304
Python/9 frontend passes and 518 distinct outcomes are not fresh rerun counts.
Core evaluation selects experiments 1,2,3,4,6; chest-X-ray is out of scope.
No final evaluation, release or clinical-validation claim.
