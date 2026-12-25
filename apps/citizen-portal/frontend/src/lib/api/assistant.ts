import { appConfig } from "@/config/app";
import { ApiClientError, apiFetch } from "@/lib/api/client";
import type {
  ApiErrorEnvelope,
  AssistantChatResponse,
  AssistantConversationDetailResponse,
  AssistantConversationListResponse,
  IntegrationStatus,
  Locale,
} from "@/types";

/**
 * Same-origin proxy client for Scholarship Services Conversational Assistant (Phase C6).
 * Requests flow through `/api/assistant/*` so the anonymous HttpOnly session cookie
 * (`cb_assistant_session`) and CSRF token stay scoped cleanly without exposing backend
 * URLs, secrets, or Citizen Portal auth cookies.
 *
 * Gemini direct browser execution (Phase G) remains UNVERIFIED.
 */
export const ASSISTANT_INTEGRATION_STATUS: IntegrationStatus = "connected";
export const GEMINI_BROWSER_STATUS = "UNVERIFIED" as const;

const ASSISTANT_PROXY_BASE = "/api/assistant";
const ASSISTANT_TIMEOUT_MS = 50_000;

export interface SendAssistantResult {
  data: AssistantChatResponse;
  csrfToken: string | null;
}

export async function sendAssistantMessage(payload: {
  message: string;
  locale: Locale;
  conversationId?: string | null;
  context?: Record<string, unknown>;
}): Promise<SendAssistantResult> {
  const controller = new AbortController();
  let timedOut = false;
  const timeoutId = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, Math.max(appConfig.requestTimeoutMs, ASSISTANT_TIMEOUT_MS));

  let response: Response;
  try {
    response = await fetch(`${ASSISTANT_PROXY_BASE}/chat`, {
      method: "POST",
      credentials: "same-origin",
      cache: "no-store",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        conversation_id: payload.conversationId ?? undefined,
        message: payload.message,
        language: payload.locale,
        context: payload.context ?? undefined,
      }),
      signal: controller.signal,
    });
  } catch {
    if (timedOut) {
      throw new ApiClientError({
        message: "The assistant request timed out. Please try again.",
        status: 504,
        code: "REQUEST_TIMEOUT",
        retryable: true,
      });
    }
    throw new ApiClientError({
      message: "Unable to reach the assistant service. Please try again.",
      status: 0,
      code: "NETWORK_ERROR",
      retryable: true,
    });
  } finally {
    clearTimeout(timeoutId);
  }

  const csrfToken = response.headers.get("x-csrf-token");
  const contentType = response.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");

  if (!response.ok) {
    if (isJson) {
      let errorBody: Partial<ApiErrorEnvelope> | null = null;
      try {
        errorBody = (await response.json()) as Partial<ApiErrorEnvelope>;
      } catch {
        errorBody = null;
      }
      if (errorBody?.error) {
        throw new ApiClientError({
          message: errorBody.error.message,
          status: response.status,
          code: errorBody.error.code,
          requestId: errorBody.error.request_id,
          retryable: errorBody.error.retryable,
        });
      }
    }
    throw new ApiClientError({
      message: "The assistant service returned an unexpected error.",
      status: response.status,
      code: `HTTP_${response.status}`,
      requestId: response.headers.get("x-request-id") || undefined,
      retryable: response.status >= 500,
    });
  }

  if (!isJson) {
    throw new ApiClientError({
      message: "Unexpected non-JSON response from assistant service.",
      status: response.status,
      code: "INVALID_RESPONSE",
      retryable: false,
    });
  }

  let data: AssistantChatResponse;
  try {
    data = (await response.json()) as AssistantChatResponse;
  } catch {
    throw new ApiClientError({
      message: "Malformed JSON response from assistant service.",
      status: response.status,
      code: "INVALID_RESPONSE",
      retryable: false,
    });
  }
  return { data, csrfToken };
}

export interface ListAssistantConversationsResult {
  data: AssistantConversationListResponse;
  csrfToken: string | null;
}

