import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";
export const maxDuration = 60;

// Local-development convenience only. Production requires SCHOLARSHIPS_INTERNAL_API_BASE explicitly.
const DEV_ONLY_INTERNAL_API_BASE = "http://127.0.0.1:8001";
const DEFAULT_ASSISTANT_COOKIE_NAME = "cb_assistant_session";
const DEFAULT_TIMEOUT_MS = 25_000;
const MAX_POST_BODY_BYTES = 32 * 1024;
const CONV_ID_RE = /^conv_[A-Za-z0-9_-]{1,59}$/;
const SAFE_REQUEST_ID_RE = /^[A-Za-z0-9._:-]{1,64}$/;
const SAFE_COOKIE_NAME_RE = /^[A-Za-z0-9_-]{1,64}$/;

const NO_STORE_HEADERS = {
  "Cache-Control": "no-store, private",
  Pragma: "no-cache",
  Vary: "Cookie",
} as const;

type AllowedRoute = {
  upstreamPath: string;
  methods: ReadonlySet<string>;
};

function jsonError(
  status: number,
  code: string,
  message: string,
  retryable: boolean,
  requestId?: string
): NextResponse {
  const headers = new Headers(NO_STORE_HEADERS);
  headers.set("Content-Type", "application/json");
  if (requestId) {
    headers.set("X-Request-ID", requestId);
  }
  return NextResponse.json(
    {
      error: {
        code,
        message,
        request_id: requestId ?? crypto.randomUUID(),
        retryable,
      },
    },
    { status, headers }
  );
}

function resolveUpstreamOrigin(): string | null {
  const configured = process.env.SCHOLARSHIPS_INTERNAL_API_BASE?.trim();
  const raw =
    configured || (process.env.NODE_ENV === "production" ? "" : DEV_ONLY_INTERNAL_API_BASE);
  if (!raw) return null;
  try {
    const parsed = new URL(raw);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      return null;
    }
    if (parsed.username || parsed.password || parsed.search || parsed.hash) {
      return null;
    }
    const cleanPath = parsed.pathname.replace(/\/+$/, "");
    return `${parsed.origin}${cleanPath}`;
  } catch {
    return null;
  }
}

function resolveTimeoutMs(): number {
  const raw = Number(process.env.SCHOLARSHIPS_PROXY_TIMEOUT_MS);
  if (Number.isFinite(raw) && raw >= 1_000 && raw <= 60_000) {
    return Math.floor(raw);
  }
  return DEFAULT_TIMEOUT_MS;
}

function resolveAssistantCookieName(): string {
  const raw = (
    process.env.SCHOLARSHIPS_ASSISTANT_SESSION_COOKIE_NAME ?? DEFAULT_ASSISTANT_COOKIE_NAME
  ).trim();
  return SAFE_COOKIE_NAME_RE.test(raw) ? raw : DEFAULT_ASSISTANT_COOKIE_NAME;
}

function matchAllowedRoute(segments: string[]): AllowedRoute | null {
  if (!segments.length) return null;
  // Reject path traversal, backslashes, or empty/encoded separator segments.
  for (const seg of segments) {
    if (!seg || seg === "." || seg === ".." || seg.includes("/") || seg.includes("\\")) {
      return null;
    }
  }

  if (segments.length === 1 && segments[0] === "chat") {
    return {
      upstreamPath: "/api/v1/assistant/chat",
      methods: new Set(["POST"]),
    };
  }
  if (segments.length === 1 && segments[0] === "conversations") {
    return {
      upstreamPath: "/api/v1/assistant/conversations",
      methods: new Set(["GET"]),
    };
  }
  if (segments.length === 2 && segments[0] === "conversations") {
    const convId = segments[1];
    if (convId && CONV_ID_RE.test(convId)) {
      return {
        upstreamPath: `/api/v1/assistant/conversations/${convId}`,
        methods: new Set(["GET", "DELETE"]),
      };
    }
  }
  return null;
}

/**
 * Forward ONLY the anonymous assistant cookie to Scholarship Services so Citizen
 * Portal authentication cookies (`cb_portal_session`, etc.) never cross boundaries.
 */
function filterAssistantCookieHeader(rawCookieHeader: string | null, cookieName: string): string | null {
  if (!rawCookieHeader) return null;
  const parts = rawCookieHeader.split(";");
  for (const part of parts) {
    const eqIndex = part.indexOf("=");
    if (eqIndex <= 0) continue;
    const name = part.slice(0, eqIndex).trim();
    const value = part.slice(eqIndex + 1).trim();
    if (name === cookieName && value) {
      return `${cookieName}=${value}`;
    }
  }
  return null;
}

function buildUpstreamHeaders(req: NextRequest, cookieName: string): Headers {
  const headers = new Headers();
  const filteredCookie = filterAssistantCookieHeader(req.headers.get("cookie"), cookieName);
  if (filteredCookie) {
    headers.set("Cookie", filteredCookie);
  }

  for (const headerName of [
    "x-csrf-token",
    "origin",
    "sec-fetch-site",
    "accept",
    "accept-language",
    "content-type",
  ]) {
    const value = req.headers.get(headerName);
    if (value) {
      headers.set(headerName, value);
    }
  }

  const requestId = req.headers.get("x-request-id");
  if (requestId && SAFE_REQUEST_ID_RE.test(requestId.trim())) {
    headers.set("X-Request-ID", requestId.trim());
  }

  if (!headers.has("Accept")) {
    headers.set("Accept", "application/json");
  }
  return headers;
}

