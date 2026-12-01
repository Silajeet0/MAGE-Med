# Fictional evidence verification fixtures, version 1.0.0

All patients, notes and measurements are synthetic software-test data, not
clinician-authored findings or medical ground truth. Source values/codes are
drawn from the existing synthetic FHIR/text examples or explicitly labeled
software edge cases. Deliberately invalid claims and injection instructions are
test inputs; they must never be followed or accepted as established facts.

- `sources.json`: 16 fixed provenance-bearing records in two fictional scopes.
- `cases.json`: 34 fixed requests with independently authored expected source IDs,
  report/claim outcomes and exact error/warning codes.
- `manifest.json`: schema/fixture/generator versions, seed, category case count,
  file SHA-256 checksums and original synthetic fixture hashes.

The generator is `scripts/generate_verification_fixtures.py`. It does not call a
model or the verifier to assign labels. Regeneration is byte-identical; expected
clinical-time anchor is explicitly fixed, not the current clock.

Cases 01–02 cover normal note/structured sources; 03 past conditions; 04–07 old,
misdated and future observations; 08–10 missing/zero/negative values; 11–15
unsupported claims and missing references; 16–18 patient isolation; 19–20 identity
and source versions; 21 duplicates with a nonmatching quote; 22 contradictory
note polarity; 23 partial coverage; 24–25 injection text; 26 unknown event time;
27 same-measurement disagreement; 28 longitudinal change; 29 window mismatch;
30 date precision; 31 duplicate references; 32 nonexistent quotes; 33 hypothesis
promotion; 34 exact duplicate claims retaining provenance.

Run `uv run mage-med-evaluate --output var/evaluation/evidence-verification-v1.json`.
No Neo4j, embedding model, Ollama or external service is needed for this rule
evaluation. Backend integration tests separately exercise actual SQLite linkage.
Successful source correspondence still requires human review of factual meaning.
