import { NavLink, Outlet, useLocation } from "react-router-dom";
import { useSession } from "../workbench/session";
import { PageHeading } from "../workbench/ui";
const routes = [
  {
    to: "/",
    label: "Overview",
    short: "01",
    title: "Your clinical workspace",
    description:
      "Local data, service availability and patient workflow activity.",
  },
  {
    to: "/patients",
    label: "Patient Explorer",
    short: "02",
    title: "A source-linked patient record",
    description:
      "Inspect structured history and clinical text without losing chronology or provenance.",
  },
  {
    to: "/assistant",
    label: "Clinical Assistant",
    short: "03",
    title: "From context to considered review",
    description:
      "Run a bounded clinical evidence workflow. Inspect its sources. Make an explicit research review decision.",
  },
  {
    to: "/operations",
    label: "Knowledge & Operations",
    short: "04",
    title: "See the work behind the answer",
    description:
      "Inspect the patient graph, agent activity and genuine protocol trace.",
  },
];
export function AppShell() {
  const { user, logout } = useSession();
  const location = useLocation();
  const current = routes.find((r) => r.to === location.pathname) ?? routes[0]!;
  return (
    <div className="app-layout">
      <a className="skip-link" href="#main-content">
        Skip to main content
      </a>
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-icon" aria-hidden="true">
            M
          </span>
          <div>
            <strong>MAGE–Med</strong>
            <small>Clinical intelligence</small>
          </div>
        </div>
        <div className="workspace-label">Research workspace</div>
        <nav aria-label="Primary navigation">
          {routes.map((r) => (
            <NavLink end={r.to === "/"} to={r.to} key={r.to}>
              <span aria-hidden="true" className="nav-mark" />
              {r.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-note">
          <span className="eyebrow">Human judgment remains central</span>
          <p>
            Source-linked drafts.
            <br />
            Bounded execution.
            <br />
            Explicit review.
          </p>
          <small>Research PoC · local-first</small>
        </div>
        <div className="account">
          <span className="avatar" aria-hidden="true">
            {user.username.slice(0, 1).toUpperCase()}
          </span>
          <div>
            <strong>{user.username}</strong>
            <small>{user.role}</small>
          </div>
          <button className="signout" onClick={logout}>
            Sign out
          </button>
        </div>
      </aside>
      <div className="workspace">
        <div className="topbar">
          <span>
            MAGE-Med / <strong>{current.label}</strong>
          </span>
          <span className="local-label">Local research environment</span>
        </div>
        <main id="main-content" tabIndex={-1}>
          <div className="safety-banner">
            <strong>Research proof of concept</strong>
            <span>
              Synthetic fixtures by default. Generated content requires
              clinician review. No diagnosis, prescribing or treatment.
            </span>
          </div>
          <PageHeading
            eyebrow={current.label}
            title={current.title}
            description={current.description}
          />
          <Outlet />
        </main>
        <footer>
          Two patient modalities · Structured clinical data & clinical text{" "}
          <span>Patient evidence is not external guideline knowledge.</span>
        </footer>
      </div>
    </div>
  );
}
