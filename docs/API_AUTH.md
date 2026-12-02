# Local API and account setup

This is a local, synthetic-data research prototype. There is no public signup,
preinstalled account, committed password, static API bypass or hosted identity
service. Existing patient/workflow/protocol contracts are retained; HTTP patient
APIs now require a database-issued account session. Old configured harness bearer
secrets no longer authenticate the server's HTTP API.

## Reproducible setup

From the repository root, use the pinned environment and migration-owned SQLite:

```bash
uv sync --all-packages --frozen
uv run alembic -c apps/backend/alembic.ini upgrade head
uv run mage-med import-fhir data/synthetic/fhir/r4/synthetic_patient_bundle.json --dataset-id mage-med-synthetic-r4 --dataset-version 1 --synthetic-seed 20261123
uv run mage-med create-user --username local-admin --role Admin
uv run mage-med create-user --username local-clinician --role Clinician --patient-id 9441a0a3-466d-5e01-9b73-6bfdd016ec69
make backend
```

Passwords are prompted twice using getpass (12–256 characters), never passed as
CLI arguments. Provision users only from a trusted operator shell. Keep the
SQLite database/runtime directory private to that OS account. The CLI grants
only existing patient UUIDs. Accounts without grants see no patients; there is
no synthetic-patient wildcard grant. No real patient data is required.

Send JSON `{ "username": "<operator-selected-name>", "password": "<private-password>" }`
to `POST /api/v1/auth/login`. Keep the returned opaque bearer token in memory and
send `Authorization: Bearer <token>` on API calls. `GET /auth/me` returns the
current identity, role and grants. `POST /auth/logout` revokes that token. The
prototype uses no browser cookies, JWT signing secret or persistent browser token
storage. Bind backend, model and protocol workers to loopback as documented;
this setup does not provide remote TLS, enterprise identity or SSO.

Passwords use independently random 16-byte salts and Python scrypt
(N=16384, r=8, p=1). Only salted hashes are stored. Session tokens contain 32 random
bytes; SQLite stores only their SHA-256 digests and expiry, not cleartext tokens.
`MAGE_MED_AUTH_TOKEN_TTL_SECONDS` defaults to 3600, configurable 60–86400. Every
HTTP request reloads account role/grants and disabled state. Five failed attempts
lock a known account for 60 seconds, including correct-password attempts during
that period; errors do not distinguish unknown/disabled/locked accounts. This is
small local throttling, not a public-network anti-abuse system.

## Permissions

| Operation | Clinician | Researcher | Admin |
| --- | --- | --- | --- |
| Patient/timeline/notes/evidence/graph/run reads | Granted patients | Granted synthetic patients | All patients |
| Retrieval, synthesis and bounded run execution | Granted patients | Granted synthetic patients | All patients |
| Research-packet review decisions | Granted patients | Denied | Allowed |
| Imports, data quality, reference-corpus administration, index builds | Denied | Denied | Allowed |
| Change roles/grants/disable accounts, inspect access audit | Denied | Denied | Allowed |

`POST /api/v1/admin/users/{user_id}/permissions` accepts `role`, `patient_ids` and
`disabled`. Only Admin may call it. There is no API for choosing one's own role,
registering a user, setting a caller identity, or expanding tool capabilities.
Disabling an account/revoking grants affects subsequent requests and patient
service checks. Logout revokes future HTTP requests; already delegated bounded
work is still governed by workflow deadlines and account/grant checks.

Routes authenticate before dispatch; application services independently check
patient/operation scope using the authenticated request context. Threaded and
background work inherits that context. Patient listing filters authorized rows
and totals before pagination. A supplied `X-Patient-Scope` must match the actual
patient; it never grants access. Existing workflow routes still require that
explicit header. Internal CLI batch services are trusted operator entry points.
MCP uses its separate signed capability boundary and independently checks current
originating account grants; legacy non-account protocol runs are limited to
synthetic context. The A2A service receives only bounded authorized spans, not
account credentials or direct database authority.

## API catalog

