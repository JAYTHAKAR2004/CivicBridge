"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

import {
  fetchCsrfToken,
  getCurrentUser,
  loginAccount,
  logoutAccount,
} from "@/lib/api/auth";
import { ApiClientError } from "@/lib/api/client";
import type { LoginInput } from "@/lib/validation/schemas";
import type { UserAccount } from "@/types";

interface AuthContextValue {
  user: UserAccount | null;
  csrfToken: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  sessionMessage: string | null;
  login: (input: LoginInput) => Promise<UserAccount>;
  logout: () => Promise<void>;
  refreshSession: () => Promise<void>;
  clearSessionMessage: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  // Strictly in React memory — NEVER persisted to localStorage or sessionStorage.
  const [user, setUser] = useState<UserAccount | null>(null);
  const [csrfToken, setCsrfToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [sessionMessage, setSessionMessage] = useState<string | null>(null);

  const refreshSession = useCallback(async () => {
    try {
      const current = await getCurrentUser();
      setUser(current);
      setSessionMessage(null);
    } catch (err) {
      setUser(null);
      setCsrfToken(null);
      if (err instanceof ApiClientError && (err.code === "SESSION_EXPIRED" || err.code === "SESSION_REVOKED")) {
        setSessionMessage(err.message);
      }
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshSession();
  }, [refreshSession]);

  const login = useCallback(async (input: LoginInput): Promise<UserAccount> => {
    const result = await loginAccount(input);
    setUser(result.user);
    setCsrfToken(result.csrf_token);
    setSessionMessage(null);
    return result.user;
  }, []);

  const logout = useCallback(async (): Promise<void> => {
    try {
      let tokenToUse = csrfToken;
      if (!tokenToUse) {
        tokenToUse = await fetchCsrfToken();
        setCsrfToken(tokenToUse);
      }
      await logoutAccount(tokenToUse);
      setSessionMessage(null);
    } catch (err) {
      if (err instanceof ApiClientError && err.status === 401) {
        if (err.code === "SESSION_EXPIRED" || err.code === "SESSION_REVOKED") {
          setSessionMessage(err.message);
        }
        return;
      }
      throw err;
    } finally {
      setUser(null);
      setCsrfToken(null);
    }
  }, [csrfToken]);

  const clearSessionMessage = useCallback(() => setSessionMessage(null), []);

  return (
    <AuthContext.Provider
      value={{
        user,
        csrfToken,
        isLoading,
        isAuthenticated: user !== null,
        sessionMessage,
        login,
        logout,
        refreshSession,
        clearSessionMessage,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
