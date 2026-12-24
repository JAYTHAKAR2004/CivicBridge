import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  deleteAssistantConversation,
  fetchAssistantCsrfToken,
  listAssistantConversationsWithCsrf,
} from "@/lib/api/assistant";
import { ApiClientError } from "@/lib/api/client";

describe("assistant CSRF token recovery lifecycle", () => {
  const originalFetch = global.fetch;

  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  afterEach(() => {
    global.fetch = originalFetch;
    vi.restoreAllMocks();
  });

  it("recovers session-bound X-CSRF-Token after reload and forwards it on DELETE without web storage", async () => {
    const recoveredToken = "f".repeat(64);
    const fetchSpy = vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/assistant/conversations" && init?.method === "GET") {
        expect(init.credentials).toBe("same-origin");
        expect(init.cache).toBe("no-store");
        return new Response(JSON.stringify({ conversations: [], total_conversations: 0 }), {
          status: 200,
          headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": recoveredToken,
          },
        });
      }
      if (url === "/api/assistant/conversations/conv_reload123" && init?.method === "DELETE") {
        const headers = new Headers(init.headers);
        expect(headers.get("x-csrf-token")).toBe(recoveredToken);
        expect(init.credentials).toBe("include");
        return new Response(null, { status: 204 });
      }
      throw new Error(`Unexpected fetch: ${init?.method} ${url}`);
    });
    global.fetch = fetchSpy as unknown as typeof fetch;

    const csrf = await fetchAssistantCsrfToken();
    expect(csrf).toBe(recoveredToken);

    await deleteAssistantConversation("conv_reload123", csrf);
    expect(fetchSpy).toHaveBeenCalledTimes(2);
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });

  it("rejects cleanly on 401 when no assistant session cookie exists", async () => {
    global.fetch = vi.fn(async () =>
      new Response(
        JSON.stringify({
          error: {
            code: "ASSISTANT_SESSION_REQUIRED",
            message: "An active assistant session cookie is required to access conversations.",
            request_id: "req-1",
            retryable: false,
          },
        }),
        { status: 401, headers: { "Content-Type": "application/json" } }
      )
    ) as unknown as typeof fetch;

    await expect(listAssistantConversationsWithCsrf()).rejects.toMatchObject({
      status: 401,
      code: "ASSISTANT_SESSION_REQUIRED",
    });
  });

  it("fails closed when GET response omits X-CSRF-Token", async () => {
    global.fetch = vi.fn(async () =>
      new Response(JSON.stringify({ conversations: [], total_conversations: 0 }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    ) as unknown as typeof fetch;

    await expect(fetchAssistantCsrfToken()).rejects.toBeInstanceOf(ApiClientError);
    await expect(fetchAssistantCsrfToken()).rejects.toMatchObject({
      status: 403,
      code: "CSRF_TOKEN_MISSING",
    });
  });
});
