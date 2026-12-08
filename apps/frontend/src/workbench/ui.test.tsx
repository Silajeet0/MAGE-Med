import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { App } from "../App";
import { ApiClient, ApiError } from "../api/client";
import { Finding, active } from "./assistant";
import { State, singleFlight } from "./ui";

describe("workbench safety and states", () => {
  it("does not pile up slow polling requests and resumes after completion", async () => {
    let finish: () => void = () => {};
    let calls = 0;
    const refresh = singleFlight(async () => {
      calls++;
      await new Promise<void>((resolve) => {
        finish = resolve;
      });
    });
    const first = refresh();
    await Promise.all([refresh(), refresh(), refresh()]);
    expect(calls).toBe(1);
    finish();
    await first;
    const next = refresh();
    expect(calls).toBe(2);
    finish();
    await next;
  });
  it("allows a fresh poll after failure without blocking a different scope", async () => {
    let calls = 0;
    const refresh = singleFlight(async () => {
      calls++;
      if (calls === 1) throw new Error("unit-only dependency failure");
    });
    await expect(refresh()).rejects.toThrow("unit-only dependency failure");
    await refresh();
    expect(calls).toBe(2);
    let release: () => void = () => {};
    const other = singleFlight(
      () =>
        new Promise<void>((resolve) => {
          release = resolve;
        }),
    );
    const pending = other();
    await refresh();
    expect(calls).toBe(3);
    release();
    await pending;
  });
  it("requires a real account before clinical UI renders", () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <App />
      </MemoryRouter>,
    );
    expect(html).toContain("Sign in to your workspace");
    expect(html).toContain('type="password"');
    expect(html).not.toContain("Start clinical workflow");
  });
  it("escapes retrieved text instead of interpreting markup", () => {
    const html = renderToStaticMarkup(
      <Finding
        finding={{
          evidence_id: "unit-source",
          quote: '<img src=x onerror="alert(1)"> synthetic test',
        }}
      />,
    );
    expect(html).toContain("&lt;img");
    expect(html).not.toContain("<img");
    expect(html).toContain("#evidence-unit-source");
  });
  it("distinguishes loading, permission denial, missingness and request errors", () => {
    expect(
      renderToStaticMarkup(
        <State loading error={null}>
          Secret
        </State>,
      ),
    ).toContain('role="status"');
    expect(
      renderToStaticMarkup(
        <State
          loading={false}
          error={new ApiError(403, "denied", "unit-request")}
        >
          Secret
        </State>,
      ),
    ).toContain("do not have permission");
    expect(
      renderToStaticMarkup(
        <State loading={false} error={null} empty>
          Secret
        </State>,
      ),
    ).toContain("not negative evidence");
    expect(
      renderToStaticMarkup(
        <State
          loading={false}
          error={new ApiError(503, "Unavailable", "unit-request")}
        >
          Secret
        </State>,
      ),
    ).toContain("unit-request");
  });
  it("only treats persisted executing states as active", () => {
    expect(active("RUNNING")).toBe(true);
    expect(active("AWAITING_REVIEW")).toBe(false);
    expect(active("FAILED")).toBe(false);
  });
  it("attaches bearer and patient scope and propagates expiry", async () => {
    let expired = false;
    let headers: Headers | null = null;
    const transport: typeof fetch = async (_url, init) => {
      headers = new Headers(init?.headers);
      return new Response(
        JSON.stringify({ error: { message: "Session expired" } }),
        { status: 401, headers: { "X-Request-ID": "unit-trace" } },
      );
    };
    const client = new ApiClient(
      "unit-only-token",
      () => {
        expired = true;
      },
      transport,
    );
    await expect(
      client.read("/api/v1/patients/unit", {}, "unit-patient"),
    ).rejects.toThrow("Session expired");
    expect(expired).toBe(true);
    expect((headers as Headers | null)?.get("Authorization")).toBe(
      "Bearer unit-only-token",
    );
    expect((headers as Headers | null)?.get("X-Patient-Scope")).toBe(
      "unit-patient",
    );
  });
  it("rejects malformed responses and non-API links", async () => {
    const client = new ApiClient(
      null,
      () => {},
      async () => new Response("not-json"),
    );
    await expect(client.read("/api/v1/patients")).rejects.toThrow(
      "invalid JSON",
    );
    await expect(
      client.read("https://outside.invalid/clinical"),
    ).rejects.toThrow("local application");
  });
  it("preserves the browser fetch receiver", async () => {
    const transport: typeof fetch = async function (this: unknown) {
      expect(this).toBe(globalThis);
      return new Response(JSON.stringify({ status: "ok" }));
    };
    await new ApiClient(null, () => {}, transport).read("/api/v1/health/live");
  });
});
