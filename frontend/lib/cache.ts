"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { apiGet, getToken } from "./api";

type CacheEntry<T> = {
  data: T;
  ts: number;
  scope: string; // "public" or user token hash
};

const memCache = new Map<string, CacheEntry<any>>();
const inflight = new Map<string, Promise<any>>();

function currentScope(userScoped: boolean): string {
  if (!userScoped) return "public";
  const t = getToken();
  return t ? `u:${t.slice(-12)}` : "anon";
}

function fullKey(path: string, userScoped: boolean): string {
  return `${currentScope(userScoped)}::${path}`;
}

export function clearUserCache() {
  for (const k of Array.from(memCache.keys())) {
    if (!k.startsWith("public::")) memCache.delete(k);
  }
  for (const k of Array.from(inflight.keys())) {
    if (!k.startsWith("public::")) inflight.delete(k);
  }
  try {
    if (typeof sessionStorage !== "undefined") {
      Object.keys(sessionStorage).forEach((k) => {
        if (k.startsWith("fsa_c_u:")) sessionStorage.removeItem(k);
      });
    }
  } catch {}
}

export function invalidateCache(prefixes: string[]) {
  for (const k of Array.from(memCache.keys())) {
    const path = k.split("::")[1] || "";
    if (prefixes.some((p) => path.startsWith(p))) {
      memCache.delete(k);
    }
  }
  try {
    if (typeof sessionStorage !== "undefined") {
      Object.keys(sessionStorage).forEach((k) => {
        if (k.startsWith("fsa_c_") && prefixes.some((p) => k.includes(`::${p}`))) {
          sessionStorage.removeItem(k);
        }
      });
    }
  } catch {}
}

function readStorage<T>(key: string): CacheEntry<T> | null {
  try {
    if (typeof sessionStorage === "undefined") return null;
    const raw = sessionStorage.getItem(`fsa_c_${key}`);
    if (!raw) return null;
    return JSON.parse(raw) as CacheEntry<T>;
  } catch {
    return null;
  }
}

function writeStorage<T>(key: string, entry: CacheEntry<T>) {
  try {
    if (typeof sessionStorage === "undefined") return;
    sessionStorage.setItem(`fsa_c_${key}`, JSON.stringify(entry));
  } catch {}
}

export function getCachedSnapshot<T>(path: string, userScoped = true, maxAgeMs = 5 * 60 * 1000): CacheEntry<T> | null {
  const key = fullKey(path, userScoped);
  let entry = memCache.get(key) as CacheEntry<T> | undefined;
  if (!entry) {
    const stored = readStorage<T>(key);
    if (stored) {
      memCache.set(key, stored);
      entry = stored;
    }
  }
  if (!entry) return null;
  if (Date.now() - entry.ts > maxAgeMs) return null;
  return entry;
}

export async function fetchCached<T>(
  path: string,
  opts: { userScoped?: boolean; ttlMs?: number; force?: boolean } = {}
): Promise<T> {
  const userScoped = opts.userScoped ?? true;
  const ttlMs = opts.ttlMs ?? 120_000;
  const key = fullKey(path, userScoped);

  if (!opts.force) {
    const snap = getCachedSnapshot<T>(path, userScoped, ttlMs);
    if (snap) return snap.data;
  }

  const existing = inflight.get(key);
  if (existing && !opts.force) return existing as Promise<T>;

  const req = apiGet<T>(path)
    .then((data) => {
      const entry: CacheEntry<T> = { data, ts: Date.now(), scope: currentScope(userScoped) };
      memCache.set(key, entry);
      writeStorage(key, entry);
      return data;
    })
    .finally(() => {
      inflight.delete(key);
    });

  inflight.set(key, req);
  return req;
}

/**
 * Stale-while-revalidate query hook.
 * Returns cached data immediately on navigation (no flash of spinners) while revalidating silently if stale.
 */
export function useCachedQuery<T>(
  path: string | null,
  opts: {
    userScoped?: boolean;
    staleMs?: number;
    maxAgeMs?: number;
    enabled?: boolean;
  } = {}
) {
  const userScoped = opts.userScoped ?? true;
  const staleMs = opts.staleMs ?? 30_000;
  const maxAgeMs = opts.maxAgeMs ?? 10 * 60 * 1000;
  const enabled = opts.enabled ?? true;

  const initialSnap = path && enabled ? getCachedSnapshot<T>(path, userScoped, maxAgeMs) : null;
  const [data, setData] = useState<T | null>(initialSnap?.data ?? null);
  const [loading, setLoading] = useState<boolean>(Boolean(path && enabled && !initialSnap));
  const [validating, setValidating] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  const load = useCallback(
    async (force = false) => {
      if (!path || !enabled) return;
      const snap = force ? null : getCachedSnapshot<T>(path, userScoped, maxAgeMs);
      if (snap) {
        if (mounted.current) {
          setData(snap.data);
          setLoading(false);
          setError(null);
        }
        if (Date.now() - snap.ts < staleMs) return;
        if (mounted.current) setValidating(true);
      } else {
        if (mounted.current) {
          setLoading(true);
          setError(null);
        }
      }

      try {
        const fresh = await fetchCached<T>(path, { userScoped, ttlMs: staleMs, force: true });
        if (mounted.current) {
          setData(fresh);
          setError(null);
        }
      } catch (e: any) {
        if (mounted.current && !snap) {
          setError(e?.message || "Failed to load data.");
        }
      } finally {
        if (mounted.current) {
          setLoading(false);
          setValidating(false);
        }
      }
    },
    [path, enabled, userScoped, staleMs, maxAgeMs]
  );

  useEffect(() => {
    load(false);
  }, [load]);

  const reload = useCallback(() => load(true), [load]);

  return { data, setData, loading, validating, error, reload };
}
