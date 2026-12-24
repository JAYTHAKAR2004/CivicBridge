import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { DELETE, GET, POST } from "@/app/api/assistant/[...path]/route";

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

describe("Next.js same-origin assistant proxy", () => {
  const originalFetch = global.fetch;
  const originalBase = process.env.SCHOLARSHIPS_INTERNAL_API_BASE;
  const originalTimeout = process.env.SCHOLARSHIPS_PROXY_TIMEOUT_MS;

  beforeEach(() => {
    process.env.SCHOLARSHIPS_INTERNAL_API_BASE = "http://127.0.0.1:8001";
    delete process.env.SCHOLARSHIPS_PROXY_TIMEOUT_MS;
  });

  afterEach(() => {
    global.fetch = originalFetch;
    if (originalBase === undefined) delete process.env.SCHOLARSHIPS_INTERNAL_API_BASE;
    else process.env.SCHOLARSHIPS_INTERNAL_API_BASE = originalBase;
    if (originalTimeout === undefined) delete process.env.SCHOLARSHIPS_PROXY_TIMEOUT_MS;
    else process.env.SCHOLARSHIPS_PROXY_TIMEOUT_MS = originalTimeout;
    vi.restoreAllMocks();
  });

  it("blocks disallowed routes, path traversal, and invalid conversation IDs", async () => {
    const fetchSpy = vi.fn();
    global.fetch = fetchSpy as unknown as typeof fetch;

    const rAdmin = await GET(makeRequest("http://127.0.0.1:3000/api/assistant/admin"), {
      params: Promise.resolve({ path: ["admin"] }),
    });
    expect(rAdmin.status).toBe(404);
    expect(rAdmin.headers.get("cache-control")).toBe("no-store, private");

    const rTraversal = await GET(
      makeRequest("http://127.0.0.1:3000/api/assistant/conversations/../secret"),
      { params: Promise.resolve({ path: ["conversations", "..", "secret"] }) }
    );
    expect(rTraversal.status).toBe(404);

    const rBadId = await GET(
      makeRequest("http://127.0.0.1:3000/api/assistant/conversations/not-a-conv"),
      { params: Promise.resolve({ path: ["conversations", "not-a-conv"] }) }
    );
    expect(rBadId.status).toBe(404);

    const rMethod = await GET(makeRequest("http://127.0.0.1:3000/api/assistant/chat"), {
      params: Promise.resolve({ path: ["chat"] }),
    });
    expect(rMethod.status).toBe(405);
    expect(rMethod.headers.get("allow")).toBe("POST");

    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("filters out Citizen Portal cookies and preserves assistant Cookie/Set-Cookie/CSRF/Origin", async () => {
    const fetchSpy = vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
      expect(String(input)).toBe("http://127.0.0.1:8001/api/v1/assistant/chat");
      const sentHeaders = new Headers(init?.headers);
      expect(sentHeaders.get("cookie")).toBe("cb_assistant_session=assistant_tok_123");
      expect(sentHeaders.get("origin")).toBe("http://127.0.0.1:3000");
      expect(sentHeaders.get("x-csrf-token")).toBe("csrf_in");
      expect(init?.redirect).toBe("manual");
      expect(init?.cache).toBe("no-store");

      const resHeaders = new Headers({
        "Content-Type": "application/json",
        "X-CSRF-Token": "csrf_out_64",
        "Set-Cookie":
          "cb_assistant_session=new_tok; HttpOnly; SameSite=Lax; Path=/; Max-Age=604800",
      });
      return new Response(JSON.stringify({ conversation_id: "conv_abc123" }), {
        status: 200,
        headers: resHeaders,
      });
    });
    global.fetch = fetchSpy as unknown as typeof fetch;

    const req = makeRequest("http://127.0.0.1:3000/api/assistant/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Origin: "http://127.0.0.1:3000",
        "X-CSRF-Token": "csrf_in",
        Cookie: "cb_portal_session=PORTAL_SECRET; cb_assistant_session=assistant_tok_123; other=1",
      },
      body: JSON.stringify({ message: "Hello" }),
    });

    const res = await POST(req, { params: Promise.resolve({ path: ["chat"] }) });
    expect(res.status).toBe(200);
    expect(res.headers.get("x-csrf-token")).toBe("csrf_out_64");
    expect(res.headers.get("set-cookie")).toContain("cb_assistant_session=new_tok");
    expect(res.headers.get("set-cookie")).toContain("HttpOnly");
    expect(res.headers.get("cache-control")).toBe("no-store, private");
    expect(res.headers.get("vary")).toBe("Cookie");
  });

  it("handles 204 DELETE passthrough cleanly", async () => {
    const fetchSpy = vi.fn(async () => new Response(null, { status: 204 }));
    global.fetch = fetchSpy as unknown as typeof fetch;

    const req = makeRequest("http://127.0.0.1:3000/api/assistant/conversations/conv_abc123", {
      method: "DELETE",
      headers: {
        Origin: "http://127.0.0.1:3000",
        "X-CSRF-Token": "csrf_valid",
        Cookie: "cb_assistant_session=tok",
      },
    });
    const res = await DELETE(req, {
      params: Promise.resolve({ path: ["conversations", "conv_abc123"] }),
    });
    expect(res.status).toBe(204);
    expect(res.headers.get("cache-control")).toBe("no-store, private");
  });

  it("returns 502 on unexpected upstream redirects or network failures", async () => {
    global.fetch = vi.fn(
      async () => new Response(null, { status: 302, headers: { Location: "https://evil.example" } })
    ) as unknown as typeof fetch;

    const resRedirect = await GET(
      makeRequest("http://127.0.0.1:3000/api/assistant/conversations"),
      { params: Promise.resolve({ path: ["conversations"] }) }
    );
    expect(resRedirect.status).toBe(502);
    expect(await resRedirect.json()).toMatchObject({
      error: { code: "UPSTREAM_REDIRECT_REJECTED" },
    });

    global.fetch = vi.fn(async () => {
      throw new Error("ECONNREFUSED");
    }) as unknown as typeof fetch;

    const resDown = await GET(makeRequest("http://127.0.0.1:3000/api/assistant/conversations"), {
      params: Promise.resolve({ path: ["conversations"] }),
    });
    expect(resDown.status).toBe(502);
    expect(await resDown.json()).toMatchObject({
      error: { code: "UPSTREAM_UNAVAILABLE", retryable: true },
    });
  });

  it("rejects malformed or credential-bearing upstream base URLs", async () => {
    process.env.SCHOLARSHIPS_INTERNAL_API_BASE = "https://user:pass@example.com";
    const res = await GET(makeRequest("http://127.0.0.1:3000/api/assistant/conversations"), {
      params: Promise.resolve({ path: ["conversations"] }),
    });
    expect(res.status).toBe(500);
    expect(await res.json()).toMatchObject({
      error: { code: "PROXY_CONFIGURATION_ERROR" },
    });
  });
});
