# Local semantic embeddings and FAISS

This implements the requested Milestone 12 slice, including explicitly requested
patient-note embeddings. It provides semantic retrieval of source text, without
training, clinical fact generation, or an LLM. Similarity is not a probability,
diagnosis, evidence-quality rating, or verification of a statement. Results remain
`pending_clinician_review` and retain negation/uncertainty in their original spans.

## Model and runtime

| Property | Recorded default |
| --- | --- |
| Pretrained model | `sentence-transformers/all-MiniLM-L6-v2` |
| Immutable revision | `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` |
| Model license | Apache-2.0 |
| Task | General English semantic similarity; not clinically validated |
| Device | CPU, two inference threads by default |
| Output | 384-dimensional float32, L2 normalized |
| Token limit | 256 including special tokens per inference window |
| Preprocessing | `token-window-weighted-mean-l2-v1` |
| Index | Exact CPU FAISS `IndexFlatIP`, normalized inner product/cosine |
| Default batch | 16 source texts; model windows also processed in batches of 16 |

The [model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
documents its license, dimensions and intended task. CPU is an explicitly
supported [Sentence Transformers runtime](https://sbert.net/docs/sentence_transformer/usage/efficiency.html).
The adapter uses [local model loading](https://sbert.net/docs/package_reference/sentence_transformer/model.html)
and [tokenizer overflow windows](https://huggingface.co/docs/transformers/main_classes/tokenizer).
It preserves every input token rather than silently truncating long documents.
Each window uses the pretrained Sentence Transformer pipeline, followed by L2
normalization; window vectors are averaged with non-special-token-count weights
and normalized again. This preprocessing is part of index compatibility.

Pinned direct dependencies are Sentence Transformers 6.3.0 (Apache-2.0),
FAISS CPU 1.16.0 (MIT), Hugging Face Hub 2.4.0 (Apache-2.0), NumPy 2.3.5
(BSD-3-Clause), and PyTorch 2.10.0 (BSD-3-Clause). `uv.lock` pins transitive
dependencies. The explicit PyTorch CPU wheel index avoids CUDA packages on
Windows/Linux. The selected safetensors weights are approximately 90 MB, in
addition to the Python CPU runtime; budget several hundred MB of memory for
inference. The first process load may be noticeably slower on Windows.

## Setup

From the repository root, with Python 3.11+ and uv:

```bash
uv sync --all-packages --frozen
uv run alembic -c apps/backend/alembic.ini upgrade head
uv run mage-med cache-embedding-model
```

In the already prepared Windows workspace, the equivalent commands are:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
. .\var\activate.ps1
uv sync --all-packages --frozen
python -m alembic -c apps/backend/alembic.ini upgrade head
python -m mage_med_backend.cli cache-embedding-model
```

Only the explicit cache command contacts Hugging Face, with the model ID and
revision; it does not read patient data. It downloads safetensors/configuration,
not remote Python code, and writes a receipt with per-file SHA-256 checksums to
`var/embedding_models/<model-id-with-double-hyphen>/<revision>/`. These ignored
files must not be committed. Model loading verifies the receipt and file hashes,
uses `local_files_only=True`, `trust_remote_code=False`, CPU inference/evaluation
mode, and disables hosted telemetry. No endpoint downloads weights.

All defaults have `MAGE_MED_EMBEDDING_*` environment settings in `.env.example`:
model ID/revision/license, dimensions/token limit, cache/index roots, batch size,
CPU threads, and maximum sources. Replacing a model requires a documented,
licensed immutable revision and matching dimensions/token capability, explicit
caching, process restart and new index builds. The `EmbeddingProvider` protocol
is the adapter boundary; provider failures never produce fallback embeddings.
Other pretrained models must be independently evaluated before use. Changing
model/runtime/preprocessing invalidates compatibility with existing indexes.

## APIs

Run the established backend (`mage_med_backend.main:app`). New routes are
documented in `/docs`; all are under `/api/v1`:

| Method/path | Operation |
| --- | --- |
| `GET /embeddings/status` | Actual unavailable, cached-not-loaded or loaded state; offline inference and disabled training |
| `POST /patients/{patient_id}/embeddings/indexes` | Embed that patient's imported chunks, persist source mappings and FAISS, or reuse a verified identical build |
| `GET /patients/{patient_id}/embeddings/indexes/{index_id}` | Verify/retrieve the stored index manifest |
| `POST /patients/{patient_id}/embeddings/search` | Embed a query and return exact stored note chunks with source IDs and native similarity |
| `POST /embeddings/reference/documents` | Import bounded, explicit licensed local document/evidence text into separate SQLite tables |
| `POST /embeddings/reference/indexes` | Build/reuse the specified reference corpus/version index |
| `GET /embeddings/reference/{corpus_id}/{corpus_version}/indexes/{index_id}` | Verify/retrieve reference index metadata |
| `POST /embeddings/reference/{corpus_id}/{corpus_version}/search` | Retrieve only that corpus/version's exact stored spans |

Both index-build routes accept `?rebuild=true` to publish a fresh generation,
including recovery from corrupt/missing derived files. Prior artifacts and index
metadata remain for traceability. Ordinary identical builds are idempotent and
return `reused=true` with the original measurements; no inference is claimed on
a reuse. Existing patient-note imports are unchanged. Explicitly unlinked notes
cannot enter a patient index.

Example patient search body (substitute IDs returned by the real APIs):

```json
{"index_id":"<returned-index-uuid>","query":"denial of penicillin allergy","top_k":3}
```

Reference index build body:

```json
{"kind":"reference","corpus_id":"synthetic-demo","corpus_version":"1"}
```

Reference imports require `corpus_id`, `corpus_version` and up to 20 `documents`.
Each document declares `source_id`, `title`, `publisher`, `source_locator`,
`version`, `license`, `text`, optional publication date and explicit synthetic
status (default true). Supported license declarations are CC0-1.0, CC-BY-4.0,
CC-BY-SA-4.0, Apache-2.0 and MIT; declaring a license does not verify ownership.
Use only material you are entitled to ingest. `kind` is `document` or
`evidence_document`; `embedding_granularity` defaults to `chunks`, or `document`
for one pooled vector for the whole document. Chunking reuses the established
structure-aware normalizer with 1,000-character chunks and up to 100 overlap.
Whole documents retain an explicit `whole-document-1.0.0` span/identifier.
Replays reuse stable IDs; conflicting content/metadata requires a new corpus
version. Synthetic test documents are plumbing fixtures, not medical guidelines
or clinical ground truth. No external fetch or automatic reference graph exists.

## Integrity, provenance and failures

Migration `0006_embeddings` adds `reference_documents`, `reference_chunks` and
`embedding_indexes`. SQLite owns original/normalized text and source metadata.
FAISS is a rebuildable projection; its manifest stores ordered chunk/document
IDs, immutable clinical source artifact IDs, source locators, content checksums,
cleaned/original offsets, section/chunker version, synthetic declarations,
reference license/publisher/version, model revision and installed library
versions, batch/thread settings and measured timings. Manifests omit raw text.

Patient files live under `var/embedding_indexes/patient/<patient-id>/<index-id>`;
reference files use a distinct `reference/<scope-hash>/<index-id>` namespace.
The service checks SQLite scope before loading, then verifies source freshness,
the SQLite/manifest checksum and FAISS checksum/type/dimensions/count. It follows
the [FAISS index I/O warning](https://github.com/facebookresearch/faiss/wiki/Index-IO,-cloning-and-hyper-parameter-tuning)
by refusing arbitrary uploaded index files before native deserialization.
Sources are checked again after inference before publication/search results.
Publication is serialized in a SQLite writer transaction; files are published
atomically. A crash can leave an unreferenced artifact directory; it is never
served as a successful index. Automatic orphan cleanup is not implemented.

Malformed/blank/oversized input returns 422; unknown/cross-scope source or index
returns 404, optional mismatched `X-Patient-Scope` returns 403; stale/incompatible
indexes or reference-version conflicts return 409; missing/corrupt model or
index files return 503. No result or vector is invented. Defaults bound query
text to 8,192 characters, document text to 65,536 and an index to 2,048 sources
(configurable up to 4,096). Empty patient scopes are rejected. Inference latency
uses `perf_counter`, separates model loading from encoding, and is not an SLA.

Application access logs contain route templates rather than raw identifiers;
Uvicorn's raw-path access logger is disabled. Query text and returned spans are
not logged. Current patient-scope headers preserve the existing PoC boundary;
full authentication/roles and immutable clinical workflow audit remain later
milestone work. This slice does not claim a hardened real-patient deployment.

## Verification

```powershell
$env:MAGE_MED_RUN_EMBEDDING_MODEL='1'
python -m pytest -m 'not neo4j_smoke' -q
```

The real-model tests use only explicitly cached weights, verify reproducibility
at `1e-6`, forbid network connections during initial model inference, test long
documents and real document/evidence embeddings, import both clinical modalities,
persist/reopen FAISS, and assert the synthetic penicillin-negation chunk ranks
first for its semantic query. They write actual latency reports under pytest's
temporary directory. Without opt-in they explicitly skip; with opt-in but no
cache they fail the integration gate. They never silently download weights.
Separate unit tests use an explicitly named non-semantic test provider for
orchestration failures; those vectors do not satisfy model acceptance. Other
tests cover source changes during inference, metadata/file corruption, missing
weights/files, scope denial, duplicate imports, rebuilding, invalid vectors,
version conflicts, batch processing and privacy-safe access logs.

See [PROGRESS.md](PROGRESS.md) for the commands and actual measured outcomes.
Milestone 11 corpus curation/graph projection, evaluation baselines, hybrid
GraphRAG, agents, Ollama inference, MCP/A2A and clinical review workflows are not
implemented by this slice.
