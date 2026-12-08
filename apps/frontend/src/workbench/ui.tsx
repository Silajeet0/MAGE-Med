import { useEffect, useState, type ReactNode } from "react";
import { ApiError } from "../api/client";
import type { PatientSummary } from "../api/schema";

export function singleFlight(task: () => Promise<void>) {
  // Slow local reads must settle before the next poll for this resource starts.
  let running = false;
  return async () => {
    if (running) return;
    running = true;
    try {
      await task();
    } finally {
      running = false;
    }
  };
}

export function useResource<T>(
  key: string,
  load: (signal: AbortSignal) => Promise<T>,
  interval = 0,
) {
  const [state, setState] = useState<{
    key: string;
    data: T | null;
    error: Error | null;
    loading: boolean;
  }>({ key: "", data: null, error: null, loading: true });
  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    const refresh = singleFlight(async () => {
      try {
        const data = await load(controller.signal);
        if (active) setState({ key, data, error: null, loading: false });
      } catch (e) {
        if (active)
          setState({
            key,
            data: null,
            error: e instanceof Error ? e : new Error("Service unavailable"),
            loading: false,
          });
      }
    });
    void refresh();
    const timer = interval ? setInterval(() => void refresh(), interval) : null;
    return () => {
      active = false;
      controller.abort();
      if (timer) clearInterval(timer);
    };
    // The explicit resource key includes API identity, patient, run, filters and revisions.
  }, [key, interval]);
  return state.key === key
    ? state
    : { key, data: null, error: null, loading: true };
}
export function State({
  loading,
  error,
  empty = false,
  children,
}: {
  loading: boolean;
  error: Error | null;
  empty?: boolean;
  children: ReactNode;
}) {
  if (loading)
    return (
      <p role="status" className="muted">
        Loading backend data…
      </p>
    );
  if (error)
    return (
      <p role="alert" className="error">
        {error instanceof ApiError && error.status === 403
          ? "You do not have permission for this view."
          : error.message}
        {error instanceof ApiError && error.requestId && (
          <small>Request {error.requestId}</small>
        )}
      </p>
    );
  if (empty)
    return (
      <p className="empty">
        No records in this scope. Missing evidence is not negative evidence.
      </p>
    );
  return <>{children}</>;
}
export function Panel({
  title,
  description,
  children,
  className = "",
}: {
  title: string;
  description?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`panel ${className}`}>
      <div className="panel-heading">
        <h2>{title}</h2>
        {description && <p>{description}</p>}
      </div>
      {children}
    </section>
  );
}
export function Badge({ children }: { children: ReactNode }) {
  return <span className="badge">{children}</span>;
}
export function PatientLabel({ patient }: { patient: PatientSummary }) {
  return (
    <>
      {[...(patient.given_names ?? []), patient.family_name]
        .filter(Boolean)
        .join(" ") || patient.patient_id}
    </>
  );
}
export function patientName(patient: PatientSummary) {
  return (
    [...(patient.given_names ?? []), patient.family_name]
      .filter(Boolean)
      .join(" ") || patient.patient_id
  );
}
export function date(value: string | null | undefined) {
  if (!value) return "Time not supplied";
  const parsed = new Date(value);
  return Number.isNaN(parsed.valueOf()) ? value : parsed.toLocaleString();
}
export function Json({ value }: { value: unknown }) {
  return <pre className="json">{JSON.stringify(value, null, 2)}</pre>;
}
export function PageHeading({
  eyebrow,
  title,
  description,
}: {
  eyebrow: string;
  title: string;
  description: string;
}) {
  return (
    <header className="page-heading">
      <span className="eyebrow">{eyebrow}</span>
      <h1>{title}</h1>
      <p>{description}</p>
    </header>
  );
}
