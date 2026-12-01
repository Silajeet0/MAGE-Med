# Clinical text ingestion

## Scope

Clinical text is MAGE-Med's second and only other patient-data modality. The
local importer accepts UTF-8 TXT, CSV, JSON, and FHIR R4 `DocumentReference`
attachments. It performs deterministic parsing, cleanup, optional heading
recognition, sentence/paragraph splitting, and structure-aware chunking. It does not train or invoke a model,
interpret note claims, reconcile contradictions, or infer patient identity from
text, filenames, or proximity.

Original text and cleaned text are stored separately. Every note retains source
artifact/import IDs, locator, note type, authored/event/recorded time when
supplied, author reference or source label, content origin, patient/encounter
links, assertion class, and synthetic provenance. Every chunk retains a stable
ID, note ID, zero-based index, exact cleaned-text start/end offsets, optional
section heading, text, and SHA-256 checksum.

## Direct TXT, CSV, and JSON formats

TXT represents one note. Optional metadata is supplied through CLI flags or API
form fields. CSV requires a `text` header and supports:

```text
id,note_type,title,authored_at,author_reference,source_label,patient_id,encounter_id,text
```

JSON is a note object, an array of note objects, or an object with a `notes`
array. Each note supports the same fields. `note_type` is one of
`consultation`, `clinical_history`, `progress`, or `clinical_narrative`.
`authored_at` must be an ISO 8601 timestamp with a timezone.

`patient_id` and `encounter_id` are canonical internal UUIDs, not arbitrary
source identifiers. The importer verifies that they exist in SQLite and that an
encounter belongs to the supplied patient. Missing/nonexistent references reject
the whole upload with HTTP 422 by default. To retain such input deliberately,
use API form field `allow_unlinked=true` or CLI `--allow-unlinked`. Both verified
links are then left empty for that document; requested IDs, reasons, and the
explicit opt-in are retained in the import outcome/manifest. Malformed UUIDs and
mismatched existing patient/encounter pairs are always rejected. A verified
encounter may supply its actual patient through the stored foreign key; names,
filenames, and narrative content never establish identity. Unlinked notes do not
appear in patient-scoped read APIs. A later changed JSON/CSV source with the same
explicit note ID can link an unlinked note; an already linked note cannot move
to another patient or become unlinked.

Explicit source IDs come from CSV/JSON `id` or TXT `note_id` / `--note-id`.
Otherwise a deterministic hash of that note's input fields supplies the source
ID, avoiding the former `note-0` collision across unrelated TXT uploads. Internal
note UUIDs remain dataset-scoped. Explicit IDs are recommended for later source
updates. Duplicate note IDs/JSON fields/CSV columns, malformed rows, invalid
encoding or NUL characters, empty documents, invalid timestamps, and exceeded
file/note/count limits reject atomically before persistence.

The synthetic/real declaration is supplied by import metadata (`synthetic` and,
for synthetic inputs, a required seed) and is stored on every note's provenance
and source artifact. No data is labeled synthetic by inspecting narrative text.
Each note response exposes source note ID, patient/encounter IDs, note type,
original/cleaned text, source artifact/locator, dataset ID/version, import ID,
provenance and synthetic flag. `timestamp` uses the supplied timezone-aware
`authored_at` converted to UTC; if it is missing, it uses the actual ingestion
time and explicitly says `timestamp_basis=imported_at`. Missing authored/clinical
time stays missing; ingestion time is never presented as a known clinical time.

## FHIR R4 DocumentReference

The FHIR importer parses `DocumentReference.subject`,
`DocumentReference.context.encounter`, `date`, `author`, and each
`content.attachment`. Base64 `data` is accepted only with a `text/*` content
type, valid UTF-8, and the configured per-note byte limit.

Relative attachment `url` values can be read only beneath the explicitly set
`MAGE_MED_CLINICAL_TEXT_IMPORT_ROOT`. Resolution rejects absolute paths,
`..`, backslashes, paths escaping through symlinks, query/fragment components,
non-TXT files, non-text declared types, oversized files, and invalid UTF-8.
HTTP(S), `file:`, and every other URL scheme are never fetched. Missing, unsafe,
or external references are stored in the original FHIR resource with a distinct
`unavailable` import status; no substitute text is fabricated.

Files are decoded as inert plain text. Embedded markup, instructions, or code is
not rendered or executed.

## Limits and cleanup

