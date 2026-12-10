import { runLabel } from "./clinical-display";
import { Link } from "react-router-dom";
import { PatientPicker, PatientSummaryCard } from "./patient";
import { useSession } from "./session";
import { Panel, State, Badge, useResource, date } from "./ui";
export function ServiceHealth() {
  const { api } = useSession();
  const health = useResource("operational-health", (s) => api.health(s));
  const agents = useResource("agents-status", (s) => api.agents(s));
  const llm = useResource("llm-status", (s) => api.llm(s));
  return (
    <div className="service-grid">
      <Panel title="Operational store & graph">
        <State {...health}>
          {health.data?.components.map((c) => (
            <div className="service-row" key={c.name}>
              <strong>{c.name}</strong>
              <Badge>{c.status}</Badge>
              <small>{c.detail}</small>
            </div>
          ))}
        </State>
      </Panel>
      <Panel title="Agent & tool connections">
        <State {...agents}>
          <div className="service-row">
            <strong>Medical Evidence · A2A</strong>
            <Badge>{agents.data?.medical_evidence}</Badge>
          </div>
          <div className="service-row">
            <strong>Clinical Context · MCP</strong>
            <Badge>Scoped execution required</Badge>
            <small>
              Connectivity is established by actual authorized workflow calls.
              See the run trace for proof.
            </small>
          </div>
          <p className="muted">
            Local roles: {agents.data?.clinical_context} /{" "}
            {agents.data?.verification}
          </p>
        </State>
      </Panel>
      <Panel title="Local generation">
        <State {...llm}>
          <div className="service-row">
            <strong>{llm.data?.configured_model}</strong>
            <Badge>{llm.data?.status}</Badge>
            <small>
              {llm.data?.error_code ?? llm.data?.model_info?.provider}
            </small>
          </div>
        </State>
      </Panel>
    </div>
  );
}
export function RunList({ operations = false }: { operations?: boolean }) {
  const { api, patient } = useSession();
  const resource = useResource(
    `runs:${patient}`,
    (s) =>
      patient
        ? api.runs(patient, s)
        : Promise.resolve({ items: [], total: 0, limit: 20, offset: 0 }),
    5000,
  );
  if (!patient)
    return <p className="empty">Select a patient to view their runs.</p>;
  return (
    <State {...resource} empty={!resource.data?.items.length}>
      <div className="table-scroll">
        <table>
          <caption className="sr-only">Recent patient workflow runs</caption>
          <thead>
            <tr>
              <th>Run</th>
              <th>Created</th>
              <th>State</th>
              <th>Activity</th>
            </tr>
          </thead>
          <tbody>
            {resource.data?.items.map((run) => (
              <tr key={run.context.workflow_id}>
                <td>
                  <Link
                    to={`${operations ? "/operations" : "/assistant"}?run=${run.context.workflow_id}`}
                  >
                    {run.workflow_name}
                    <small>{run.context.workflow_id}</small>
                  </Link>
                </td>
                <td>{date(run.created_at)}</td>
                <td>
                  <Badge>{runLabel(run.status, run.error_code)}</Badge>
                  {run.error_code &&
                    !["review_revision_requested", "review_rejected"].includes(
                      run.error_code,
                    ) && <small className="error">{run.error_code}</small>}
                </td>
                <td>
                  {run.steps_used} steps · {run.tool_calls} calls
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">
        Showing up to 20 runs for this patient; total {resource.data?.total}.
      </p>
    </State>
  );
}
export function Overview() {
  const { api, user, patient } = useSession();
  const imports = useResource("imports", (s) =>
    user.role === "Admin" ? api.imports(s) : Promise.resolve(null),
  );
  return (
    <>
      <ServiceHealth />
      <div className="two-column">
        <Panel
          title="Dataset & imports"
          description="Operational metadata from the local import ledger."
        >
          {user.role !== "Admin" ? (
            <p className="empty">
              Import administration is restricted to Admin. Authorized patient
              sources remain available in Patient Explorer.
            </p>
          ) : (
            <State {...imports} empty={!imports.data?.items.length}>
              {imports.data?.items.map((i) => (
                <div className="import-row" key={i.import_id}>
                  <div>
                    <strong>{i.dataset_id}</strong>
                    <small>
                      Version {i.dataset_version} · {i.source_format}
                    </small>
                  </div>
                  <Badge>{i.synthetic ? "SYNTHETIC" : "Local data"}</Badge>
                  <Badge>{i.status}</Badge>
                </div>
              ))}
              <p className="muted">
                {imports.data?.total} imports · showing up to 10
              </p>
            </State>
          )}
        </Panel>
        <Panel
          title="Continue a patient review"
          description="Choose a patient to see real workflow activity."
        >
          <PatientPicker />
        </Panel>
      </div>
      {patient && (
        <>
          <PatientSummaryCard />
          <Panel title="Recent runs">
            <RunList />
          </Panel>
        </>
      )}
    </>
  );
}