export async function listAssistantConversationsWithCsrf(): Promise<ListAssistantConversationsResult> {
  const controller = new AbortController();
  let timedOut = false;
  const timeoutId = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, ASSISTANT_TIMEOUT_MS);

  let response: Response;
  try {
    response = await fetch(`${ASSISTANT_PROXY_BASE}/conversations`, {
      method: "GET",
      credentials: "same-origin",
      cache: "no-store",
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });
  } catch {
    if (timedOut) {
      throw new ApiClientError({
        message: "The assistant request timed out. Please try again.",
        status: 504,
        code: "REQUEST_TIMEOUT",
        retryable: true,
      });
    }
    throw new ApiClientError({
      message: "Unable to reach the assistant service. Please try again.",
      status: 0,
      code: "NETWORK_ERROR",
      retryable: true,
    });
  } finally {
    clearTimeout(timeoutId);
  }

  const csrfToken = response.headers.get("x-csrf-token");
  const contentType = response.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");

  if (!response.ok) {
    if (isJson) {
      let errorBody: Partial<ApiErrorEnvelope> | null = null;
      try {
        errorBody = (await response.json()) as Partial<ApiErrorEnvelope>;
      } catch {
        errorBody = null;
      }
      if (errorBody?.error) {
        throw new ApiClientError({
          message: errorBody.error.message,
          status: response.status,
          code: errorBody.error.code,
          requestId: errorBody.error.request_id,
          retryable: errorBody.error.retryable,
        });
      }
    }
    throw new ApiClientError({
      message: "Unable to load assistant conversations.",
      status: response.status,
      code: `HTTP_${response.status}`,
      requestId: response.headers.get("x-request-id") || undefined,
      retryable: response.status >= 500,
    });
  }

  if (!isJson) {
    throw new ApiClientError({
      message: "Unexpected non-JSON response from assistant service.",
      status: response.status,
      code: "INVALID_RESPONSE",
      retryable: false,
    });
  }

  let data: AssistantConversationListResponse;
  try {
    data = (await response.json()) as AssistantConversationListResponse;
  } catch {
    throw new ApiClientError({
      message: "Malformed JSON response from assistant service.",
      status: response.status,
      code: "INVALID_RESPONSE",
      retryable: false,
    });
  }
  return { data, csrfToken };
}

export async function listAssistantConversations(): Promise<AssistantConversationListResponse> {
  const { data } = await listAssistantConversationsWithCsrf();
  return data;
}

/**
 * Safely recover the session-bound HMAC CSRF token after a browser reload
 * via the existing cookie-authenticated `GET /api/assistant/conversations`
 * endpoint. Token is returned strictly for in-memory React state — never
 * persisted to localStorage or sessionStorage.
 */
export async function fetchAssistantCsrfToken(): Promise<string> {
  const { csrfToken } = await listAssistantConversationsWithCsrf();
  if (!csrfToken) {
    throw new ApiClientError({
      message: "Missing CSRF token from assistant session.",
      status: 403,
      code: "CSRF_TOKEN_MISSING",
      retryable: false,
    });
  }
  return csrfToken;
}

export async function getAssistantConversation(
  conversationId: string
): Promise<AssistantConversationDetailResponse> {
  return apiFetch<AssistantConversationDetailResponse>(
    `${ASSISTANT_PROXY_BASE}/conversations/${encodeURIComponent(conversationId)}`,
    {
      method: "GET",
      includeCredentials: true,
      cache: "no-store",
      timeoutMs: ASSISTANT_TIMEOUT_MS,
    }
  );
}

export async function deleteAssistantConversation(
  conversationId: string,
  csrfToken: string | null
): Promise<void> {
  await apiFetch<void>(
    `${ASSISTANT_PROXY_BASE}/conversations/${encodeURIComponent(conversationId)}`,
    {
      method: "DELETE",
      includeCredentials: true,
      csrfToken,
      cache: "no-store",
      timeoutMs: ASSISTANT_TIMEOUT_MS,
    }
  );
}
