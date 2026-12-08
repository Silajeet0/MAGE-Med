# Patient and reference GraphRAG

The separate2026-12-08 Synthea integration preserves the retrieval/ranking
contracts below. Ten patient-note indexes contain1,862 genuine vectors; structured
facts still use structured/keyword/graph channels. An initial short reference
question failed the harness vector-result gate despite channel availability;
that negative observation remains. A narrative-focused follow-up reached review
without changing weights/gates or old research results. See DATASET_VALIDATION_REPORT.md.

Current R9 documentation links measured retrieval/ablation results in
EVALUATION_RESULTS.md and current integration receipts in FINAL_RELEASE_REPORT.md.
The dated R4/R5 results below are historical gates, not a fresh measurement.

## Patient retrieval and comparison boundaries

The patient retriever uses canonical patient/encounter/time eligibility before
truncation. Structured matching and BM25 are separate from note vectors and
actual Neo4j patient traversal. `vector_only` selects only the vector channel;
`graph_only` selects source-validated relationships using explicit bounded
lexical seeds, without vector/keyword-result fallback. `hybrid` fuses
structured/keyword/vector/graph candidates using shared weighted RRF and stable
identity deduplication. Each result retains native/normalized scores, ranks,
channel contributions, exact source links and graph relationships where real.

Production patient vectors index note chunks. R8's all-canonical-source vector
baseline is a separate evaluation projection to give structured records equal
eligibility; it is not a silent change to the production index. Patient and
reference rankings are evaluated separately. A combined evidence package keeps
scope quotas and attribution; there is no invented cross-scope clinical probability.

Source checks, time filtering and rank fusion are software contracts. They do
not guarantee relevance or semantic entailment. R8 patient recall favored vectors
(.65 vs graph.40/hybrid.50); reference recall1/.25/.75. Actual graph participation
was corrected in a separate versioned analysis without altering rankings or
removing the negative quality findings. Current reference modes follow below.

R4, 2026-12-03: existing patient GraphRAG remains unchanged in scope. Reference
GraphRAG is a distinct resolver/retriever over validated corpus versions, not a
third patient modality. The existing MiniLM, FAISS, BM25, score normalization,
weighted reciprocal-rank fusion and Neo4j boundary are reused.

## Reference retrieval

`POST /api/v1/reference-evidence/search` is authenticated (existing reference
administration API policy); workflow reads additionally require live patient,
purpose and tool authorization. `MAGE_MED_REFERENCE_ALLOWED_CORPORA` is an exact
corpus/version allowlist: default `["medlineplus-diabetes@1.0.0"]`; `[]` denies all.
It authorizes only public reference reads, never patient access or corpus writes.

Use `ReferenceRetrievalRequest`: corpus ID/version, bounded query/concept IDs,
`vector_only`, `graph_only` or `hybrid`, bounded channel/result/path limits,
optional reference index ID, positive channel weights and fixed RRF constant.
No arbitrary SQL/Cypher or LLM query planning exists. Unknown/foreign concepts
are rejected, as are unsupported/empty lexical queries.

- Vector-only runs only the existing reference FAISS scope and cached provider.
- Graph-only matches query/catalog concepts and runs actual Neo4j paths:
  concept, optionally one source-attributed MAPS_TO/ASSOCIATED_WITH edge,
  referenced concept, incoming MENTIONS_CONCEPT chunk, document and source.
- Hybrid additionally runs BM25 and literal catalog concept matching over
  canonical chunks. Each channel retains native/normalized scores, rank and
  weighted `weight/(rrf_k+rank)` contribution. The fixed configured-channel
  denominator does not inflate scores when a service fails. Scores are not
  clinical probabilities. IDs deduplicate results and ties sort stably by ID.

Every graph node/edge in a returned path is compared with the R3 canonical
projection; corpus counts detect missing projection/relationships. Every source
is reloaded and checked against accepted hashes, metadata and rederived chunks.
FAISS validates its own model/version/source manifest. Query concepts can be
supplied from separately authorized patient context; public paths contain no
patient nodes or edges. Source-update dates are distinct from publication dates
and patient clinical times. No universal medical freshness threshold is assumed.

Missing index/weights/graph or stale/corrupt source is explicit in channel and
overall status. Single-channel modes return unavailable rather than silently
falling back. Hybrid can return degraded evidence from working channels. No
validated corpus means unavailable with no results. Clinical applicability and
association meaning always require review.

## Actual R4 acceptance

`test_reference_retrieval.py`, existing patient retrieval/live retrieval and
`services/retrieval/tests/test_fusion.py`: **26 passed, 146.42 s**, with actual
isolated Neo4j and cached CPU weights enabled. Unit-only preliminary run:
5 passed/1 explicitly deselected live gate. The actual modes each returned four
results: vector had zero graph paths, graph had eight, hybrid had eighteen.
All four hybrid channels were available (30 candidates/channel with the fixed
test limits); genuine ASSOCIATED_WITH expansion was also checked. Repeat IDs/
ranking were stable. These are software checks, not clinical retrieval-quality
metrics. Receipts: `var/reconciliation/r4-r5-20261203/r4-results.json` and JUnit.

## Actual R5 integration acceptance

R4 acceptance preceded R5. Final real isolated and normal operator reference
workflows both reached AWAITING_REVIEW using actual MCP/A2A and local Ollama.
Each package contained twelve patient items and four reference chunks with
twelve real graph paths. The smaller synthesis context reserved both patient
modalities plus two reference spans. The final deterministic report resolved
both source categories; clinical applicability remains indeterminate/review.
Patient-only real workflow regression also reached review. Source/index/graph
preservation and failed draft attempts are recorded in PROGRESS.md; these are
integration results, not a new retrieval-quality evaluation. R6–R9 remain open.
