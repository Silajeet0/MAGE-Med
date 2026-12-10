import { expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { FindingContent, clinicalLabel, runLabel } from "./clinical-display";

it("renders saved structured quotations as labeled fields without changing values or uncertainty", () => {
  const html = renderToStaticMarkup(
    <FindingContent
      quote={JSON.stringify({
        code: { display: "HbA1c", code: "4548-4" },
        value_quantity: { value: 0, unit: "%" },
        reference_range: [{ low: 4, high: 6 }],
        status: "preliminary",
        negated: false,
      })}
    />,
  );
  expect(html).toContain("<dt>Value quantity</dt>");
  expect(html).toContain("HbA1c");
  expect(html).toContain("4548-4");
  expect(html).toContain("<dd>0</dd>");
  expect(html).toContain("<dd>%</dd>");
  expect(html).toContain("Reference range");
  expect(html).toContain("preliminary");
  expect(html).toContain("<dd>No</dd>");
  expect(html).toContain("Exact cited source quotation");
});
it("flags old disclaimer-only excerpts and preserves clinical negation verbatim", () => {
  const html = renderToStaticMarkup(
    <FindingContent quote="SYNTHETIC NOTE — FICTIONAL TEST DATA, NOT CLINICIAN-AUTHORED." />,
  );
  expect(html).toContain("No clinical finding was selected");
  expect(html).toContain("Original saved excerpt");
  const text = renderToStaticMarkup(
    <FindingContent quote="Patient denies penicillin allergy." />,
  );
  expect(text).toContain("Patient denies penicillin allergy.");
  expect(text).not.toContain("No clinical finding was selected");
});
it("separates closed review decisions from execution failures without changing stored states", () => {
  expect(runLabel("FAILED", "review_revision_requested")).toBe(
    "Revision requested",
  );
  expect(runLabel("FAILED", "review_rejected")).toBe("Packet rejected");
  expect(runLabel("FAILED", "a2a_unavailable")).toBe("FAILED");
  expect(clinicalLabel("potential_measurement_conflict")).toContain(
    "Compare values, units and dates",
  );
});

it("keeps a supplied quantity comparator and clinical source text in readable headlines", () => {
  const html = renderToStaticMarkup(
    <FindingContent
      quote={JSON.stringify({
        code: { display: "Synthetic measurement" },
        value_quantity: { comparator: "<", value: 7.2, unit: "%" },
      })}
    />,
  );
  expect(html).toContain("Synthetic measurement: &lt;7.2 %");
  const clinical = renderToStaticMarkup(
    <FindingContent quote="SYNTHETIC PATIENT DENIES PENICILLIN ALLERGY." />,
  );
  expect(clinical).toContain("SYNTHETIC PATIENT DENIES PENICILLIN ALLERGY.");
  expect(clinical).not.toContain("No clinical finding was selected");
});
