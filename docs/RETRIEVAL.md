# Deterministic patient GraphRAG retrieval

The requested Milestone 14 slice combines canonical SQLite records, local note
vectors, allowlisted Neo4j paths and keyword search. It returns evidence, not an
LLM answer. It does not diagnose, extract clinical assertions from narratives,
invent graph relationships, or decide whether a retrieved statement is true.
Pipeline version: `patient-graphrag-1.0.0`; wire schema: `1.0.0`.

## Setup and request

Use the existing installed workspace, SQLite migrations, synthetic FHIR/text
imports and [explicit embedding model cache](EMBEDDINGS.md). Then project the
canonical patient into the real Neo4j service and build that patient's FAISS
index with the existing APIs:

```bash
uv run mage-med graph-sync --patient-id <patient-uuid>
```

`POST /api/v1/patients/{patient_id}/embeddings/indexes` creates or verifies the
patient index. Retrieval does not automatically import, sync, rebuild or download.

`POST /api/v1/patients/{patient_id}/retrieval` accepts:

```json
{
  "query": "4548-4 HbA1c penicillin",
  "mode": "hybrid",
  "date_from": "2026-01-15",
  "date_to": "2026-01-15",
  "include_unknown_time": false,
  "limits": {
    "top_k": 20,
    "structured": 30,
    "keyword": 30,
    "vector": 30,
    "graph": 100,
    "graph_seeds": 16,
    "graph_hops": 2
  },
  "weights": {"structured": 1, "keyword": 1, "vector": 1, "graph": 1},
  "rrf_k": 60
}
```

Optional `encounter_id` must resolve within the selected patient. Optional
`index_id` must belong to that patient; otherwise the newest patient index is
selected and verified. A supplied index is never borrowed from a reference
corpus or another patient. Incompatible/stale indexes are reported, not silently
replaced. `graph_only` rejects an index ID because it never invokes vectors.
The existing optional `X-Patient-Scope` header is checked before retrieval.
Full identity/role/purpose authorization remains a preexisting PoC limitation.

| Configuration | Scored evidence channels | Necessary source/context reads |
| --- | --- | --- |
| `vector_only` | FAISS note chunks only | SQLite patient resolution, temporal eligibility and source verification; no Neo4j call |
| `graph_only` | Verified actual Neo4j paths only | SQLite context/source verification and lexical seed discovery; no model inference or FAISS search |
| `hybrid` | Structured, keyword, vector and graph | All four bounded adapters |

These are reproducible retrieval configurations, not claims of clinical quality
or comparative superiority. Current retrieval is patient-scoped. Reference
document embeddings remain available through their separate existing APIs;
curated reference graph expansion and literature stance assessment await the
reference-corpus milestone. No patient text is projected into a reference corpus.

## Pipeline and source semantics

1. Validate query, UUID scope, interval ordering, weights and limits. Apply NFKC,
   whitespace normalization, casefolded lexical tokenization and a small generic
   stop list. Negation words, numeric values and source codes are retained. Query
   processing version is `unicode-lexical-1.0.0`; there is no LLM query rewriting.
2. Read one explicit SQLite snapshot for the patient. Only encounters, conditions,
   observations, medication requests, allergies, linked notes and chunks are
   candidates. Source artifacts/import manifests, synthetic declarations, chunk
   hashes/offsets and encounter ownership must resolve. Unlinked notes and other
   patients never enter the candidate set. Oversized scopes fail explicitly.
3. Apply encounter and temporal gates before channel ranking. Structured time is
   canonical clinical event time; note time is authored/event time. Recorded and
   imported times are returned separately and never silently used as clinical
   event time. Date-only values retain day precision and match overlapping
   intervals; datetime comparisons use UTC. Boundaries are inclusive, and date
   upper bounds include the entire day. Unknown time is excluded from bounded
   queries unless `include_unknown_time=true`. Narrative mentions of historical
   events are not extracted or assigned new timestamps.
4. Structured SQLite candidates use deterministic query-token coverage over
   source-supplied domain fields. Keyword search uses BM25 (`k1=1.2`, `b=0.75`)
   over only eligible patient facts/text, excluding source IDs/provenance from
   searchable fact fields. This small PoC uses bounded in-memory scoring after
   parameterized patient queries; no FTS dependency or SQL/Cypher from user text.
5. FAISS embeds the actual local query and retrieves eligible chunks before
   top-k truncation. This avoids dropping an in-window chunk merely because
   higher-scoring out-of-window chunks occupy an initial search page. Native
   cosine scores and exact chunk/document/source IDs are preserved.
6. Graph seeds are eligible canonical record/note IDs ranked by lexical matching
   and, in hybrid mode, available vector relevance. Neo4j traverses one or two
   hops over fixed ownership, source and source-supplied concept relation types.
   Every traversed patient node and edge is explicitly patient-scoped; unscoped
   nodes must be terminology/source nodes. The fixed parameterized read uses an
   explicit query timeout. Actual paths are checked against the existing public
   deterministic SQLite projection builder: endpoints, patient ownership,
   provenance, clinical values/times, note checksums and relation types must
   match. Shared terminology nodes are verified by identity/coding; their
   patient-owned mapping edges retain exact provenance. Clinical fact nodes
   outside temporal/encounter eligibility are not traversed into returned
   evidence or path metadata. Encounters may act as context containers without
   themselves becoming out-of-window results.
