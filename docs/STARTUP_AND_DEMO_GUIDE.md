# MAGE-Med: from a fresh clone to a complete feature demonstration

Last checked against this checkout: 2026-12-09.

This guide starts with an empty working directory. It installs the locked
application, prepares the **committed fictional patient and public reference
corpus**, launches the services, and walks through the UI, API and administration
features. You do not need another developer's `var/`, database, accounts, raw
Synthea files or model cache. Optional expanded-data acquisition is included
later; it is not a startup dependency.

MAGE-Med is a local, clinician-supervised research PoC. Exactly two patient
modalities are supported: structured clinical records and clinical text. FHIR R4
is their exchange format; external literature/terminology is a separate reference
corpus. Generated material remains pending review. The application does not
prescribe, order treatment or establish a final diagnosis.

**Read steps in order.** Steps 1–16 are the main presentation. Steps 17–24 finish
the API/administration/data/evaluation feature tour. Step 25 stops the services;
step 26 explains subsequent startups. Optional sections are explicitly marked.
Do not start additional workflows until the current one reaches a terminal or
review state. A failed gate is an observed failure, never a successful demo.

<details>
<summary>Chronological contents</summary>

- [1. Install the host tools](#1-install-the-host-tools)
- [2. Clone the revision containing this guide](#2-clone-the-revision-containing-this-guide)
- [3. Install the locked Python and frontend environments](#3-install-the-locked-python-and-frontend-environments)
- [4. Create a dedicated, persistent demo configuration](#4-create-a-dedicated-persistent-demo-configuration)
- [5. Start the dedicated Neo4j graph](#5-start-the-dedicated-neo4j-graph)
- [6. Start local Ollama in a second terminal](#6-start-local-ollama-in-a-second-terminal)
- [7. Explicitly acquire the two pretrained models](#7-explicitly-acquire-the-two-pretrained-models)
- [8. Migrate, import both patient modalities, and build projections](#8-migrate-import-both-patient-modalities-and-build-projections)
- [9. Prepare the committed external reference corpus](#9-prepare-the-committed-external-reference-corpus)
- [10. Provision four local demonstration accounts](#10-provision-four-local-demonstration-accounts)
- [11. Launch FastAPI/MCP, independent A2A and the UI](#11-launch-fastapimcp-independent-a2a-and-the-ui)
- [12. Sign in and inspect Overview](#12-sign-in-and-inspect-overview)
- [13. Explore the complete source record](#13-explore-the-complete-source-record)
- [14. Inspect the multi-tier graph before generation](#14-inspect-the-multi-tier-graph-before-generation)
- [15. Run patient-only and reference-enhanced clinical workflows](#15-run-patient-only-and-reference-enhanced-clinical-workflows)
- [16. Demonstrate review, revision, rejection, cancellation and lineage](#16-demonstrate-review-revision-rejection-cancellation-and-lineage)
- [17. Open a token-safe API console and the complete API catalog](#17-open-a-token-safe-api-console-and-the-complete-api-catalog)
- [18. Exercise all retrieval modes, temporal filtering and exact sources](#18-exercise-all-retrieval-modes-temporal-filtering-and-exact-sources)
- [19. Run deterministic verification and the standalone generation adapter](#19-run-deterministic-verification-and-the-standalone-generation-adapter)
- [20. Exercise bounded workflow controls, idempotency and MCP inspection](#20-exercise-bounded-workflow-controls-idempotency-and-mcp-inspection)
- [21. Demonstrate authentication, roles, grants, revocation and audit](#21-demonstrate-authentication-roles-grants-revocation-and-audit)
- [22. Finish the ingestion, indexing and reference administration tour](#22-finish-the-ingestion-indexing-and-reference-administration-tour)
- [23. Inspect actual MLflow execution/review records](#23-inspect-actual-mlflow-executionreview-records)
- [24. Demonstrate evaluation and automated checks without launching a full study](#24-demonstrate-evaluation-and-automated-checks-without-launching-a-full-study)
- [25. Stop the demonstration without deleting it](#25-stop-the-demonstration-without-deleting-it)
- [26. Start the same app again later](#26-start-the-same-app-again-later)

</details>

## 1. Install the host tools

Choose one environment and keep its Python, Node, repository and terminals
together. The primary commands below use **Bash on 64-bit Linux or Ubuntu in
WSL2**. Native Windows PowerShell alternatives are supplied where syntax differs.
Avoid mixing Windows Python with a WSL virtual environment.

| Tool    | Version / installation                                                                                                                                         | Purpose                                              |
| ------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------- |
| Git     | [Official Git installer](https://git-scm.com/downloads/)                                                                                                       | Clone the repository                                 |
| uv      | [Official installation](https://docs.astral.sh/uv/getting-started/installation/)                                                                               | Install Python and the locked workspace              |
| Python  | Use **3.11** for this walkthrough; project requires 3.11+                                                                                                      | Backend and local services                           |
| Node.js | Select **24.x LTS** from [official downloads](https://nodejs.org/en/download)                                                                                  | Match the repository's Node >=24 requirement         |
| npm     | Repository declares **11.16.0**; installation command below pins it                                                                                            | Locked frontend installation                         |
| Docker  | [Linux Engine](https://docs.docker.com/engine/install/ubuntu/) or [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/) | Run the one Neo4j dependency without installing Java |
| Ollama  | [Official local installation](https://docs.ollama.com/quickstart)                                                                                              | Run the local Qwen model                             |
| Browser | Current browser; Chrome required only for the optional automated browser check                                                                                 | Workbench                                            |

For uv, the official standalone installer commands are:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Reopen the terminal after installing tools. On Windows, start Docker Desktop
with Linux containers; for WSL2, enable Docker's integration for your distribution.
Docker must be running, not just installed. Installing Node/Docker/Ollama is an
OS-level prerequisite, not something the repository silently performs.

Have internet access for the initial packages, container and explicit weight
acquisition. CPU inference is supported; a GPU, hosted model key, FHIR server,
external MLflow server and model training are unnecessary. Allow several GB for
Python/Torch, Node packages, images and weights, plus sufficient free RAM for
Neo4j, embeddings and Qwen simultaneously. This is resource planning, not a
measured minimum-RAM or latency guarantee.

Verify in the terminal you will use:

```bash
git --version
uv --version
node --version
npm --version
docker version
ollama --version
```

Use `npm.cmd` instead of `npm` in PowerShell if script execution policy blocks
`npm.ps1`. If Docker reports permission denied, complete your platform's Docker
setup; do not launch the Python application as root to work around it.

## 2. Clone the revision containing this guide

```bash
git clone https://github.com/Silajeet0/MAGE-Med.git MAGE-Med-demo
cd MAGE-Med-demo
git status --short
git rev-parse HEAD
```

The repository's SSH alternative is
`git clone git@github.com:Silajeet0/MAGE-Med.git MAGE-Med-demo`. Private repository
access requires your authorized GitHub account/SSH key. Choose the branch or
revision containing this guide if it has not yet become the default branch.
Do not put an access token in a copied clone URL.

Record the commit for your demonstration. Keep existing checkouts/databases
separate. All subsequent commands run from **this repository root**, unless a
step explicitly opens another terminal.

## 3. Install the locked Python and frontend environments

```bash
uv python install 3.11
uv sync --python 3.11 --all-packages --frozen
npx --yes --package=npm@11.16.0 npm ci
```

`--frozen` uses `uv.lock`; `npm ci` uses `package-lock.json`. Do not regenerate
lockfiles or substitute packages when a download/wheel is unavailable: report
the install error and platform. `npx` here selects the repository's npm version;
it does not install a second application framework.

Activate the installed environment:

```bash
source .venv/bin/activate
python --version
python -m mage_med_backend.cli --help
python -m scripts.start_local --help
```

Native PowerShell equivalent:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
. ./.venv/Scripts/Activate.ps1
python --version
python -m mage_med_backend.cli --help
python -m scripts.start_local --help
```

These commands use the installed workspace packages. No `PYTHONPATH` editing is
needed. The older `scripts/activate.ps1` can discover an existing operator's
local tools, but a fresh clone must install its own tools first.

## 4. Create a dedicated, persistent demo configuration

The guide uses these loopback services:

| Service                                     | Address                                             |
| ------------------------------------------- | --------------------------------------------------- |
| Workbench                                   | `http://127.0.0.1:5173`                             |
| FastAPI / OpenAPI                           | `http://127.0.0.1:8000/docs`                        |
| Single MCP endpoint, mounted inside FastAPI | `http://127.0.0.1:8000/mcp`                         |
| Independent Medical Evidence A2A Agent Card | `http://127.0.0.1:9001/.well-known/agent-card.json` |
| Dedicated Neo4j Bolt / Browser              | `bolt://127.0.0.1:28687` / `http://127.0.0.1:28474` |
| Local Ollama                                | `http://127.0.0.1:11434`                            |
| MLflow                                      | Local files created below; no port 5000 dependency  |

Create the ignored `var` folder:

```bash
python -c "from pathlib import Path; Path('var').mkdir(exist_ok=True)"
```

Save the following complete Python block as **`var/configure_startup_demo.py`**
in your editor. It works on Linux and native Windows. It refuses an existing
`.env`; use a fresh clone rather than replacing an operator's configuration.
It generates the two private signing keys directly into the ignored `.env`
without printing them.

```python
import json
import secrets
from pathlib import Path
from uuid import uuid4

repo = Path.cwd().resolve()
if not (repo / "pyproject.toml").is_file():
    raise SystemExit("Run from the MAGE-Med repository root")
if (repo / ".env").exists():
    raise SystemExit("Existing .env preserved; use a separate fresh demo clone")
demo = repo / "var" / "startup-demo" / str(uuid4())
demo.mkdir(parents=True)
updates = {
    "MAGE_MED_DATABASE_URL": "sqlite:///" + (demo / "app.sqlite").as_posix(),
    "MAGE_MED_EMBEDDING_CACHE_ROOT": (repo / "var/embedding_models").as_posix(),
    "MAGE_MED_EMBEDDING_INDEX_ROOT": (demo / "indexes").as_posix(),
    "MAGE_MED_RUNTIME_MLFLOW_DATABASE": (demo / "mlflow.db").as_posix(),
    "MAGE_MED_RUNTIME_MLFLOW_ARTIFACTS": (demo / "mlflow-artifacts").as_posix(),
    "MAGE_MED_NEO4J_URI": "bolt://127.0.0.1:28687",
    "MAGE_MED_NEO4J_USERNAME": "neo4j",
    "MAGE_MED_NEO4J_PASSWORD": "mage-med-local",
    "MAGE_MED_CORS_ORIGINS": json.dumps(["http://127.0.0.1:5173"]),
    "MAGE_MED_REFERENCE_ALLOWED_CORPORA": json.dumps(["medlineplus-diabetes@1.0.0"]),
    "MAGE_MED_MCP_SIGNING_KEY": secrets.token_urlsafe(48),
    "MAGE_MED_A2A_SIGNING_KEY": secrets.token_urlsafe(48),
    "MAGE_MED_MCP_TIMEOUT_SECONDS": "120",
    "MAGE_MED_A2A_TIMEOUT_SECONDS": "180",
    "MAGE_MED_HARNESS_TIMEOUT_SECONDS": "180",
    "MAGE_MED_HARNESS_STEP_TIMEOUT_SECONDS": "60",
}
lines = []
for line in (repo / ".env.example").read_text(encoding="utf-8").splitlines():
    key = line.split("=", 1)[0]
    if key in updates:
        line = key + "=" + updates.pop(key)
    lines.append(line)
lines.extend(key + "=" + value for key, value in updates.items())
with (repo / ".env").open("x", encoding="utf-8") as stream:
    stream.write("\n".join(lines) + "\n")
print("Demo root:", demo)
print("Configuration: .env (private keys omitted from output)")
```

Run it once:

```bash
python var/configure_startup_demo.py
git check-ignore .env var/configure_startup_demo.py
```

Both paths should be ignored. The printed demo root contains the SQLite store,
indexes and runtime tracking, separate from historical evaluations/operator data.
Keep `.env` private. Password `mage-med-local` is the repository's local-only
Neo4j demo example; the application user passwords below are chosen separately.
Pydantic loads `.env` automatically; **do not `source .env` as a shell script**
(it contains JSON values). Explicit environment variables override this file;
unset conflicting `MAGE_MED_*` variables inherited from another session.

## 5. Start the dedicated Neo4j graph

Run once; the command works as one line in Bash and PowerShell:

```bash
docker run --detach --name mage-med-startup-demo --env NEO4J_AUTH=neo4j/mage-med-local --env NEO4J_server_memory_heap_initial__size=128m --env NEO4J_server_memory_heap_max__size=512m --env NEO4J_server_memory_pagecache_size=128m --publish 127.0.0.1:28687:7687 --publish 127.0.0.1:28474:7474 neo4j:2026.10.1-community
```

The pinned image matches the repository. Its data remain in the container's
storage when stopped; the guide does not use `--rm`. Do not run deletion/reset
commands against another database. If the name is already yours from an earlier
execution, use step 26 instead of recreating it.

Wait for readiness:

```bash
docker logs mage-med-startup-demo
docker exec mage-med-startup-demo cypher-shell -u neo4j -p mage-med-local "RETURN 1 AS ready"
```

Retry the readiness **check**, not container creation, while initialization is
still in progress. Continue only when it returns `ready = 1`. Neo4j's
[Docker configuration](https://neo4j.com/docs/operations-manual/current/docker/configuration/)
and [environment-variable mapping](https://neo4j.com/docs/operations-manual/current/docker/ref-settings/)
document these settings. The same application can use native Neo4j, but the
container route avoids a separate Java setup for the main walkthrough.

## 6. Start local Ollama in a second terminal

Call the current setup terminal **A**. Open **terminal B** for Ollama. If a local
Ollama application/service already owns 11434, configure that instance for
local-only operation and reuse it; do not start a competing daemon.

For a manually owned server on Linux/WSL:

```bash
OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 ollama serve
```

Native PowerShell:

```powershell
$env:OLLAMA_NO_CLOUD='1'
$env:OLLAMA_HOST='127.0.0.1:11434'
ollama serve
```

Leave B running. The variable must apply to the **Ollama server process**, not
just FastAPI. For an existing desktop/service installation, use its configuration
and restart it as described in the [official local-only FAQ](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features).
Changing an environment variable in A cannot reconfigure an already running
server. No Ollama cloud account/API key is needed for this local model.

## 7. Explicitly acquire the two pretrained models

Back in activated terminal A, from the repository root:

```bash
python -m mage_med_backend.cli cache-embedding-model
ollama pull qwen2.5:0.5b
ollama list
```

These are the intentional network/download steps. Application inference and tests
do not silently download weights. MiniLM is pinned to revision
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`,384 normalized dimensions, CPU,
Apache-2.0. Qwen is the configured local `qwen2.5:0.5b` model; record the actual
installed digest rather than assuming a historical tag resolves identically.
The optional `MAGE_MED_LLM_MODEL_DIGEST` setting pins that full digest.

Check the actual local server/model list without invoking generation:

```bash
python -c "from httpx2 import Client; c=Client(trust_env=False,timeout=10); print(c.get('http://127.0.0.1:11434/api/version').json()); print([(m['name'],m['digest']) for m in c.get('http://127.0.0.1:11434/api/tags').json()['models']]); c.close()"
```

A successful download is not a completed clinical workflow. If weights are
unavailable, stop the generation portion here and report the missing prerequisite.

## 8. Migrate, import both patient modalities, and build projections

Still in terminal A:

```bash
python -m alembic -c apps/backend/alembic.ini upgrade head
python -c "from mage_med_backend.demo import prepare,load_case; from mage_med_backend.config import Settings; import json; print(json.dumps(prepare(Settings(),load_case()),indent=2))"
```

`prepare` validates the fixture manifest/hashes, applies migrations, uses the real
FHIR/text parsers, imports each twice to check idempotency, builds real patient
note embeddings/FAISS and projects canonical records into Neo4j. Its report must
show `idempotent_import_replay: true`, a real index manifest and graph report.
A failure is a preparation blocker. **Run the preparer only on a fresh demo
store**: its first-import assertion deliberately fails on a previously populated
store. Step26 never repeats it.

The committed patient is **SYNTHETIC Ada Testpatient**, internal ID
`ab4420ba-b859-5f05-8f5e-3607684b9e9d`. The fixture encounter is
`6ba4bb69-313d-5b88-9bff-85e840b9cb1f`. Its manifest fixes the snapshot time to
`2026-11-27T00:00:00Z`.

What was actually imported from the fixture:

- Structured Patient, Encounter, Condition, Observation, MedicationRequest and
  AllergyIntolerance; original codes, timestamps, units and provenance retained.
- A fictional type 2 diabetes condition, medication record and penicillin allergy
  record. These are fixture inputs, not medical advice or new orders.
- HbA1c observations **7.2% and 6.1% at the same 2026-01-15T08:45:00Z event time**,
  deliberately conflicting for software verification.
- Embedded `DocumentReference` text and additional consultation/history/progress
  notes from `notes.json`, including uncertain/negative/conflicting narrative.

View data integrity independently:

```bash
python -m mage_med_backend.cli data-quality-report
```

Do not “correct” the intentional conflicts to make a demo look cleaner.
SQLite is canonical; Neo4j/FAISS are rebuildable projections. No FHIR server is
required. Allergies remain visible in SQLite/structured evidence; an allergy
node projection is not implemented in the current graph schema.

## 9. Prepare the committed external reference corpus

```bash
python -m mage_med_backend.cli import-reference-corpus data/reference/medlineplus-diabetes/1.0.0/manifest.json
python -m mage_med_backend.cli index-reference-corpus medlineplus-diabetes 1.0.0
python -m mage_med_backend.cli reference-graph-sync medlineplus-diabetes 1.0.0 --patient-id ab4420ba-b859-5f05-8f5e-3607684b9e9d
python -m mage_med_backend.cli reference-paths medlineplus-diabetes 1.0.0 --patient-id ab4420ba-b859-5f05-8f5e-3607684b9e9d --limit 5
```

The checked-in corpus contains **five attributed NLM medical-test documents**,
not a fabricated guideline set. Package validation checks licenses, checksums,
versions and exact spans. The separate reference index and patient-to-reference
paths carry their own provenance. An idempotent import/index can report reuse;
reuse does not claim new inference. A path/association does not prove causation,
clinical applicability or a finding in the patient.

This committed corpus makes the main tour independent of raw XML downloads.
Broader MedlinePlus **health-topic XML and MeSH descriptor XML** ingestion is a
separate implemented administration path demonstrated in step 22; those raw files
are not bundled with a clone.

## 10. Provision four local demonstration accounts

Run each once. Every command prompts twice for a private password of at least
12 characters. Keep your choices for the UI/API tour; there are **no default
application credentials**.

```bash
python -m mage_med_backend.cli create-user --username demo-admin --role Admin
python -m mage_med_backend.cli create-user --username demo-clinician --role Clinician --patient-id ab4420ba-b859-5f05-8f5e-3607684b9e9d
python -m mage_med_backend.cli create-user --username demo-researcher --role Researcher --patient-id ab4420ba-b859-5f05-8f5e-3607684b9e9d
python -m mage_med_backend.cli create-user --username demo-restricted --role Clinician
```

Admin administers imports/accounts/audit. Clinician reads the granted chart,
runs workflows and reviews research packets. Researcher reads/runs only granted
synthetic data and cannot submit review decisions. The restricted account has
no patient grants and demonstrates server-side denial. Save the printed
`user_id` values for optional permission administration; never save passwords in
Git or paste bearer tokens into screenshots.

## 11. Launch FastAPI/MCP, independent A2A and the UI

In terminal A:

```bash
python -m scripts.start_local
```

Leave this running. It creates a fresh `var/local-sessions/<UUID>` directory with
`startup.json`, `backend.log`, `evidence.log` and `frontend.log`. It starts only
its own processes, refuses occupied ports and stops only its children on Ctrl+C.
It does not migrate/import again, start Ollama/Neo4j, pull models or create a
second MCP server. Matching MCP/A2A signing keys come from the private `.env`.

Expect the startup receipt to report actual storage connectivity and URLs.
It explicitly does **not** assert a completed workflow. On startup error, inspect
the named log before continuing. Do not kill an unrelated service to free a port.
`--api-port`, `--a2a-port` and `--ui-port` exist for a deliberate separate setup;
this guide keeps defaults so all URLs/examples stay consistent.

## 12. Sign in and inspect Overview

Open **http://127.0.0.1:5173** and sign in as `demo-clinician` with your password.
The four navigation items are **Overview**, **Patient Explorer**, **Clinical
Assistant**, and **Knowledge & Operations**.

On Overview:

1. Confirm SQLite and Neo4j under **Operational store & graph**.
2. Inspect **Agent & tool connections**. A2A status discovers an actual Agent
   Card; MCP says scoped execution is required. These indicators do not prove
   that a task/tool was executed.
3. Inspect **Local generation** for the actual configured model/availability.
4. Choose the synthetic patient in **Patient**. Search matches name/ID on the
   current page; patient pagination is separately bounded.
5. Inspect patient ID, encounter/note counts and **Recent runs** (initially empty).
6. Note that **Dataset & imports** is restricted for Clinician. Later sign in as
   Admin to see actual import IDs, formats, synthetic flags, versions and outcomes.

The UI calls real authenticated APIs. Patient filtering in the browser is not
the authorization boundary; account grants are enforced on the backend too.

## 13. Explore the complete source record

Open **Patient Explorer**, retaining the same patient.

1. In **Longitudinal record**, choose `observation` under **Record type**; find
   the two HbA1c values and original percent units. Set **From** and **To** to
   `2026-01-15` to isolate their event date, then clear filters.
2. Inspect `condition`, `medication_request`, `allergy`, `encounter` and
   `clinical_note` in turn; distinguish recorded orders in input data from a
   capability to create new orders (the latter does not exist).
3. Copy the encounter UUID into **Encounter ID** to filter linked records and
   notes together. Clear it afterward. Use record/note pagination when enabled.
4. Expand **Exact normalized fields** on an item. Compare clinical/event time,
   import time, code system, supplied value, missingness and assertion state.
5. Click **Inspect source**. Read the source locator, SHA-256 and **Resource
   mapping and provenance**; FHIR resources remain traceable to their source.
6. Under **Clinical text**, open consultation, contradictory progress and history
   notes. Their source text, negation and uncertainty must stay visible.
7. Click **Inspect note provenance**. The API extension in step 18 shows aligned
   chunk IDs/cleaned/original offsets as well.

The deliberately inconsistent notes/values are a feature of this fictional
case. Missing values are not negative evidence. Source text is rendered inertly.

## 14. Inspect the multi-tier graph before generation

Open **Knowledge & Operations**.

1. In **Interactive knowledge graph**, pan/zoom; try **Zoom graph in**,
   **Zoom graph out**, **Fit graph** and the layout/reset controls.
2. Use **Find node** to locate an observation or HbA1c concept. Select a real node
   with the pointer or **Select graph node**, then inspect its kind, scope,
   provenance and source navigation. Select an actual relationship separately.
3. Click **Expand selected neighborhood (2 hops, max 200)**. Expansion remains
   bounded and patient scoped; it does not fetch an entire hospital graph.
4. Try **Encounter**, dates, **Tier** and **Relationship**, then **Reset graph view**.
5. Use **Highlight real graph path** if paths are returned. Examine the existing
   patient→concept→reference chain and exact source basis, not an invented link.
6. Inspect the legend. The hypothesis/inference tier is currently unpopulated;
   an empty tier must remain empty. Some selectable relationship types can also
   have zero populated edges. Associations remain unverified/noncausal.

The graph shows bounded data, not every stored node at once. A citation's saved
retrieval overlay becomes available after a successful workflow; return here
from its evidence card rather than assuming every visual edge was retrieved.

## 15. Run patient-only and reference-enhanced clinical workflows

Open **Clinical Assistant**. Keep the corpus checkbox **off** for the first run.
Enter this committed-case question:

> Summarize 4548-4 HbA1c and penicillin history from the supplied records.

Click **Start clinical workflow** once. Follow persisted state/budgets under
**Run status**, and use **Inspect agent and protocol trace** while it runs.
The expected path, when its real dependencies and gates succeed, is:

```text
PENDING → RUNNING / VERIFYING → AWAITING_REVIEW
```

The harness routes Clinical Context, independent Medical Evidence over A2A, and
Verification, performs genuine scoped MCP reads, local retrieval/inference and
independent deterministic gates. These are three roles; composition is a
harness operation, not a fourth agent. CPU work may take minutes.

At **AWAITING_REVIEW**:

1. Inspect **Recorded patient facts**, **Evidence-linked review draft**, uncertainty and **UNCONFIRMED
   HYPOTHESIS** labels where present. Exact wording/counts are model-dependent;
   never invent an answer if the model fails.
2. Expand **Original generated artifact and model receipt** for actual identity,
   parameters, prompt/schema versions, usage and latency.
3. Read **Verification & gaps**, reference integrity, factual entailment,
   missing information, independent warnings and unsupported/human-review claims.
   Citation integrity is distinct from medical factual validity.
4. In the patient evidence inspector, expand exact source spans/facts,
   contributions/scores, temporal scope, source navigation and graph links.

Leave this first packet pending until step 16. To demonstrate the other mode,
open a new Clinical Assistant page without its `?run=` parameter, enable
**Include NLM reference evidence (medlineplus-diabetes 1.0.0, hybrid)**, and ask:

> Summarize HbA1c with reference context.

Start once, inspect the same gates, then inspect the separate public reference
cards: title, source/publisher/URL, corpus/document/chunk versions, exact excerpt,
license, checksum, contributions, paths and applicability limitations. Follow a
reference citation back to Knowledge & Operations. Patient and external-reference
statements must remain distinguishable. The UI checkbox currently selects this
**fixed corpus**, not arbitrary imported MeSH/health-topic corpora; step 22 uses
API configuration for those.

**If either run fails:** preserve its error/state and trace. Do not approve a
missing packet or promise that every patient/question will work. Historically
the canonical case reached review; the later expanded-chart evaluation recorded
`empty_patient_graph` and `no_reference_concepts`. Those are unresolved scoped
workflow limitations, even when direct retrieval works. This guide is not a
fresh successful inference claim.

## 16. Demonstrate review, revision, rejection, cancellation and lineage

Review actions require an actual pending backend packet and Clinician/Admin.
Use the named synthetic runs, one decision per pending packet:

1. On the first patient-only run, type a nonblank **Review comment**, for example
   “Synthetic software demonstration: retain source conflicts; request clearer
   missing-information wording.” Click **Request revision**. Its review status
   becomes `revision_requested`; the original workflow is FAILED with
   `review_revision_requested`, not silently rewritten.
2. Edit the question to request source-linked missingness and click **Start
   revised run** on that same page. This creates a distinct run linked by
   `revision_of`, retaining original artifacts/history. If it reaches review,
   inspect it, enter your actual research-review comment and click **Approve
   research packet**. Expected state: COMPLETED for packet acceptance only.
3. On the separate reference run, if pending, enter a reason and click **Reject
   packet**. Expected state: FAILED / `review_rejected`, with immutable history.
   Neither acceptance nor rejection mutates clinical source facts or confirms a
   diagnosis. Do not describe a demonstration decision as clinical approval.
4. Expand **Immutable review history** and verify actor/time/comment/artifact
   digest. Refresh/reopen **Recent runs** to show server persistence.
5. For cancellation, start one additional run and click **Cancel run**
   while that control is visible.
   If it finishes before cancellation, retain its actual terminal state instead
   of claiming cancellation occurred. Step20 shows deterministic cancellation
   of a PENDING run without invoking a model.
6. Open a selected run in **Knowledge & Operations**. Inspect **Agents, MCP & A2A trace**, **Execution lineage & tracking**, stage/span timing, request/workflow/
   trace IDs, MCP call IDs, A2A task/status/artifact events, inference/verifier
   IDs, and the separate delayed review event/run where one actually occurred.
7. Read **Workflow measurements**: outcomes, tool/agent counts, latency samples,
   missingness and tracking state. Operational p95 requires five samples and
   remains descriptive; evaluation studies use their own stated denominators.

Tracking can be pending/degraded independently of workflow computation. These
are observed spans/metrics, not hidden model reasoning. No successful generation
is claimed for FAILED/CANCELLED runs. The following steps expose capabilities
that do not have dedicated UI controls.

## 17. Open a token-safe API console and the complete API catalog

Leave A/B running. Open **terminal C**, enter this repository and activate its
`.venv` as in step 3. Start `python` and keep this console open through step 21.
Paste this setup block (no password/token is printed or written to disk):

```python
import getpass
import json
import time
from pathlib import Path
from uuid import uuid4
from httpx2 import Client

PATIENT = "ab4420ba-b859-5f05-8f5e-3607684b9e9d"
AS_OF = "2026-11-27T00:00:00Z"
P = "/api/v1/patients/" + PATIENT
api = Client(base_url="http://127.0.0.1:8000", trust_env=False, timeout=190)

def login(username):
    api.headers.pop("Authorization", None)
    response = api.post("/api/v1/auth/login", json={
        "username": username, "password": getpass.getpass("Password: ")})
    response.raise_for_status()
    api.headers["Authorization"] = "Bearer " + response.json()["access_token"]
    return api.get("/api/v1/auth/me").json()

def call(method, path, **kwargs):
    response = api.request(method, path,
        headers={"X-Patient-Scope": PATIENT}, **kwargs)
    if not response.is_success:
        print("HTTP", response.status_code, response.json())
    response.raise_for_status()
    return response.json()

print(login("demo-clinician"))
```

A pasted `def` in an interactive console needs a blank line after its body.
Alternatively save these snippets as a local `var` script and run it in the
activated environment. The output of `/auth/me` is account metadata, not its
bearer token. Use a separate authenticated browser session for UI examples.

The authoritative, current interactive API catalog is
**http://127.0.0.1:8000/docs**; JSON schemas are at `/openapi.json`. If using
Swagger's **Authorize**, provide your own login-issued bearer, keep it out of
screenshots, and do not confuse public OpenAPI with permission to read patients.
The Python console is sufficient; you need no extra HTTP client installation.

Inspect basic services/read models:

```python
print(api.get("/api/v1/health/live").json())
print(api.get("/api/v1/health/ready").json())
print(call("GET", "/api/v1/agents/status"))
print(call("GET", "/api/v1/llm/status"))
print(call("GET", "/api/v1/embeddings/status"))
print(call("GET", "/api/v1/patients?page=1&page_size=25"))
print(call("GET", P + "/clinical-context"))
print(call("GET", P + "/observations?code=4548-4&page_size=25"))
```

The public `/health/ready` checks SQLite/Neo4j only, not complete LLM/FAISS/MCP/
A2A readiness. A raw `GET /mcp` is not proof of a real MCP invocation.

## 18. Exercise all retrieval modes, temporal filtering and exact sources

In the same Python console:

```python
base_query = {
    "query": "4548-4 HbA1c penicillin",
    "date_to": AS_OF,
    "limits": {"top_k": 4, "structured": 8, "keyword": 8,
               "vector": 8, "graph": 32, "graph_seeds": 8},
}
retrieved = {}
for mode in ("vector_only", "graph_only", "hybrid"):
    result = call("POST", P + "/retrieval", json={**base_query, "mode": mode})
    retrieved[mode] = result
    print(mode, result["status"], "ms=", result["elapsed_ms"])
    print("channels:", result["methods"])
    print("sources:", [(r["evidence_id"], r["modality"], r["contributions"])
                       for r in result["results"]])
```

Production patient vectors search note chunks; structured evidence is retained
by structured/keyword/graph channels in hybrid. The evaluation-only all-source
vector baseline is different. Scores/ranks are retrieval signals, not clinical
probabilities. Empty/degraded channels remain explicit and results may differ.

Try a clinical-time window and an encounter filter:

```python
temporal = call("POST", P + "/retrieval", json={
    **base_query, "mode": "hybrid", "date_from": "2026-01-15",
    "date_to": "2026-01-15", "include_unknown_time": False,
    "encounter_id": "6ba4bb69-313d-5b88-9bff-85e840b9cb1f"})
print(temporal["results"])
```

This filters clinical times, not a claim about when a hospital knew a result.
To inspect a returned canonical item and its exact source, use an actual result:

```python
if not retrieved["hybrid"]["results"]:
    raise RuntimeError("No hybrid evidence; inspect channels before continuing")
e = retrieved["hybrid"]["results"][0]
print(call("GET", P + "/evidence/" + e["evidence_id"]))
print(call("GET", e["source"]["provenance_href"]))
print(call("GET", e["source"]["content_href"]))
```

Note/chunk reads also expose original and cleaned text, Unicode character spans,
chunker version and checksums. To retrieve the raw permitted source artifact,
use `GET /api/v1/sources/{source_artifact_id}?patient_id=<PATIENT>&include_content=true`;
unsafe/multi-patient raw sources can be denied even when a scoped summary exists.
Do not guess IDs or read arbitrary filesystem paths through an API.

Run separately scoped public-reference retrieval in each mode:

```python
for mode in ("vector_only", "graph_only", "hybrid"):
    reference = call("POST", "/api/v1/reference-evidence/search", json={
        "corpus_id": "medlineplus-diabetes", "corpus_version": "1.0.0",
        "query": "Hemoglobin A1c", "mode": mode, "top_k": 4,
        "channel_limit": 12, "graph_limit": 100})
    print(mode, reference["status"], reference["elapsed_ms"])
    print([(r["title"], r["evidence_id"], r["license"], r["contributions"])
           for r in reference["results"]])
```

Reference results have corpus scope, exact excerpts/offsets and source metadata;
they do not have a patient modality. A statement in a reference does not establish
that statement about Ada. This read/search endpoint does not itself exercise A2A.

## 19. Run deterministic verification and the standalone generation adapter

Use the actual retrieved source, not invented evidence IDs. This demonstrates
a valid source correspondence request and an explicitly corrupted **test claim**;
neither modifies the source chart.

```python
from mage_med_contracts.retrieval import RetrievedEvidence
from mage_med_contracts.verification import (
    EvidenceReference, VerificationClaim, VerificationOptions, VerificationRequest)

source = RetrievedEvidence.model_validate(e)
if source.content is not None:
    claim = VerificationClaim(claim_id="guide-source", kind="source_quote",
        text=source.content, citations=[source.evidence_id])
    corrupt = claim.model_copy(update={
        "text": "DELIBERATE SYNTHETIC TEST CORRUPTION absent from this source"})
else:
    claim = VerificationClaim(claim_id="guide-source", kind="structured_fact",
        text="Synthetic source correspondence demonstration",
        structured_fact=source.structured_fact, citations=[source.evidence_id])
    corrupt = claim.model_copy(update={
        "structured_fact": {"guide_deliberate_wrong_field": "TEST_CORRUPTION"}})
request = VerificationRequest(
    options=VerificationOptions(as_of=AS_OF, max_observation_age_days=None),
    evidence=[EvidenceReference.from_evidence(source)], claims=[claim])
valid_report = call("POST", P + "/verification", json=request.model_dump(mode="json"))
bad_request = request.model_copy(update={"claims": [corrupt]})
bad_report = call("POST", P + "/verification", json=bad_request.model_dump(mode="json"))
print("source correspondence:", valid_report["outcome"], valid_report["claims"])
print("deliberate corruption:", bad_report["outcome"], bad_report["claims"])
```

Inspect actual issue codes, reference integrity, temporal/contradiction findings
and indeterminate claims. Even a matching claim remains `requires_human_review`;
verification is not a semantic/clinical truth certificate. Here observation-age
checking is disabled explicitly to isolate correspondence; production workflow
gates were not disabled. Full valid/malformed/version contracts are in OpenAPI.

The separate local generation endpoint can also be demonstrated **once**, if you
want its direct adapter response rather than another three-agent workflow:

```python
standalone = call("POST", P + "/synthesis", json={
    "retrieval": {**base_query, "mode": "hybrid"}})
print(standalone)
```

This performs real retrieval/local generation and returns a typed receipt or
actual schema/citation/dependency failure. It is not the same as a persisted
three-agent review workflow; use the Clinical Assistant/runs API for review,
audit and execution lineage. Do not treat this response as an automatically
approved or clinician-reviewed answer.

## 20. Exercise bounded workflow controls, idempotency and MCP inspection

The main UI uses the two clinical workflows. All currently accepted workflow
names are:

| Name                              | Scope                                                    |
| --------------------------------- | -------------------------------------------------------- |
| `source_review`                   | Deterministic local source/verification workflow         |
| `mcp_source_review`               | Bounded source reads over the genuine MCP connection     |
| `clinical_context`                | Clinical Context role only                               |
| `medical_evidence`                | Independent Medical Evidence role over A2A               |
| `verification`                    | Verification role with approved deterministic capability |
| `three_agent_review`              | Three bounded roles without local LLM synthesis          |
| `clinical_intelligence`           | Patient-only three-agent synthesis/review packet         |
| `clinical_intelligence_reference` | Separately authorized public-reference extension         |

These are fixed harness definitions, not an API for spawning arbitrary agents.
For nonclinical/role-only workflows, use `agent_input` for query/focus/references/
claims as specified in OpenAPI. Clinical workflows require `clinician_question`;
the server derives their matching agent input and rejects an inconsistent
caller-supplied alternative.

A deterministic pending cancellation/idempotency example (no LLM call):

```python
pending_body = {"workflow_name": "source_review", "idempotency_key": str(uuid4()),
                "as_of": AS_OF}
pending = call("POST", P + "/runs", json=pending_body)
again = call("POST", P + "/runs", json=pending_body)
assert pending["context"]["workflow_id"] == again["context"]["workflow_id"]
cancel_id = pending["context"]["workflow_id"]
print(call("POST", P + "/runs/" + cancel_id + "/cancel"))
print(call("GET", P + "/runs/" + cancel_id + "/status"))
```

Expected status is CANCELLED. Reusing the same idempotency key with different
input is an idempotency conflict, not a new execution. `/start` returns202 and
runs asynchronously; `/execute` is the bounded synchronous alternative. Inspect
`/status`, `/result`, `/artifacts`, `/trace`, `/audit`, `/review-history` and
`/lineage`; `/result` returns409 while execution is unfinished.

To exercise another named non-LLM workflow once:

```python
body = {"workflow_name": "three_agent_review", "idempotency_key": str(uuid4()),
        "as_of": AS_OF, "agent_input": {"query": "4548-4 HbA1c penicillin"}}
created = call("POST", P + "/runs", json=body)
run_id = created["context"]["workflow_id"]
call("POST", P + "/runs/" + run_id + "/start")
deadline = time.monotonic() + 240
while time.monotonic() < deadline:
    view = call("GET", P + "/runs/" + run_id)
    if view["state"]["status"] not in {"PENDING", "RUNNING", "VERIFYING"}:
        break
    time.sleep(1)
else:
    call("POST", P + "/runs/" + run_id + "/cancel")
    raise TimeoutError("Guide polling deadline; cancellation requested")
print(view["state"])
print(call("GET", P + "/runs/" + run_id + "/trace"))
```

Do not invent a clinical synthesis for a role-only/source workflow or expect the
UI's clinical-generation packet renderer to show one. The API exposes the actual
state, artifacts and verification/review contract. FAILED is a real outcome.
A process restart does not promise transparent resumption of an in-flight task;
inspect persisted state before sending a fresh bounded request. There is no
unrestricted “retry until pass” control.

For all-five-tool MCP discovery and a genuine bounded read workflow, leave this
Python console using `exit()`, then run in activated terminal C:

```bash
python -m mage_med_backend.cli mcp-inspect --patient-id ab4420ba-b859-5f05-8f5e-3607684b9e9d --as-of 2026-11-27T00:00:00Z --output var/startup-mcp-inspection.json
```

Choose a new output filename if preserving a previous inspection. It uses the
private signing key/endpoints from `.env`, actual protocol discovery/invocation,
trace IDs and real server checks. It reports failure if it cannot reach review;
a list of advertised tool schemas alone is not invocation proof. The five tools
are the server's narrow source-summary, observation, note, graph-context and
evidence-search reads; reference search is a scoped branch of the existing
search tool. There is no SQL/shell/file-write or clinical-action tool.

## 21. Demonstrate authentication, roles, grants, revocation and audit

Reopen the step 17 Python console/setup if you exited it. Use the four accounts
created in step 10. The following tests actual backend access policy:

```python
restricted = login("demo-restricted")
restricted_auth = api.headers["Authorization"]  # Private, memory only; do not print.
print(call("GET", "/api/v1/patients"))          # No patient grants: empty list.
denied = api.get(P + "/timeline", headers={"X-Patient-Scope": PATIENT})
print("Restricted chart read:", denied.status_code)  # Expected403.

print(login("demo-researcher"))
print(call("GET", P))                         # Granted synthetic chart permitted.
admin_denied = api.get("/api/v1/imports?limit=1")
print("Researcher import administration:", admin_denied.status_code)  #403.

print(login("demo-admin"))
print(call("GET", "/api/v1/imports?limit=10&offset=0"))
print(call("GET", "/api/v1/data-quality"))
print(call("GET", "/api/v1/admin/audit?limit=10&offset=0"))
```

Researcher cannot review: the UI has no decision controls for that role; a real
pending packet's review request is also denied server-side. Do not manufacture a
review ID or call an approval “successful” when no pending packet exists.

As Admin, temporarily grant/revoke access for **only the demo-restricted
account** you just created (the API accepts its actual `user_id`):

```python
permission_path = "/api/v1/admin/users/" + restricted["user_id"] + "/permissions"
call("POST", permission_path, json={
    "role": "Clinician", "patient_ids": [PATIENT], "disabled": False})
granted = api.get(P + "/timeline", headers={
    "Authorization": restricted_auth, "X-Patient-Scope": PATIENT})
print("Previously issued restricted session after grant:", granted.status_code)  #200.
call("POST", permission_path, json={
    "role": "Clinician", "patient_ids": [PATIENT], "disabled": True})
revoked = api.get(P + "/timeline", headers={
    "Authorization": restricted_auth, "X-Patient-Scope": PATIENT})
print("Disabled account:", revoked.status_code)  # Access denied, not a successful read.
call("POST", permission_path, json={
    "role": "Clinician", "patient_ids": [], "disabled": False})
print(call("GET", "/api/v1/admin/audit?limit=20&offset=0"))
```

Observe current grants/disabled state affecting an already issued session.
Role changes, logins and denied access enter immutable, privacy-safe access
audit. Workflow review history is a distinct audit trail.

Check logout revocation and close this console before administration CLI work:

```python
old_auth = api.headers["Authorization"]
call("POST", "/api/v1/auth/logout")
print(api.get("/api/v1/auth/me", headers={"Authorization": old_auth}).status_code)  #401.
api.close()
exit()
```

The browser's **Sign out** revokes its own separate session. No token is stored
in browser localStorage by this application. An expired/revoked login requires
signing in again; legacy harness bearer settings are not HTTP authentication.

## 22. Finish the ingestion, indexing and reference administration tour

Do this **after closing/reviewing the earlier packets**. New source imports can
invalidate pending snapshots/indexes; that is a safety boundary, not a reason to
bypass a review checkpoint. Keep A/B running unless a subsection calls for an
application restart. CLI commands use the same `.env` and trusted local operator
boundary; HTTP administration uses `demo-admin`.

### 22A. Reproduce FHIR/text idempotency and inspect reports

The original imports are reproducible from tracked files:

```bash
python -m mage_med_backend.cli import-fhir data/synthetic/clinical_demo/v1/patient_bundle.json --dataset-id mage-med-synthetic-core-demo-v1 --dataset-version 1.0.0 --synthetic-seed 20261123
python -m mage_med_backend.cli import-text data/synthetic/clinical_demo/v1/notes.json --dataset-id mage-med-synthetic-core-demo-notes --dataset-version 1.0.0 --synthetic --synthetic-seed 20261123
```

With matching metadata and unchanged source bytes, reports expose replay/stable
import IDs rather than duplicate patient records. Do not change the dataset ID
of identical bytes and expect a new chart. Review per-resource outcomes,
unsupported domains, missing/unsafe references and validation errors explicitly.
FHIR support is a bounded local R4 subset, not a full profile/IG certification.

To demonstrate the same import through HTTP, sign in as Admin using the step 17
console, then send the existing fixture as a multipart upload (no new client
library is needed):

```python
print(login("demo-admin"))
with Path("data/synthetic/clinical_demo/v1/patient_bundle.json").open("rb") as stream:
    imported = api.post("/api/v1/imports/fhir", data={
        "dataset_id": "mage-med-synthetic-core-demo-v1",
        "dataset_version": "1.0.0", "synthetic_seed": "20261123"},
        files={"file": ("patient_bundle.json", stream, "application/json")})
print(imported.status_code, imported.json())
```

The response contains the actual import ID. Read its report with
`GET /api/v1/imports/{import_id}` and list imports with dataset/status/limit/offset
filters in OpenAPI. `/import/fhir` and `/import/text` are compatibility aliases;
their existence does not create a different modality. The UI lists imports but
has no upload/account-administration form; use these operator/API interfaces.

### 22B. Exercise TXT, CSV and JSON note adapters without inventing clinical findings

Exit the Python console, then create **explicitly fictional format-test notes**
using this complete block saved as `var/make_guide_notes.py`:

```python
import csv
import json
from pathlib import Path
from mage_med_backend.config import Settings

root = Path(Settings().database_url.removeprefix("sqlite:///" )).parent / "format-examples"
root.mkdir(parents=True, exist_ok=True)
common = {
    "note_type": "clinical_narrative", "authored_at": "2026-01-15T10:00:00Z",
    "patient_id": "ab4420ba-b859-5f05-8f5e-3607684b9e9d",
    "encounter_id": "6ba4bb69-313d-5b88-9bff-85e840b9cb1f",
    "source_label": "SYNTHETIC guide format fixture, not clinician-authored",
}
for kind in ("txt", "csv", "json"):
    row = {**common, "id": "guide-" + kind, "title": "SYNTHETIC " + kind + " format",
           "text": "SYNTHETIC FICTIONAL " + kind + " FORMAT TEST. No new clinical finding is asserted."}
    path = root / ("example." + kind)
    with path.open("x", encoding="utf-8", newline="") as stream:
        if kind == "txt":
            stream.write(row["text"])
        elif kind == "json":
            json.dump({"notes": [row]}, stream)
        else:
            writer = csv.DictWriter(stream, fieldnames=list(row))
            writer.writeheader()
            writer.writerow(row)
print(root)
```

```bash
python var/make_guide_notes.py
```

It prints the local folder and refuses overwriting prior examples. Substitute
that printed directory for `FORMAT_DIRECTORY` in each command:

```bash
python -m mage_med_backend.cli import-text FORMAT_DIRECTORY/example.txt --dataset-id guide-note-formats --dataset-version 1 --synthetic --synthetic-seed 20261123 --note-id guide-txt --patient-id ab4420ba-b859-5f05-8f5e-3607684b9e9d --encounter-id 6ba4bb69-313d-5b88-9bff-85e840b9cb1f --authored-at 2026-01-15T10:00:00Z --note-type clinical_narrative
python -m mage_med_backend.cli import-text FORMAT_DIRECTORY/example.csv --dataset-id guide-note-formats --dataset-version 1 --synthetic --synthetic-seed 20261123
python -m mage_med_backend.cli import-text FORMAT_DIRECTORY/example.json --dataset-id guide-note-formats --dataset-version 1 --synthetic --synthetic-seed 20261123
```

Quote full paths if they contain spaces. Refresh Patient Explorer and inspect the
three labeled notes, verified encounter link, chunks and provenance. Exact replay
with identical metadata is idempotent. Different source bytes with the same
explicit note ID are a source update, not permission to move the note to another
patient. Unresolved links are rejected by default; `--allow-unlinked` is an
explicit alternative retaining an unusable-for-patient-retrieval note.

The HTTP equivalent is `POST /api/v1/imports/text` multipart with `file`,
`dataset_id`, `dataset_version`, `synthetic=true`, `synthetic_seed` and, for TXT,
`note_id`, `patient_id`, `encounter_id`, `authored_at`, `note_type` and optional
label/title. For CSV/JSON these fields are carried in each row/object. CSV's
required header is `text`; JSON accepts a note object, list, or `notes` list.
**Structured clinical CSV/JSON adapters are not implemented**; this CSV/JSON
support refers to the clinical-text modality, not arbitrary structured tables.

### 22C. Safely linked DocumentReference text, rebuilds and low-level vector APIs

Embedded DocumentReference text was already imported in step 8. To exercise the
other supported FHIR text path, use a distinct, explicitly labeled
DocumentReference linked to the existing canonical-source FHIR patient/encounter.
Save this as `var/make_linked_guide_note.py`:

```python
import json
from pathlib import Path
from mage_med_backend.config import Settings

root = Path(Settings().database_url.removeprefix("sqlite:///")).parent / "linked-example"
root.mkdir(parents=True, exist_ok=True)
text = "SYNTHETIC linked FHIR format test. No new clinical finding is asserted."
(root / "linked.txt").open("x", encoding="utf-8").write(text)
bundle = json.loads(Path("data/synthetic/clinical_demo/v1/patient_bundle.json").read_text())
original = next(e["resource"] for e in bundle["entry"]
                if e["resource"]["resourceType"] == "DocumentReference")
linked = json.loads(json.dumps(original))
linked["id"] = "synthetic-guide-linked-note"
linked["content"] = [{"attachment": {"contentType": "text/plain", "url": "linked.txt"}}]
bundle["entry"].append({"resource": linked})
with (root / "linked_bundle.json").open("x", encoding="utf-8") as stream:
    json.dump(bundle, stream)
print(root)
```

```bash
python var/make_linked_guide_note.py
```

Use its printed directory as `LINKED_DIRECTORY`. For **this CLI import only**,
configure the allowed root; existing server settings are unaffected until a
restart. Bash:

```bash
MAGE_MED_CLINICAL_TEXT_IMPORT_ROOT="LINKED_DIRECTORY" python -m mage_med_backend.cli import-fhir "LINKED_DIRECTORY/linked_bundle.json" --dataset-id mage-med-synthetic-core-demo-v1 --dataset-version 1.0.0 --synthetic-seed 20261123
```

PowerShell:

```powershell
$env:MAGE_MED_CLINICAL_TEXT_IMPORT_ROOT='LINKED_DIRECTORY'
python -m mage_med_backend.cli import-fhir 'LINKED_DIRECTORY/linked_bundle.json' --dataset-id mage-med-synthetic-core-demo-v1 --dataset-version 1.0.0 --synthetic-seed 20261123
Remove-Item Env:MAGE_MED_CLINICAL_TEXT_IMPORT_ROOT
```

The added resource uses the original fixture's patient/encounter references and
synthetic labeling; identity is not inferred from a filename. Inspect its actual
import outcome/content origin. Unsafe paths, symlink escapes, unresolved links,
external HTTP/file URLs and unsupported attachments are rejected/unavailable;
the importer never fetches external patient documents. There is no PDF/image
workflow. Do not follow a missing file with invented replacement text.

After any actual note/source change, rebuild only this demo's projections:

```bash
python -m mage_med_backend.cli graph-sync --patient-id ab4420ba-b859-5f05-8f5e-3607684b9e9d --rebuild
python -m mage_med_backend.cli reference-graph-sync medlineplus-diabetes 1.0.0 --patient-id ab4420ba-b859-5f05-8f5e-3607684b9e9d
```

The public reference sync restores the demo's patient-to-reference bridges after
a patient projection replacement. In a system with additional retained corpora,
restore each corpus/version's bridges; the unified dataset pipeline does this
for its own retained corpora. Do not rewrite immutable source artifacts.

In an Admin API console, rebuild and verify the patient FAISS index:

```python
print(login("demo-admin"))
index_report = call("POST", P + "/embeddings/indexes?rebuild=true")
index_id = index_report["manifest"]["index_id"]
print(call("GET", P + "/embeddings/indexes/" + index_id))
print(call("POST", P + "/embeddings/search", json={
    "index_id": index_id, "query": "penicillin allergy uncertainty", "top_k": 3}))
```

Ordinary builds without `rebuild=true` reuse a compatible index. Stale/corrupt
indexes fail409/503; explicit rebuild publishes a new generation and preserves
old artifacts/metadata. Source/model/library/checksum compatibility is enforced.
Changing a source must not silently reuse its stale vectors.

The lower-level licensed reference-document/vector facility is also available
for small explicit documents. This **synthetic plumbing example** has no medical
knowledge and must not be cited as literature:

```python
plumbing = call("POST", "/api/v1/embeddings/reference/documents", json={
    "corpus_id": "guide-plumbing", "corpus_version": "1",
    "documents": [{"source_id": "synthetic-guide-document", "kind": "document",
        "title": "SYNTHETIC reference plumbing fixture", "publisher": "MAGE-Med guide",
        "source_locator": "synthetic://guide/plumbing", "version": "1",
        "license": "MIT", "synthetic": True,
        "text": "SYNTHETIC plumbing fixture. This document supplies no medical recommendation."}]})
reference_index = call("POST", "/api/v1/embeddings/reference/indexes", json={
    "kind": "reference", "corpus_id": "guide-plumbing", "corpus_version": "1"})
reference_index_id = reference_index["manifest"]["index_id"]
print(call("GET", "/api/v1/embeddings/reference/guide-plumbing/1/indexes/" + reference_index_id))
print(call("POST", "/api/v1/embeddings/reference/guide-plumbing/1/search", json={
    "index_id": reference_index_id, "query": "plumbing fixture", "top_k": 1}))
```

This legacy document-vector facility does not create a governed reference
package/graph corpus or grant its use in a clinical workflow. Use licensed
manifest packages for real reference GraphRAG, as in step 9/22D.

### 22D. Optional: authentic Synthea + MedlinePlus health-topic XML + MeSH XML

This extension is **not needed for the committed-case presentation**. It
requires public source acquisition and another isolated graph/store. A clone
contains neither the supplied expanded datasets nor the private focused-study
receipts. Do not relabel the committed demo Bundle as a Synthea export.

You may place your already obtained synthetic Synthea FHIR Bundles, locally
linked TXT and actual metadata under this new input root:

```text
data/raw/startup-guide/synthea/fhir/*.json
data/raw/startup-guide/synthea/<relative linked TXT paths>
data/raw/startup-guide/synthea/metadata/*.json
data/raw/startup-guide/reference/medlineplus/*.xml
data/raw/startup-guide/reference/mesh/*.xml
```

If obtaining a new one-patient export, install JDK 17+ (Java is required only for
this optional generator). The [Synthea setup documentation](https://github.com/synthetichealth/synthea/wiki/Basic-Setup-and-Running),
[pinned 4.0.0 release asset](https://github.com/synthetichealth/synthea/releases/tag/v4.0.0)
and [its exporter configuration](https://github.com/synthetichealth/synthea/blob/v4.0.0/src/main/resources/synthea.properties)
provide the generator/options. From activated terminal C, exit any API console:

```bash
python -c "from pathlib import Path; Path('var/tools').mkdir(parents=True,exist_ok=True); Path('data/raw/startup-guide/synthea').mkdir(parents=True,exist_ok=True)"
curl --fail --location https://github.com/synthetichealth/synthea/releases/download/v4.0.0/synthea-with-dependencies.jar --output var/tools/synthea-4.0.0.jar
python -c "import hashlib; from pathlib import Path; p=Path('var/tools/synthea-4.0.0.jar'); assert hashlib.sha256(p.read_bytes()).hexdigest()=='ed43c20ad40ba5c3bc724503a5af032715fe3c491620b766148e7c2361e6ecc1'; print('Synthea release checksum verified')"
java -version
java -jar var/tools/synthea-4.0.0.jar -p 1 -s 43 -cs 43 -r 20261127 --exporter.baseDirectory data/raw/startup-guide/synthea --exporter.years_of_history 1 --exporter.fhir.export true --exporter.metadata.export true --exporter.clinical_note.export true --generate.thread_pool_size 1 Massachusetts
```

Use `curl.exe` in native PowerShell. Download into a new file/root rather than
overwriting a prior acquisition. The published asset digest is verified above;
record the actual generator/version, seed/reference date/configuration. This
new export is **not** the earlier expanded evaluation population and has not
been claimed as a freshly verified ingestion by the documentation author.
Only notes actually embedded or linked by FHIR enter patient text ingestion;
standalone exporter text files are not linked by guessed identity.

Acquire XML from the official [MedlinePlus health-topic download page](https://medlineplus.gov/xml.html)
and [MeSH production XML directory](https://nlmpubs.nlm.nih.gov/projects/mesh/MESH_FILES/xmlmesh/).
Use health-topic XML, not a group XML/DTD; MeSH requires English **descriptor**
XML, not qualifier/supplemental/RDF files. Review [MedlinePlus reuse](https://medlineplus.gov/about/using/usingcontent/)
and [MeSH terms](https://www.nlm.nih.gov/databases/download/terms_and_conditions_mesh.html).
To make acquisition concrete while allowing MedlinePlus's daily filename to
change, save/run this as `var/acquire_public_guide_xml.py`:

```python
import hashlib
import json
import re
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import urlopen

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs.extend(v for k, v in attrs if k == "href" and v)

landing = "https://medlineplus.gov/xml.html"
with urlopen(landing, timeout=60) as response:
    page = response.read().decode("utf-8")
links = Links()
links.feed(page)
candidates = [urljoin(landing, href) for href in links.hrefs]
candidates = [url for url in candidates
              if urlsplit(url).hostname == "medlineplus.gov"
              and re.search(r"/xml/mplus_topics[^/]*\.xml$", urlsplit(url).path)]
if not candidates:
    raise SystemExit("Health-topic link format changed; select Health Topic XML on official page")
chosen = {"medlineplus": max(candidates),
          "mesh": "https://nlmpubs.nlm.nih.gov/projects/mesh/MESH_FILES/xmlmesh/desc2026.xml"}
receipts = []
for kind, url in chosen.items():
    root = Path("data/raw/startup-guide/reference") / kind
    root.mkdir(parents=True, exist_ok=True)
    target = root / Path(urlsplit(url).path).name
    with urlopen(url, timeout=120) as response, target.open("xb") as output:
        while block := response.read(1024 * 1024):
            output.write(block)
    with target.open("rb") as source:
        checksum = hashlib.file_digest(source, "sha256").hexdigest()
    receipts.append({"url": url, "path": str(target), "sha256": checksum,
                     "downloaded_at": datetime.now(UTC).isoformat()})
with Path("data/raw/startup-guide/acquisition.json").open("x", encoding="utf-8") as output:
    json.dump(receipts, output, indent=2)
print(receipts)
```

```bash
python var/acquire_public_guide_xml.py
docker run --detach --name mage-med-startup-data --env NEO4J_AUTH=neo4j/mage-med-local --env NEO4J_server_memory_heap_initial__size=128m --env NEO4J_server_memory_heap_max__size=512m --env NEO4J_server_memory_pagecache_size=128m --publish 127.0.0.1:38687:7687 --publish 127.0.0.1:38474:7474 neo4j:2026.10.1-community
docker exec mage-med-startup-data cypher-shell -u neo4j -p mage-med-local "RETURN 1 AS ready"
```

Wait for readiness as in step 5. This graph must be empty on first ingestion.
Then run the existing pipeline with explicit small limits:

```bash
python -m scripts.ingest_datasets --source-root data/raw/startup-guide --output-dir data/processed/startup-guide --graph-uri bolt://127.0.0.1:38687 --patient-limit 1 --reference-limit 1 --synthetic-seed 43
```

It validates whole XML inputs, imports at most one patient and one record per
reference source, publishes licensed/checksummed packages, projects graph tiers,
and builds/reloads separate genuine FAISS indexes. Full input discovery/XML
validation still scans source files; limits bound selection/publication, not
network download or every preprocessing byte. The two selected public records
are deterministically ordered, **not guaranteed relevant to the generated chart**.
English-only extraction, bounded supplied aliases and explicit missing summaries
remain. No biomedical relation is invented from a MeSH tree number/topic link.
Unsupported FHIR domains stay raw/explicit. Missing linked text remains an error,
and no notes means an index can be `not_applicable`.

Inspect the returned `receipt` and the output folder:

```text
data/processed/startup-guide/canonical.sqlite
data/processed/startup-guide/packages/<corpus>/<version>/manifest.json
data/processed/startup-guide/indexes/
data/processed/startup-guide/runs/<actual-run-UUID>.json
```

Run the **same bounded command** once more to demonstrate replay/resume after a
dependency repair or interruption; imports/indexes are verified, not assumed
successful because a hash ledger exists. Keep source/output/graph bindings the
same. Do not remove the limits to launch an unrequested full-catalog study.

To use these actual packages in the main app, import a returned `manifest.json`
with `python -m mage_med_backend.cli import-reference-corpus <actual-path>`,
index its returned corpus ID/version, and run `reference-graph-sync` as in step 9
against the main28687 graph. Add the **exact** `corpus_id@corpus_version` keys to
`MAGE_MED_REFERENCE_ALLOWED_CORPORA` in `.env`, preserving the original key; restart
only the owned app services in A. Then call `/api/v1/reference-evidence/search`
with that corpus/version and a title/label taken from its actual manifest.
This demonstrates MedlinePlus and MeSH through the existing authenticated
retrieval service without pretending the fixed UI checkbox selects them.

To inspect the separate generated patient interactively instead, use a separate
app profile/clone with database `data/processed/startup-guide/canonical.sqlite`,
index root `data/processed/startup-guide/indexes`, graph 38687, exact corpus
allowlist and its own provisioned accounts/tracking. Do not point a copied
clinical database at the wrong graph/index root or reuse grants from Ada's store.
The patient ID is obtained from actual import resources/SQLite/API, not a filename.
The core demonstration remains intact in its original profile.

### 22E. Invalid input and stale/degraded states

In the API console, try an invalid date range or blank retrieval query and inspect
the actual422 envelope/request ID. As Clinician, an Admin import/index request
must be403. A mismatched `X-Patient-Scope` must be403. Wrong-patient evidence,
unresolvable source/chunk IDs and invalid references must not be served as facts.

To demonstrate service outage without deleting data, temporarily stop **only**
your `mage-med-startup-demo` container. Refresh graph/health and inspect the real
unavailable/degraded response, then `docker start mage-med-startup-demo`, wait
for readiness and refresh. This does not erase data. Do not stop a shared model
service for a presentation; missing models/outages are already explicit status
and error paths. Do not corrupt indexes or remove files to manufacture failure.

## 23. Inspect actual MLflow execution/review records

Return to **Knowledge & Operations**, choose a workflow, and copy an actual
execution/review MLflow run ID from **Execution lineage & tracking**. There may
be only a failed execution run, or no recorded ID while delivery is pending;
never invent an ID or interpret tracking as clinical acceptance.

In a new local Python console (no HTTP token required for this trusted local
file inspection), use settings so the demo's tracking DB is selected correctly:

```python
from mage_med_backend.config import Settings
from mage_med_backend.operations.mlflow import local_client

settings = Settings()
client = local_client(settings.runtime_mlflow_database, settings.runtime_mlflow_artifacts)
mlflow_id = input("Actual MLflow run ID from Knowledge & Operations: ").strip()
tracked = client.get_run(mlflow_id)
print(tracked.info.status)
print(tracked.data.tags, tracked.data.params, tracked.data.metrics)
```

This is the installed local MLflow Skinny client; no full MLflow UI/server
installation is needed. Metadata carries actual model/index/prompt/policy
versions, source-scope hashes, outcomes and measured timing when executed. It
omits clinical spans/questions/prompts/credentials. Review is a separate delayed
MLflow event; a pending review has no genuine review-decision run yet.

For a local source-only reproducibility bundle, preserve the printed demo root,
private `.env` separately, canonical SQLite, its matching indexes, tracked corpus
manifests, logs/receipts and the commit/lockfiles. Stop writers before a normal
filesystem backup or use SQLite's backup API. These files are not all in Git;
cloning alone cannot restore a prior user's accounts, reviews, private traces or
model weights. Do not commit private files or claim hashes formally de-identify
real patient data. The guide requires synthetic data throughout.

## 24. Demonstrate evaluation and automated checks without launching a full study

For a small deterministic evaluation independent of the browser/model services,
exit the Python console. Choose a new output name; the low-level evaluator
writes the supplied report path:

```bash
python -m mage_med_evaluation.cli --output var/startup-verifier-evaluation.json
```

It runs the committed source-linked verification case suite and prints actual
case count, matched expected outcomes, failures and elapsed time. Read its report
rather than assuming a fixed number passed. This is a deterministic software
benchmark, not clinical diagnostic accuracy. It is not automatically an MLflow
comparison study.

For the saved comparative research capabilities available **from a clone**, open:

- `docs/evaluation/focused-expanded-20261209/observations.json`, `summary.json`,
  `metrics.csv`, `verification.json` and checksums: actual later three-chart
  modality, vector/graph/hybrid, patient/reference, verifier and A2A/workflow
  measurements, including failed/blocked results.
- `docs/results/r8-2.0.2/`: the separately dated historical R8 tables/figures.
- `docs/EVALUATION_RESULTS.md`: interpretation, latency denominators, MLflow
  readback and limitations; these are historical measurements, not your live run.

You have already exercised all three retrieval modes directly in step 18. A
comparison study additionally needs frozen labels/subset/hashes and its own
tracking/output; timings or a successful request alone do not prove superiority.
The focused study's original expanded-cohort IDs/private inputs are ignored and
are **not reconstructed by downloading a new random Synthea patient**. Its
`--prepare`, `--resume` and bounded retry commands in `FOCUSED_EVALUATION.md`
require the stated inputs. Do not run them against missing/different data and
claim to have reproduced its metrics. No full study is part of ordinary startup.

Optional component checks (not needed just to launch the UI):

```bash
python -m pytest services/evaluation/tests -q
ruff check .
ruff format --check .
mypy
npm run format:check
npm run lint
npm run typecheck
npm test
npm run build
```

Use `npm.cmd` on native PowerShell. Tests with mocks/unit models validate isolated
logic, not genuine live protocol/model acceptance. Existing research CLI tests
may add safe files to their shared `var/evaluation/mlflow-artifacts` root while
using temporary tracking DBs; existing files are not a license to delete history.
The last focused task recorded 46 evaluation tests passed and an existing global
mypy Linux error at `r8_runner.py:82` (`ctypes.windll`). These are dated results,
not a guarantee about a later invocation. Vite's existing bundle-size warning is
also documented; report actual current output.

**Optional real-Chrome end-to-end check:** this uses a **third dedicated graph**
on 27687, separate from the interactive graph. Install Chrome; set
`MAGE_MED_CHROME_BIN` to its actual executable if autodetection cannot find it.
Do not run the browser profile against operator/interactive graph data.

```bash
docker run --detach --name mage-med-startup-browser-test --env NEO4J_AUTH=neo4j/mage-med-local --env NEO4J_server_memory_heap_initial__size=128m --env NEO4J_server_memory_heap_max__size=512m --env NEO4J_server_memory_pagecache_size=128m --publish 127.0.0.1:27687:7687 --publish 127.0.0.1:27474:7474 neo4j:2026.10.1-community
docker exec mage-med-startup-browser-test cypher-shell -u neo4j -p mage-med-local "RETURN 1 AS ready"
```

Wait for readiness. In Bash, run one bounded browser demonstration:

```bash
MAGE_MED_NEO4J_URI=bolt://127.0.0.1:27687 MAGE_MED_RELEASE_ISOLATED_GRAPH=1 MAGE_MED_BROWSER_REFERENCE=1 MAGE_MED_RELEASE_DEMO=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python -m scripts.browser_dashboard_smoke
```

Native PowerShell:

```powershell
$env:MAGE_MED_NEO4J_URI='bolt://127.0.0.1:27687'
$env:MAGE_MED_RELEASE_ISOLATED_GRAPH='1'
$env:MAGE_MED_BROWSER_REFERENCE='1'
$env:MAGE_MED_RELEASE_DEMO='1'
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
python -m scripts.browser_dashboard_smoke
Remove-Item Env:MAGE_MED_NEO4J_URI,Env:MAGE_MED_RELEASE_ISOLATED_GRAPH,Env:MAGE_MED_BROWSER_REFERENCE,Env:MAGE_MED_RELEASE_DEMO,Env:HF_HUB_OFFLINE,Env:TRANSFORMERS_OFFLINE
```

The script creates its own SQLite/index/accounts/tracking under
`var/browser-smoke/<UUID>`, exercises actual Chrome/UI/MCP/A2A/local generation,
authenticated research-packet review, incomplete/conflicting information and
scope denial. It writes actual reports/screenshots and reports failure if any
required gate fails. It is not a prerecorded UI animation. This optional script
submits an explicit **automated synthetic software-test review**, distinct from
your manual clinician demonstration or clinical validation. It can take minutes;
do not repeatedly rerun it until a desired output appears.

## 25. Stop the demonstration without deleting it

1. Sign out of the workbench; close/revoke any API-console session with
   `/api/v1/auth/logout` and `api.close()`.
2. Press **Ctrl+C in terminal A**. The starter stops only its own API/A2A/Vite
   children; `.env`, SQLite, reviews, indexes and MLflow remain.
3. If you manually started Ollama in B just for this demonstration, press Ctrl+C
   there. Do not stop an unrelated existing OS service.
4. Stop only the containers you created, omitting optional names you did not use:

```bash
docker stop mage-med-startup-demo
```

Optional, only if created in this guide:

```bash
docker stop mage-med-startup-data
docker stop mage-med-startup-browser-test
```

Do not use `docker rm`, `docker system prune`, `down -v`, database deletion,
`git clean` or blanket process-kill commands as shutdown instructions. Retain the
actual failed/blocked run and evaluation receipts as well as successful ones.

## 26. Start the same app again later

Open terminal A in the **same checkout**, activate its `.venv` (step 3), and keep
its private `.env` and matching demo directory. Then:

```bash
docker start mage-med-startup-demo
docker exec mage-med-startup-demo cypher-shell -u neo4j -p mage-med-local "RETURN 1 AS ready"
```

Start/reuse the same local-only Ollama server as in step 6; `ollama list` should
show the cached model. No model pull is required unless it is genuinely absent.
After graph readiness:

```bash
python -m scripts.start_local
```

Sign in with the accounts you provisioned. The existing patient, pending/closed
runs, review history and tracking are read from the same SQLite/index/graph
profile. **Do not rerun `prepare`, create-user, or the environment generator**
for an already prepared store. Use ordinary idempotent imports/explicit rebuilds
only if deliberately updating sources. A fresh clone has no previous passwords
or patient history and must follow the full first-start sequence.

## Troubleshooting checkpoints

| Symptom                                     | Check / action                                                                                                                                      |
| ------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| Clone404/SSH denial                         | Confirm access and the correct revision/URL; no private dataset is needed for the main demo                                                         |
| `ModuleNotFoundError`, wrong Python         | Activate this clone's `.venv`; run from root; verify frozen workspace sync                                                                          |
| Node engine/native build problem            | Use64-bit supported Node 24/Python 3.11 and the locks; do not invent a successful install                                                           |
| Docker command/socket failure               | Start/configure Docker; the Dockerless native Neo4j alternative needs its own correctly configured instance                                         |
| Graph refused/503                           | Confirm28687, credentials, container readiness and `.env`; never mix28687/27687/38687/39687 graphs                                                  |
| Ollama connection/model failure             | Server11434 must be running locally; inspect actual `/api/tags`; configure cloud-off on that server and explicitly pull only if missing             |
| Port8000/9001/5173 in use                   | Identify its owner; stop only your old starter or choose a deliberately separate port profile                                                       |
| 401/403                                     | Use a real login-issued token/current grant; Admin does not imply a default password; workflow scope header must match                              |
| 422 upload/query                            | Inspect the typed schema, path-safe filename, timestamp/UUID, synthetic seed and supported subset; reject ambiguous identity                        |
| 409 source/index/projection                 | Inspect the specific error; changed sources invalidate old snapshots; explicit projection/index rebuilds retain prior artifacts                     |
| `no_reference_concepts`                     | Corpus allowlist/catalog matching is a separate prerequisite; successful vector search does not prove an authorized workflow query can be derived   |
| `empty_patient_graph`                       | Inspect the selected question/graph retrieval/projection and trace; do not treat a nonempty global graph as proof of this scoped query's evidence   |
| Generation schema/citation timeout/failure  | Show the FAILED state/receipt. No output is substituted. Do not disable source verification or raise budgets without a deliberate new configuration |
| Tracking pending/degraded                   | Inspect actual lineage/local runtime DB and artifacts; port 5000 is not required; it is distinct from computational outcome                         |
| New notes but stale retrieval               | Rebuild the selected demo's indexes/graph and restore relevant reference bridges, after resolving pending reviews                                   |
| `.env` exists / demo replay assertion fails | It is probably a subsequent start. Preserve the profile and use step 26 or a new clone/profile                                                      |
| Browser graph blank/empty tier              | Inspect returned bounded data/filters and health; tier 4/allergy graph population are stated limits, not a reason to fabricate nodes                |

## Feature coverage map

Every currently implemented user/operator capability family has a concrete
walkthrough above. API documentation additionally lists low-level route aliases
and schema fields; listing them does not claim all possible inputs are valid.

| Capability                                                                                     | Demonstration          |
| ---------------------------------------------------------------------------------------------- | ---------------------- |
| Locked installation, configuration, migration, local services, persistence                     | 1–11,25–26             |
| Login/logout, roles/grants/disable, patient isolation, access audit                            | 10,12,17,21            |
| Two-modality FHIR + notes, original units/time/missingness/conflicts                           | 8,13                   |
| Timeline/type/date/encounter/search/paging, notes/chunks, exact provenance                     | 12–13,18               |
| Patient/reference graph tiers, filters/expansion, real paths and citation overlay              | 9,14–16,18             |
| Pretrained embedding status, FAISS build/reuse/rebuild/manifest/search                         | 7–9,17–18,22C          |
| Vector-only, graph-only, hybrid and clinical-time/source restrictions                          | 18                     |
| Licensed reference packages/corpus versions, public evidence and terminology                   | 9,15,18,22C–D          |
| Exactly three roles, genuine MCP and independent A2A, bounded workflows                        | 15–16,20               |
| Patient-only and reference-enabled local synthesis; direct adapter                             | 15,19                  |
| Deterministic source/value/quote/citation verification and explicit uncertainty                | 13,15,19               |
| Start/status/result/artifacts/trace, idempotency and cancellation                              | 15–16,20               |
| Approve/reject/revision, fresh checks, immutable history and no automatic approval             | 16,20–21               |
| Runtime measurements, source/model/index/prompt lineage, MLflow readback                       | 16,23                  |
| FHIR/text upload/CLI, replay/reports/data quality, TXT/CSV/JSON/local FHIR text                | 8,21–22                |
| Synthea generation/import, MedlinePlus health-topic XML, MeSH descriptors, resumable ingestion | 22D                    |
| Evaluation cases, saved measured ablations/failures, optional actual browser acceptance        | 24                     |
| Loading/empty/unauthorized/degraded/error handling; restart without deleting data              | 12–26, troubleshooting |

Not implemented/claimed: arbitrary structured CSV adapters, imaging, a required
FHIR server, model training, arbitrary agents/tools/SQL/Cypher, automatic clinical
actions, a populated hypothesis graph tier, universal terminology equivalence,
clinical validation, hospital deployment or guaranteed success on expanded charts.
Raw XML tree/link fields are retained without fabricated biomedical relations.
The latest measured expanded-data workflow failures remain in the research
results. Prefer an honest bounded demonstration over a fabricated success.

## What was checked while writing this guide

The new guide's 21 Python blocks compile, 26 steps are ordered, and Markdown links/
formatting pass. Its environment generator, migrations, committed two-modality
imports/replay, CLI replay commands, three note adapters and local-linked FHIR
example were exercised in an isolated temporary synthetic database. Nineteen
request-schema cases and 15 method/routes were checked against the current code/
OpenAPI without runtime network access; documented CLI help was exercised.
External installation/acquisition instructions were checked against the cited
official documentation. No new container/model installation, public dataset
download, live API/A2A/UI deployment, browser demonstration, LLM inference,
research evaluation or review decision was performed for this documentation
change. Follow the actual readiness/outcome checkpoints on your own machine;
historical successful runs and known later failures remain separately dated.

### Readability and revision behavior (2026-12-10)

After updating, restart the backend and reload the frontend. Existing packets
retain their saved generation output; structured quotes display as labeled
fields and disclaimer-only excerpts are flagged. Start a new clinical workflow
to exercise updated question-aware evidence selection and quote choices. A
clinical question describes the requested patient evidence; a review comment
records a concern about a packet. Revision comments do not edit code or become
model editing instructions. A revised run links to the closed original run.
The UI labels closed review outcomes **Revision requested** or **Packet rejected**;
the preserved wire state remains FAILED with the corresponding review code.
Recorded facts and source quotations are not a complete clinical assessment.
