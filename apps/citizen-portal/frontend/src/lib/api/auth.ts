import { appConfig } from "@/config/app";
import { apiFetch, EndpointUnavailableError } from "@/lib/api/client";
import type { LoginInput, RegisterInput } from "@/lib/validation/schemas";
import type { IntegrationStatus, UserAccount } from "@/types";

export const AUTH_INTEGRATION_STATUS: IntegrationStatus = "connected";

export interface AuthSessionResult {
  user: UserAccount;
  csrf_token: string;
}

export interface CsrfTokenResponse {
  csrf_token: string;
}

export async function loginAccount(input: LoginInput): Promise<AuthSessionResult> {
  return apiFetch<AuthSessionResult>(`${appConfig.portalApiBase}/api/v1/auth/login`, {
    method: "POST",
    includeCredentials: true,
    body: JSON.stringify({
      email: input.email,
      password: input.password,
    }),
  });
}

export async function registerAccount(
  input: Omit<RegisterInput, "confirmPassword">
): Promise<UserAccount> {
  return apiFetch<UserAccount>(`${appConfig.portalApiBase}/api/v1/auth/register`, {
    method: "POST",
    includeCredentials: true,
    body: JSON.stringify({
      email: input.email,
      password: input.password,
      preferred_language: input.preferred_language,
    }),
  });
}

export async function getCurrentUser(): Promise<UserAccount> {
  return apiFetch<UserAccount>(`${appConfig.portalApiBase}/api/v1/auth/me`, {
    method: "GET",
    includeCredentials: true,
  });
}

export async function fetchCsrfToken(): Promise<string> {
  const payload = await apiFetch<CsrfTokenResponse>(
    `${appConfig.portalApiBase}/api/v1/auth/csrf`,
    {
      method: "GET",
      includeCredentials: true,
    }
  );
  return payload.csrf_token;
}

export async function logoutAccount(csrfToken: string): Promise<void> {
  await apiFetch<void>(`${appConfig.portalApiBase}/api/v1/auth/logout`, {
    method: "POST",
    includeCredentials: true,
    csrfToken,
  });
}

export async function deleteAccount(): Promise<void> {
  throw new EndpointUnavailableError("DELETE /api/v1/auth/me");
}
