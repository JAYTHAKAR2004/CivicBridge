import { NextRequest } from "next/server";
import { afterEach, describe, expect, it, vi } from "vitest";

import { GET as healthGet } from "@/app/api/health/route";
import { GET as proxyGet } from "@/app/api/assistant/[...path]/route";

describe("production runtime configuration", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.resetModules();
  });

  it("refuses to proxy in production when SCHOLARSHIPS_INTERNAL_API_BASE is unset (no localhost default)", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("SCHOLARSHIPS_INTERNAL_API_BASE", "");
    const fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);

    const res = await proxyGet(new NextRequest("http://portal.test/api/assistant/conversations"), {
      params: Promise.resolve({ path: ["conversations"] }),
    });
    expect(res.status).toBe(500);
    expect(await res.json()).toMatchObject({ error: { code: "PROXY_CONFIGURATION_ERROR" } });
    expect(fetchSpy).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });

  it("keeps NEXT_PUBLIC_PORTAL_API_BASE optional in production builds and never falls back to localhost", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("NEXT_PUBLIC_PORTAL_API_BASE", "");
    vi.stubEnv("NEXT_PUBLIC_SCHOLARSHIPS_API_BASE", "");
    vi.resetModules();
    const { appConfig: prodUnsetConfig } = await import("@/config/app");
    expect(prodUnsetConfig.portalApiBase).toBe("");
    expect(prodUnsetConfig.scholarshipsApiBase).toBe("");
    expect(JSON.stringify(prodUnsetConfig)).not.toMatch(/127\.0\.0\.1|localhost/);

    vi.stubEnv("NEXT_PUBLIC_PORTAL_API_BASE", "https://api-portal.example.test/");
    vi.resetModules();
    const { appConfig } = await import("@/config/app");
    expect(appConfig.portalApiBase).toBe("https://api-portal.example.test");
    expect(appConfig.scholarshipsApiBase).toBe("");
    expect(JSON.stringify(appConfig)).not.toMatch(/127\.0\.0\.1|localhost/);
  });

  it("rejects non-http(s) and credential-bearing public base URLs", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("NEXT_PUBLIC_PORTAL_API_BASE", "ftp://example.test");
    vi.resetModules();
    await expect(import("@/config/app")).rejects.toThrow(/http or https/);

    vi.stubEnv("NEXT_PUBLIC_PORTAL_API_BASE", "https://user:pw@example.test");
    vi.resetModules();
    await expect(import("@/config/app")).rejects.toThrow(/credentials/);
  });

  it("exposes an uncached, information-free health endpoint", async () => {
    const res = healthGet();
    expect(res.status).toBe(200);
    expect(res.headers.get("cache-control")).toBe("no-store");
    expect(await res.json()).toEqual({ status: "ok", service: "citizen-portal-frontend" });
  });
});
