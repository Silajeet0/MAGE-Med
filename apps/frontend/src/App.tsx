import { Component, type ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { SessionProvider } from "./workbench/session";
import { Overview } from "./workbench/overview";
import { PatientExplorer } from "./workbench/patient";
import { ClinicalAssistant } from "./workbench/assistant";
import { Operations } from "./workbench/operations";
class DisplayBoundary extends Component<
  { children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? (
      <main>
        <h1>Unable to display this response</h1>
        <p role="alert">
          The backend response could not be rendered safely. Reload to sign in
          again.
        </p>
      </main>
    ) : (
      this.props.children
    );
  }
}
export function App() {
  return (
    <DisplayBoundary>
      <SessionProvider>
        <Routes>
          <Route element={<AppShell />}>
            <Route index element={<Overview />} />
            <Route path="patients" element={<PatientExplorer />} />
            <Route path="assistant" element={<ClinicalAssistant />} />
            <Route path="operations" element={<Operations />} />
            <Route path="*" element={<Navigate replace to="/" />} />
          </Route>
        </Routes>
      </SessionProvider>
    </DisplayBoundary>
  );
}
