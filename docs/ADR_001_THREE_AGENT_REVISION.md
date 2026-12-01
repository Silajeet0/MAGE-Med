# ADR 001: User-requested three-agent role revision

Date: 2026-11-26. Status: accepted by the user's explicit implementation request.

Subsequent decision: [ADR 002](ADR_002_A2A_PATIENT_EVIDENCE.md), 2026-11-27,
moves the existing patient mode over genuine A2A per the next explicit request.
The reference-only research dependency below remains pending; it is distinct
from the now-implemented patient-mode protocol boundary.

The current request explicitly replaces the previously planned Structured Clinical
Data Agent, Clinical Text Agent and Evidence Agent with exactly Clinical Context,
Medical Evidence and Verification. This is a role/scope revision, not permission
to add a fourth agent or to weaken patient isolation, provenance or review gates.

Milestone 18 implements this revised vertical slice: three independent harness
workflows and their combined deterministic review workflow. It consolidates the
earlier structured/text agent responsibilities into Clinical Context and makes
verification an explicit specialized role. The harness still independently
verifies every checkpoint; the Verification Agent cannot approve a packet.

The Medical Evidence Agent uses the existing patient-scoped hybrid GraphRAG over
authorized clinical records and notes through MCP. This is explicitly labeled a
patient corpus, not external medical literature or guideline knowledge. There is
no curated reference-corpus hybrid retrieval service yet. Reference indexing
alone does not satisfy that future capability. Evidence stance is limited to
exact correspondence and conservative potential-conflict rules; semantic
similarity is not support or medical entailment.

The independently running, de-identified, reference-only A2A service remains a
future Medical Evidence deployment mode, dependent on reference-corpus retrieval.
This slice neither implements nor claims A2A traffic. It must eventually use a
genuine supported protocol and independently enforce minimized reference scope.
It must not copy this local patient-chart capability into that boundary.

The new agent request/result contracts are version 2.0.0. The three canonical
role values are `clinical_context_agent`, `medical_evidence_agent`, and
`verification_agent`. Legacy Python member names and legacy string values read
as aliases: structured/text map to Context, evidence maps to Medical Evidence.
They never register extra agents. Old persisted JSON/immutable traces are not
rewritten. Serialized reads normalize legacy role names; old agent-specific
workflow definitions cannot silently resume under the new role policy.

The existing `source_review` and `mcp_source_review` definitions retain version
1.0.0 and fingerprints. Their empty-input idempotency hashes remain compatible.
Additive artifact/context fields have defaults, so prior stored packets remain
readable without a schema migration. New workflows use version 2.0.0 and distinct
names. Exactly the five existing MCP tools remain exposed; `verify_evidence` is
a local deterministic harness capability, not a sixth MCP tool.

No new third-party runtime package, hosted model, training, clinical write,
diagnosis or clinician approval is introduced. These agents do not require an
LLM: they preserve exact source facts and spans and return human-review-required
results. Future optional generation must remain a separately budgeted, validated
local adapter with real failure handling.