All paths below are under `/api/v1`; `/docs` and `/openapi.json` expose typed
OpenAPI, HTTP bearer security and error schemas. Shared TypeScript account/run
contracts are in `packages/contracts/src/auth.ts` and `harness.ts`.

| Area | Paths and bounds |
| --- | --- |
| Patients | `GET /patients`, `GET /patients/{id}`; page/page_size (max 100) |
| Timeline | `GET /patients/{id}/timeline`; record types, encounter, dates, ordering, paging |
| Notes/observations | `GET /patients/{id}/notes`, `/notes/{note_id}`, chunk reads, `/observations`; existing bounded filters/paging |
| Imports | Admin `GET /imports` uses dataset/status filters, limit (max 100) and offset; `POST /imports/fhir`, `/imports/text`; legacy `/import/fhir`, `/import/text` preserved; `GET /imports/{import_id}` retains FHIR report contract |
| Graph | `GET /patients/{id}/graph?limit=100` (max 200); fixed patient-scoped Neo4j query, typed projection metadata, honest 503 on outage |
| Retrieval/evidence | `POST /patients/{id}/retrieval`; existing bounded ranked/date-filtered request; `GET /patients/{id}/evidence/{evidence_id}` resolves canonical source evidence |
| Runs | `GET/POST /patients/{id}/runs`; list uses status, limit (max 100), offset; existing `/workflows` paths remain aliases |
| Run controls | `/runs/{run_id}/start`, `/status`, `/result`, `/cancel`, `/artifacts`, `/trace` |
| Agents | `/patients/{id}/runs/agents` advertises exactly three capabilities; `/agents/status` performs real A2A Card discovery, reports local roles as registered and MCP as requiring a scoped invocation |
| Reviews | `GET /patients/{id}/reviews` (bounded pending views), `/runs/pending-reviews`, `POST /runs/{run_id}/review`, `/review-history`, `/audit` |
| Operations | Protected `GET /operations/health` reuses real SQLite/Neo4j readiness; public `/health/live`, `/health/ready` remain content-free infrastructure probes; model/index status routes require login |
| Account audit | Admin `GET /admin/audit?limit=50&offset=0`; chronological, bounded immutable access metadata |

Approval is still research-packet acceptance only; it never medically validates
a diagnosis or modifies the patient record. Original outputs, verifier flags and
review history retain the established contracts in CLINICAL_WORKFLOW.md.

## Limits, errors, audit and compatibility

`MAGE_MED_API_MAX_BODY_BYTES` defaults to 12 MiB and bounds the streamed request
body before multipart/JSON parsing; login is additionally capped at 4 KiB. Existing
FHIR/text/per-note limits remain stricter at their respective services. Request
IDs propagate on errors and success through `X-Request-ID` and error envelopes.
401/403/409/413/422 errors use `{error:{code,message,request_id}}`; unavailable
retrieval retains its typed degraded result. Synthesis failures now include the
request ID in the common envelope; attempt/latency details are no longer separate
error fields (successful synthesis metrics remain available).

Migration `0008_local_auth` creates accounts, token hashes and immutable access
audit. Login outcome/token issuance and permission updates are audited in their
own transactions. API authorization records access granted/denied, not a claim
that clinical work succeeded. Events contain timestamps, request IDs and hashes
of actors/patient scope, never passwords, bearer values, clinical content or
review comments. Workflow/review audit remains separate and immutable. HTTP
client/driver/SDK payload diagnostics are suppressed in normal application logs.

The synthetic demo runner now provisions an ephemeral granted Clinician account
and logs in through the real API. It still downloads no weights at runtime and
has no authentication bypass. Existing domain tests explicitly isolate account
auth with a test-only fixture; `test_auth_api.py` uses actual passwords, sessions,
SQLite, service guards and genuine MCP HTTP with no auth override. Unit doubles
and disabled external-service gates are reported separately in PROGRESS.md.

Implementation references: [Python scrypt](https://docs.python.org/3.11/library/hashlib.html#hashlib.scrypt)
and [FastAPI security](https://fastapi.tiangolo.com/advanced/security/http-basic-auth/).
