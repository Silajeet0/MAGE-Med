import type { WorkflowObservation, ExecutionTrace } from "@mage-med/contracts";
import { Badge, Json, date } from "./ui";
export function ExecutionTimeline({
  observation,
  trace,
}: {
  observation: WorkflowObservation;
  trace: ExecutionTrace[];
}) {
  const spans = observation.spans.filter((s) => s.stage !== "execution");
  const longest = Math.max(1, ...spans.map((s) => s.duration_ms ?? 0));
  return (
    <section aria-label="Persisted execution timeline">
      <h3>Actual execution stages</h3>
      <p>
        Only recorded stages are shown. Missing events are not assumed
        successful or skipped. Delayed human review is separate from inference.
      </p>
      <dl className="run-metadata">
        <dt>Executed model</dt>
        <dd>{observation.parameters.llm_model ?? "Not reported"}</dd>
        <dt>Reference corpus</dt>
        <dd>
          {observation.parameters.reference_corpus ?? "Not selected"} /{" "}
          {observation.parameters.reference_version ?? "Not reported"}
        </dd>
        <dt>Retrieval mode</dt>
        <dd>
          {observation.parameters.retrieval_mode ??
            "See patient retrieval configuration"}
        </dd>
        <dt>Tracking</dt>
        <dd>{observation.tracking_status}</dd>
      </dl>
      <ol className="execution-timeline">
        {spans.map((span) => {
          const event =
            trace.find((e) => e.timestamp === span.started_at) ??
            (span.mcp_call_id
              ? trace.find((e) => e.mcp_call_id === span.mcp_call_id)
              : undefined);
          const state =
            span.error_category === "dependency"
              ? "Blocked dependency"
              : span.outcome;
          return (
            <li
              key={span.span_id}
              className={`execution-stage state-${span.outcome}`}
            >
              <div
                className="execution-bar"
                style={{
                  width: `${Math.max(1, (100 * (span.duration_ms ?? 0)) / longest)}%`,
                }}
              />
              <details>
                <summary>
                  <strong>
                    {event?.agent?.replaceAll("_", " ") ??
                      span.stage.replaceAll("_", " ")}
                  </strong>{" "}
                  · <Badge>{state}</Badge> ·{" "}
                  {span.duration_ms == null
                    ? "Duration unavailable"
                    : `${Math.round(span.duration_ms)} ms`}
                </summary>
                <p>
                  {date(span.started_at)} →{" "}
                  {span.ended_at ? date(span.ended_at) : "Not finished"}
                </p>
                <p>
                  Tool{" "}
                  {event?.mcp_tool ??
                    event?.tool ??
                    event?.operation ??
                    "Not applicable"}{" "}
                  · protocol {event?.transport ?? "local / ledger"} · attempt{" "}
                  {span.attempt ?? 1}
                </p>
                {span.error_category && (
                  <p role="status" className="error">
                    {span.error_category}
                  </p>
                )}
                <Json value={span} />
              </details>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
