import {
  createContext,
  useContext,
  useMemo,
  useState,
  type ReactNode,
  type FormEvent,
} from "react";
import type { Principal } from "@mage-med/contracts";
import { ApiClient } from "../api/client";
interface Session {
  api: ApiClient;
  user: Principal;
  patient: string;
  selectPatient: (id: string) => void;
  logout: () => void;
}
const Context = createContext<Session | null>(null);
export function useSession() {
  const session = useContext(Context);
  if (!session) throw new Error("Sign in required");
  return session;
}
export function SessionProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<{
    token: string;
    user: Principal;
  } | null>(null);
  const [patient, selectPatient] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const api = useMemo(
    () =>
      new ApiClient(session?.token ?? null, () => {
        setSession(null);
        selectPatient("");
        setError("Your session expired. Sign in again.");
      }),
    [session],
  );
  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    setBusy(true);
    setError("");
    try {
      const result = await api.login(
        String(data.get("username")),
        String(data.get("password")),
      );
      const user = await new ApiClient(result.access_token).me();
      setSession({ token: result.access_token, user });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Sign in unavailable");
    } finally {
      form.reset();
      setBusy(false);
    }
  }
  if (!session)
    return (
      <div className="login-wrap">
        <div className="login-intro">
          <span className="eyebrow">MAGE–Med · Research workbench</span>
          <h1>
            Clinical context.
            <br />
            Traceable evidence.
            <br />
            <em>Human judgment.</em>
          </h1>
          <p>
            A local clinical intelligence proof of concept, bringing structured
            history and clinical text into one source-linked review.
          </p>
          <p className="research-note">
            Synthetic fixtures by default. Clinician-supervised research only.
          </p>
        </div>
        <section className="login-card">
          <span className="eyebrow">Secure local access</span>
          <h2>Sign in to your workspace</h2>
          <p>Use an account provisioned by your local administrator.</p>
          <form onSubmit={login}>
            <label>
              Username
              <input
                name="username"
                required
                autoComplete="username"
                maxLength={64}
              />
            </label>
            <label>
              Password
              <input
                name="password"
                type="password"
                required
                minLength={12}
                maxLength={256}
                autoComplete="current-password"
              />
            </label>
            {error && (
              <p role="alert" className="error">
                {error}
              </p>
            )}
            <button disabled={busy} type="submit">
              {busy ? "Signing in…" : "Sign in"}
            </button>
          </form>
          <p className="muted">
            No public registration. Sessions are kept in memory and end when
            this page reloads.
          </p>
        </section>
      </div>
    );
  return (
    <Context.Provider
      value={{
        api,
        user: session.user,
        patient,
        selectPatient,
        logout: () => {
          void api.logout().catch(() => {});
          setSession(null);
          selectPatient("");
        },
      }}
    >
      {children}
    </Context.Provider>
  );
}
