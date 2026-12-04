# MAGE-Med handoff - 2026-12-04, R8

**R8 implemented and executed; stop after R8. Ready for the separately requested
R9 acceptance task, not released or clinically validated.** The current user R8
request supersedes the old pre-evaluation/Prompt24/R7 stopping instructions.
Read [EVALUATION_RESULTS.md](EVALUATION_RESULTS.md),
[EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md) and
[FAILURE_ANALYSIS.md](FAILURE_ANALYSIS.md) before further work.

## Checkout and boundaries

Windows main HEAD21963decbe928f7514a5c2371a69225a5faf89ba contains R6/R7.
R8 changes remain uncommitted/untracked; no commit, push or history rewrite.
Entry pre-evaluation documentation is retained in PROGRESS/PRE_EVALUATION_CHECK;
the old handoff is archived at var/r8/handoff-before-r8.md. Do not replay recovery
milestones or overwrite historical/pilot/current evaluation artifacts.

Exactly two patient modalities; three bounded agents; one genuine MCP server;
independent A2A Medical Evidence. SQLite0010 canonical; Neo4j/FAISS projections.
Separate public references, local MiniLM/Ollama, deterministic verification and
explicit authenticated review. No training, real patient data or clinical action.

## Actual R8 results

Study var/evaluation/r8-2.0.1-20261204:302 RUN observations across A-G,
302 actual local MLflow records/readbacks. RUN means executed measurement,
including expected faults and bad outputs. Patient recall vector.65/graph.40/
hybrid.50; reference1.00/.25/.75. Graph participation does not imply relevance.
Six schema-valid raw drafts:ten claims,zero strict-supported; verification
rejected all ten. References supplied additional relevant public definitions in
the vector arm, without demonstrated improvement in generated interpretation.
Temporal wrong-window rate0 filtered vs.4583 unfiltered. All26 independently
labeled invalid verifier candidates detected; no control false rejections.
All95 selected security/protocol regressions passed. Five direct/A2A pairs
matched, mean overhead154.04ms; four expected fault probes failed safely.
Two genuine governed workflows reached AWAITING_REVIEW with six MCP calls/one
A2A task each, actual local generation, correlated traces and runtime MLflow.
The warm new fictional packet alone received explicit authenticated test approval.

Separate var/evaluation/r8-2.0.2-analysis-20261204 corrects30 patient graph
diagnostics from saved real channel membership:graph1.0/hybrid.9/vector0.
The evaluation adapter had dropped relationship metadata during fusion; it is
fixed/tested. No ranks/latencies/quality/model outputs changed or were rerun.
Its302 derived tracking rows are not additional experimental samples; all725
input files remained identical. Source archive108 hashes matches execution.
PowerShell correction shell reported1 after SDK INFO stderr; Python artifacts
report RUN302/302 and independent artifact validation exited0. Preserve both.

Historical111 observations (108 RUN/2 FAILED/1 BLOCKED), patient-only study and
blocked chest-X-ray remain. Audit reproduced13/13 saved zero strict-groundedness
drafts;38/53 invalid-context links and15 nonmatching excerpt links. No old metric
bug explains that zero. The interrupted2.0.0 pilot is retained, including54
retrievals, one saved raw draft and one cancelled call; later gates/tracking unrun.
Dataset10 questions/one fictional patient/two encounters is dependent and exposed;
no clinical ground truth, population interval or independent holdout claim.

## Code and checks

Existing research_cli.py adds --suite r8, A-G selection and analysis-only
--r8-correct-graph. New r8_{models,backend,metrics,audit,experiments,protocols,
worker,tracking_policy,exports,runner,correction}.py extend existing services,
verifiers, SDK clients and local tracking. v2 manifest/generator uses source-
supported annotations; v1 files unchanged. No production module rewrite.

The only earlier prerequisite fix is test_operations.py: initialize the genuine
MLflow SDK/schema before delivery assertions. Ordinary R6 now5 passed/115.93s;
old failures remain. Final R8 unit13 passed/23.11s; earlier research/R8 regression
23 passed/143.38s; embedded security95 passed/118.80s. Ruff/format287 files and
strict mypy143 sources passed. Locks unchanged:140 resolved/133 compatible;
frontend unchanged (prior actual16 tests/types/build/browser acceptance retained).
No complete old experimental suite or R9 acceptance run.

## Runtime and preservation

Activate with process-only PowerShell execution-policy bypass and
. ./scripts/activate.ps1. Python3.11.18, uv0.13.9, Node24.22.3/npm11.16.0.
Session operator services last probed200:API/MCP8000, frontend5173, A2A9001,
Ollama11434, native Neo4j7687/7474; local SQLite/file MLflow, no HTTP5000 needed.
MiniLM pinned revision1110a243fdf4706b3f48f1d95db1a4f5529b4d41; Qwen2.5:0.5b
digest/environment in report. Cached local models only. Recheck listeners next
session; services are not boot-persistent. Credentials stay in ignored local
configuration/setup files; never print or commit them.

R8 used separate disposable Neo4j27687/27474 under var/r8/neo4j and fresh
SQLite/index/MLflow directories, plus owned ephemeral API/A2A workers that exited.
The disposable native graph remains a session service; do not use it as operator
storage. No operator graph/index rebuild/import. Existing SQLite0010 passed
quick_check/foreign keys;19 canonical tables,18 old workflows/47 artifacts/579
traces and3460 recorded files unchanged. Study additionally checked2169 historical
evaluation/fixture files. var/r8/artifact-validation.json confirms results.

## Next session

R9 may assess clean setup/release acceptance only when requested. Keep raw and
governed results distinct; source existence/excerpt matching is not medical
entailment. No clinical accuracy, GraphRAG superiority, universal security or
population performance claim. Follow report commands with fresh output paths;
never overwrite these studies or count derived rows as new samples.
