# Security, safety and limitations

MAGE-Med is a local synthetic-data academic PoC. This document describes tested
boundaries and residual risk, not a security certification, clinical validation
or a hospital deployment guide. Current test/live status belongs to
FINAL_RELEASE_REPORT.md; older receipts stay separately dated.

## Threat model

Untrusted inputs include local uploads, linked paths, notes, reference text,
tool results, protocol artifacts, request parameters and model output. Relevant
threats are source/citation forgery, cross-patient or corpus access, path escape,
prompt injection, tool/agent scope expansion, excessive execution, replay,
late results, unauthorized review and telemetry leakage. A malicious local OS
administrator, compromised Python dependency or stolen workstation is outside
the enforced application boundary; processes are not formally isolated sandboxes.

## Authentication and isolation

Migration0008 introduces real local accounts, salted scrypt password hashes,
expiring random session tokens stored as digests, roles and patient grants.
There is no default account/public registration/static bearer bypass. Clinical
routes require a login-issued session and current server-side policy; scoped
requests require matching patient context. Clinicians can review authorized
patients, Researchers are limited to granted synthetic data and cannot approve,
and Admin has operational privileges. UI filtering is not the authorization gate.
See API_AUTH.md for actual route and role behavior.

MCP capabilities are distinct from account sessions and separately bind active
workflow/patient/purpose/tool/deadline. The server rechecks grants and exact
workflow-owned parameters. A2A task ownership binds payload hash, task/workflow/
trace/patient/purpose to a short-lived signed capability. Reference access does
not grant patient access. The remote reference task receives public catalog
queries/results; patient mode receives only bounded authorized context. Opaque
local IDs are not a claim of formal anonymization.

## Clinical and execution restrictions

Exactly three bounded roles operate under one harness. There is no prescribing,
ordering, treatment or autonomous final-diagnosis endpoint/tool. Agents cannot
spawn roles, expand scope, write source records or approve themselves. Tool,
step/token, retry and time budgets are deterministic. Unknown tools/parameters,
wrong-scope artifacts and late/cancelled outputs fail closed. A2A outage never
uses a silent local Evidence fallback. Model outage never substitutes canned text.

Citation checks resolve current canonical source identity, exact text/value,
units, hashes and patient/corpus scope. Public statements never establish a
patient finding. Missing evidence is not a negative finding. Reference relevance
and applicability can remain indeterminate. AWAITING_REVIEW requires an explicit
authenticated audited backend action; COMPLETED records packet acceptance only.
Synthetic automated approvals test software, not medical correctness.

## Privacy and local data

Default inference, embeddings and protocol traffic remain local. No patient text
is sent to hosted search, LLM/embedding APIs or generic analytics. Generic logs,
traces and MLflow omit clinical text, prompts, source spans and secrets; they
use fixed categories and permitted hashes/correlation identifiers. Private raw
synthetic receipts remain under ignored `var/`, separate from published aggregate
metrics. Autologging, telemetry/system metrics and hosted artifact URIs are
disabled/rejected at the shared tracking boundary.

`.env`, credentials, databases, indexes, caches and downloaded weights are
excluded from Git. Public fixtures are explicitly synthetic; reference sources
retain license/attribution. Real patient use requires separate explicit approval,
local access/retention controls and a privacy review. This release does not
authorize real patient onboarding. Source-license decisions remain with the owner.

## Data, graph and model limitations

FHIR validation is base structure/project invariants, not full profiles or
terminology certification. Notes use deterministic structure/chunking and narrow
conflict checks, not comprehensive clinical interpretation. Neo4j has three
populated tiers and an unpopulated inference schema tier; allergies are not
projected. Public associations are unverified/noncausal. The source corpus is
small patient-education material, not comprehensive guideline coverage.

Production patient vectors index notes; R8's all-source vector index is explicitly
evaluation-only. Similarity/rank scores are not clinical probabilities. MiniLM
and Qwen are pretrained general models, not clinically validated here. R8 raw
outputs retained zero strict support; verification rejection reduced coverage to
zero for those drafts. Strict source matching is not independent semantic
entailment or evidence of improved diagnostic accuracy.

## Evaluation and deployment limits

R8 uses one fictional chart, dependent/exposed questions, limited labels and
small transport/system samples. No patient-population confidence interval,
diagnostic ground truth, clinical benefit or GraphRAG superiority is established.
Historical failures/blocked imaging remain. R9 is an engineering audit/demo,
not an independent new efficacy study or retrospective prompt optimization.

The application is intended for trusted local loopback operation. There is no
enterprise SSO, internet-facing abuse protection, production TLS/key management,
distributed task recovery, high availability or regulated deployment validation.
A2A tasks are bounded/ephemeral; SQLite retains workflow/review history. Tested
timeouts and injection containment do not prove immunity to all attacks.
Browser landmarks/keyboard/mobile checks are not full accessibility certification.
The current bundle-size warning and memory/cold-start costs are disclosed.

## Reproduction and safe failure

Use locked environments, explicit model caching, migrations and separate service
readiness checks. Public health readiness verifies SQLite/Neo4j connectivity,
not model/index/MCP/A2A/full-workflow success. Test and demonstration stores are
disposable and separate from user data. FINAL_DEMO.md describes the incomplete-
information and forbidden-access cases. If a live dependency fails, show that
failure and use labeled historical receipts for explanation; do not present
recorded output as live. Do not disable user-facing clinical controls for ablation.

## Focused expanded-data study limitations — 2026-12-09

The later study selects three synthetic charts and six public reference records;
it does not validate the full Synthea population or MedlinePlus/MeSH catalogs.
Its modality ablation restricts retrieval candidates, rather than training models
or proving that combined modalities improve clinical answers. Term-mention and
reference-document membership labels lack independent clinical relevance,
entailed-claim and applicability review. Both-modality gold sets impose a
coverage ceiling on single-modality arms. Reference enhancement adds separately
bounded retrieval slots and latency. Vector baselines embed all canonical
source types only within evaluation; production vectors remain note-only.
Graph results retain bounded lexical seeding and actual candidate/provenance
relationships; no curated biomedical hierarchy is inferred from XML.

One repeat, fixed arm order and shared CPU/model caches confound latency
comparisons; tiny-arm p95 and superiority claims are unsupported. Verifier
mutations are intentional software faults, not measured model-error prevalence.
Protocol fixtures and deliberate outages test specified boundaries only.
Failed setup receipts remain visible and are not successful trials. The copied
SQLite ledger must be accompanied by its selected FAISS artifacts; encoder
requests must respect the existing 128-input bound. Workflow tracking must use
explicit study-local paths. See FOCUSED_EVALUATION.md and EVALUATION_RESULTS.md
for the exact run, measured failures and pending-clinician-review boundary.