7. Graph relevance is seed relevance divided by path length. Duplicate paths
   collapse to one canonical evidence ID, retaining relationship metadata and
   the best graph score. Channel ranks break equal scores by stable evidence ID.
8. Normalize cosine with `(score+1)/2`; normalize positive lexical/structured/
   graph scores by each channel's maximum. Preserve raw scores separately.
   Weighted reciprocal rank fusion uses `sum(weight/(rrf_k+rank))`, normalized
   by the configured active channels' maximum possible contribution. Empty or
   unavailable channels stay in that denominator; degradation cannot inflate a
   score. Fusion uses ranks, not raw-score arithmetic. The
   [original RRF paper](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf)
   documents the underlying method.
9. Merge repeated evidence IDs across all channels, preserving per-channel rank,
   raw/normalized score and fusion contribution, then take final top-k. Identical
   wording from distinct sources and conflicting values remain separate sources;
   deduplication does not erase provenance or conflate two clinical assertions.
10. Verify the canonical source fingerprint again after external reads/inference;
    concurrent source changes reject the request for a retry. SQLite remains
    authoritative; retrieval never writes patient, graph, index or source data.

Each evidence item returns a stable UUID, patient/encounter, exact text or
structured fact, one of the two patient modalities, clinical timestamp/basis,
recorded/imported times, assertion class, synthetic flag, source/checksums and
resolvable source/chunk URLs. Graph contributions add actual relationship IDs,
types, endpoint IDs, scope, source/provenance and verification state, with
`causal=false`. Source verification means provenance/projection consistency,
not clinical verification. Scores are retrieval scores, not probabilities.

The response includes all effective limits/weights/filters, index/source snapshot
identity, method status/count/timing and actual elapsed time. No raw query,
patient identifiers or evidence spans are added to application logs. All results
remain `pending_clinician_review`. `stance=unassessed` and
`stance_assessment=not_performed` explicitly keep supporting/contradicting groups
empty: similarity or an ownership edge is not evidence of clinical agreement.
Stale/missing groups report sanitized diagnostic codes; missing evidence does
not establish a negative finding.

## Limits and failures

Defaults are above; API maximums are 100 final results, 100 structured/keyword/
vector hits, 500 graph paths/candidates, 64 graph seeds and two hops. Query text
is bounded to 8,192 characters and 64 distinct lexical terms of at most 128
characters. `MAGE_MED_RETRIEVAL_MAX_RECORDS` bounds all patient fact/note/chunk
rows scanned (default 2,048, configurable to 10,000).
`MAGE_MED_RETRIEVAL_GRAPH_TIMEOUT_SECONDS` bounds each graph expansion query
(default 5, maximum 30 seconds); connection/retry behavior additionally follows
the existing Neo4j driver. These are PoC limits, not a request-latency SLA.

- Invalid input or scan bounds: 422; wrong scope header: 403; unknown or
  cross-patient patient/encounter/index: 404; unverifiable/changed canonical
  snapshot: 409.
- Missing/corrupt/stale model/index or unavailable/missing graph projection:
  report the real failed channel. Hybrid returns remaining verified evidence
  with `degraded` status. A mode with no available scored channel returns 503
  with a structured `unavailable` retrieval response. It never substitutes
  embeddings, graph paths or canned results.
- Empty eligible results remain an explicit empty result, not a clinical answer.
  Rejected stale/foreign graph paths are omitted and counted without exposing
  foreign identifiers. Stale indexes require explicit embedding rebuild; graph
  projection updates use the established explicit sync command.

No new dependencies, SQLite migration, model download, Neo4j schema migration,
LLM, clinical agent or remote API is required by this slice. Neo4j traversal
uses the official [path/list functions](https://neo4j.com/docs/cypher-manual/current/functions/list/)
and [Python Query timeout](https://neo4j.com/docs/api/python-driver/current/api.html#neo4j.Query).

## Verification

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
. .\var\activate.ps1
ruff format --check .
ruff check .
mypy
$env:MAGE_MED_RUN_NEO4J_SMOKE='1'
$env:MAGE_MED_RUN_EMBEDDING_MODEL='1'
python -m pytest -q
```

The live retrieval test imports two distinct synthetic patients, uses the real
Neo4j service and explicitly cached pretrained weights, builds actual FAISS,
compares all three modes, and checks scope, time and source integrity. It writes
actual IDs/counts/timings to pytest's `graphrag-comparison.json` temporary artifact.
No clinical performance/superiority metric is claimed. Without both opt-in flags
it explicitly skips; requested model acceptance without weights fails. Isolated
unit graph/vector doubles are explicitly named and do not satisfy acceptance.
See [PROGRESS.md](PROGRESS.md) for actual commands, results and limitations.
