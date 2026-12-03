# Reference evidence contracts

Schema `1.0.0`, introduced in recovery R4. Source:
`packages/contracts/src/mage_med_contracts/reference_evidence.py`.

`RetrievedEvidence` remains the existing patient-scoped contract. Its UUID IDs,
patient scope, clinical timestamps, modality and verifier remain intact. A
`ReferenceEvidence` has neither patient ID nor patient modality: extra fields
are rejected. It carries `evidence_type=external_reference` and stable
`ref:<chunk-UUID>` citations, exact corpus/document versions, chunk/document/
source IDs, title/publisher/URL/license, publication/update dates, original and
normalized offsets, section, content/chunk hashes, corpus fingerprint, import
and retrieval timestamps, concept IDs, actual graph paths, contributions,
score semantics, provenance and applicability limitations.

`ReferenceGraphPath` records actual ordered node IDs/kinds and source-directed
edges, including provenance, unverified clinical state and `causal=false`.
An undirected concept expansion does not reverse or invent the stored edge.
Returned paths are public-reference-only. Patient cross-tier prefix verification
remains separately patient-authorized in the R3 service.

`ReferenceRetrievalRequest` and response bind exact corpus/version and mode,
bounded limits, weights/RRF, explicit channel status, index ID, source fingerprint,
retrieval timestamp, missingness and limitations. Reproducibility concerns source
IDs/configuration/ranking, not wall-clock timestamps or latency equality.

Canonical resolution uses corpus authorization, exact document/chunk identity,
version/hash and stored text; caller-supplied citations cannot create documents.
References are external statements, patient evidence is recorded clinical data,
and model interpretations remain unconfirmed hypotheses. Reference existence,
graph association and lexical overlap do not prove clinical applicability or
factual entailment. Human review is always required. No fabricated patient ID,
universal freshness rule or model-generated medical ground truth is permitted.

## R5 package, synthesis and verification

`reference_workflow.py` adds `UnifiedEvidencePackage` schema 1.0.0: separate
structured patient facts, clinical note evidence, patient graph relationships,
external references, contradictions, missing information, provenance and limits.
It retains the patient source snapshot and reference corpus fingerprint.
Existing `SynthesisResponse`, `VerificationReport` and `ClinicalReviewPacket`
gain optional typed fields, so old patient-only artifacts remain readable.
Reference mode is opt-in; null reference options are excluded from legacy
idempotency hashes. No old patient UUID or patient modality is renamed.

The demonstrated workflow package holds twelve patient items and four reference
chunks. Its schema caps structured facts and notes at thirty-two each, graph
relationships at 256 and reference chunks at eight; oversize artifacts fail
validation. The workflow's reference request limits retrieval to four chunks.
Model context reserves four patient items
(requiring both a structured fact and a note) and two references. Existing context
byte/token and execution budgets are still enforced: exceeding them fails
explicitly, rather than silently dropping an entire source category. Within
the reference retriever, request limits allow up to twelve results, one hundred
per-channel candidates and five hundred paths; workflow uses smaller limits.
Stable chunk/source IDs deduplicate evidence; distinct chunks of one document
retain distinct exact spans. Graph metadata is bounded by the request.

Mixed model citation aliases are `pat:<existing evidence UUID>` and
`ref:<reference chunk UUID>`. `ReferenceAnalysis` requires patient summary,
recorded observations, external evidence, tentative applicability, contradictions,
missing information, uncertainty and review status. Factual fields use
`EvidenceQuote` (typed citation plus an exact source quote). The local constrained
schema supplies allowed quotes; it does not create medical values or literature.
Applicability pairs a supplied patient citation with a supplied reference citation
and a generic, explicitly unverified label. No diagnosis or recommendation is
established by association. The legacy patient synthesis representation remains
available for the original verifier and comparative patient-only mode.

Prompt `clinical-reference-synthesis-1.1.0` supplies at most two distinct
contradiction pairs, each from a single existing deterministic rule finding.
Without a flagged pair, that output array is constrained empty. A model cannot
validate a self-contradiction or combine unrelated rule groups into a new
confirmed contradiction. Other possible clinical conflicts are unassessed.

`ReferenceVerificationReport` separately checks canonical patient and reference
sources, scope, corpus authorization, document/chunk identity/version, hashes,
exact excerpt/offset correspondence and actual path properties. It retains
patient value/unit/time checks and detects missing/wrong-type citations,
duplicate claims and unresolved/unsupported conflicts. Claim outcomes include
`UNSUPPORTED`, `INDETERMINATE`, `CONTRADICTORY`, `NEEDS_HUMAN_REVIEW`; even matched
source quotes do not establish clinical entailment. The harness repeats gates
independently of the Verification Agent and on an authenticated review decision.
An unavailable/corrupt source cannot become an approvable packet.

## Authorization and wire compatibility

The same MCP evidence tool accepts an optional exact `reference_request`;
`reference_retrieval` is exclusive of patient evidence in its output. The signed
grant gains an optional corpus scope and both sides check the active server-owned
workflow request. Public reference access never grants patient access. Extra
patient/date/query operations in reference mode are rejected.

A2A Card 4.0.0/protocol 1.0 preserves patient delegation 1.0.0 and adds reference
delegation 2.0.0 with `medical-reference-v1` completion artifacts. The harness
derives a public catalog query/concept list and sends only that configuration
and opaque authorization/trace ownership IDs. It mediates actual MCP at
INPUT_REQUIRED, supplies authentic bounded reference context and validates
the returned artifact against those exact results. See MCP_A2A.md and ADR 003.
Clients/server must be updated together for the strict tool schema; no silent
fallback to patient mode or a local call is allowed.
