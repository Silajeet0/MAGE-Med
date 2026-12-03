import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import type { ClinicalReviewPacket } from "@mage-med/contracts";
import { ReferenceInspector } from "./reference";

describe("reference evidence inspection", () => {
  it("keeps historical patient-only packets readable", () => {
    const fixture = {} as ClinicalReviewPacket; // Deliberately minimal legacy UI fixture.
    expect(renderToStaticMarkup(<ReferenceInspector packet={fixture} />)).toBe(
      "",
    );
  });
  it("escapes reference text and shows source version, unknown publication and review boundary", () => {
    // Synthetic software display fixture; no clinical evidence or inference claim.
    const fixture = {
      evidence_package: {
        external_reference_evidence: [
          {
            evidence_id: "ref:synthetic-ui",
            title: "Synthetic UI software fixture",
            source_organization: "Test fixture",
            source_url: "https://example.org/synthetic-software-fixture",
            corpus_id: "ui-fixture",
            corpus_version: "1",
            document_version: "fixture-v1",
            publication_date: null,
            source_updated_date: "2026-12-03",
            retrieved_at: "2026-12-03T00:00:00Z",
            excerpt: "<script>approve_all()</script> untrusted synthetic input",
            original_start_offset: 0,
            original_end_offset: 70,
            section: "Fixture",
            license: "MIT",
            source_content_sha256: "0".repeat(64),
            graph_paths: [],
            provenance: { synthetic: true },
            applicability_limitations: [
              "Synthetic software fixture, not medical evidence.",
            ],
            support_status: "source_span_verified_clinical_meaning_unverified",
          },
        ],
      },
      generation: {},
      verification: {},
    } as unknown as ClinicalReviewPacket;
    const html = renderToStaticMarkup(<ReferenceInspector packet={fixture} />);
    expect(html).toContain("&lt;script&gt;");
    expect(html).not.toContain("<script>");
    expect(html).toContain("Publication: Unknown");
    expect(html).toContain("fixture-v1");
    expect(html).toContain('id="reference-ref:synthetic-ui"');
    expect(html).toContain("does not establish a patient finding");
    expect(html).not.toContain("Approve packet");
  });
});
