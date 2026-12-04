# R8 source-annotated synthetic study 2.0.1

Ten questions, one fictional patient, two encounters; no real patient data or
clinical ground truth. Five old questions remain development cases. New NLM
definition anchors and a fictional 2025 encounter are additive; v1 is unchanged.
Six development/four question-held-out cases share the same chart and corpus.

Labels use explicit FHIR/note source selectors or manually selected public-source
quotes. They are frozen before study execution and resolve to chunk IDs from
source offsets, not retrieval ranks. The generator is
`python -m scripts.generate_r8_fixtures`; exact hashes bind the manifest.
See `docs/EVALUATION_METHODOLOGY.md` for scope, budgets, metrics, dependence,
protocols, privacy and commands. Results are engineering measurements, not
diagnostic accuracy, clinical validation or evidence of independent patients.
