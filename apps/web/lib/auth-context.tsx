"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { apiFetch, type BookmarkDTO, type TokenResponse, type UserProfileDTO } from "@/lib/api-client";

const SESSION_FLAG_KEY = "acdp_has_session";

function readSessionFlag(): boolean {
  if (typeof window === "undefined") return false;
  try {
    return localStorage.getItem(SESSION_FLAG_KEY) === "1";
  } catch {
    return false;
  }
}

function writeSessionFlag(active: boolean): void {
  if (typeof window === "undefined") return;
  try {
    if (active) {
      localStorage.setItem(SESSION_FLAG_KEY, "1");
    } else {
      localStorage.removeItem(SESSION_FLAG_KEY);
    }
  } catch {
    // Non-fatal in restricted storage environments
  }
}

interface AuthContextValue {
  user: UserProfileDTO | null;
  accessToken: string | null;
  loading: boolean;
  bookmarkedKeys: Set<string>;
  setBookmarkLocal: (competitionKey: string, saved: boolean) => void;
  refreshBookmarks: () => Promise<void>;
  setSession: (token: TokenResponse) => void;
  updateUserLocal: (patch: Partial<UserProfileDTO>) => void;
  logout: () => Promise<void>;
  refreshSession: () => Promise<string | null>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfileDTO | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [bookmarkedKeys, setBookmarkedKeys] = useState<Set<string>>(() => new Set());

  const refreshBookmarks = useCallback(async (tokenOverride?: string | null) => {
    const token = tokenOverride ?? accessToken;
    if (!token) {
      setBookmarkedKeys(new Set());
      return;
    }
    try {
      const list = await apiFetch<BookmarkDTO[]>("/api/v1/bookmarks", { token });
      setBookmarkedKeys(new Set(list.map((b) => b.competition_key)));
    } catch {
      // Non-fatal bookmark sync error
    }
  }, [accessToken]);

  const setBookmarkLocal = useCallback((competitionKey: string, saved: boolean) => {
    setBookmarkedKeys((prev) => {
      const next = new Set(prev);
      if (saved) {
        next.add(competitionKey);
      } else {
        next.delete(competitionKey);
      }
      return next;
    });
  }, []);

  const refreshSession = useCallback(async (): Promise<string | null> => {
    try {
      const data = await apiFetch<TokenResponse>("/api/v1/auth/refresh", { method: "POST" });
      writeSessionFlag(true);
      setAccessToken(data.access_token);
      setUser(data.user);
      return data.access_token;
    } catch {
      writeSessionFlag(false);
      setAccessToken(null);
      setUser(null);
      setBookmarkedKeys(new Set());
      return null;
    }
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      if (readSessionFlag()) {
        await refreshSession();
      }
      if (active) setLoading(false);
    })();
    return () => {
      active = false;
    };
  }, [refreshSession]);

  useEffect(() => {
    if (!accessToken) {
      setBookmarkedKeys(new Set());
      return;
    }
    void refreshBookmarks(accessToken);
  }, [accessToken, refreshBookmarks]);

  const setSession = useCallback((token: TokenResponse) => {
    writeSessionFlag(true);
    setAccessToken(token.access_token);
    setUser(token.user);
  }, []);

  const updateUserLocal = useCallback((patch: Partial<UserProfileDTO>) => {
    setUser((prev) => (prev ? { ...prev, ...patch } : prev));
  }, []);

  const logout = useCallback(async () => {
    try {
      if (accessToken) {
        await apiFetch<void>("/api/v1/auth/logout", {
          method: "POST",
          token: accessToken,
        });
      }
    } finally {
      writeSessionFlag(false);
      setAccessToken(null);
      setUser(null);
      setBookmarkedKeys(new Set());
    }
  }, [accessToken]);

  return (
    <AuthContext.Provider
      value={{
        user,
        accessToken,
        loading,
        bookmarkedKeys,
        setBookmarkLocal,
        refreshBookmarks: () => refreshBookmarks(accessToken),
        setSession,
        updateUserLocal,
        logout,
        refreshSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
