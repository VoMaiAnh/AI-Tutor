"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { getMe, login as apiLogin, register as apiRegister, UNAUTHORIZED_EVENT } from "./api";
import type { User } from "./types";

const TOKEN_STORAGE_KEY = "ai-tutor:token";

type AuthContextValue = {
  token: string | null;
  user: User | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  signup: (email: string, password: string, fullName: string) => Promise<void>;
  logout: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

function readStoredToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

function writeStoredToken(token: string | null) {
  try {
    if (token) {
      window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Storage can be unavailable (private mode); the session then lasts until reload.
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const logout = useCallback(() => {
    writeStoredToken(null);
    setToken(null);
    setUser(null);
  }, []);

  // Restore and validate the stored session once on mount.
  useEffect(() => {
    const storedToken = readStoredToken();
    if (!storedToken) {
      setIsLoading(false);
      return;
    }

    let cancelled = false;
    getMe(storedToken)
      .then((me) => {
        if (!cancelled) {
          setToken(storedToken);
          setUser(me);
        }
      })
      .catch(() => {
        if (!cancelled) {
          writeStoredToken(null);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    window.addEventListener(UNAUTHORIZED_EVENT, logout);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, logout);
  }, [logout]);

  const startSession = useCallback(async (accessToken: string) => {
    const me = await getMe(accessToken);
    writeStoredToken(accessToken);
    setToken(accessToken);
    setUser(me);
  }, []);

  const login = useCallback(
    async (email: string, password: string) => {
      const response = await apiLogin(email, password);
      await startSession(response.access_token);
    },
    [startSession],
  );

  const signup = useCallback(
    async (email: string, password: string, fullName: string) => {
      // The backend requires a non-empty name; the signup form leaves it optional.
      const name = fullName || email.split("@")[0] || "Learner";
      const response = await apiRegister(email, password, name);
      await startSession(response.access_token);
    },
    [startSession],
  );

  const value = useMemo<AuthContextValue>(
    () => ({ token, user, isLoading, login, signup, logout }),
    [token, user, isLoading, login, signup, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside <AuthProvider>.");
  }
  return context;
}
