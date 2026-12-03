# Inputs required for reconciliation R2

Status update, **2026-12-03 R2/R3**: the five-document NLM corpus is now imported,
indexed and projected; see [REFERENCE_CORPUS.md](REFERENCE_CORPUS.md) for the
implemented package contract and actual results. R0/R1 created no corpus. The
sections below retain that earlier generic JSON/API input handoff as historical
interface guidance, not the current implementation status. The new manifest is
a validated ingestion contract, rather than only the proposed curation sidecar
described below. Both generic `ReferenceDocumentsRequest` and the new offline
package CLI remain supported. The license allowlist additionally supports the
source-restricted `LicenseRef-NLM-Public-Domain` identifier; it must never be used
to relabel unrelated or third-party content as public domain.

## What to provide

Provide a small, deliberately selected set of **actual published or curated
biomedical reference text**, with permission to use and redistribute each item
as intended. Reference knowledge is separate from both patient modalities. Do
not supply patient charts, invented literature, LLM-generated clinical facts,
unlicensed excerpts or inferred biomedical relationships as ground truth.

The minimum import-ready file is a UTF-8 JSON file, such as `corpus.json`, whose
contents match the existing `ReferenceDocumentsRequest` below. It contains the
document text itself; it is not a list of remote URLs for the system to download.

For an auditable R2 handoff, also provide:

1. `manifest.json`: corpus ID/version, selection purpose, curator and curation
   date, upstream sources/versions, and a file inventory with SHA-256 checksums.
   State whether local storage and public redistribution are permitted. This is
   a curation sidecar, **not** an already implemented API request schema.
2. `licenses/`: the applicable license/permission notices and required attribution
   for every document. A source URL alone does not establish permission.
3. Exact UTF-8 `.txt` source/excerpt files if the JSON text was extracted from a
   publication. Preserve the original supplied text and its checksum; record the
   extraction method and any normalization. The JSON may be sufficient for text
   transport, but provenance must still identify the exact upstream edition/span.
4. Where applicable, section headings, page numbers/ranges, DOI/PMID or another
   stable upstream identifier, language, retrieval date, and superseded/withdrawn
   status in the manifest. Cite the exact included span. Unknown metadata must
   be explicitly unknown, not guessed.

The user can provide these as a local folder or archive. R2 should validate it
before choosing a versioned repository location, for example
`data/reference/<corpus-id>/<corpus-version>/`, and should commit only material
whose redistribution is permitted. That directory is a **proposed R2 destination**;
R0/R1 does not create it or implement an archive/PDF ingestion adapter.

## Existing JSON contract

Source of truth:
`packages/contracts/src/mage_med_contracts/embeddings.py`,
`apps/backend/src/mage_med_backend/embeddings/service.py` and `routes.py`.
Pydantic rejects extra request fields.

| Field | Existing accepted value / bound | What the user must supply |
| --- | --- | --- |
| `corpus_id` | 1–128 characters; first alphanumeric, remaining alphanumeric/period/underscore/hyphen | Stable corpus identifier, distinct from patient/dataset IDs |
| `corpus_version` | Nonempty string, maximum 128 characters | Immutable release/version label |
| `documents` | 1–20 documents per request | One or more actual documents or identified excerpts; more than 20 requires multiple batches with the same corpus identity/version |
| `documents[].source_id` | Nonempty string, maximum 128 | Stable unique source identifier within this corpus/version; no duplicate IDs in a batch |
| `kind` | `document` or `evidence_document`; default `evidence_document` | Use `evidence_document` for cited biomedical reference material |
| `embedding_granularity` | `chunks` or `document`; default `chunks` | Normally `chunks` for section/span retrieval |
| `title` | Nonempty string, maximum 512 | Exact source title or accurately labeled excerpt title |
| `publisher` | Nonempty string, maximum 256 | Actual publisher/issuing organization |
| `source_locator` | Nonempty string, maximum 2048 | Stable original URL, publication identifier or clearly resolvable local source locator; the API does not fetch it |
| `version` | Nonempty string, maximum 128 | Actual document/edition version, distinct from the corpus version |
| `publication_date` | ISO calendar date `YYYY-MM-DD` or null | Verified date when known; use null rather than inventing month/day for a year-only source, and preserve known precision in the sidecar |
| `license` | Exactly `CC0-1.0`, `CC-BY-4.0`, `CC-BY-SA-4.0`, `Apache-2.0` or `MIT` | Correct allowed license, with evidence/attribution; other licenses are currently rejected, not automatically approved |
| `text` | Nonblank string, maximum 65,536 characters; UTF-8 encodable, no NUL | Exact permitted source text; no generated substitute |
| `synthetic` | Boolean; currently defaults to true | Set explicitly **false** for genuine published reference text; true only for clearly labeled software-test documents that cannot satisfy the curated biomedical corpus requirement |

