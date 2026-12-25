import { appConfig } from "@/config/app";
import type { ApiErrorEnvelope } from "@/types";

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId?: string;
  readonly retryable: boolean;

  constructor(options: {
    message: string;
    status: number;
    code: string;
    requestId?: string;
    retryable?: boolean;
  }) {
    super(options.message);
    this.name = "ApiClientError";
    this.status = options.status;
    this.code = options.code;
    this.requestId = options.requestId;
    this.retryable = Boolean(options.retryable);
  }
}

export class EndpointUnavailableError extends ApiClientError {
  constructor(endpointLabel: string) {
    super({
      message: `${endpointLabel} is not yet implemented on the Phase A backend.`,
      status: 501,
      code: "ENDPOINT_NOT_IMPLEMENTED",
      retryable: false,
    });
    this.name = "EndpointUnavailableError";
  }
}

interface RequestOptions extends RequestInit {
  includeCredentials?: boolean;
  csrfToken?: string | null;
  timeoutMs?: number;
}

export async function apiFetch<T>(url: string, options: RequestOptions = {}): Promise<T> {
  const {
    includeCredentials = false,
    csrfToken,
    timeoutMs = appConfig.requestTimeoutMs,
    headers,
    signal,
    ...rest
  } = options;

  const requestHeaders = new Headers(headers);
  if (!requestHeaders.has("Accept")) {
    requestHeaders.set("Accept", "application/json");
  }
  if (rest.body && !requestHeaders.has("Content-Type")) {
    requestHeaders.set("Content-Type", "application/json");
  }
  if (csrfToken) {
    requestHeaders.set("X-CSRF-Token", csrfToken);
  }

  const controller = new AbortController();
  let timedOut = false;
  const timeoutId = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  const forwardAbort = () => controller.abort();
  if (signal) {
    if (signal.aborted) controller.abort();
    else signal.addEventListener("abort", forwardAbort, { once: true });
  }

  let response: Response;
  try {
    response = await fetch(url, {
      ...rest,
      headers: requestHeaders,
      credentials: includeCredentials ? "include" : "omit",
      signal: controller.signal,
    });
  } catch {
    if (timedOut) {
      throw new ApiClientError({
        message: "The request timed out. Please check your connection and try again.",
        status: 0,
        code: "REQUEST_TIMEOUT",
        retryable: true,
      });
    }
    throw new ApiClientError({
      message: "Unable to reach the backend service. Please verify it is running and try again.",
      status: 0,
      code: "NETWORK_ERROR",
      retryable: true,
    });
  } finally {
    clearTimeout(timeoutId);
    signal?.removeEventListener("abort", forwardAbort);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");

  if (!response.ok) {
    if (isJson) {
      let payload: Partial<ApiErrorEnvelope> | null = null;
      try {
        payload = (await response.json()) as Partial<ApiErrorEnvelope>;
      } catch {
        payload = null;
      }
      if (payload?.error) {
        throw new ApiClientError({
          message: payload.error.message,
          status: response.status,
          code: payload.error.code,
          requestId: payload.error.request_id,
          retryable: payload.error.retryable,
        });
      }
    }
    throw new ApiClientError({
      message:
        response.status === 404
          ? "The requested endpoint or record was not found."
          : "The service returned an unexpected error.",
      status: response.status,
      code: `HTTP_${response.status}`,
      requestId: response.headers.get("X-Request-ID") || undefined,
      retryable: response.status >= 500,
    });
  }

  if (!isJson) {
    throw new ApiClientError({
      message: "Unexpected non-JSON response from service.",
      status: response.status,
      code: "INVALID_RESPONSE",
      retryable: false,
    });
  }

  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiClientError({
      message: "Malformed JSON response from service.",
      status: response.status,
      code: "INVALID_RESPONSE",
      retryable: false,
    });
  }
}