Defaults are a 2 MiB upload, 256 KiB per note, 1,000 notes per CSV/JSON import,
1,000-character chunks, and 100-character overlap. Configuration is listed in
`.env.example`. UTF-8 and NUL checks happen before parsing. Cleanup applies NFC
Unicode normalization, newline normalization, removal of unsupported control
characters, trailing-whitespace removal, and blank-line compaction. It does not
change words, negate statements, correct medical content, or silently update
dates.

Chunking version `structure-1.0.0` recognizes standalone uppercase headings and
common named headings (for example `History:` and `Assessment:`). Chunks stay
within sections and prefer paragraph boundaries, then sentence boundaries, then
whitespace. An overlong sentence or token falls back to a bounded character
split. Configured overlap is a maximum, reduced when a sentence/word boundary is
available, and never crosses a section. Splitting is deterministic punctuation
heuristics with a small abbreviation list, not a clinical NLP interpretation.
Negation, uncertainty, numbers and source wording are not rewritten.

`start_offset` and `end_offset` are zero-based, end-exclusive Unicode code-point
offsets into cleaned note text (`offset_basis=cleaned_text_characters`). Exact
chunk text and its SHA-256 checksum are stored. New chunks also retain
`original_start_offset`/`original_end_offset` into the decoded original note text,
not JSON/CSV file bytes. The normalization map accounts for CRLF, NFC composition,
removed controls and whitespace. A normalized combining sequence maps to its
containing original sequence. `original_text` preserves the decoded input.

Migration `0005_text_structure` adds the original offsets and `chunker_version`.
Existing chunks keep their IDs/text and are marked `legacy-characters-1` with
null original offsets, rather than inventing historical alignment. New IDs bind
the note, chunker version, ordinal, offsets and text checksum. A changed note
replaces its current chunks atomically and retains its old immutable artifact.

Exact request replays return the stored import and stable chunks. A request
fingerprint binds dataset/version, input metadata, synthetic declaration,
unlinked policy, importer version and chunk settings. The existing global source
checksum uniqueness is preserved: identical bytes with conflicting metadata are
rejected rather than replaying another patient's or dataset's note. Legacy
manifests can replay only with matching dataset/version/format, source IDs and
synthetic declaration; they keep their original chunk versions. Legacy anonymous
`note-0` imports may need an explicit matching source ID for replay. There is no
automatic destructive reprocessing of legacy chunks.

## Commands and APIs

```bash
uv run alembic -c apps/backend/alembic.ini upgrade head
uv run mage-med import-text data/synthetic/clinical_text/synthetic_notes.json \
  --dataset-id mage-med-synthetic-clinical-text \
  --dataset-version 1.0.0 \
  --synthetic --synthetic-seed 20261123
```

Import the structured fixture first using dataset ID `mage-med-synthetic-r4`
(as shown in README) so the committed JSON notes reference existing canonical
UUIDs. For TXT, supply `--note-id`, `--patient-id`, optional `--encounter-id`,
`--authored-at`, and `--note-type`; CSV/JSON carry these fields per note.

An intentionally unlinked synthetic TXT import is explicit:

```bash
uv run mage-med import-text data/synthetic/clinical_text/synthetic_unlinked_note.txt \
  --dataset-id synthetic-unlinked --synthetic --synthetic-seed 20261123 \
  --allow-unlinked
```

- `POST /api/v1/import/text` imports one bounded multipart upload.
- `GET /api/v1/patients/{patient_id}/clinical-context` returns source-linked
  structured summaries and linked notes with chunks.
- `GET /api/v1/patients/{patient_id}/notes` lists bounded, filterable note references.
- `GET /api/v1/patients/{patient_id}/notes/{note_id}` returns original and cleaned
  note content, import provenance, and persisted chunks.
- `GET /api/v1/patients/{patient_id}/notes/{note_id}/chunks/{chunk_id}` returns one
  persisted chunk with note/patient identity, dataset/source reference, synthetic
  flag, transformation version and both sets of offsets. Unknown/wrong-patient,
  wrong-note, and superseded chunk IDs return 404.

All note/context/chunk reads validate path scope; a mismatched optional
`X-Patient-Scope` header returns 403. No caller-supplied SQL or filesystem path is
accepted by read routes.

The current research PoC API still lacks authentication. Keep it bound to a
trusted local interface and use only synthetic data until the authorization
milestone is implemented.
