import { expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import cytoscape from "cytoscape";
import { graphElements, EdgeInspector } from "./graph";
import { ExecutionTimeline } from "./execution";
import type {
  ExplorerNode,
  ExplorerEdge,
  WorkflowObservation,
} from "@mage-med/contracts";

const nodes: ExplorerNode[] = [
  {
    id: "synthetic-node-a",
    kind: "Observation",
    tier: "temporal_patient_facts",
    label: "<script>synthetic software fixture</script>",
    assertion_type: "observed",
    verification_status: "UNVERIFIED",
    source_artifact_id: "synthetic-source",
    properties: {},
  },
  {
    id: "synthetic-node-b",
    kind: "ClinicalConcept",
    tier: "biomedical_concepts",
    label: "Software fixture concept",
    assertion_type: "extracted",
    verification_status: "UNVERIFIED",
    source_artifact_id: "synthetic-reference",
    properties: {},
  },
];
const edge: ExplorerEdge = {
  id: "synthetic-edge",
  source: nodes[0]!.id,
  target: nodes[1]!.id,
  relationship_type: "ASSOCIATED_WITH",
  assertion_type: "extracted",
  verification_status: "UNVERIFIED",
  provenance_id: "synthetic-provenance",
  source_artifact_id: "synthetic-reference",
  properties: {},
  causal: false,
};
it("uses only returned nodes/endpoints and genuine Cytoscape selection/viewport APIs", () => {
  const cy = cytoscape({
    headless: true,
    elements: graphElements(nodes, [
      edge,
      { ...edge, id: "foreign", target: "not-returned" },
    ]),
  });
  expect(cy.nodes().length).toBe(2);
  expect(cy.edges().length).toBe(1);
  cy.getElementById(edge.id).select();
  expect(cy.$(":selected").id()).toBe(edge.id);
  cy.zoom(1.5);
  cy.pan({ x: 20, y: 30 });
  expect(cy.zoom()).toBe(1.5);
  expect(cy.pan().x).toBe(20);
  expect(cy.nodes()[0]!.data("label")).toContain("<script>");
  cy.destroy();
});
it("makes association direction, extraction and noncausality explicit", () => {
  const html = renderToStaticMarkup(<EdgeInspector edge={edge} />);
  expect(html).toContain("never causation");
  expect(html).toContain("extracted");
  expect(html).toContain("synthetic-node-a");
});
it("shows actual failure/retry events and no predetermined successful stages", () => {
  const observation = {
    workflow_id: "synthetic-run",
    trace_id: "synthetic-trace",
    revision: 1,
    state: "FAILED",
    synthetic: true,
    parameters: {},
    metrics: {},
    tracking_status: "degraded",
    mlflow_runs: {},
    spans: [
      {
        span_id: "test-failure",
        parent_id: "synthetic-run",
        stage: "agent",
        started_at: "2026-12-03T00:00:00Z",
        ended_at: "2026-12-03T00:00:01Z",
        duration_ms: 1000,
        outcome: "failed",
        error_category: "dependency",
        attempt: 2,
      },
      {
        span_id: "test-retry",
        parent_id: "synthetic-run",
        stage: "retry",
        started_at: "2026-12-03T00:00:01Z",
        outcome: "failed",
        duration_ms: 0,
        attempt: 1,
      },
    ],
  } as WorkflowObservation;
  const html = renderToStaticMarkup(
    <ExecutionTimeline observation={observation} trace={[]} />,
  );
  expect(html).toContain("Blocked dependency");
  expect(html).toContain("retry");
  expect(html).toContain("attempt 2");
  expect(html).not.toContain("Clinical Context Agent");
  expect(html).toContain("Not reported");
});
