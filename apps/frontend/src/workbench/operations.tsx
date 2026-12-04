import { GraphExplorer } from "./graph";
import { ExecutionTimeline } from "./execution";
import type { OperationsSummary } from "@mage-med/contracts";
import { useSearchParams } from "react-router-dom";
import { PatientPicker } from "./patient";
import { useSession } from "./session";
import { useResource, Panel, State, Badge, Json, date } from "./ui";
import { ServiceHealth } from "./overview";
export function RuntimeMeasurements({
  summary,
}: {
  summary: OperationsSummary;
}) {
  return (
    <>
      <p>
        {summary.sample_count} runs · {date(summary.window_start)} to{" "}
        {date(summary.window_end)}
      </p>
      <p>
        {summary.latency_sample_count} latency samples · mean{" "}
        {summary.mean_latency_ms == null
          ? "Unavailable"
          : `${Math.round(summary.mean_latency_ms)} ms`}{" "}
        · p95{" "}
        {summary.p95_latency_ms == null
          ? "Insufficient samples"
          : `${Math.round(summary.p95_latency_ms)} ms`}
      </p>
      <p>
        {summary.legacy_untracked_count} historical runs have no R6 tracking
        delivery record.
        {summary.truncated && " Bounded sample; additional runs excluded."}
      </p>
      <Json
        value={{
          outcomes: summary.outcomes,
          counts: summary.counts,
          tracking: summary.tracking,
        }}
      />
    </>
  );
}
function PatientOperations() {
  const { api, patient } = useSession();
  const [params, setParams] = useSearchParams();
  const run = params.get("run") ?? "";
  const statistics = useResource(
    `operational-statistics:${patient}`,
    (s) => api.operations(patient, s),
    5000,
  );
  const lineage = useResource(
    `lineage:${patient}:${run}`,
    (s) => (run ? api.lineage(patient, run, s) : Promise.resolve(null)),
    run ? 3000 : 0,
  );
  const graph = useResource(`graph:${patient}`, (s) => api.graph(patient, s));
  const runs = useResource(`operations-runs:${patient}`, (s) =>
    api.runs(patient, s),
  );
  const trace = useResource(
    `trace:${patient}:${run}`,
    (s) => (run ? api.trace(patient, run, s) : Promise.resolve([])),
    run ? 3000 : 0,
  );
  return (
    <>
      <GraphExplorer
        key={`${patient}:${run}`}
        workflow={run}
        citation={params.get("evidence") ?? ""}
      />
      <Panel
        title="Workflow measurements"
        description="Persisted executions for this authorized patient. Percentiles require at least five measured executions; source correspondence is not clinical accuracy."
      >
        <State {...statistics}>
          {statistics.data && <RuntimeMeasurements summary={statistics.data} />}
        </State>
      </Panel>
      {run && (
        <Panel
          title="Execution lineage & tracking"
          description="Opaque request, stage, protocol, inference and review IDs. Review is a separate delayed event, never automatic approval."
        >
          <State {...lineage}>
            {lineage.data && (
              <>
                <ExecutionTimeline
                  observation={lineage.data}
                  trace={trace.data ?? []}
                />
                <Badge>{lineage.data.tracking_status}</Badge>
                {lineage.data.tracking_error && (
                  <p role="status">{lineage.data.tracking_error}</p>
                )}
                <p>
                  MLflow run IDs:{" "}
                  {Object.entries(lineage.data.mlflow_runs)
                    .map(([phase, id]) => `${phase}: ${id}`)
                    .join(" · ") || "No recorded run"}
                </p>
                <p>
                  Use the local MlflowClient instructions in docs/MLOPS.md to
                  inspect these IDs.
                </p>
                <div className="table-scroll">
                  <table>
                    <caption className="sr-only">
                      Persisted execution lineage
                    </caption>
                    <thead>
                      <tr>
                        <th>Stage / outcome</th>
                        <th>Span / parent</th>
                        <th>Time / duration</th>
                        <th>Related execution</th>
                      </tr>
                    </thead>
                    <tbody>
                      {lineage.data.spans.map((span) => (
                        <tr key={span.span_id}>
                          <td>
                            {span.stage}
                            <small>{span.outcome}</small>
                          </td>
                          <td>
                            {span.span_id}
                            <small>{span.parent_id ?? "Root"}</small>
                          </td>
                          <td>
                            {date(span.started_at)}
                            <small>
                              {span.duration_ms == null
                                ? "Running / unavailable"
                                : `${Math.round(span.duration_ms)} ms`}
                            </small>
                          </td>
                          <td>
                            {span.mcp_call_id ??
                              span.a2a_task_id ??
                              span.inference_id ??
                              span.verification_report_id ??
                              span.review_event_id ??
                              span.agent_task_id ??
                              "—"}
                            <small>{span.error_category}</small>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </State>
        </Panel>
      )}
      <div className="two-column">
        <Panel
          title="Patient graph projection"
          description="Legacy bounded patient graph table retained alongside the interactive view; no nodes are invented."
        >
          <State {...graph} empty={!graph.data?.nodes.length}>
            <p>
              {graph.data?.nodes.length} returned nodes ·{" "}
              {graph.data?.links.length} links · max {graph.data?.limit} nodes
            </p>
            <div className="table-scroll">
              <table>
                <caption className="sr-only">Patient graph nodes</caption>
                <thead>
                  <tr>
                    <th>Node</th>
                    <th>Tier</th>
                    <th>Assertion</th>
                  </tr>
                </thead>
                <tbody>
                  {graph.data?.nodes.map((n) => (
                    <tr key={n.id}>
                      <td>
                        {n.kind}
                        <small>{n.id}</small>
                      </td>
                      <td>{n.tier}</td>
                      <td>{n.assertion_type}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <details>
              <summary>Real graph links and source IDs</summary>
              <Json value={graph.data} />
            </details>
          </State>
        </Panel>
        <Panel
          title="Run trace selection"
          description="Select an actual patient run to inspect persisted agent and protocol events."
        >
          <State {...runs} empty={!runs.data?.items.length}>
            <label>
              Run
              <select
                aria-label="Trace run"
                value={run}
                onChange={(e) =>
                  setParams(e.target.value ? { run: e.target.value } : {})
                }
              >
                <option value="">Select a run</option>
                {runs.data?.items.map((r) => (
                  <option
                    value={r.context.workflow_id}
                    key={r.context.workflow_id}
                  >
                    {r.status} · {r.context.workflow_id.slice(0, 8)} ·{" "}
                    {r.workflow_name}
                  </option>
                ))}
              </select>
            </label>
          </State>
          <p className="muted">
            MCP is a scoped read transport. A2A delegates only the Medical
            Evidence role. The harness owns policy, budgets and review.
          </p>
        </Panel>
      </div>
      {run && (
        <Panel
          title="Agents, MCP & A2A trace"
          description="Persisted events, not simulated animations or inferred task progress."
        >
          <State {...trace} empty={!trace.data?.length}>
            {trace.data && (
              <div className="trace-summary">
                <Badge>{trace.data.length} recorded events</Badge>
                <Badge>
                  {
                    trace.data.filter((e) => e.event === "mcp_server_call")
                      .length
                  }{" "}
                  MCP server calls
                </Badge>
                <Badge>
                  {trace.data.filter((e) => e.event.startsWith("a2a_")).length}{" "}
                  A2A events
                </Badge>
              </div>
            )}
            <div className="table-scroll">
              <table>
                <caption className="sr-only">Immutable workflow trace</caption>
                <thead>
                  <tr>
                    <th>Sequence / time</th>
                    <th>Event</th>
                    <th>Agent or tool</th>
                    <th>Task / outcome</th>
                  </tr>
                </thead>
                <tbody>
                  {trace.data?.map((e) => (
                    <tr key={e.sequence}>
                      <td>
                        {e.sequence}
                        <small>{date(e.timestamp)}</small>
                      </td>
                      <td>
                        {e.event}
                        <small>{e.state}</small>
                      </td>
                      <td>
                        {e.agent ??
                          e.mcp_tool ??
                          e.tool ??
                          e.operation ??
                          "Harness"}
                      </td>
                      <td>
                        {e.error_code ?? e.a2a_state ?? "Recorded"}
                        {e.a2a_task_id && <small>Task {e.a2a_task_id}</small>}
                        {e.elapsed_ms != null && (
                          <small>{Math.round(e.elapsed_ms)} ms</small>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </State>
        </Panel>
      )}
    </>
  );
}
export function Operations() {
  const { patient } = useSession();
  return (
    <>
      <ServiceHealth />
      <PatientPicker />
      {patient ? (
        <PatientOperations key={patient} />
      ) : (
        <p className="empty">
          Select a patient to inspect graph metadata and workflow traces.
        </p>
      )}
    </>
  );
}
