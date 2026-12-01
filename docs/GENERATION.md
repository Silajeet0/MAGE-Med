# Local source-grounded clinical information synthesis

Milestone 15 adds a provider-independent async LLM interface and an initial real
Ollama adapter connected to patient GraphRAG. It returns a research information
packet pending clinician review. It does not diagnose, prescribe, order treatment,
train/fine-tune a model or promote generated output to observed clinical facts.

## Setup and model

```bash
uv sync --all-packages --frozen
ollama serve
ollama pull qwen2.5:0.5b
```

Set `OLLAMA_NO_CLOUD=1` before starting Ollama, bind it to loopback and keep request
body debugging disabled. Pull weights explicitly during setup; no application
endpoint downloads a model or uses a hosted fallback. Prepare the synthetic
SQLite records, patient Neo4j projection and FAISS index using the existing
[retrieval workflow](RETRIEVAL.md).

The prepared Windows workspace uses the official portable Ollama **0.40.18**,
verified against the release's SHA-256. CPU runtime files were extracted under
ignored `var/tools/ollama-0.40.18`; optional accelerator directories were skipped.
The downloaded archive is approximately 1.72 GB and the model approximately
398 MB. Runtime keys/configuration and model files stay under ignored `var/`.
Local setup helpers/results are verification artifacts; the regular commands
above reproduce the service. Do not commit model weights or real records.

