import { Link } from "react-router-dom";
import type { ClinicalReviewPacket } from "@mage-med/contracts";
import { Panel, Badge, Json, date } from "./ui";

export function ReferenceInspector({
  packet,
}: {
  packet: ClinicalReviewPacket;
}) {
  const evidence = packet.evidence_package?.external_reference_evidence;
  if (!evidence?.length) return null;
  const analysis = packet.generation.reference_analysis;
  const verification = packet.verification.reference_report;
  return (
    <Panel
      title="External biomedical evidence"
      description="Reference knowledge does not establish a patient finding. Clinical applicability requires review."
    >
      {analysis?.external_evidence.map((finding, index) => (
        <blockquote key={index}>
          <p>{finding.quote}</p>
          <a href={`#reference-${finding.citation_id}`}>
            Source {finding.citation_id}
          </a>
        </blockquote>
      ))}
      {analysis?.candidate_explanations.map((candidate, index) => (
        <section key={index}>
          <Badge>Unverified applicability — not a diagnosis</Badge>
          <p>{candidate.interpretation.replaceAll("_", " ")}</p>
          <a href={`#evidence-${candidate.patient_citation_id.slice(4)}`}>
            Recorded patient evidence
          </a>{" "}
          <a href={`#reference-${candidate.reference_citation_id}`}>
            External reference
          </a>
        </section>
      ))}
      {evidence.map((item) => (
        <article key={item.evidence_id} id={`reference-${item.evidence_id}`}>
          <h3>{item.title}</h3>
          <Badge>{item.support_status}</Badge>
          {verification?.claims
            .filter((c) => c.citation_ids.includes(item.evidence_id))
            .map((c) => (
              <p
                key={c.claim_id}
                className={
                  c.status === "UNSUPPORTED" || c.status === "INDETERMINATE"
                    ? "warning"
                    : ""
                }
              >
                {c.status} · source correspondence {c.source_correspondence};
                clinical applicability remains unconfirmed.
              </p>
            ))}
          {item.graph_paths?.length ? (
            <Link
              to={`/operations?run=${packet.workflow_id}&evidence=${encodeURIComponent(item.evidence_id)}`}
            >
              Highlight actual reference retrieval path
            </Link>
          ) : (
            <p>
              {item.contributions?.some((c) => c.method === "vector")
                ? "Vector-retrieved evidence; no graph traversal recorded."
                : "No graph retrieval path recorded."}
            </p>
          )}
          <p>
            {item.source_organization} ·{" "}
            <a href={item.source_url} target="_blank" rel="noreferrer">
              Original source
            </a>
          </p>
          <p>
            Corpus {item.corpus_id} / {item.corpus_version}; document{" "}
            {item.document_version}
          </p>
          <p>
            Publication: {item.publication_date ?? "Unknown"}; source updated:{" "}
            {item.source_updated_date ?? "Unknown"}; retrieved:{" "}
            {date(item.retrieved_at)}
          </p>
          <blockquote>{item.excerpt}</blockquote>
          <small>
            Original character offsets {item.original_start_offset}–
            {item.original_end_offset}; section {item.section ?? "Not supplied"}
            ; license {item.license}
          </small>
          <code>Content SHA-256: {item.source_content_sha256}</code>
          <details>
            <summary>Source metadata and retrieval contributions</summary>
            <Json
              value={{
                citation_id: item.evidence_id,
                document_id: item.document_id,
                chunk_id: item.chunk_id,
                provenance: item.provenance,
                contributions: item.contributions,
              }}
            />
          </details>
          {(item.graph_paths?.length ?? 0) > 0 && (
            <details>
              <summary>
                Actual reference graph paths ({item.graph_paths?.length ?? 0})
              </summary>
              <Json value={item.graph_paths} />
            </details>
          )}
          <ul>
            {item.applicability_limitations.map((limitation, index) => (
              <li key={index}>{limitation}</li>
            ))}
          </ul>
        </article>
      ))}
      {analysis?.contradictory_evidence.length ? (
        <details>
          <summary>Potential contradictory evidence</summary>
          <Json value={analysis.contradictory_evidence} />
        </details>
      ) : null}
      {verification && (
        <details open>
          <summary>Mixed-source verification — human review required</summary>
          <Badge>{verification.reference_integrity}</Badge>
          <Json value={verification} />
        </details>
      )}
    </Panel>
  );
}
