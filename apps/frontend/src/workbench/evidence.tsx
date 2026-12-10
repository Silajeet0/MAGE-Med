import { SourceContent, ClinicalFact } from "./clinical-display";
import { useState } from "react";
import { Link } from "react-router-dom";
import type {
  ClinicalReviewPacket,
  RetrievedEvidence,
} from "@mage-med/contracts";
import { useSession } from "./session";
import { Panel, Badge, Json, State, useResource, date } from "./ui";
function PatientSource({ item }: { item: RetrievedEvidence }) {
  const { api, patient } = useSession();
  const source = useResource(
    `evidence-source:${patient}:${item.evidence_id}`,
    (s) => api.source(patient, item.source.source_artifact_id, s, true),
  );
  return (
    <State {...source}>{source.data && <Json value={source.data} />}</State>
  );
}
function EvidenceItem({
  item,
  packet,
}: {
  item: RetrievedEvidence;
  packet: ClinicalReviewPacket;
}) {
  const [open, setOpen] = useState(false);
  const checks =
    packet.verification.reference_report?.claims.filter((c) =>
      c.citation_ids.includes("pat:" + item.evidence_id),
    ) ?? [];
  return (
    <details className="evidence" id={`evidence-${item.evidence_id}`}>
      <summary>
        {item.source.record_type.replaceAll("_", " ")} ·{" "}
        {item.evidence_id.slice(0, 8)} · {item.retrieval_methods.join(" + ")}
      </summary>
      <p>
        <Badge>{item.assertion_type}</Badge>{" "}
        <Badge>REQUIRES CLINICIAN REVIEW</Badge>
      </p>
      <p>
        Evidence ID <code>{item.evidence_id}</code>
      </p>
      <p className="muted">
        {item.source.source_locator} · {date(item.timestamp)} ·{" "}
        {item.timestamp_basis}
      </p>
      <SourceContent item={item} />
      {checks.map((c) => (
        <p
          className={
            c.status === "UNSUPPORTED" || c.status === "INDETERMINATE"
              ? "warning"
              : ""
          }
          key={c.claim_id}
        >
          {c.status} · source correspondence {c.source_correspondence} ·{" "}
          {c.issue_codes.join(", ")}
        </p>
      ))}
      {!checks.length && (
        <p>
          Clinical entailment unconfirmed; inspect the deterministic report. A
          citation ID is not medical verification.
        </p>
      )}
      {item.graph_relationships.length ? (
        <Link
          to={`/operations?run=${packet.workflow_id}&evidence=${encodeURIComponent(item.evidence_id)}`}
        >
          Inspect real patient retrieval relationships
        </Link>
      ) : (
        <p>
          {item.retrieval_methods.includes("vector")
            ? "Vector-retrieved evidence; no graph traversal recorded."
            : "No graph path recorded."}
        </p>
      )}
      <button className="secondary" onClick={() => setOpen(!open)}>
        {open ? "Close" : "Inspect"} original authorized source
      </button>
      {open && <PatientSource item={item} />}
      <details>
        <summary>Provenance and retrieval-channel contributions</summary>
        <Json
          value={{
            source: item.source,
            contributions: item.contributions,
            graph_relationships: item.graph_relationships,
          }}
        />
      </details>
    </details>
  );
}
export function PatientEvidenceInspector({
  packet,
}: {
  packet: ClinicalReviewPacket;
}) {
  return (
    <Panel
      title="Evidence package"
      description="Patient observations and clinical notes are separate from external medical references and generated hypotheses."
    >
      {(
        ["structured_clinical_data", "unstructured_clinical_text"] as const
      ).map((modality) => (
        <section key={modality}>
          <h3>
            {modality === "structured_clinical_data"
              ? "Patient observations"
              : "Clinical notes"}
          </h3>
          {packet.evidence
            .filter((item) => item.modality === modality)
            .map((item) => (
              <EvidenceItem
                key={item.evidence_id}
                item={item}
                packet={packet}
              />
            ))}
        </section>
      ))}
    </Panel>
  );
}

// This is a view of authentic retrieved records, separate from model-selected excerpts.
export function RecordedFacts({ evidence }: { evidence: RetrievedEvidence[] }) {
  const facts = evidence.filter(
    (item) =>
      item.structured_fact !== null && item.source.record_type !== "encounter",
  );
  if (!facts.length)
    return (
      <Panel title="Recorded patient facts">
        <p>
          No structured findings were supplied in this bounded evidence package.
        </p>
      </Panel>
    );
  return (
    <Panel
      title="Recorded patient facts"
      description="Source-linked records from this run. Conflicting values remain separate; this is not a complete chart."
    >
      {facts.map((item) => (
        <section key={item.evidence_id} className="evidence">
          <h3>{item.source.record_type.replaceAll("_", " ")}</h3>
          <p>
            Clinical date:{" "}
            {item.timestamp
              ? `${date(item.timestamp)} (${item.timestamp})`
              : "Unknown"}
          </p>
          <ClinicalFact fact={item.structured_fact ?? {}} />
          <a href={`#evidence-${item.evidence_id}`}>
            Inspect source {item.evidence_id.slice(0, 8)}
          </a>
        </section>
      ))}
    </Panel>
  );
}