The default pretrained model is **qwen2.5:0.5b**, 494.03M parameters, Q4_K_M,
Apache-2.0. Its installed digest is
`a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67`.
See the [official model page](https://ollama.com/library/qwen2.5:0.5b) and
[upstream model card/license](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct).
It is a general language model without demonstrated clinical validity. CPU
inference can take minutes on this workstation; it is not a latency SLA.

## Provider and configuration

`services/generation/.../provider.py` defines `LLMProvider`, `GenerationInput[T]`
and `GenerationResult[T]`. Providers implement availability and typed structured
generation; clinical logic depends on that protocol. Replace the adapter through
the composition factory, or select another locally installed, suitably licensed
model through configuration. Matching context/license/digest settings are required.
HTTPX2 2.13.1 (BSD-3-Clause) provides async transport; Pydantic 2.14.4 (MIT) validates
outputs. Both were already pinned workspace dependencies; the new generation
package declares its runtime dependencies and is included in `uv.lock`.

Defaults in `.env.example` use the `MAGE_MED_` prefix:

| Setting | Default |
| --- | --- |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` |
| `LLM_MODEL` / `LLM_MODEL_LICENSE` | `qwen2.5:0.5b` / `Apache-2.0` |
| `LLM_MODEL_DIGEST` | Optional SHA-256 pin; blank records/verifies the actual installed digest |
| `LLM_CONTEXT_TOKENS` | 16,384 |
| `LLM_MAX_OUTPUT_TOKENS` | 1,536 |
| `LLM_MAX_INPUT_BYTES` | 24,576 |
| `LLM_TIMEOUT_SECONDS` | 180 total provider-call seconds, including checks, queue, inference and retries |
| `LLM_AVAILABILITY_TIMEOUT_SECONDS` | 3 |
| `LLM_MAX_RETRIES` | 1 extra attempt, configurable 0–2 |
| `LLM_TEMPERATURE` / `LLM_SEED` | 0 / 42 |
| `LLM_CPU_THREADS` | 2, with `num_gpu=0` |
| `LLM_MAX_EVIDENCE` | 4, configurable 2–12 subject to context bounds |

The Ollama adapter permits only plain loopback HTTP origins, pins `localhost` to
`127.0.0.1`, disables environment proxies/redirects, rejects cloud model names and
remote metadata, and supplies no tools. Actual version/tags/show responses must
identify a cached model, digest, completion capability, supported context and
license receipt. A post-generation tag check rejects a changed model. Missing
capabilities fail explicitly. Startup does not probe or load an LLM.

Requests use `/api/chat`, `stream=false`, and an actual JSON Schema. Duplicate
JSON fields, non-finite numbers, wrong models, incomplete/truncated output, tool
calls, malformed schemas and responses over 512 KiB fail. Only transient transport,
429 and selected 5xx failures retry within the same total deadline. Schema and
grounding errors do not start repair conversations. One generation runs per
provider instance; queue waiting counts against its deadline.

Context budgeting covers messages and the actual schema, reserving output and
512 template tokens. Without inventing a tokenizer API, one UTF-8 byte per token
is a conservative input upper bound. Oversized context rejects before transport;
clinical sentences/values are not silently clipped. Actual reported token counts,
provider durations, monotonic elapsed time and attempts are retained; unreported
counters stay null. Seed/temperature do not promise exact cross-hardware output.

## API and grounding

- `GET /api/v1/llm/status`: actual available/unavailable model state and safe code.
- `POST /api/v1/patients/{patient_id}/synthesis`: patient-gated GraphRAG synthesis.

```json
{"retrieval":{"query":"4548-4 HbA1c penicillin conflicting readings","mode":"hybrid","date_from":"2026-01-15","date_to":"2026-01-15","limits":{"top_k":12}}}
```

The optional `X-Patient-Scope` gate runs before retrieval/model access. GraphRAG
resolves patient context and verifies sources. A bounded evidence set preserves
both modalities when available; omitted count and actual retrieval status are
returned. Names and a wholesale chart are not added to the model context.
Patient content goes only to the configured local runtime.

Prompt `clinical-synthesis-excerpts-1.0.0` separates fixed instructions from
JSON-serialized untrusted question/evidence. The schema binds every quote to a
supplied evidence ID. The current small packet profile allows one summary excerpt,
two observations, one candidate/conflict each and four missing-information codes.
With both modalities, the summary selects a structured record and observations
select additional note excerpts. This is a partial packet, not a full chart rewrite.

Factual language is extractive. Note quotes must match complete source sentences.
Structured quotes canonically render supplied domain values, units and ranges;
null placeholders are omitted while zero/false remain. Independent checks verify
ID/quote pairs, modality coverage, candidate labels, context-gap codes and review
status, even if a provider ignores its schema. No new medical value or uncited
free-form clinical assertion is allowed.

The LLM returns a validated `ClinicalSynthesisDraft` with per-finding citations.
The server forms the sorted unique `supporting_evidence_ids` from those verified
citations. This deterministic aggregate adds no clinical assertion or new source.
Final `ClinicalSynthesis` includes source-quoted summary/observations, optional
source-backed candidates, supporting IDs, potential conflicts, actual context-gap
codes, uncertainty and fixed review-required status. Candidates use only supplied
condition labels, stay `unverified_hypothesis` and have `is_diagnosis=false`.
Conflict pairs quote different sources and remain `potential_conflict_requires_review`;
they are not proven contradictions. Source linkage does not establish clinical truth.

The response preserves source/provenance/offset links, model/runtime/digest/
quantization/license receipt, parameters, prompt/schema/context hashes, real run
time/ID, actual metrics and omitted coverage. A new SQLite snapshot rejects source
changes during generation. Generated material never overwrites clinical records.
There is no approval endpoint or simulated clinician approval. Full authentication,
roles, workflow audit, review transitions and artifact persistence remain later
milestones. Missing evidence never establishes a negative clinical finding.

Synthesis now also includes an optional `verification_report` produced by the
reusable deterministic verifier. It independently checks canonical source
identity/scope/time and reports missing data, duplicates and potential conflicts.
Exact source correspondence does not establish factual entailment; the report
always requires human review. See [evidence verification](EVIDENCE_VERIFICATION.md).

## Errors and verification

Unavailable provider/model/retrieval: 503; oversized context: 413; deadline: 504;
changed sources: 409; malformed/truncated/unverifiable output: 502. Existing scope/
input errors remain 403/404/422. Safe responses include only code, attempts and
actual provider elapsed time, never raw prompts, provider bodies, validation
values or an invented fallback synthesis. Application logs omit clinical content.

```powershell
$env:MAGE_MED_RUN_NEO4J_SMOKE='1'
$env:MAGE_MED_RUN_EMBEDDING_MODEL='1'
$env:MAGE_MED_RUN_OLLAMA_SMOKE='1'
python -m pytest -q
```

The genuine API gate uses real SQLite, Neo4j, cached pretrained embeddings, FAISS
and Ollama. It fails if explicitly requested services/weights are unavailable;
without opt-in it explicitly skips. Unit-only transports/providers are marked as
simulations and never satisfy acceptance. Actual results, including rejected real
model attempts, are recorded in [PROGRESS.md](PROGRESS.md).

Official protocol references: [structured outputs](https://docs.ollama.com/capabilities/structured-outputs),
[chat](https://docs.ollama.com/api/chat), [tags](https://docs.ollama.com/api/tags),
[model information](https://docs.ollama.com/api/show),
[privacy/runtime configuration](https://docs.ollama.com/faq) and
[Windows setup](https://docs.ollama.com/windows).
