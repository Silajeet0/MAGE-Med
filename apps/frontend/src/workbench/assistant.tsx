import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import type {
  GroundedFinding,
  ReviewDecision,
  WorkflowView,
} from "@mage-med/contracts";
import { PatientPicker, PatientSummaryCard } from "./patient";
import { RunList } from "./overview";
import { ReferenceInspector } from "./reference";
import { useSession } from "./session";
import { useResource, State, Panel, Badge, Json, date } from "./ui";
export function active(status: string) {
  return ["PENDING", "RUNNING", "VERIFYING"].includes(status);
}
export function Finding({ finding }: { finding: GroundedFinding }) {
  return (
    <blockquote>
      <p>{finding.quote}</p>
      <a href={`#evidence-${finding.evidence_id}`}>
        Evidence {finding.evidence_id.slice(0, 8)}
      </a>
    </blockquote>
  );
}
export function ReviewControls({
  view,
  onSaved,
}: {
  view: WorkflowView;
  onSaved: () => void;
}) {
  const { api, user, patient } = useSession();
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const allowed = user.role === "Admin" || user.role === "Clinician";
  async function submit(decision: ReviewDecision["decision"]) {
    if (!view.review || !comment.trim()) return;
    setBusy(true);
    setError("");
    try {
      await api.review(patient, view.state.context.workflow_id, {
        review_id: view.review.review_id,
        decision,
        comment,
      });
      setComment("");
      onSaved();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Review failed");
    } finally {
      setBusy(false);
    }
  }
  return (
    <Panel
      title="Human review"
      description="A decision accepts or closes this research packet only. It does not validate a diagnosis or change patient records."
    >
      <p>
        Backend review: <Badge>{view.review?.status ?? "not requested"}</Badge>
      </p>
      {view.state.status === "AWAITING_REVIEW" &&
      view.review?.status === "pending" ? (
        allowed ? (
          <>
            <label>
              Review comment
              <textarea
                value={comment}
                onChange={(e) => setComment(e.target.value)}
                maxLength={4096}
                required
                placeholder="Record your research review and any concerns."
              />
            </label>
            <div className="actions">
              <button
                disabled={busy || !comment.trim()}
                onClick={() => void submit("APPROVE")}
              >
                Approve research packet
              </button>
              <button
                className="secondary"
                disabled={busy || !comment.trim()}
                onClick={() => void submit("REQUEST_REVISION")}
              >
                Request revision
              </button>
              <button
                className="danger"
                disabled={busy || !comment.trim()}
                onClick={() => void submit("REJECT")}
              >
                Reject packet
              </button>
            </div>
          </>
        ) : (
          <p className="warning">
            Your Researcher role cannot submit review decisions.
          </p>
        )
      ) : (
        <p className="muted">
          Review actions are available only for a pending backend review.
        </p>
      )}
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
    </Panel>
  );
}
export function RunPacket({
  view,
  onSaved,
}: {
  view: WorkflowView;
  onSaved: () => void;
}) {
  const { api, patient } = useSession();
  const packet = view.review_packet;
  const [historyRefresh, setHistoryRefresh] = useState(0);
  const history = useResource(
    `history:${patient}:${view.state.context.workflow_id}:${view.state.revision}:${historyRefresh}`,
    (s) => api.history(patient, view.state.context.workflow_id, s),
  );
  return (
    <div className="stack">
      <Panel
        title="Run status"
        description="Persisted state from the bounded harness."
      >
        <div className="row">
          <Badge>{view.state.status}</Badge>
          <span>
            {view.state.steps_used} steps · {view.state.tool_calls} tool calls ·{" "}
            {view.state.tokens_used} reported tokens
          </span>
        </div>
        <code>{view.state.context.workflow_id}</code>
        {view.state.error_code && (
          <p role="alert" className="error">
            {view.state.error_code} · No successful synthesis is claimed for
            this run.
          </p>
        )}
        <p className="muted">
          Updated {date(view.state.updated_at)} · Source snapshot{" "}
          {view.state.context.source_snapshot_sha256.slice(0, 16)}
        </p>
        <Link to={`/operations?run=${view.state.context.workflow_id}`}>
          Inspect agent and protocol trace
        </Link>
      </Panel>
      {packet ? (
        <>
          <Panel
            title="Evidence-linked synthesis"
            description="MODEL INFERRED · original generated output · clinical review required"
          >
            <div className="row">
              <Badge>
                {packet.synthetic ? "SYNTHETIC" : "Authorized local data"}
              </Badge>
              <Badge>{packet.generation.model_info.model}</Badge>
              <Badge>{packet.review_status}</Badge>
            </div>
            <h3>Patient summary</h3>
            {packet.generation.synthesis.patient_summary.map((f, i) => (
              <Finding key={i} finding={f} />
            ))}
            <h3>Relevant observations</h3>
            {packet.generation.synthesis.relevant_observations.map((f, i) => (
              <Finding key={i} finding={f} />
            ))}
            {packet.generation.synthesis.candidate_explanations.map((c, i) => (
              <section key={i}>
                <h3>Unverified hypothesis · not a diagnosis</h3>
                <Finding finding={c.candidate} />
                {c.basis.map((f, j) => (
                  <Finding key={j} finding={f} />
                ))}
              </section>
            ))}
            <h3>Potential contradictions</h3>
            {packet.generation.synthesis.contradictory_evidence.length ? (
              packet.generation.synthesis.contradictory_evidence.map((c, i) => (
                <div className="warning" key={i}>
                  <Finding finding={c.first} />
                  <Finding finding={c.second} />
                </div>
              ))
            ) : (
              <p className="muted">
                No model-reported conflict pair. Check the independent verifier
                flags below.
              </p>
            )}
            <h3>Uncertainty</h3>
            <ul>
              {packet.generation.synthesis.uncertainty.map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
            <details>
              <summary>Original generated artifact and model receipt</summary>
              <Json value={packet.generation} />
            </details>
          </Panel>
          <Panel
            title="Verification & gaps"
            description="Citation integrity is distinct from clinical factual validity."
          >
            <p>
              Reference integrity:{" "}
              <Badge>{packet.verification.reference_integrity}</Badge>
            </p>
            <p>
              Factual entailment:{" "}
              <Badge>{packet.verification.factual_entailment}</Badge>
            </p>
            <h3>Missing information</h3>
            <ul>
              {packet.missing_information.map((m) => (
                <li key={m}>{m}</li>
              ))}
            </ul>
            <h3>Verifier warnings</h3>
            {packet.verification_warnings.length ? (
              <ul className="warning">
                {packet.verification_warnings.map((flag, i) => (
                  <li key={i}>
                    {flag.code}
                    <small>
                      {flag.evidence_ids.map((id) => (
                        <a key={id} href={`#evidence-${id}`}>
                          Source {id.slice(0, 8)}{" "}
                        </a>
                      ))}
                    </small>
                  </li>
                ))}
              </ul>
            ) : (
              <p>No warning flags returned.</p>
            )}
            <p>
              Unsupported claims:{" "}
              {packet.unsupported_claim_ids.length
                ? packet.unsupported_claim_ids.join(", ")
                : "None flagged"}
            </p>
            <p>
              Claims requiring human review:{" "}
              {packet.human_review_claim_ids.length}
            </p>
            <details>
              <summary>Full deterministic report</summary>
              <Json value={packet.verification} />
            </details>
          </Panel>
          <Panel
            title="Evidence package"
            description="Patient-corpus evidence only; this is not external guideline knowledge."
          >
            {packet.evidence.map((item) => (
              <details
                className="evidence"
                id={`evidence-${item.evidence_id}`}
                key={item.evidence_id}
              >
                <summary>
                  {item.source.record_type} · {item.evidence_id.slice(0, 8)} ·{" "}
                  {item.retrieval_methods.join(" + ")}
                </summary>
                <p className="muted">
                  {item.source.source_locator} · {date(item.timestamp)}
                </p>
                {item.content ? (
                  <pre>{item.content}</pre>
                ) : (
                  <Json value={item.structured_fact} />
                )}
                <h4>Provenance and retrieval contributions</h4>
                <Json
                  value={{
                    source: item.source,
                    contributions: item.contributions,
                    graph_relationships: item.graph_relationships,
                  }}
                />
              </details>
            ))}
          </Panel>
        </>
      ) : (
        <Panel title="Synthesis">
          <p className="empty">
            {active(view.state.status)
              ? "Waiting for the actual model and verification result. This can take several minutes on CPU."
              : "No clinical review packet was produced. Inspect the run state and trace."}
          </p>
        </Panel>
      )}
      {packet && <ReferenceInspector packet={packet} />}
      <ReviewControls
        view={view}
        onSaved={() => {
          setHistoryRefresh(historyRefresh + 1);
          onSaved();
        }}
      />
      <Panel title="Immutable review history">
        <State {...history} empty={!history.data?.length}>
          {history.data?.map((h) => (
            <article className="history-item" key={h.review_id}>
              <Badge>{h.decision}</Badge>
              <p>{h.comment}</p>
              <small>
                {date(h.decided_at)} · Reviewer {h.reviewer_id}
              </small>
              <code>Artifact digest: {h.artifact_sha256}</code>
              {h.revision_of && <p>Revision of {h.revision_of}</p>}
            </article>
          ))}
        </State>
      </Panel>
    </div>
  );
}
function AssistantPatient() {
  const { api, patient } = useSession();
  const [params, setParams] = useSearchParams();
  const runId = params.get("run") ?? "";
  const [question, setQuestion] = useState("");
  const [includeReferences, setIncludeReferences] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);
  const resource = useResource(
    `run:${patient}:${runId}:${version}`,
    (s) => (runId ? api.run(patient, runId, s) : Promise.resolve(null)),
    runId ? 2000 : 0,
  );
  async function start() {
    setBusy(true);
    setError("");
    try {
      const revision =
        resource.data?.review?.status === "revision_requested"
          ? runId
          : undefined;
      const created = await api.create(
        patient,
        question,
        revision,
        includeReferences
          ? {
              corpus_id: "medlineplus-diabetes",
              corpus_version: "1.0.0",
              mode: "hybrid",
            }
          : undefined,
      );
      setParams({ run: created.context.workflow_id });
      await api.start(patient, created.context.workflow_id);
      setVersion((v) => v + 1);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Workflow could not start");
    } finally {
      setBusy(false);
    }
  }
  async function cancel() {
    if (!runId) return;
    setBusy(true);
    try {
      await api.cancel(patient, runId);
      setVersion((v) => v + 1);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Cancellation failed");
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <PatientSummaryCard />
      <div className="assistant-grid">
        <div className="stack">
          <Panel
            title="Ask a source-grounded question"
            description="The harness runs all three agents, real MCP/A2A, patient GraphRAG, local inference and deterministic verification."
          >
            <label>
              <input
                type="checkbox"
                checked={includeReferences}
                onChange={(e) => setIncludeReferences(e.target.checked)}
              />
              Include NLM reference evidence (medlineplus-diabetes 1.0.0,
              hybrid)
            </label>
            <label>
              Clinical evidence question
              <textarea
                aria-label="Clinical evidence question"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                maxLength={512}
                placeholder="Ask about the supplied history and notes. Do not enter identifying information."
              />
            </label>
            <small>
              {question.length}/512 characters · research review only
            </small>
            <div className="actions">
              <button
                disabled={
                  busy ||
                  !question.trim() ||
                  !!(resource.data && active(resource.data.state.status))
                }
                onClick={() => void start()}
              >
                {busy
                  ? "Submitting…"
                  : resource.data?.review?.status === "revision_requested"
                    ? "Start revised run"
                    : "Start clinical workflow"}
              </button>
              {resource.data && active(resource.data.state.status) && (
                <button
                  className="danger"
                  disabled={busy}
                  onClick={() => void cancel()}
                >
                  Cancel run
                </button>
              )}
            </div>
            {resource.data?.review?.status === "revision_requested" && (
              <p className="warning">
                A fresh run will link to this revision request. Enter the
                revised question explicitly.
              </p>
            )}
            {error && (
              <p role="alert" className="error">
                {error}
              </p>
            )}
          </Panel>
          {runId && (
            <State {...resource}>
              {resource.data && (
                <RunPacket
                  view={resource.data}
                  onSaved={() => setVersion((v) => v + 1)}
                />
              )}
            </State>
          )}
        </div>
        <Panel title="Patient run history">
          <RunList />
        </Panel>
      </div>
    </>
  );
}
export function ClinicalAssistant() {
  const { patient } = useSession();
  return (
    <>
      <PatientPicker />
      {patient ? (
        <AssistantPatient key={patient} />
      ) : (
        <p className="empty">
          Select a patient before starting or reviewing a run.
        </p>
      )}
    </>
  );
}
