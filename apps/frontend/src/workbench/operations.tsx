import { useSearchParams } from "react-router-dom";
import { PatientPicker } from "./patient";
import { useSession } from "./session";
import { useResource, Panel, State, Badge, Json, date } from "./ui";
import { ServiceHealth } from "./overview";
function PatientOperations() {
  const { api, patient } = useSession();
  const [params, setParams] = useSearchParams();
  const run = params.get("run") ?? "";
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
      <div className="two-column">
        <Panel
          title="Patient graph projection"
          description="Bounded graph JSON inspection. Interactive spatial graph layout is deferred; no nodes are invented."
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
