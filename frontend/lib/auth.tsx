"use client";
import { createContext, useContext, useEffect, useState, ReactNode, useCallback } from "react";
import { useRouter, usePathname } from "next/navigation";
import { apiGet, apiPost, getToken, setToken } from "./api";
import { clearUserCache } from "./cache";

export type User = {
  id: string;
  email: string;
  full_name?: string | null;
  created_at?: string | null;
};

const USER_CACHE_KEY = "fsa_user_cache";

function readCachedUser(): User | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = localStorage.getItem(USER_CACHE_KEY);
    return raw ? (JSON.parse(raw) as User) : null;
  } catch {
    return null;
  }
}

function writeCachedUser(u: User | null) {
  if (typeof window === "undefined") return;
  try {
    if (u) localStorage.setItem(USER_CACHE_KEY, JSON.stringify(u));
    else localStorage.removeItem(USER_CACHE_KEY);
  } catch {}
}

type AuthCtx = {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string, rememberMe?: boolean) => Promise<void>;
  register: (email: string, password: string, confirmPassword: string, fullName: string) => Promise<void>;
  logout: () => void;
  setUserState: (u: User | null) => void;
  refreshUser: () => Promise<void>;
};

const Ctx = createContext<AuthCtx>({
  user: null,
  loading: true,
  login: async () => {},
  register: async () => {},
  logout: () => {},
  setUserState: () => {},
  refreshUser: async () => {},
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const setUserAndCache = useCallback((u: User | null) => {
    setUser(u);
    writeCachedUser(u);
  }, []);

  const load = useCallback(async () => {
    const token = getToken();
    if (!token) {
      setUserAndCache(null);
      setLoading(false);
      return;
    }
    // Hydrate cached user immediately so navigation/reload doesn't block on /me
    const cached = readCachedUser();
    if (cached) {
      setUser(cached);
      setLoading(false);
    }
    try {
      const me = await apiGet<User>("/api/auth/me");
      setUserAndCache(me);
    } catch {
      setToken(null);
      setUserAndCache(null);
      clearUserCache();
    } finally {
      setLoading(false);
    }
  }, [setUserAndCache]);

  useEffect(() => {
    load();
    const onUnauthorized = () => {
      setToken(null);
      setUserAndCache(null);
      clearUserCache();
    };
    window.addEventListener("fsa:unauthorized", onUnauthorized);
    return () => window.removeEventListener("fsa:unauthorized", onUnauthorized);
  }, [load, setUserAndCache]);

  const login = async (email: string, password: string, rememberMe = false) => {
    clearUserCache();
    const res = await apiPost<{ access_token: string; user: User }>("/api/auth/login", {
      email,
      password,
      remember_me: rememberMe,
    });
    setToken(res.access_token);
    setUserAndCache(res.user);
  };

  const register = async (email: string, password: string, confirmPassword: string, fullName: string) => {
    clearUserCache();
    const res = await apiPost<{ access_token: string; user: User }>("/api/auth/register", {
      email,
      password,
      confirm_password: confirmPassword,
      full_name: fullName.trim() || null,
    });
    setToken(res.access_token);
    setUserAndCache(res.user);
  };

  const logout = () => {
    setToken(null);
    setUserAndCache(null);
    clearUserCache();
  };

  return (
    <Ctx.Provider
      value={{
        user,
        loading,
        login,
        register,
        logout,
        setUserState: setUserAndCache,
        refreshUser: load,
      }}
    >
      {children}
    </Ctx.Provider>
  );
}

export const useAuth = () => useContext(Ctx);

export function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!loading && !user) {
      router.replace(`/login?next=${encodeURIComponent(pathname)}`);
    }
  }, [loading, user, router, pathname]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-canvas">
        <div className="flex items-center gap-2.5 text-xs font-medium text-slate-400">
          <div className="h-4 w-4 animate-spin rounded-full border-2 border-accent border-t-transparent" />
          <span>Opening workspace…</span>
        </div>
      </div>
    );
  }

  if (!user) return null;
  return <>{children}</>;
}
