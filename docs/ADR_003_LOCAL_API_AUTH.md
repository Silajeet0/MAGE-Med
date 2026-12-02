# ADR 003 — Local accounts and a shared API authorization boundary

Status: implemented for the user's explicit small-auth/API consolidation request.

The earlier static workflow bearer did not protect other clinical APIs or provide
separate Clinician, Researcher and Admin identities. Keep established routes and
wire contracts, add coherent typed catalog/run aliases, and require real local
sessions on all patient/data/workflow paths. Public health/schema endpoints stay
content-free. No additional external identity system is required for this PoC.

SQLite migration 0008 owns local users, salted scrypt password hashes, expiring
SHA-256 token digests and immutable access metadata. CLI-only getpass provisioning
creates accounts with explicit grants; HTTP Admin permission updates are audited.
No default account, plaintext password store, public registration or server static
bearer bypass exists. Local HTTP sessions use random opaque bearer values, not
cookies or JWT signing keys. Existing MCP/A2A keys remain separate secrets.

Clinicians read/run/review granted patients; Researchers read/run only explicitly
granted synthetic patients and cannot approve; Admin manages operational inputs,
indexes, grants and audit. All scopes are server-owned. FastAPI dependencies and
service guards share policy; refreshed database roles/grants propagate through
nested and background application operations. MCP independently checks account
scope before returning clinical context. Patient records and original model
artifacts remain untouched by account/review decisions.

Existing clients must log in; the prior configured harness HTTP token is retired
as a server credential. The synthetic runner creates a fresh granted account and
logs in. Historical run actors/reviews remain readable, with no fabricated
enterprise identities. Legacy protocol-only non-account runs are restricted to
synthetic context. Explicit test-only auth isolation preserves domain regression
coverage, while separate real-account tests exercise policy and actual MCP.

This is a single-machine research boundary, not enterprise SSO, internet-facing
abuse protection, TLS termination, a compliance certification or clinical
validation. See API_AUTH.md and PROGRESS.md for exact behavior and test evidence.
