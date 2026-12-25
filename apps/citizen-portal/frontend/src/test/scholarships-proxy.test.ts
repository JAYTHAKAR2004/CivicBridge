import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GET, POST } from "@/app/api/scholarships/[[...path]]/route";

describe("Next.js same-origin scholarships proxy", () => {
  const originalFetch = global.fetch;
  const originalBase = process.env.SCHOLARSHIPS_INTERNAL_API_BASE;

  beforeEach(() => {
    process.env.SCHOLARSHIPS_INTERNAL_API_BASE = "http://127.0.0.1:8001";
  });

  afterEach(() => {
    global.fetch = originalFetch;
    if (originalBase === undefined) delete process.env.SCHOLARSHIPS_INTERNAL_API_BASE;
    else process.env.SCHOLARSHIPS_INTERNAL_API_BASE = originalBase;
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
  });

  it("blocks disallowed routes, path traversal, and invalid methods", async () => {
    const fetchSpy = vi.fn();
    global.fetch = fetchSpy as unknown as typeof fetch;

    const rTraversal = await GET(
      new NextRequest("http://127.0.0.1:3000/api/scholarships/../admin"),
      { params: Promise.resolve({ path: ["..", "admin"] }) }
    );
    expect(rTraversal.status).toBe(404);

    const rUnknownSub = await GET(
      new NextRequest("http://127.0.0.1:3000/api/scholarships/GJ-MYSY-UG/secret"),
      { params: Promise.resolve({ path: ["GJ-MYSY-UG", "secret"] }) }
    );
    expect(rUnknownSub.status).toBe(404);

    const rBadMethod = await POST(
      new NextRequest("http://127.0.0.1:3000/api/scholarships", { method: "POST", body: "{}" }),
      { params: Promise.resolve({ path: [] }) }
    );
    expect(rBadMethod.status).toBe(405);

    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("strips cookies/Authorization, filters query params, and enforces no-store", async () => {
    const fetchSpy = vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
      expect(String(input)).toBe(
        "http://127.0.0.1:8001/api/v1/scholarships?q=MYSY&coverage=gujarat_state&page=1"
      );
      const headers = new Headers(init?.headers);
      expect(headers.get("cookie")).toBeNull();
      expect(headers.get("authorization")).toBeNull();

      return new Response(
        JSON.stringify({
          items: [],
          pagination: { page: 1, page_size: 20, total_items: 0, total_pages: 0 },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    });
    global.fetch = fetchSpy as unknown as typeof fetch;

    const req = new NextRequest(
      "http://127.0.0.1:3000/api/scholarships?q=MYSY&coverage=gujarat_state&page=1&evil_param=1",
      {
        headers: {
          Cookie: "cb_portal_session=PORTAL_SECRET; cb_assistant_session=ASST_SECRET",
          Authorization: "Bearer secret_jwt",
        },
      }
    );

    const res = await GET(req, { params: Promise.resolve({ path: [] }) });
    expect(res.status).toBe(200);
    expect(res.headers.get("cache-control")).toBe("no-store, private");
  });

  it("forwards deterministic C1 eligibility evaluation POST without cookies", async () => {
    const fetchSpy = vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
      expect(String(input)).toBe(
        "http://127.0.0.1:8001/api/v1/scholarships/GJ-MYSY-UG/eligibility/evaluate"
      );
      const headers = new Headers(init?.headers);
      expect(headers.get("cookie")).toBeNull();
      expect(init?.method).toBe("POST");
      return new Response(JSON.stringify({ scholarship_id: "GJ-MYSY-UG" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });
    global.fetch = fetchSpy as unknown as typeof fetch;

    const res = await POST(
      new NextRequest("http://127.0.0.1:3000/api/scholarships/GJ-MYSY-UG/eligibility/evaluate", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Cookie: "cb_portal_session=SECRET",
        },
        body: JSON.stringify({ student_profile: { study_state: "Gujarat" } }),
      }),
      { params: Promise.resolve({ path: ["GJ-MYSY-UG", "eligibility", "evaluate"] }) }
    );
    expect(res.status).toBe(200);
    expect(res.headers.get("cache-control")).toBe("no-store, private");
  });

  it("fails closed in production when SCHOLARSHIPS_INTERNAL_API_BASE is unset", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("SCHOLARSHIPS_INTERNAL_API_BASE", "");
    const res = await GET(new NextRequest("http://portal.test/api/scholarships"), {
      params: Promise.resolve({ path: [] }),
    });
    expect(res.status).toBe(500);
    expect(await res.json()).toMatchObject({
      error: { code: "PROXY_CONFIGURATION_ERROR" },
    });
  });

  it("returns 502 UPSTREAM_INVALID_RESPONSE on non-JSON or truncated JSON from upstream", async () => {
    global.fetch = vi.fn(
      async () =>
        new Response("<html>502 Bad Gateway</html>", {
          status: 502,
          headers: { "Content-Type": "text/html" },
        })
    ) as unknown as typeof fetch;

    const rHtml = await GET(new NextRequest("http://127.0.0.1:3000/api/scholarships"), {
      params: Promise.resolve({ path: [] }),
    });
    expect(rHtml.status).toBe(502);
    expect(await rHtml.json()).toMatchObject({
      error: { code: "UPSTREAM_INVALID_RESPONSE" },
    });

    global.fetch = vi.fn(
      async () =>
        new Response('{"items": [truncated', {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
    ) as unknown as typeof fetch;

    const rCorrupt = await GET(new NextRequest("http://127.0.0.1:3000/api/scholarships"), {
      params: Promise.resolve({ path: [] }),
    });
    expect(rCorrupt.status).toBe(502);
    expect(await rCorrupt.json()).toMatchObject({
      error: { code: "UPSTREAM_INVALID_RESPONSE", retryable: true },
    });
  });

  it("returns 504 GATEWAY_TIMEOUT when upstream exceeds SCHOLARSHIPS_PROXY_TIMEOUT_MS", async () => {
    vi.stubEnv("SCHOLARSHIPS_PROXY_TIMEOUT_MS", "1000");
    global.fetch = vi.fn(
      (_input: string | URL | Request, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        })
    ) as unknown as typeof fetch;

    const rTimeout = await GET(new NextRequest("http://127.0.0.1:3000/api/scholarships"), {
      params: Promise.resolve({ path: [] }),
    });
    expect(rTimeout.status).toBe(504);
    expect(await rTimeout.json()).toMatchObject({
      error: { code: "GATEWAY_TIMEOUT", retryable: true },
    });
  });
});
