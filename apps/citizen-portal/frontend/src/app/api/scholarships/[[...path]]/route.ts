import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";
export const maxDuration = 60;

// Local-development convenience only. Production requires SCHOLARSHIPS_INTERNAL_API_BASE explicitly.
const DEV_ONLY_INTERNAL_API_BASE = "http://127.0.0.1:8001";
const DEFAULT_TIMEOUT_MS = 15_000;
const MAX_POST_BODY_BYTES = 32 * 1024;
const SAFE_SCHEME_ID_RE = /^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$/;
const SAFE_REQUEST_ID_RE = /^[A-Za-z0-9._:-]{1,64}$/;

const NO_STORE_HEADERS = {
  "Cache-Control": "no-store, private",
  Pragma: "no-cache",
} as const;

const LIST_QUERY_ALLOWLIST = new Set([
  "q",
  "education_level",
  "coverage",
  "category",
  "income_ceiling",
  "status",
  "include_stale",
  "sort",
  "page",
  "page_size",
]);

const FILTERS_QUERY_ALLOWLIST = new Set(["include_stale"]);
const DOCUMENTS_QUERY_ALLOWLIST = new Set(["lang", "is_mandatory"]);

type AllowedRoute = {
  upstreamPath: string;
  methods: ReadonlySet<string>;
  queryAllowlist: ReadonlySet<string>;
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

function matchAllowedRoute(segments: string[]): AllowedRoute | null {
  for (const seg of segments) {
    if (!seg || seg === "." || seg === ".." || seg.includes("/") || seg.includes("\\")) {
      return null;
    }
  }

  if (segments.length === 0) {
    return {
      upstreamPath: "/api/v1/scholarships",
      methods: new Set(["GET"]),
      queryAllowlist: LIST_QUERY_ALLOWLIST,
    };
  }

  if (segments.length === 1 && segments[0] === "filters") {
    return {
      upstreamPath: "/api/v1/scholarships/filters",
      methods: new Set(["GET"]),
      queryAllowlist: FILTERS_QUERY_ALLOWLIST,
    };
  }

  if (segments.length === 2 && segments[0] === "health") {
    const probe = segments[1];
    if (probe === "live" || probe === "ready") {
      return {
        upstreamPath: `/api/v1/health/${probe}`,
        methods: new Set(["GET"]),
        queryAllowlist: new Set(),
      };
    }
    return null;
  }

  const schemeId = segments[0];
  if (
    !schemeId ||
    schemeId === "filters" ||
    schemeId === "health" ||
    !SAFE_SCHEME_ID_RE.test(schemeId)
  ) {
    return null;
  }
  const encodedId = encodeURIComponent(schemeId);

  if (segments.length === 1) {
    return {
      upstreamPath: `/api/v1/scholarships/${encodedId}`,
      methods: new Set(["GET"]),
      queryAllowlist: new Set(),
    };
  }

  if (segments.length === 2 && segments[1] === "documents") {
    return {
      upstreamPath: `/api/v1/scholarships/${encodedId}/documents`,
      methods: new Set(["GET"]),
      queryAllowlist: DOCUMENTS_QUERY_ALLOWLIST,
    };
  }

  if (segments.length === 3 && segments[1] === "eligibility" && segments[2] === "evaluate") {
    return {
      upstreamPath: `/api/v1/scholarships/${encodedId}/eligibility/evaluate`,
      methods: new Set(["POST"]),
      queryAllowlist: new Set(),
    };
  }

  return null;
}

function buildFilteredQueryString(
  searchParams: URLSearchParams,
  allowlist: ReadonlySet<string>
): string {
  if (allowlist.size === 0) return "";
  const filtered = new URLSearchParams();
  for (const [key, value] of searchParams.entries()) {
    if (allowlist.has(key) && value !== "") {
      filtered.append(key, value);
    }
  }
  const qs = filtered.toString();
  return qs ? `?${qs}` : "";
}

/**
 * Credential-free upstream request headers: never forwards Citizen Portal or
 * assistant session cookies or Authorization headers to discovery/documents/eligibility.
 */
function buildUpstreamHeaders(req: NextRequest, requestId: string, method: string): Headers {
  const headers = new Headers();
  headers.set("Accept", req.headers.get("accept") || "application/json");
  const acceptLang = req.headers.get("accept-language");
  if (acceptLang) {
    headers.set("Accept-Language", acceptLang);
  }
  if (method === "POST") {
    headers.set("Content-Type", req.headers.get("content-type") || "application/json");
  }
  headers.set("X-Request-ID", requestId);
  return headers;
}

function copySafeResponseHeaders(upstream: Response): Headers {
  const headers = new Headers(NO_STORE_HEADERS);
  const contentType = upstream.headers.get("content-type");
  if (contentType) {
    headers.set("Content-Type", contentType);
  }
  const requestId = upstream.headers.get("x-request-id");
  if (requestId && SAFE_REQUEST_ID_RE.test(requestId.trim())) {
    headers.set("X-Request-ID", requestId.trim());
  }
  return headers;
}

async function handleProxy(
  req: NextRequest,
  context: { params: Promise<{ path?: string[] }> }
): Promise<NextResponse> {
  const rawRequestId = req.headers.get("x-request-id");
  const requestId =
    rawRequestId && SAFE_REQUEST_ID_RE.test(rawRequestId.trim())
      ? rawRequestId.trim()
      : crypto.randomUUID();

  const resolvedParams = await context.params;
  const route = matchAllowedRoute(resolvedParams.path ?? []);
  if (!route) {
    return jsonError(404, "NOT_FOUND", "Scholarship service endpoint not found.", false, requestId);
  }

  const method = req.method.toUpperCase();
  if (!route.methods.has(method)) {
    const res = jsonError(
      405,
      "METHOD_NOT_ALLOWED",
      "HTTP method is not allowed for this scholarship endpoint.",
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
      "Scholarship service upstream URL is not properly configured.",
      false,
      requestId
    );
  }

  const queryString = buildFilteredQueryString(req.nextUrl.searchParams, route.queryAllowlist);
  const targetUrl = `${upstreamOrigin}${route.upstreamPath}${queryString}`;
  const headers = buildUpstreamHeaders(req, requestId, method);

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
        "The scholarship service timed out. Please try again.",
        true,
        requestId
      );
    }
    return jsonError(
      502,
      "UPSTREAM_UNAVAILABLE",
      "Unable to reach the scholarship service. Please try again later.",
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
      "Scholarship service returned an unexpected redirect.",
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
      "Scholarship service returned an unexpected non-JSON payload.",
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
      "Scholarship service returned malformed JSON.",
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
