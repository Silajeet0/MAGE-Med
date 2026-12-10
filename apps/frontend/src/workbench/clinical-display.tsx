import type { RetrievedEvidence } from "@mage-med/contracts";
import { Json, date } from "./ui";

const messages: Record<string, string> = {
  clinical_review_required: "A clinician must review these findings.",
  source_content_unverified: "Source content has not been clinically verified.",
  limited_retrieval_context:
    "Only a limited selection of records was retrieved.",
  potential_conflicts_unverified: "Potential conflicts have not been resolved.",
  bounded_context_not_complete_chart:
    "The context contains only part of the chart.",
  bounded_retrieval_not_complete_chart:
    "Retrieval does not cover the complete chart.",
  complete_chart_not_verified: "The complete chart has not been verified.",
  external_reference_corpus_not_available:
    "This patient-evidence step did not assess external references.",
  reference_guidelines_not_supplied:
    "Clinical guidelines were not supplied to this step.",
  independent_clinician_assessment_required:
    "An independent clinician assessment is required.",
  incomplete_evidence_context: "The evidence context is incomplete.",
  potential_measurement_conflict:
    "Recorded measurements may conflict. Compare values, units and dates.",
  potential_text_conflict:
    "Notes may conflict. Compare the original statements and dates.",
  duplicate_claim:
    "The same source assertion appears more than once in this packet.",
};
export function clinicalLabel(code: string): string {
  return messages[code] ?? code.replaceAll("_", " ").replaceAll(":", ": ");
}
export function runLabel(status: string, error: string | null): string {
  if (status === "FAILED" && error === "review_revision_requested")
    return "Revision requested";
  if (status === "FAILED" && error === "review_rejected")
    return "Packet rejected";
  return status;
}
function label(key: string): string {
  return key.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
}
function FieldValue({ value }: { value: unknown }) {
  if (value === null || value === undefined) return <span>Not supplied</span>;
  if (Array.isArray(value))
    return (
      <ul>
        {value.map((v, i) => (
          <li key={i}>
            <FieldValue value={v} />
          </li>
        ))}
      </ul>
    );
  if (typeof value === "object")
    return (
      <dl className="clinical-fields">
        {Object.entries(value)
          .filter(([, v]) => v !== null)
          .map(([k, v]) => (
            <div key={k}>
              <dt>{label(k)}</dt>
              <dd>
                <FieldValue value={v} />
              </dd>
            </div>
          ))}
      </dl>
    );
  return (
    <>{typeof value === "boolean" ? (value ? "Yes" : "No") : String(value)}</>
  );
}
function suppliedHeadline(fact: Record<string, unknown>): string | null {
  const concept =
    fact.code ?? fact.substance ?? fact.medication ?? fact.encounter_type;
  if (!concept || typeof concept !== "object" || Array.isArray(concept))
    return null;
  const fields = concept as Record<string, unknown>;
  const name = fields.display ?? fields.text ?? fields.code;
  if (typeof name !== "string") return null;
  const quantity = fact.value_quantity;
  if (quantity && typeof quantity === "object" && !Array.isArray(quantity)) {
    const q = quantity as Record<string, unknown>;
    if (typeof q.value === "number" || typeof q.value === "string") {
      const comparator = typeof q.comparator === "string" ? q.comparator : "";
      const unit = typeof q.unit === "string" ? ` ${q.unit}` : "";
      return `${name}: ${comparator}${q.value}${unit}`;
    }
  }
  return typeof fact.value_text === "string"
    ? `${name}: ${fact.value_text}`
    : name;
}
export function ClinicalFact({ fact }: { fact: Record<string, unknown> }) {
  // Presentation only: never infer an interpretation, convert a unit or change a value.
  const metadata = new Set([
    "internal_id",
    "patient_id",
    "encounter_id",
    "source_artifact_id",
    "import_manifest_id",
    "source_locator",
    "source_resource_type",
    "source_resource_id",
    "schema_version",
    "modality",
    "provenance",
    "imported_at",
  ]);
  const fields = Object.fromEntries(
    Object.entries(fact).filter(
      ([k, v]) =>
        !metadata.has(k) && v !== null && !(Array.isArray(v) && !v.length),
    ),
  );
  return (
    <div className="clinical-fact">
      {suppliedHeadline(fact) && (
        <p>
          <strong>{suppliedHeadline(fact)}</strong>
        </p>
      )}
      <FieldValue value={fields} />
    </div>
  );
}
export function SourceContent({ item }: { item: RetrievedEvidence }) {
  return (
    <>
      <p className="muted">
        Source date:{" "}
        {item.timestamp
          ? `${date(item.timestamp)} (${item.timestamp})`
          : "Unknown"}
      </p>
      {item.content !== null ? (
        <p className="source-text">{item.content}</p>
      ) : (
        <ClinicalFact fact={item.structured_fact ?? {}} />
      )}
      <details>
        <summary>Original source fields and provenance</summary>
        <Json value={item} />
      </details>
    </>
  );
}
export function FindingContent({ quote }: { quote: string }) {
  let value: unknown;
  try {
    value = JSON.parse(quote);
  } catch {
    value = null;
  }
  if (value && typeof value === "object" && !Array.isArray(value)) {
    return (
      <>
        <ClinicalFact fact={value as Record<string, unknown>} />
        <details>
          <summary>Exact cited source quotation</summary>
          <pre>{quote}</pre>
        </details>
      </>
    );
  }
  if (
    /^SYNTHETIC(?: FICTIONAL TEST DATA| NOTE [—–-] (?:FICTIONAL TEST DATA, NOT CLINICIAN-AUTHORED|INTENTIONAL CONFLICT FOR TESTING|NEGATION TEST|OUTDATED TEST DATA))\.?$/.test(
      quote.trim(),
    )
  ) {
    return (
      <>
        <p className="warning">
          This saved excerpt contains only a synthetic-data label. No clinical
          finding was selected here. Start a new run after updating the backend.
        </p>
        <details>
          <summary>Original saved excerpt</summary>
          <p>{quote}</p>
        </details>
      </>
    );
  }
  return <p className="source-text">{quote}</p>;
}