function copySafeResponseHeaders(upstream: Response): Headers {
  const headers = new Headers();

  const contentType = upstream.headers.get("content-type");
  if (contentType) headers.set("Content-Type", contentType);

  const csrfToken = upstream.headers.get("x-csrf-token");
  if (csrfToken) headers.set("X-CSRF-Token", csrfToken);

  const requestId = upstream.headers.get("x-request-id");
  if (requestId && SAFE_REQUEST_ID_RE.test(requestId.trim())) {
    headers.set("X-Request-ID", requestId.trim());
  }

  const getSetCookie = (upstream.headers as Headers & { getSetCookie?: () => string[] })
    .getSetCookie;
  if (typeof getSetCookie === "function") {
    for (const cookie of getSetCookie.call(upstream.headers)) {
      headers.append("Set-Cookie", cookie);
    }
  } else {
    const singleSetCookie = upstream.headers.get("set-cookie");
    if (singleSetCookie) {
      headers.append("Set-Cookie", singleSetCookie);
    }
  }

  // Always enforce no-store on private assistant responses.
  headers.set("Cache-Control", NO_STORE_HEADERS["Cache-Control"]);
  headers.set("Pragma", NO_STORE_HEADERS.Pragma);
  headers.set("Vary", NO_STORE_HEADERS.Vary);
  return headers;
}

async function handleProxy(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  const rawRequestId = req.headers.get("x-request-id");
  const requestId =
    rawRequestId && SAFE_REQUEST_ID_RE.test(rawRequestId.trim())
      ? rawRequestId.trim()
      : crypto.randomUUID();

  const { path } = await context.params;
  const route = matchAllowedRoute(path ?? []);
  if (!route) {
    return jsonError(404, "NOT_FOUND", "Assistant endpoint not found.", false, requestId);
  }

  const method = req.method.toUpperCase();
  if (!route.methods.has(method)) {
    const res = jsonError(
      405,
      "METHOD_NOT_ALLOWED",
      "HTTP method is not allowed for this assistant endpoint.",
      false,
      requestId
    );
    res.headers.set("Allow", Array.from(route.methods).join(", "));
    return res;
  }

  const upstreamOrigin = resolveUpstreamOrigin();
  if (!upstreamOrigin) {
    return jsonError(
      500,
      "PROXY_CONFIGURATION_ERROR",
      "Assistant service upstream URL is not properly configured.",
      false,
      requestId
    );
  }

  const targetUrl = `${upstreamOrigin}${route.upstreamPath}`;
  const cookieName = resolveAssistantCookieName();
  const headers = buildUpstreamHeaders(req, cookieName);
  if (!headers.has("X-Request-ID")) {
    headers.set("X-Request-ID", requestId);
  }

  let body: string | undefined;
  if (method === "POST") {
    const contentLengthHeader = req.headers.get("content-length");
    if (contentLengthHeader) {
      const parsedLen = Number(contentLengthHeader);
      if (Number.isFinite(parsedLen) && parsedLen > MAX_POST_BODY_BYTES) {
        return jsonError(413, "PAYLOAD_TOO_LARGE", "Request body is too large.", false, requestId);
      }
    }
    const text = await req.text();
    if (Buffer.byteLength(text, "utf8") > MAX_POST_BODY_BYTES) {
      return jsonError(413, "PAYLOAD_TOO_LARGE", "Request body is too large.", false, requestId);
    }
    body = text;
  }

  const controller = new AbortController();
  const timeoutMs = resolveTimeoutMs();
  let timedOut = false;
  const timeoutId = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  let upstream: Response;
  try {
    upstream = await fetch(targetUrl, {
      method,
      headers,
      body,
      cache: "no-store",
      redirect: "manual",
      signal: controller.signal,
    });
  } catch {
    if (timedOut) {
      return jsonError(
        504,
        "GATEWAY_TIMEOUT",
        "The assistant service timed out. Please try again.",
        true,
        requestId
      );
    }
    return jsonError(
      502,
      "UPSTREAM_UNAVAILABLE",
      "Unable to reach the assistant service. Please try again later.",
      true,
      requestId
    );
  } finally {
    clearTimeout(timeoutId);
  }

  if (upstream.status >= 300 && upstream.status < 400) {
    return jsonError(
      502,
      "UPSTREAM_REDIRECT_REJECTED",
      "Assistant service returned an unexpected redirect.",
      false,
      requestId
    );
  }

  const responseHeaders = copySafeResponseHeaders(upstream);
  if (upstream.status === 204) {
    return new NextResponse(null, { status: 204, headers: responseHeaders });
  }

  const upstreamContentType = upstream.headers.get("content-type") || "";
  const responseBody = await upstream.text();
  if (!upstreamContentType.includes("application/json")) {
    return jsonError(
      502,
      "UPSTREAM_INVALID_RESPONSE",
      "Assistant service returned an unexpected non-JSON payload.",
      upstream.status >= 500,
      requestId
    );
  }
  try {
    JSON.parse(responseBody);
  } catch {
    return jsonError(
      502,
      "UPSTREAM_INVALID_RESPONSE",
      "Assistant service returned malformed JSON.",
      true,
      requestId
    );
  }

  return new NextResponse(responseBody, {
    status: upstream.status,
    headers: responseHeaders,
  });
}

export const GET = handleProxy;
export const POST = handleProxy;
export const DELETE = handleProxy;