All documents in one HTTP request must also fit the configured backend body
limit (currently `Settings.api_max_body_bytes`, default 12 MiB). Twenty documents
is a request limit, not a claim of unbounded corpus/index capacity. The embedding
service also enforces configured source limits and finite index/manifest bounds.
For a first R2 corpus, keep the total chunk count small and CPU-reproducible.

A metadata-only template follows. Angle-bracket values are placeholders, **not
valid evidence or an import-ready dataset**; replace them with verified inputs.

```json
{
  "corpus_id": "<stable-corpus-id>",
  "corpus_version": "<corpus-release>",
  "documents": [
    {
      "source_id": "<stable-document-id>",
      "kind": "evidence_document",
      "embedding_granularity": "chunks",
      "title": "<actual-title>",
      "publisher": "<actual-publisher>",
      "source_locator": "<exact-source-locator>",
      "version": "<actual-document-version>",
      "publication_date": null,
      "license": "<one-of-the-allowed-license-identifiers>",
      "text": "<exact-permitted-source-span>",
      "synthetic": false
    }
  ]
}
```

PDF, DOCX, HTML, URL-only lists, images and biomedical relationship CSV files are
**not accepted by this reference import endpoint**. If a source is a PDF, supply
the permitted plain-text extraction plus page/section/extraction provenance.
No extraction/download feature is being added here. Clinical-note TXT/CSV/JSON
adapters must not be used to disguise literature as a patient note.

## Current storage, processing and APIs to reuse in R2

The existing authenticated API supports:

- `POST /api/v1/embeddings/reference/documents`: JSON contract above; stores
  original/cleaned text and metadata in `reference_documents`, and aligned spans
  in `reference_chunks`.
- `POST /api/v1/embeddings/reference/indexes`: reference-only scope body
  `{"kind":"reference","corpus_id":"...","corpus_version":"..."}`;
  genuine cached pretrained embedding inference and FAISS publication.
- `GET /api/v1/embeddings/reference/{corpus_id}/{corpus_version}/indexes/{index_id}`:
  validate/retrieve the manifest.
- `POST /api/v1/embeddings/reference/{corpus_id}/{corpus_version}/search`: body
  `{"index_id":"<returned-UUID>","query":"<bounded-query>","top_k":5}`;
  exact stored text and source metadata with similarity scores.

Use the existing local account authorization; reference administration is an
Admin operation. Do not put passwords/tokens in committed scripts or examples.
These are existing interfaces to inspect/use in **R2**, not instructions to
import a corpus during R0/R1.

IDs are generated deterministically from corpus ID, corpus version and source
ID. An identical repeat import is reused. Changing any document input at the
same identity/version causes a version conflict; issue a new corpus version
rather than silently replacing content. The user need not manufacture internal
UUIDs, embeddings, chunk IDs, graph nodes, or citations.

The current chunk importer uses 1,000-character structure-aware chunks with
100-character overlap and original/normalized offset alignment. Whole-document
embedding is separately supported; long input handling remains the existing
CPU tokenizer-window implementation. The pinned model is Apache-2.0
`sentence-transformers/all-MiniLM-L6-v2`, revision
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, 384 dimensions, L2 normalization.
Model weights and indexes remain local and ignored.

Page, DOI, curation date, license proof and extraction method are **not current
ReferenceDocumentInput fields**. Keep them in the sidecar; do not send unsupported
keys or claim they are already indexed/validated. R2 must decide and test how
that metadata remains resolvable before calling its provenance acceptance done.

## R2 readiness and stopping boundary

R2 can start when actual permitted text and the metadata/license package above
are available. No source retrieval or content selection has been performed in
R0/R1. Existing synthetic reference-vector tests prove software behavior only.

R2 acceptance will require actual corpus ingestion/retrieval, idempotency,
version/license rejection, source-span/checksum integrity, and separation from
patient data. R3 adds curated graph projection; R4 reference GraphRAG; R5 agent,
synthesis and verifier integration. Do not fabricate those downstream links or
claim they follow merely from a successful vector import.
