import { useEffect, useMemo, useRef, useState } from "react";
import cytoscape, { type Core, type ElementDefinition } from "cytoscape";
import type {
  ExplorerNode,
  ExplorerEdge,
  GraphExploreRequest,
  GraphExploreResponse,
} from "@mage-med/contracts";
import { useSession } from "./session";
import { useResource, Panel, State, Badge, Json } from "./ui";

export const tierLabels = {
  temporal_patient_facts: "1 · Patient facts",
  biomedical_concepts: "2 · Biomedical concepts",
  evidence_reference_provenance: "3 · Evidence & provenance",
  nonconfirmed_hypotheses_inference_runs: "4 · Unconfirmed inference",
};
export const tierColors = {
  temporal_patient_facts: "#1c667a",
  biomedical_concepts: "#7550a5",
  evidence_reference_provenance: "#99600b",
  nonconfirmed_hypotheses_inference_runs: "#b54162",
};
export function graphElements(
  nodes: ExplorerNode[],
  edges: ExplorerEdge[],
): ElementDefinition[] {
  const ids = new Set(nodes.map((n) => n.id));
  return [
    ...nodes.map((n) => ({
      data: {
        id: n.id,
        label: n.label.length > 58 ? n.label.slice(0, 55) + "…" : n.label,
        tier: n.tier,
        kind: n.kind,
        color: tierColors[n.tier],
        shape:
          n.kind === "Hypothesis"
            ? "diamond"
            : n.kind === "ClinicalConcept"
              ? "ellipse"
              : "round-rectangle",
      },
    })),
    ...edges
      .filter((e) => ids.has(e.source) && ids.has(e.target))
      .map((e) => ({
        data: {
          id: e.id,
          source: e.source,
          target: e.target,
          label: e.relationship_type,
        },
      })),
  ];
}
export function GraphCanvas({
  graph,
  highlight,
  onSelect,
  selected,
}: {
  graph: GraphExploreResponse;
  highlight: string[];
  onSelect: (id: string) => void;
  selected: string;
}) {
  const container = useRef<HTMLDivElement>(null);
  const core = useRef<Core | null>(null);
  const [viewport, setViewport] = useState("Not rendered");
  useEffect(() => {
    if (!container.current) return;
    const cy = cytoscape({
      container: container.current,
      elements: graphElements(graph.nodes, graph.edges),
      minZoom: 0.15,
      maxZoom: 3,
      layout: {
        name: "cose",
        animate: false,
        randomize: false,
        numIter: 120,
        padding: 35,
      },
      style: [
        {
          selector: "node",
          style: {
            label: "data(label)",
            "background-color": "data(color)",
            shape: "round-rectangle",
            color: "#172b40",
            "font-size": 11,
            "text-wrap": "wrap",
            "text-max-width": "110px",
            "text-valign": "bottom",
            "text-margin-y": 8,
            width: 28,
            height: 28,
          },
        },
        {
          selector: "node[kind = 'ClinicalConcept']",
          style: { shape: "ellipse" },
        },
        {
          selector: "edge",
          style: {
            width: 1.5,
            "line-color": "#94a2b5",
            "target-arrow-color": "#94a2b5",
            "target-arrow-shape": "triangle",
            "curve-style": "bezier",
          },
        },
        {
          selector: "node[kind = 'Hypothesis']",
          style: {
            shape: "diamond",
            "border-style": "dashed",
            "border-width": 3,
            "border-color": "#711d38",
          },
        },
        {
          selector: ":selected",
          style: {
            "border-width": 4,
            "border-color": "#0e2639",
            "line-color": "#0e2639",
            "target-arrow-color": "#0e2639",
          },
        },
        {
          selector: ".highlight",
          style: {
            "line-color": "#db3e12",
            "target-arrow-color": "#db3e12",
            width: 4,
            "border-color": "#db3e12",
            "border-width": 4,
          },
        },
      ],
    });
    core.current = cy;
    const readViewport = () =>
      setViewport(
        `Zoom ${cy.zoom().toFixed(2)} · pan ${Math.round(cy.pan().x)}, ${Math.round(cy.pan().y)}`,
      );
    cy.on("zoom pan", readViewport);
    readViewport();
    cy.on("tap", "node, edge", (e) => onSelect(e.target.id()));
    const observer = new ResizeObserver(() => {
      cy.resize();
    });
    observer.observe(container.current);
    return () => {
      observer.disconnect();
      cy.destroy();
      core.current = null;
    };
  }, [graph, onSelect]);
  useEffect(() => {
    const cy = core.current;
    if (!cy) return;
    cy.elements().removeClass("highlight");
    for (const id of highlight) cy.getElementById(id).addClass("highlight");
  }, [highlight, graph]);
  useEffect(() => {
    const cy = core.current;
    if (!cy) return;
    cy.elements().unselect();
    if (selected) cy.getElementById(selected).select();
  }, [selected, graph]);
  const fit = () => core.current?.fit(undefined, 35);
  const zoom = (factor: number) => {
    const cy = core.current;
    if (cy)
      cy.zoom({
        level: cy.zoom() * factor,
        renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 },
      });
  };
  return (
    <>
      <div className="actions graph-toolbar">
        <button onClick={() => zoom(1.25)} aria-label="Zoom graph in">
          Zoom +
        </button>
        <button onClick={() => zoom(0.8)} aria-label="Zoom graph out">
          Zoom −
        </button>
        <button onClick={fit}>Fit graph</button>
        <button
          className="secondary"
          onClick={() => core.current?.panBy({ x: 60, y: 0 })}
        >
          Pan right
        </button>
      </div>
      <output aria-label="Graph viewport">{viewport}</output>
      <div
        ref={container}
        className="graph-canvas"
        role="img"
        aria-label="Interactive scoped knowledge graph. Use the node and relationship selectors for keyboard inspection."
        tabIndex={0}
        data-node-count={graph.nodes.length}
        data-center={graph.request.center ?? ""}
        data-edge-count={graph.edges.length}
        onKeyDown={(e) => {
          const pan: Record<string, { x: number; y: number }> = {
            ArrowLeft: { x: 40, y: 0 },
            ArrowRight: { x: -40, y: 0 },
            ArrowUp: { x: 0, y: 40 },
            ArrowDown: { x: 0, y: -40 },
          };
          if (pan[e.key]) {
            e.preventDefault();
            const position = pan[e.key];
            if (position) core.current?.panBy(position);
          } else if (e.key === "+" || e.key === "=") {
            e.preventDefault();
            zoom(1.25);
          } else if (e.key === "-") {
            e.preventDefault();
            zoom(0.8);
          } else if (e.key === "f") {
            e.preventDefault();
            fit();
          }
        }}
      />
      <p className="muted">
        Drag to pan, wheel/pinch to zoom. Keyboard: arrow keys pan, +/− zoom, F
        fits. Equivalent named selectors below inspect every node and edge.
      </p>
    </>
  );
}
function NodeInspector({
  node,
  graph,
  select,
}: {
  node: ExplorerNode;
  graph: GraphExploreResponse;
  select: (id: string) => void;
}) {
  const { api, patient } = useSession();
  const [sourceOpen, setSourceOpen] = useState(false);
  const source = useResource(
    `graph-source:${patient}:${node.id}:${sourceOpen}`,
    (s) =>
      sourceOpen && node.patient_source_id
        ? api.source(patient, node.patient_source_id, s, true)
        : Promise.resolve(null),
  );
  const note = useResource(
    `graph-note:${patient}:${node.id}:${sourceOpen}`,
    (s) =>
      sourceOpen && node.note_id
        ? api.note(patient, node.note_id, s)
        : Promise.resolve(null),
  );
  const related = graph.edges.filter(
    (e) => e.source === node.id || e.target === node.id,
  );
  const url = node.source_details?.source_url ?? node.properties.source_url;
  return (
    <section aria-label="Selected graph node" className="graph-inspector">
      <h3>{node.label}</h3>
      <Badge>{node.kind}</Badge> <Badge>{node.assertion_type}</Badge>{" "}
      <Badge>{node.verification_status} · requires clinician review</Badge>
      {node.kind === "Hypothesis" && <strong>UNCONFIRMED HYPOTHESIS</strong>}
      <code>{node.id}</code>
      <p>Event: {node.event_time ?? "Unknown"}</p>
      <p>Source: {node.source_artifact_id}</p>
      {node.properties.corpus_version != null && (
        <p>
          Corpus {String(node.properties.corpus_id)} /{" "}
          {String(node.properties.corpus_version)} · document{" "}
          {String(node.properties.document_version ?? "See linked document")}
        </p>
      )}
      {typeof node.source_details?.original_excerpt === "string" && (
        <blockquote>{node.source_details.original_excerpt}</blockquote>
      )}
      <Json value={node.source_details ?? {}} />
      {typeof node.source_details?.original_excerpt !== "string" &&
        typeof node.properties.text === "string" && (
          <blockquote>{node.properties.text}</blockquote>
        )}
      {typeof url === "string" && /^https:\/\//.test(url) && (
        <p>
          <a href={url} target="_blank" rel="noreferrer">
            Original public reference
          </a>
        </p>
      )}
      {node.patient_source_id && (
        <button onClick={() => setSourceOpen(!sourceOpen)}>
          {sourceOpen ? "Close" : "Inspect"} authorized source
        </button>
      )}
      {sourceOpen && (
        <State {...source}>{source.data && <Json value={source.data} />}</State>
      )}
      {sourceOpen && node.note_id && (
        <State {...note}>{note.data && <Json value={note.data} />}</State>
      )}
      <h4>Connected relationships ({related.length})</h4>
      <ul>
        {related.map((e) => (
          <li key={e.id}>
            <button className="text-button" onClick={() => select(e.id)}>
              {e.relationship_type} →{" "}
              {
                graph.nodes.find(
                  (n) => n.id === (e.source === node.id ? e.target : e.source),
                )?.label
              }
            </button>
          </li>
        ))}
      </ul>
      <details>
        <summary>Source-linked node properties</summary>
        <Json value={node.properties} />
      </details>
    </section>
  );
}
export function EdgeInspector({ edge }: { edge: ExplorerEdge }) {
  return (
    <section
      aria-label="Selected graph relationship"
      className="graph-inspector"
    >
      <h3>{edge.relationship_type}</h3>
      <Badge>{edge.assertion_type}</Badge>{" "}
      <Badge>{edge.verification_status}</Badge>
      <p>
        Direction: {edge.source} → {edge.target}
      </p>
      <p>
        Provenance {edge.provenance_id} · source {edge.source_artifact_id}
      </p>
      <p>
        {edge.relationship_type === "ASSOCIATED_WITH"
          ? "ASSOCIATED_WITH is an unverified association, never causation."
          : "Relationship provenance does not prove clinical entailment."}
      </p>
      <Json value={edge} />
    </section>
  );
}
export function GraphExplorer({
  workflow,
  citation,
}: {
  workflow: string;
  citation: string;
}) {
  const { api, patient } = useSession();
  const [request, setRequest] = useState<GraphExploreRequest>({ limit: 80 });
  const [selected, setSelected] = useState("");
  const [search, setSearch] = useState("");
  const [pathId, setPathId] = useState("");
  const [resetVersion, setResetVersion] = useState(0);
  const graph = useResource(
    `explore:${patient}:${workflow}:${JSON.stringify(request)}`,
    (signal) =>
      api.explore(
        patient,
        { ...request, ...(workflow ? { workflow_id: workflow } : {}) },
        signal,
      ),
  );
  const encounters = useResource(`graph-encounters:${patient}`, (signal) =>
    api.timeline(patient, "record_type=encounter&page_size=100", signal),
  );
  const paths = useMemo(
    () =>
      graph.data?.paths.filter(
        (p) => !citation || p.evidence_id === citation,
      ) ?? [],
    [graph.data, citation],
  );
  const path =
    paths.find((p) => p.id === pathId) ??
    (citation ? paths.find((p) => p.basis.includes("retrieval")) : undefined);
  const highlight = useMemo(
    () => (path ? [...path.node_ids, ...path.edge_ids] : []),
    [path],
  );
  const node = graph.data?.nodes.find((n) => n.id === selected);
  const edge = graph.data?.edges.find((e) => e.id === selected);
  const update = (value: Partial<GraphExploreRequest>) => {
    setSelected("");
    setPathId("");
    setRequest({ ...request, center: null, ...value });
  };
  return (
    <Panel
      title="Interactive knowledge graph"
      description="Actual scoped Neo4j records and source-checked paths. No patient finding is established by a reference or association."
    >
      <div className="graph-filters">
        <label>
          Find node
          <input
            type="search"
            aria-label="Find graph node"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </label>
        <label>
          Encounter
          <select
            aria-label="Graph encounter"
            value={request.encounter_id ?? ""}
            onChange={(e) => update({ encounter_id: e.target.value || null })}
          >
            <option value="">All authorized encounters</option>
            {encounters.data?.items.map((e) => (
              <option key={e.record_id} value={e.record_id}>
                {e.event_time ?? "Unknown time"} · {e.record_id.slice(0, 8)}
              </option>
            ))}
          </select>
        </label>
        <label>
          From
          <input
            aria-label="Graph from date"
            type="date"
            value={request.date_from ?? ""}
            onChange={(e) => update({ date_from: e.target.value || null })}
          />
        </label>
        <label>
          To
          <input
            aria-label="Graph to date"
            type="date"
            value={request.date_to ?? ""}
            onChange={(e) => update({ date_to: e.target.value || null })}
          />
        </label>
        <label>
          Tier
          <select
            aria-label="Graph tier"
            value={request.tiers?.[0] ?? ""}
            onChange={(e) =>
              update({
                tiers: e.target.value
                  ? [e.target.value as ExplorerNode["tier"]]
                  : [],
              })
            }
          >
            <option value="">All populated tiers</option>
            {Object.entries(tierLabels).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Relationship
          <select
            aria-label="Graph relationship filter"
            value={request.relationships?.[0] ?? ""}
            onChange={(e) =>
              update({ relationships: e.target.value ? [e.target.value] : [] })
            }
          >
            <option value="">All relationships</option>
            {[
              "HAS_ENCOUNTER",
              "HAS_OBSERVATION",
              "HAS_CONDITION",
              "HAS_MEDICATION",
              "HAS_NOTE",
              "MENTIONS_CONCEPT",
              "MAPS_TO",
              "ASSOCIATED_WITH",
              "DERIVED_FROM",
              "SUPPORTED_BY",
              "CONTRADICTED_BY",
            ].map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </label>
      </div>
      <div className="actions">
        <button
          className="secondary"
          onClick={() => {
            setRequest({ limit: 80 });
            setResetVersion((v) => v + 1);
            setSelected("");
            setPathId("");
            setSearch("");
          }}
        >
          Reset graph view
        </button>
        <button
          disabled={!node}
          onClick={() => {
            if (node)
              setRequest({
                ...request,
                center: node.id,
                hops: 2,
                limit: Math.min(200, (request.limit ?? 80) + 40),
              });
          }}
        >
          Expand selected neighborhood (2 hops, max 200)
        </button>
      </div>
      <ul className="graph-legend" aria-label="Graph legend">
        {Object.entries(tierLabels).map(([tier, label]) => (
          <li key={tier}>
            <span
              style={{ background: tierColors[tier as ExplorerNode["tier"]] }}
            />
            {label} ·{" "}
            {graph.data?.nodes.filter((n) => n.tier === tier).length ?? 0}
          </li>
        ))}
      </ul>
      <State {...graph} empty={!graph.data?.nodes.length}>
        {graph.data && (
          <>
            <p role="status">
              {graph.data.nodes.length} nodes · {graph.data.edges.length} edges
              · {graph.data.status}{" "}
              {graph.data.truncated &&
                "· Bounded result truncated; expand a neighborhood or narrow filters."}
            </p>
            <GraphCanvas
              key={resetVersion}
              selected={selected}
              graph={graph.data}
              highlight={highlight}
              onSelect={setSelected}
            />
            <div className="graph-selectors">
              <label>
                Select node
                <select
                  aria-label="Select graph node"
                  value={node?.id ?? ""}
                  onChange={(e) => setSelected(e.target.value)}
                >
                  <option value="">Choose an actual node</option>
                  {graph.data.nodes
                    .filter((n) =>
                      n.label.toLowerCase().includes(search.toLowerCase()),
                    )
                    .map((n) => (
                      <option key={n.id} value={n.id}>
                        {n.kind} · {n.label}
                      </option>
                    ))}
                </select>
              </label>
              <label>
                Select relationship
                <select
                  aria-label="Select graph relationship"
                  value={edge?.id ?? ""}
                  onChange={(e) => setSelected(e.target.value)}
                >
                  <option value="">Choose an actual relationship</option>
                  {graph.data.edges.map((e) => (
                    <option key={e.id} value={e.id}>
                      {e.relationship_type} · {e.source.slice(0, 8)} →{" "}
                      {e.target.slice(0, 8)}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Real graph path
                <select
                  aria-label="Highlight real graph path"
                  value={path?.id ?? ""}
                  onChange={(e) => setPathId(e.target.value)}
                >
                  <option value="">No path highlighted</option>
                  {paths.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.basis} · {p.evidence_id.slice(0, 20)}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            {citation && !paths.length && (
              <p className="warning">
                No recorded graph path in this bounded view. A vector hit never
                creates a graph path.
              </p>
            )}
            {path && (
              <p className="graph-path-label">
                Highlighted {path.basis}: {path.edge_ids.length} actual directed
                relationships; traversal may follow an edge in reverse.
              </p>
            )}
            {node && (
              <NodeInspector
                key={node.id}
                node={node}
                graph={graph.data}
                select={setSelected}
              />
            )}{" "}
            {edge && <EdgeInspector edge={edge} />}
            <details>
              <summary>Graph limits, provenance and unavailable tiers</summary>
              <ul>
                {graph.data.limitations.map((l, i) => (
                  <li key={i}>{l}</li>
                ))}
              </ul>
              <Json value={graph.data.request} />
            </details>
          </>
        )}
      </State>
      {graph.data?.status === "empty" && (
        <ul>
          {graph.data.limitations.map((l, i) => (
            <li key={i}>{l}</li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
