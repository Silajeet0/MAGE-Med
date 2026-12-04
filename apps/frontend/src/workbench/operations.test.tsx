import { expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import type { OperationsSummary } from "@mage-med/contracts";
import { RuntimeMeasurements } from "./operations";
import { ApiClient } from "../api/client";

it("shows actual measurement counts and insufficient percentile samples", () => {
  const summary: OperationsSummary = {
    window_start: "2026-12-03T00:00:00Z",
    window_end: "2026-12-03T01:00:00Z",
    sample_count: 2,
    legacy_untracked_count: 1,
    truncated: false,
    outcomes: { AWAITING_REVIEW: 1, FAILED: 1 },
    counts: { mcp_calls: 6 },
    latency_sample_count: 2,
    mean_latency_ms: 1234,
    p50_latency_ms: null,
    p95_latency_ms: null,
    tracking: { degraded: 1, not_recorded: 1 },
  };
  const html = renderToStaticMarkup(<RuntimeMeasurements summary={summary} />);
  expect(html).toContain("2 latency samples");
  expect(html).toContain("1234 ms");
  expect(html).toContain("Insufficient samples");
  expect(html).toContain("degraded");
  expect(html).toContain("historical runs have no");
  expect(html).not.toContain("accuracy");
});

it("scopes operational summary and lineage requests to the selected patient", async () => {
  const calls: { path: string; scope: string | null }[] = [];
  const api = new ApiClient(
    "test-token",
    () => {},
    async (input, options) => {
      calls.push({
        path: String(input),
        scope: new Headers(options?.headers).get("X-Patient-Scope"),
      });
      return new Response(JSON.stringify({}), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    },
  );
  const signal = new AbortController().signal;
  await api.operations("synthetic-a", signal);
  await api.lineage("synthetic-b", "run-b", signal);
  expect(calls[0]).toEqual({
    path: "/api/v1/patients/synthetic-a/operations?hours=24",
    scope: "synthetic-a",
  });
  expect(calls[1]).toEqual({
    path: "/api/v1/patients/synthetic-b/runs/run-b/lineage",
    scope: "synthetic-b",
  });
});
