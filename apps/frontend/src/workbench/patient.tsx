import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useSession } from "./session";
import {
  useResource,
  State,
  Panel,
  Badge,
  PatientLabel,
  patientName,
  date,
  Json,
} from "./ui";
import type { TimelineEntry } from "../api/schema";

export function PatientPicker() {
  const { api, patient, selectPatient } = useSession();
  const [, setParams] = useSearchParams();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const resource = useResource(`patients:${page}`, (signal) =>
    api.patients(page, signal),
  );
  const patients = resource.data?.items ?? [];
  const filtered = patients.filter((p) =>
    `${patientName(p)} ${p.patient_id}`
      .toLowerCase()
      .includes(search.toLowerCase()),
  );
  return (
    <div className="patient-picker">
      <label>
        Find a patient on this page
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Name or patient ID"
        />
      </label>
      <State {...resource} empty={patients.length === 0}>
        <label>
          Patient
          <select
            aria-label="Patient"
            value={
              patients.some((p) => p.patient_id === patient) ? patient : ""
            }
            onChange={(e) => {
              selectPatient(e.target.value);
              setParams({});
            }}
          >
            <option value="">Select a patient</option>
            {filtered.map((p) => (
              <option key={p.patient_id} value={p.patient_id}>
                {patientName(p)}
              </option>
            ))}
          </select>
        </label>
        {filtered.length === 0 && patients.length > 0 && (
          <p className="muted">No matches on this page.</p>
        )}
        <div className="pagination">
          <button
            className="secondary"
            disabled={page === 1}
            onClick={() => {
              setPage(page - 1);
              setSearch("");
            }}
          >
            Previous patients
          </button>
          <span>
            Page {page} · {resource.data?.page.total} authorized patients
          </span>
          <button
            className="secondary"
            disabled={page * 25 >= (resource.data?.page.total ?? 0)}
            onClick={() => {
              setPage(page + 1);
              setSearch("");
            }}
          >
            Next patients
          </button>
        </div>
      </State>
    </div>
  );
}
export function PatientSummaryCard() {
  const { api, patient } = useSession();
  const data = useResource(`patient:${patient}`, (s) =>
    api.patient(patient, s),
  );
  const sourceId = data.data?.source.source_artifact_id ?? "";
  const provenance = useResource(
    `patient-provenance:${patient}:${sourceId}`,
    (s) =>
      sourceId ? api.source(patient, sourceId, s) : Promise.resolve(null),
  );
  if (!patient) return null;
  return (
    <State {...data}>
      {data.data && (
        <div className="patient-summary">
          <div>
            <span className="eyebrow">Selected patient</span>{" "}
            {provenance.data && (
              <Badge>
                {provenance.data.synthetic
                  ? "SYNTHETIC"
                  : "Authorized local data"}
              </Badge>
            )}
            <h2>
              <PatientLabel patient={data.data} />
            </h2>
            <code>{patient}</code>
          </div>
          <dl>
            <div>
              <dt>Birth date</dt>
              <dd>{data.data.birth_date ?? "Not supplied"}</dd>
            </div>
            <div>
              <dt>Encounters</dt>
              <dd>{data.data.encounter_count}</dd>
            </div>
            <div>
              <dt>Source notes</dt>
              <dd>{data.data.note_count}</dd>
            </div>
          </dl>
        </div>
      )}
    </State>
  );
}
export function SourceView({ source }: { source: string }) {
  const { api, patient } = useSession();
  const resource = useResource(`source:${patient}:${source}`, (s) =>
    api.source(patient, source, s),
  );
  return (
    <State {...resource}>
      {resource.data && (
        <div className="source">
          <Badge>
            {resource.data.synthetic ? "SYNTHETIC" : "Authorized local data"}
          </Badge>
          <p>
            {resource.data.source_format} ·{" "}
            {resource.data.original_filename ?? "Source artifact"}
          </p>
          <code>{resource.data.source_locator}</code>
          <p className="muted">SHA-256: {resource.data.sha256}</p>
          <details>
            <summary>Resource mapping and provenance</summary>
            <Json value={resource.data} />
          </details>
        </div>
      )}
    </State>
  );
}
function TimelineRecord({
  entry,
  onSource,
}: {
  entry: TimelineEntry;
  onSource: (id: string) => void;
}) {
  const details = entry.details;
  return (
    <li className="timeline-entry">
      <div className="timeline-time">
        {date(entry.event_time)}
        <small>{entry.sort_time_basis}</small>
      </div>
      <div>
        <div className="row">
          <Badge>{entry.record_type}</Badge>
          <span className="muted">
            {entry.assertion_type} · {entry.value_state}
          </span>
        </div>
        <h3>{details.code?.display ?? details.title ?? entry.record_type}</h3>
        {details.code && (
          <p className="muted">
            {details.code.system} · {details.code.code}
          </p>
        )}
        <p>
          {details.value_quantity ??
            details.value_text ??
            details.status ??
            "Value not supplied"}{" "}
          {details.value_unit ?? ""}
        </p>
        {entry.missing_fields && entry.missing_fields.length > 0 && (
          <p className="warning">Missing: {entry.missing_fields.join(", ")}</p>
        )}
        <p className="muted">Encounter: {entry.encounter_id ?? "Not linked"}</p>
        <button
          className="text-button"
          onClick={() => onSource(entry.source.source_artifact_id)}
        >
          Inspect source
        </button>
        <details>
          <summary>Exact normalized fields</summary>
          <Json value={entry.details} />
        </details>
      </div>
    </li>
  );
}
function ExplorerData() {
  const { api, patient } = useSession();
  const [kind, setKind] = useState("");
  const [page, setPage] = useState(1);
  const [notePage, setNotePage] = useState(1);
  const [encounter, setEncounter] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [source, setSource] = useState("");
  const [note, setNote] = useState("");
  const query = new URLSearchParams({
    page: String(page),
    page_size: "25",
    sort: "desc",
  });
  if (kind) query.set("record_type", kind);
  if (encounter) query.set("encounter_id", encounter);
  if (start) query.set("date_from", start);
  if (end) query.set("date_to", end);
  const timeline = useResource(`timeline:${patient}:${query}`, (s) =>
    api.timeline(patient, query.toString(), s),
  );
  const notes = useResource(`notes:${patient}:${notePage}:${encounter}`, (s) =>
    api.notes(patient, notePage, s, encounter),
  );
  const selected = useResource(`note:${patient}:${note}`, (s) =>
    note ? api.note(patient, note, s) : Promise.resolve(null),
  );
  return (
    <>
      <PatientSummaryCard />
      <div className="two-column">
        <Panel
          title="Longitudinal record"
          description="FHIR-derived facts with original units, missingness and source links."
        >
          <div className="filters">
            <label>
              Record type
              <select
                value={kind}
                onChange={(e) => {
                  setKind(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">All records</option>
                {[
                  "encounter",
                  "condition",
                  "observation",
                  "allergy",
                  "medication_request",
                  "clinical_note",
                ].map((k) => (
                  <option key={k} value={k}>
                    {k}
                  </option>
                ))}
              </select>
            </label>
            <label>
              From
              <input
                type="date"
                value={start}
                onChange={(e) => {
                  setStart(e.target.value);
                  setPage(1);
                }}
              />
            </label>
            <label>
              To
              <input
                type="date"
                value={end}
                onChange={(e) => {
                  setEnd(e.target.value);
                  setPage(1);
                }}
              />
            </label>
            <label>
              Encounter ID
              <input
                value={encounter}
                onChange={(e) => {
                  setEncounter(e.target.value);
                  setPage(1);
                  setNotePage(1);
                  setNote("");
                }}
                placeholder="Optional UUID"
              />
            </label>
          </div>
          <State {...timeline} empty={!timeline.data?.items.length}>
            <ol className="timeline">
              {timeline.data?.items.map((e) => (
                <TimelineRecord
                  key={e.record_id}
                  entry={e}
                  onSource={setSource}
                />
              ))}
            </ol>
            <div className="pagination">
              <button
                className="secondary"
                disabled={page === 1}
                onClick={() => setPage(page - 1)}
              >
                Previous records
              </button>
              <span>
                Page {page} · {timeline.data?.page.total} records
              </span>
              <button
                className="secondary"
                disabled={page * 25 >= (timeline.data?.page.total ?? 0)}
                onClick={() => setPage(page + 1)}
              >
                Next records
              </button>
            </div>
          </State>
        </Panel>
        <div className="stack">
          <Panel
            title="Clinical text"
            description="Encounter-linked source notes; text is shown verbatim, never executed."
          >
            <State {...notes} empty={!notes.data?.items.length}>
              <div className="note-list">
                {notes.data?.items.map((n) => (
                  <button
                    key={n.note_id}
                    className={`note-button ${note === n.note_id ? "selected" : ""}`}
                    onClick={() => setNote(n.note_id)}
                  >
                    {n.title ?? n.note_type}
                    <small>
                      {date(n.authored_at ?? n.imported_at)} · Encounter{" "}
                      {n.encounter_id ?? "not linked"}
                    </small>
                  </button>
                ))}
              </div>
              <div className="pagination">
                <button
                  className="secondary"
                  disabled={notePage === 1}
                  onClick={() => setNotePage(notePage - 1)}
                >
                  Previous notes
                </button>
                <span>Page {notePage}</span>
                <button
                  className="secondary"
                  disabled={notePage * 25 >= (notes.data?.page.total ?? 0)}
                  onClick={() => setNotePage(notePage + 1)}
                >
                  Next notes
                </button>
              </div>
            </State>
            {note && (
              <State {...selected}>
                {selected.data && (
                  <article className="note-content">
                    <Badge>
                      {selected.data.synthetic ? "SYNTHETIC" : "Local source"}
                    </Badge>
                    <h3>{selected.data.title}</h3>
                    <p className="muted">
                      {selected.data.content_origin} ·{" "}
                      {selected.data.assertion_type}
                    </p>
                    <pre>{selected.data.original_text}</pre>
                    <button
                      className="text-button"
                      onClick={() =>
                        setSource(selected.data!.source_artifact_id)
                      }
                    >
                      Inspect note provenance
                    </button>
                  </article>
                )}
              </State>
            )}
          </Panel>
          {source && (
            <Panel title="Source provenance">
              <SourceView source={source} />
            </Panel>
          )}
        </div>
      </div>
    </>
  );
}
export function PatientExplorer() {
  const { patient } = useSession();
  return (
    <>
      <PatientPicker />
      {patient ? (
        <ExplorerData key={patient} />
      ) : (
        <p className="empty">
          Select a patient to inspect structured history and source text.
        </p>
      )}
    </>
  );
}
