import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GET, POST } from "@/app/api/portal/[...path]/route";

function makeRequest(
  url: string,
  init: { method?: string; headers?: Record<string, string>; body?: string } = {}
): NextRequest {
  return new NextRequest(url, {
    method: init.method ?? "GET",
    headers: init.headers,
    body: init.body,
  });
}

describe("Next.js same-origin Citizen Portal proxy", () => {
  const originalFetch = global.fetch;
  const originalBase = process.env.PORTAL_INTERNAL_API_BASE;
  const originalTimeout = process.env.PORTAL_PROXY_TIMEOUT_MS;

  beforeEach(() => {
    process.env.PORTAL_INTERNAL_API_BASE = "https://portal-internal.example.test";
    delete process.env.PORTAL_PROXY_TIMEOUT_MS;
  });

  afterEach(() => {
    global.fetch = originalFetch;
    vi.unstubAllEnvs();
    if (originalBase === undefined) delete process.env.PORTAL_INTERNAL_API_BASE;
    else process.env.PORTAL_INTERNAL_API_BASE = originalBase;
    if (originalTimeout === undefined) delete process.env.PORTAL_PROXY_TIMEOUT_MS;
    else process.env.PORTAL_PROXY_TIMEOUT_MS = originalTimeout;
    vi.restoreAllMocks();
  });

  it("rejects unknown routes, path traversal, and disallowed HTTP methods", async () => {
    const fetchSpy = vi.fn();
    global.fetch = fetchSpy as unknown as typeof fetch;

    const rUnknown = await GET(makeRequest("https://app.example.test/api/portal/admin/users"), {
      params: Promise.resolve({ path: ["admin", "users"] }),
    });
    expect(rUnknown.status).toBe(404);
    expect(rUnknown.headers.get("cache-control")).toBe("no-store, private");

    const rTraversal = await GET(
      makeRequest("https://app.example.test/api/portal/auth/.."),
      { params: Promise.resolve({ path: ["auth", ".."] }) }
    );
    expect(rTraversal.status).toBe(404);

    const rBadMethodLogin = await GET(
      makeRequest("https://app.example.test/api/portal/auth/login"),
      { params: Promise.resolve({ path: ["auth", "login"] }) }
    );
    expect(rBadMethodLogin.status).toBe(405);
    expect(rBadMethodLogin.headers.get("allow")).toBe("POST");

    const rBadMethodMe = await POST(
      makeRequest("https://app.example.test/api/portal/auth/me", { method: "POST" }),
      { params: Promise.resolve({ path: ["auth", "me"] }) }
    );
    expect(rBadMethodMe.status).toBe(405);
    expect(rBadMethodMe.headers.get("allow")).toBe("GET");

    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("forwards only cb_portal_session, strips assistant cookies, and preserves CSRF/Origin/Sec-Fetch-Site and Set-Cookie", async () => {
    const fetchSpy = vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
      expect(String(input)).toBe("https://portal-internal.example.test/api/v1/auth/login");
      const sentHeaders = new Headers(init?.headers);
      expect(sentHeaders.get("cookie")).toBe("cb_portal_session=portal_tok_123");
      expect(sentHeaders.get("cookie")).not.toContain("cb_assistant_session");
      expect(sentHeaders.get("x-csrf-token")).toBe("csrf_in_tok");
      expect(sentHeaders.get("origin")).toBe("https://app.example.test");
      expect(sentHeaders.get("sec-fetch-site")).toBe("same-origin");
      expect(init?.redirect).toBe("manual");
      expect(init?.cache).toBe("no-store");

      return new Response(
        JSON.stringify({
          user: { id: "u1", email: "student@example.edu", preferred_language: "en" },
          csrf_token: "csrf_new",
        }),
        {
          status: 200,
          headers: {
            "Content-Type": "application/json",
            "Set-Cookie":
              "cb_portal_session=new_portal_tok; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=86400",
          },
        }
      );
    });
    global.fetch = fetchSpy as unknown as typeof fetch;

    const req = makeRequest("https://app.example.test/api/portal/auth/login", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Origin: "https://app.example.test",
        "Sec-Fetch-Site": "same-origin",
        "X-CSRF-Token": "csrf_in_tok",
        Cookie:
          "cb_assistant_session=ASSISTANT_SECRET; cb_portal_session=portal_tok_123; unrelated=xyz",
      },
      body: JSON.stringify({ email: "student@example.edu", password: "StrongPassword!123" }),
    });

    const res = await POST(req, { params: Promise.resolve({ path: ["auth", "login"] }) });
    expect(res.status).toBe(200);
    const setCookie = res.headers.get("set-cookie") ?? "";
    expect(setCookie).toContain("cb_portal_session=new_portal_tok");
    expect(setCookie).toContain("HttpOnly");
    expect(setCookie).toContain("Secure");
    expect(setCookie).toContain("SameSite=Lax");
    expect(res.headers.get("cache-control")).toBe("no-store, private");
    expect(res.headers.get("pragma")).toBe("no-cache");
    expect(res.headers.get("vary")).toBe("Cookie");
  });

  it("supports all allowed auth and credential-free health routes including 204 logout", async () => {
    const fetchSpy = vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/logout")) {
        return new Response(null, {
          status: 204,
          headers: {
            "Set-Cookie": "cb_portal_session=; Max-Age=0; Path=/; HttpOnly; Secure; SameSite=Lax",
          },
        });
      }
      if (url.endsWith("/api/v1/health/live") || url.endsWith("/api/v1/health/ready")) {
        const sentHeaders = new Headers(init?.headers);
        expect(sentHeaders.get("cookie")).toBeNull();
        return new Response(JSON.stringify({ status: "ok" }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });
    global.fetch = fetchSpy as unknown as typeof fetch;

    const rReg = await POST(
      makeRequest("https://app.example.test/api/portal/auth/register", {
        method: "POST",
        body: JSON.stringify({ email: "a@b.edu", password: "StrongPassword!123" }),
      }),
      { params: Promise.resolve({ path: ["auth", "register"] }) }
    );
    expect(rReg.status).toBe(200);

    const rMe = await GET(makeRequest("https://app.example.test/api/portal/auth/me"), {
      params: Promise.resolve({ path: ["auth", "me"] }),
    });
    expect(rMe.status).toBe(200);

    const rCsrf = await GET(makeRequest("https://app.example.test/api/portal/auth/csrf"), {
      params: Promise.resolve({ path: ["auth", "csrf"] }),
    });
    expect(rCsrf.status).toBe(200);

    const rLogout = await POST(
      makeRequest("https://app.example.test/api/portal/auth/logout", {
        method: "POST",
        headers: { "X-CSRF-Token": "tok", Cookie: "cb_portal_session=s1" },
      }),
      { params: Promise.resolve({ path: ["auth", "logout"] }) }
    );
    expect(rLogout.status).toBe(204);
    expect(rLogout.headers.get("set-cookie")).toContain("Max-Age=0");

    const rLive = await GET(
      makeRequest("https://app.example.test/api/portal/health/live", {
        headers: { Cookie: "cb_portal_session=should_not_forward" },
      }),
      { params: Promise.resolve({ path: ["health", "live"] }) }
    );
    expect(rLive.status).toBe(200);

    const rReady = await GET(
      makeRequest("https://app.example.test/api/portal/health/ready", {
        headers: { Cookie: "cb_portal_session=should_not_forward" },
      }),
      { params: Promise.resolve({ path: ["health", "ready"] }) }
    );
    expect(rReady.status).toBe(200);
  });

  it("enforces 32 KB maximum POST body size", async () => {
    const fetchSpy = vi.fn();
    global.fetch = fetchSpy as unknown as typeof fetch;

    const oversized = "a".repeat(33 * 1024);
    const res = await POST(
      makeRequest("https://app.example.test/api/portal/auth/register", {
        method: "POST",
        body: oversized,
      }),
      { params: Promise.resolve({ path: ["auth", "register"] }) }
    );
    expect(res.status).toBe(413);
    expect(await res.json()).toMatchObject({ error: { code: "PAYLOAD_TOO_LARGE" } });
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("fails closed in production when PORTAL_INTERNAL_API_BASE is missing or invalid", async () => {
    vi.stubEnv("NODE_ENV", "production");
    process.env.PORTAL_INTERNAL_API_BASE = "";
    const fetchSpy = vi.fn();
    global.fetch = fetchSpy as unknown as typeof fetch;

    const resMissing = await GET(makeRequest("https://app.example.test/api/portal/auth/me"), {
      params: Promise.resolve({ path: ["auth", "me"] }),
    });
    expect(resMissing.status).toBe(500);
    const bodyMissing = await resMissing.json();
    expect(bodyMissing).toMatchObject({ error: { code: "PROXY_CONFIGURATION_ERROR" } });
    expect(JSON.stringify(bodyMissing)).not.toContain("127.0.0.1");

    process.env.PORTAL_INTERNAL_API_BASE = "https://user:secret@internal-host.example";
    const resCreds = await GET(makeRequest("https://app.example.test/api/portal/auth/me"), {
      params: Promise.resolve({ path: ["auth", "me"] }),
    });
    expect(resCreds.status).toBe(500);
    const bodyCreds = await resCreds.json();
    expect(JSON.stringify(bodyCreds)).not.toContain("secret");
    expect(JSON.stringify(bodyCreds)).not.toContain("internal-host.example");
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("handles timeouts (504), redirects (502), malformed JSON (502), and upstream failures without leaking internal URLs", async () => {
    // 504 timeout
    process.env.PORTAL_PROXY_TIMEOUT_MS = "1000";
    global.fetch = vi.fn(
      (_url: string | URL | Request, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        })
    ) as unknown as typeof fetch;

    const resTimeout = await GET(makeRequest("https://app.example.test/api/portal/auth/me"), {
      params: Promise.resolve({ path: ["auth", "me"] }),
    });
    expect(resTimeout.status).toBe(504);
    const bodyTimeout = await resTimeout.json();
    expect(bodyTimeout).toMatchObject({ error: { code: "GATEWAY_TIMEOUT", retryable: true } });
    expect(JSON.stringify(bodyTimeout)).not.toContain("portal-internal.example.test");

    // 3xx redirect rejected as 502
    global.fetch = vi.fn(
      async () => new Response(null, { status: 302, headers: { Location: "https://evil.example" } })
    ) as unknown as typeof fetch;
    const resRedirect = await GET(makeRequest("https://app.example.test/api/portal/auth/me"), {
      params: Promise.resolve({ path: ["auth", "me"] }),
    });
    expect(resRedirect.status).toBe(502);
    expect(await resRedirect.json()).toMatchObject({
      error: { code: "UPSTREAM_REDIRECT_REJECTED" },
    });

    // Malformed JSON rejected as 502
    global.fetch = vi.fn(
      async () =>
        new Response("{not-valid-json", {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
    ) as unknown as typeof fetch;
    const resBadJson = await GET(makeRequest("https://app.example.test/api/portal/auth/me"), {
      params: Promise.resolve({ path: ["auth", "me"] }),
    });
    expect(resBadJson.status).toBe(502);
    expect(await resBadJson.json()).toMatchObject({
      error: { code: "UPSTREAM_INVALID_RESPONSE" },
    });

    // Network failure rejected as 502 without leaking upstream origin
    global.fetch = vi.fn(async () => {
      throw new Error("connect ECONNREFUSED portal-internal.example.test");
    }) as unknown as typeof fetch;
    const resDown = await GET(makeRequest("https://app.example.test/api/portal/auth/me"), {
      params: Promise.resolve({ path: ["auth", "me"] }),
    });
    expect(resDown.status).toBe(502);
    const bodyDown = await resDown.json();
    expect(bodyDown).toMatchObject({ error: { code: "UPSTREAM_UNAVAILABLE", retryable: true } });
    expect(JSON.stringify(bodyDown)).not.toContain("portal-internal.example.test");
  });

  it("preserves multiple Set-Cookie headers separately with all security attributes intact", async () => {
    const cookieA =
      "cb_portal_session=tok_multi_1; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=86400";
    const cookieB =
      "cb_portal_hint=en; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=3600";

    global.fetch = vi.fn(async () => {
      const headers = new Headers({ "Content-Type": "application/json" });
      headers.append("Set-Cookie", cookieA);
      headers.append("Set-Cookie", cookieB);
      return new Response(
        JSON.stringify({
          user: { id: "u1", email: "student@example.edu", preferred_language: "en" },
          csrf_token: "csrf_multi",
        }),
        { status: 200, headers }
      );
    }) as unknown as typeof fetch;

    const res = await POST(
      makeRequest("https://app.example.test/api/portal/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json", Origin: "https://app.example.test" },
        body: JSON.stringify({ email: "student@example.edu", password: "StrongPassword!123" }),
      }),
      { params: Promise.resolve({ path: ["auth", "login"] }) }
    );

    expect(res.status).toBe(200);
    const setCookies = res.headers.getSetCookie();
    expect(setCookies).toHaveLength(2);
    expect(setCookies[0]).toBe(cookieA);
    expect(setCookies[1]).toBe(cookieB);
    for (const c of setCookies) {
      expect(c).toContain("HttpOnly");
      expect(c).toContain("Secure");
      expect(c).toContain("SameSite=Lax");
      expect(c).toContain("Path=/");
      expect(c).toContain("Max-Age=");
    }
  });

  it("returns safe 502 on non-JSON upstream HTML error pages without leaking HTML or infra details", async () => {
    const rawHtml =
      "<!doctype html><html><body><h1>502 Bad Gateway</h1><p>Render internal-node-42 waking up</p></body></html>";
    global.fetch = vi.fn(
      async () =>
        new Response(rawHtml, {
          status: 502,
          headers: { "Content-Type": "text/html; charset=utf-8" },
        })
    ) as unknown as typeof fetch;

    const res = await GET(makeRequest("https://app.example.test/api/portal/auth/me"), {
      params: Promise.resolve({ path: ["auth", "me"] }),
    });

    expect(res.status).toBe(502);
    expect(res.headers.get("content-type")).toContain("application/json");
    expect(res.headers.get("cache-control")).toBe("no-store, private");
    const body = await res.json();
    expect(body).toMatchObject({
      error: { code: "UPSTREAM_INVALID_RESPONSE", retryable: true },
    });
    const serialized = JSON.stringify(body);
    expect(serialized).not.toContain("<html");
    expect(serialized).not.toContain("Render");
    expect(serialized).not.toContain("internal-node-42");
  });
});
