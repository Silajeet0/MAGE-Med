# Deterministic evidence verification

This is the requested verification/evaluation slice following local generation:
a reusable deterministic verifier, SQLite source resolver, synthesis integration,
read-only API and versioned synthetic software-check cases. It does not complete
the later three-agent/harness/review workflow or clinical evaluation milestones.

The verifier never certifies clinical truth. `reference_integrity=passed` means
the implemented source/scope/consistency checks passed. Both report and claim
`factual_entailment` remain `requires_human_review`, even for an exact source
quotation. Results are either `rejected` or `requires_human_review`; neither
changes a clinical record or constitutes clinician approval.

## Checks and boundaries

`services/verification` is independent of FastAPI, SQLite, models and network
services. Its `EvidenceResolver` protocol provides canonical evidence;
`EvidenceVerifier` produces versioned reports. The backend resolves references
from the existing SQLite `RetrievalStore` snapshot. Client-supplied text is a
claim, not an authoritative source. Source content/owner fields are never trusted
because a request says they are verified.

- Citation IDs must belong to the explicitly supplied context and match their
  canonical record identity. Missing/duplicate references are detected.
- Sources must exist, have a matching canonical payload hash and satisfy supplied
  artifact/version expectations. SQLite supplies provenance, not client URLs.
  The structured hash retains the existing store's ASCII-escaped JSON contract;
  note hashes use exact UTF-8 text. Valid Unicode units are not treated as changes.
- Patient scope is checked independently of the request's declared owner. Unknown
  record hints use parameterized queries selecting only ownership; foreign note
  text/values never enter the patient's report. Foreign sources have no source URL
  or content hash in the response. Existing patient-scope headers gate the API.
- Clinical time uses explicit `as_of` and optional interval boundaries, with UTC
  datetime comparison, inclusive date precision and warnings when exact time is
  unsupported. Recorded/import times are not substituted for unknown event time.
  `as_of` is a clinical-time anchor, not a claim about when a hospital originally
  knew the record. Future clinical evidence and incompatible claimed times fail.
- The default 365-day observation-age warning is a configurable software-test
  policy, not a clinical freshness standard. Old observations remain available as
  history; presenting them as current fails. Past conditions can remain historical
  context outside a target window when explicitly allowed; they are not discarded
  merely because their onset is old. This does not prove they remain active.
- Exact source quotations and typed structured selections are checked against
  canonical sources. Unsupported free interpretations/hypotheses remain human
  review; nonexistent quotes and mismatching exact structured values fail. A
  substring can omit negation or context, so correspondence is not entailment.
  The existing generation service retains its stricter complete-excerpt gate.
- Missing citations fail. Missing observation values, omitted source units,
  unknown times and incomplete evidence generate explicit warnings. Zero and
  explicit negative values are not treated as absent. Coverage is limited to the
  supplied/imported dataset, never proof that a complete clinical chart was read.
- Duplicate claims retain provenance and identify the earlier claim. Comparison
  normalizes case/Unicode/whitespace, preserving negation, temporality and source
  time distinctions. One invalid claim does not taint another valid claim sharing
  a source. Duplicate claim IDs and ambiguous duplicate evidence references fail.
- Instruction markers embedded in notes/claims generate warnings. Text remains
  untrusted data and cannot approve review, invoke tools or become policy.
  Marker detection is deliberately limited, not comprehensive injection detection.

Canonical snapshot changes during standalone verification produce 409 for retry.
Malformed request contracts produce 422; unknown patients 404; scope-header denial
403. A well-formed packet with invalid evidence returns HTTP 200 containing a
structured `rejected` report. No source contents, raw claims, foreign patient IDs
or exception details are copied into diagnostics or general logs.

## Contradiction hooks

Server-owned `ContradictionRule` implementations declare an ID/version and receive
copies of scoped canonical evidence. Requests cannot load code or arbitrary graph
queries. Default rules identify potential disagreement for the same patient,
code, unit and event time, or narrowly opposed note wording at the same authored
time. They do not infer causation, reconcile units, diagnose, determine experiencer
comprehensively, or prove contradiction. Differently timed measurements remain
separate longitudinal observations.

