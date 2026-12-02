# Fictional core demonstration case

Every resource and narrative is synthetic, repository-authored test data. The
manifest pins checksums, dataset namespaces, normalized patient ID, clinical
as-of time, question, seed, license and expected potential-conflict warning codes.

`patient_bundle.json` extends the earlier synthetic R4 fixture with an explicitly
conflicting same-time observation. It retains Patient, Encounter, Condition,
Observation, MedicationRequest, AllergyIntolerance and embedded DocumentReference
sources. `notes.json` contains linked synthetic consultation/history/progress
text, including same-time opposing penicillin-allergy sentences. The narrow
deterministic verifier flags measurement and polarity disagreement; it does not
choose a correct value or establish a diagnosis. Historical text, absent values
and bounded chart coverage remain explicit missingness/uncertainty.

Run `uv run python -m scripts.run_clinical_demo` from the repository root after
the service/model setup in [CLINICAL_WORKFLOW.md](../../../../docs/CLINICAL_WORKFLOW.md).
The runner uses real local providers and genuine protocols, never test doubles,
and stops at pending clinician review. These fixtures are unsuitable for medical
decisions or model training.
