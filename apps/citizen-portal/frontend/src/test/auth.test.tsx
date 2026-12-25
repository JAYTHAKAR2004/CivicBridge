import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider, useAuth } from "@/components/providers/auth-provider";
import DashboardPage from "@/app/dashboard/page";
import LoginPage from "@/app/login/page";
import RegisterPage from "@/app/register/page";
import { apiFetch } from "@/lib/api/client";
import { LanguageProvider } from "@/lib/i18n/language-provider";

const pushMock = vi.fn();
const replaceMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock, replace: replaceMock }),
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => "/login",
}));

function AuthHarness() {
  const { user, isAuthenticated, isLoading, sessionMessage, logout } = useAuth();
  if (isLoading) return <p>loading</p>;
  return (
    <div>
      <span data-testid="auth-state">{isAuthenticated ? user?.email : "guest"}</span>
      {sessionMessage ? <span data-testid="session-msg">{sessionMessage}</span> : null}
      <button type="button" onClick={() => void logout()}>
        do-logout
      </button>
    </div>
  );
}

function renderWithProviders(ui: React.ReactElement) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <LanguageProvider>
        <AuthProvider>{ui}</AuthProvider>
      </LanguageProvider>
    </QueryClientProvider>
  );
}

describe("frontend authentication integration", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    pushMock.mockReset();
    replaceMock.mockReset();
    window.localStorage.clear();
    window.sessionStorage.clear();
  });

  it("validates weak password and submits registration to POST /api/portal/auth/register", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/portal/auth/me")) {
        return new Response(JSON.stringify({ error: { code: "UNAUTHORIZED", message: "Auth required", request_id: "r1", retryable: false } }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(
        JSON.stringify({ id: "u1", email: "new@example.edu", preferred_language: "en" }),
        { status: 201, headers: { "Content-Type": "application/json" } }
      );
    });

    renderWithProviders(<RegisterPage />);

    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "new@example.edu" } });
    fireEvent.change(screen.getByLabelText(/Password \(10\+/), { target: { value: "onlylettersonly" } });
    fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "onlylettersonly" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(
      await screen.findByText(/Password must include letters and at least one number or symbol/)
    ).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Password \(10\+/), { target: { value: "StrongPass!123" } });
    fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "StrongPass!123" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    await waitFor(() => expect(pushMock).toHaveBeenCalledWith("/login?registered=1"));
    const registerCall = fetchMock.mock.calls.find(([url]) => String(url).endsWith("/api/portal/auth/register"));
    expect(registerCall).toBeTruthy();
    expect(registerCall?.[1]?.credentials).toBe("include");
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
  });

  it("handles failed login and successful login without persisting secrets in web storage", async () => {
    let attempt = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/portal/auth/me")) {
        return new Response(JSON.stringify({ error: { code: "UNAUTHORIZED", message: "Auth required", request_id: "r1", retryable: false } }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        });
      }
      attempt += 1;
      if (attempt === 1) {
        return new Response(
          JSON.stringify({ error: { code: "INVALID_CREDENTIALS", message: "Invalid email or password.", request_id: "r2", retryable: false } }),
          { status: 401, headers: { "Content-Type": "application/json" } }
        );
      }
      return new Response(
        JSON.stringify({
          user: { id: "u1", email: "student@example.edu", preferred_language: "en" },
          csrf_token: "csrf-mem-only-token",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    });

    renderWithProviders(<LoginPage />);

    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "student@example.edu" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "WrongPass!123" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Invalid email or password.")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "RightPass!123" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(() => expect(pushMock).toHaveBeenCalledWith("/dashboard"));
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
  });

  it("restores session via /me and fetches CSRF token before logout", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/portal/auth/me")) {
        return new Response(
          JSON.stringify({ id: "u1", email: "restored@example.edu", preferred_language: "en" }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.endsWith("/api/portal/auth/csrf")) {
        return new Response(JSON.stringify({ csrf_token: "fresh-csrf-token" }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(null, { status: 204 });
    });

    renderWithProviders(<AuthHarness />);

    expect(await screen.findByTestId("auth-state")).toHaveTextContent("restored@example.edu");

    fireEvent.click(screen.getByRole("button", { name: "do-logout" }));

    await waitFor(() => expect(screen.getByTestId("auth-state")).toHaveTextContent("guest"));
    const logoutCall = fetchMock.mock.calls.find(([url]) => String(url).endsWith("/api/portal/auth/logout"));
    expect(logoutCall).toBeTruthy();
    expect(logoutCall?.[1]?.credentials).toBe("include");
    const headers = new Headers(logoutCall?.[1]?.headers);
    expect(headers.get("X-CSRF-Token")).toBe("fresh-csrf-token");
  });

  it("surfaces expired session message safely on /me", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          error: {
            code: "SESSION_EXPIRED",
            message: "Session has expired. Please sign in again.",
            request_id: "r3",
            retryable: false,
          },
        }),
        { status: 401, headers: { "Content-Type": "application/json" } }
      )
    );

    renderWithProviders(<AuthHarness />);
    expect(await screen.findByTestId("auth-state")).toHaveTextContent("guest");
    expect(screen.getByTestId("session-msg")).toHaveTextContent("Session has expired");
  });

  it("redirects unauthenticated users away from /dashboard to /login", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          error: { code: "UNAUTHORIZED", message: "Auth required", request_id: "r4", retryable: false },
        }),
        { status: 401, headers: { "Content-Type": "application/json" } }
      )
    );

    renderWithProviders(<DashboardPage />);
    await waitFor(() => expect(replaceMock).toHaveBeenCalledWith("/login"));
  });

  it("renders safe profile info on /dashboard when authenticated", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/portal/auth/me")) {
        return new Response(
          JSON.stringify({ id: "u1", email: "dash@example.edu", preferred_language: "gu" }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      return new Response(JSON.stringify({ status: "ok", service: "svc" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });

    renderWithProviders(<DashboardPage />);
    expect(await screen.findByText("Welcome back, dash@example.edu")).toBeInTheDocument();
  });

  it("maps aborted requests past timeoutMs to REQUEST_TIMEOUT", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(
      (_url, init) =>
        new Promise((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        })
    );

    await expect(
      apiFetch("http://127.0.0.1:8000/api/v1/auth/me", { timeoutMs: 25 })
    ).rejects.toMatchObject({
      code: "REQUEST_TIMEOUT",
      status: 0,
      retryable: true,
    });
  });

  it("clears frontend auth state even if CSRF fetch fails during logout", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/portal/auth/me")) {
        return new Response(
          JSON.stringify({ id: "u1", email: "stale@example.edu", preferred_language: "en" }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      return new Response(
        JSON.stringify({
          error: { code: "SESSION_EXPIRED", message: "Expired", request_id: "r5", retryable: false },
        }),
        { status: 401, headers: { "Content-Type": "application/json" } }
      );
    });

    renderWithProviders(<AuthHarness />);
    expect(await screen.findByTestId("auth-state")).toHaveTextContent("stale@example.edu");
    fireEvent.click(screen.getByRole("button", { name: "do-logout" }));
    await waitFor(() => expect(screen.getByTestId("auth-state")).toHaveTextContent("guest"));
  });
});