Findings remain warnings requiring human review. Rule failures are explicit
`failed` runs and reject the overall report; they are never reported as a completed
clinical verification. Hooks cannot mutate canonical inputs or cite foreign/
unknown evidence. Rule IDs/versions and actual findings are included in reports.

## API and generation integration

`POST /api/v1/patients/{patient_id}/verification` accepts:

```json
{
  "options": {"as_of":"2026-02-01T00:00:00Z","coverage":"partial"},
  "evidence": [{
    "evidence_id":"<retrieval evidence UUID>",
    "record_id":"<retrieval source.record_id UUID>",
    "record_type":"observation",
    "content_sha256":"<retrieval source.content_sha256>"
  }],
  "claims": [{
    "claim_id":"lab-0", "kind":"structured_fact",
    "text":"Selection of a supplied observation value",
    "citations":["<same evidence UUID>"],
    "structured_fact":{"value_quantity":"<exact stored value>"}
  }]
}
```

Replace the placeholders with actual returned evidence metadata. Claims can be
`source_quote`, `structured_fact`, `interpretation` or `hypothesis`. No endpoint
accepts caller-provided source text as authoritative. References may additionally
pin patient, artifact ID and artifact checksum. Default bounds are 128 references,
64 claims, 16 citations per claim and 8,192 text characters per claim; canonical
source scans retain existing configured patient limits. Clinical frame/age rules
are explicit request parameters and appear in the report.

The report includes deterministic ID and input/source fingerprints, rule versions,
source status, claim outcomes/correspondence, duplicate links, errors/warnings and
mandatory human-review state. Repeating the same packet and canonical snapshot
produces identical report JSON. Standalone selections are labeled caller-declared;
this verifies current sources, not a historical retrieval transcript.

Synthesis automatically verifies its source-backed findings after the existing
JSON/excerpt checks and fresh source snapshot. It adds the optional
`verification_report` response field (backward-compatible additive contract).
Invalid evidence rejects generation; warnings remain visible for clinician review.
This path records `server_retrieval_selection`. No agent, approval transition,
clinical mutation, model download or database migration is introduced.

## Reproducible cases and evaluation

`data/synthetic/evidence_verification/v1` contains 34 explicitly fictional cases,
16 fixed source records and two fictional patient scopes. A checksum manifest
pins version `1.0.0`, generator `verification-fixtures-1.0.0`, seed `20261124`,
source/claim files and original synthetic FHIR/text fixture hashes. Expected
source IDs, claim outcomes and exact error/warning codes are authored independently
of the verifier; the generator never calls it to create labels.

```bash
uv sync --all-packages --frozen
uv run python scripts/generate_verification_fixtures.py
uv run mage-med-evaluate --output var/evaluation/evidence-verification-v1.json
uv run pytest services/verification/tests services/evaluation/tests apps/backend/tests/test_verification.py -q
```

The generator produces byte-identical files. Cases include normal source matches,
relevant past conditions, outdated observations, contradictory notes/measurements,
absent/zero/negative labs, unsupported interpretations/values, missing/invalid
citations, wrong patients and forged owners, incomplete/stale evidence, injection
text, unknown/future/date-precision time and duplicate claims/references.

`services/evaluation` validates checksums, versions, synthetic flags and category
coverage before comparing actual reports with labels. It measures elapsed time
and counts actual matched/failed cases. Runs are `run` or `failed`; invalid bundles
are `blocked`, not fake successes. CLI exit codes are 0, 1 and 2 respectively.
Reports contain no source text. Timestamps/timings vary across runs; fixture bytes,
verification reports and labeled outcomes repeat for fixed inputs.

These results measure deterministic software controls, not medical truth,
clinical accuracy, retrieval quality, agent superiority or production readiness.
No LLM-generated answer was used as ground truth. Broader baselines, curated
reference corpus, harness/protocol integration, MLflow and clinical validation
remain outside this slice. Exact verification results are in [PROGRESS.md](PROGRESS.md).
