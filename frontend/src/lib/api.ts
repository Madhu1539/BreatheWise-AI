import { useAuthStore } from "@/store/authStore";

function resolveApiBase(): string {
  const raw = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1").trim().replace(/\/+$/, "");
  return raw.endsWith("/api/v1") ? raw : `${raw}/api/v1`;
}

export const API_BASE = resolveApiBase();
const BASE = API_BASE;

export function getErrorMessage(err: unknown, fallback: string): string {
  return err instanceof Error && err.message ? err.message : fallback;
}

type PersistedAuthState = {
  state?: {
    accessToken?: string;
    refreshToken?: string;
  };
};

function readStoredToken(
  storageKey: "access_token" | "refresh_token",
  stateKey: "accessToken" | "refreshToken",
  syncDirectKey = false
): string | null {
  if (typeof window === "undefined") return null;
  let token = localStorage.getItem(storageKey);
  if (!token) {
    try {
      const stored = localStorage.getItem("breathewise-auth");
      if (stored) {
        const parsed = JSON.parse(stored) as PersistedAuthState;
        token = parsed?.state?.[stateKey] || null;
        if (token && syncDirectKey) localStorage.setItem(storageKey, token);
      }
    } catch {
      /* ignore corrupted localStorage state */
    }
  }
  return token;
}

export function getToken(): string | null {
  return readStoredToken("access_token", "accessToken", true);
}

function getRefreshToken(): string | null {
  return readStoredToken("refresh_token", "refreshToken", false);
}

async function tryRefresh(): Promise<string | null> {
  const rt = getRefreshToken();
  if (!rt) return null;
  try {
    const res = await fetch(`${BASE}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: rt }),
    });
    if (!res.ok) return null;
    const data = (await res.json()) as { access_token?: string; refresh_token?: string };
    const newTok = data.access_token;
    const newRt = data.refresh_token;
    if (newTok) {
      localStorage.setItem("access_token", newTok);
      if (newRt) localStorage.setItem("refresh_token", newRt);
      try {
        const stored = localStorage.getItem("breathewise-auth");
        if (stored) {
          const parsed = JSON.parse(stored) as { state: { accessToken?: string; refreshToken?: string } };
          parsed.state.accessToken = newTok;
          if (newRt) parsed.state.refreshToken = newRt;
          localStorage.setItem("breathewise-auth", JSON.stringify(parsed));
        }
      } catch { /* ignore */ }
      return newTok;
    }
  } catch { /* ignore */ }
  return null;
}

function clearSessionAndRedirect(): void {
  useAuthStore.getState().clearTokens();
}

export async function fetchWithAuth(url: string, opts?: RequestInit, _retry = true): Promise<Response> {
  const tok = getToken();
  const res = await fetch(url, {
    ...opts,
    headers: {
      ...(tok ? { Authorization: `Bearer ${tok}` } : {}),
      ...(opts?.headers || {}),
    },
  });
  if (res.status === 401 && _retry) {
    const newTok = await tryRefresh();
    if (newTok) return fetchWithAuth(url, opts, false);
    clearSessionAndRedirect();
  }
  return res;
}

async function f<T>(path: string, opts?: RequestInit, _retry = true): Promise<T> {
  const tok = getToken();
  const method = (opts?.method || "GET").toUpperCase();
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, {
      ...opts,
      headers: {
        "Content-Type": "application/json",
        ...(tok ? { Authorization: `Bearer ${tok}` } : {}),
        ...(opts?.headers || {}),
      },
    });
  } catch (err) {
    if (_retry && method === "GET") {
      await new Promise((r) => setTimeout(r, 1500));
      return f<T>(path, opts, false);
    }
    throw err;
  }

  if (res.status === 401 && _retry) {
    const newTok = await tryRefresh();
    if (newTok) {
      return f<T>(path, opts, false);
    }
    clearSessionAndRedirect();
    throw new Error("Session expired. Please log in again.");
  }

  if (!res.ok) {
    const e = (await res.json().catch(() => ({ detail: "Request failed" }))) as {
      detail?: string | Array<{ msg?: string; message?: string }> | { message?: string };
    };
    let msg = `HTTP ${res.status}`;
    if (typeof e.detail === "string") {
      msg = e.detail;
    } else if (Array.isArray(e.detail)) {
      msg = e.detail
        .map((d) => d.msg?.replace(/^Value error,\s*/i, "") || d.message || JSON.stringify(d))
        .join(". ");
    } else if (e.detail && typeof e.detail === "object") {
      msg = e.detail.message || JSON.stringify(e.detail);
    }
    throw new Error(msg);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  auth: {
    register: (b: Record<string, unknown>) => f("/auth/register", { method: "POST", body: JSON.stringify(b) }),
    login: (b: Record<string, unknown>) => f("/auth/login", { method: "POST", body: JSON.stringify(b) }),
    logout: (rt: string) => f("/auth/logout", { method: "POST", body: JSON.stringify({ refresh_token: rt }) }),
    refresh: (rt: string) => f("/auth/refresh", { method: "POST", body: JSON.stringify({ refresh_token: rt }) }),
    me: () => f("/auth/me"),
    updateMe: (b: Record<string, unknown>) => f("/auth/me", { method: "PATCH", body: JSON.stringify(b) }),
  },
  air: {
    current: (lat: number, lon: number) => f(`/air/current?lat=${lat}&lon=${lon}`),
    stage: (naqi: number) => f(`/air/stage?naqi=${naqi}`),
    history: (stationId: string, hours = 24) => f(`/air/history/${encodeURIComponent(stationId)}?hours=${hours}`),
  },
  alerts: {
    list: () => f("/alerts"),
    create: (b: { naqi_threshold: number; lat: number; lon: number; channel: string }) =>
      f("/alerts", { method: "POST", body: JSON.stringify(b) }),
    remove: (id: string) => f<void>(`/alerts/${encodeURIComponent(id)}`, { method: "DELETE" }),
  },
  plans: {
    generate: (lat: number, lon: number) => f("/plans/generate", { method: "POST", body: JSON.stringify({ lat, lon }) }),
    current: () => f("/plans/current"),
  },
  impact: {
    compare: (b: Record<string, unknown>) => f("/impact/compare", { method: "POST", body: JSON.stringify(b) }),
  },
  indoor: {
    recommendations: (lat: number, lon: number, roomVol?: number) =>
      f(`/indoor/recommendations?lat=${lat}&lon=${lon}${roomVol ? `&room_volume_m3=${roomVol}` : ""}`),
  },
  household: {
    get: () => f("/household"),
    update: (b: Record<string, unknown>) => f("/household", { method: "PATCH", body: JSON.stringify(b) }),
    replaceMembers: (members: Array<Record<string, unknown>>) =>
      f("/household/members/bulk", { method: "PUT", body: JSON.stringify({ members }) }),
  },
  places: {
    search: (q: string) => f(`/places/search?q=${encodeURIComponent(q)}`),
  },
  community: {
    actions: () => f("/community/actions"),
    groups: () => f("/community/groups"),
    createAction: (b: Record<string, unknown>) => f("/community/actions", { method: "POST", body: JSON.stringify(b) }),
    endorseAction: (id: string) => f(`/community/actions/${id}/endorse`, { method: "POST" }),
    joinGroup: (id: string) => f(`/community/groups/${id}/join`, { method: "POST" }),
  },
  privacy: {
    exportArchive: () => fetchWithAuth(`${BASE}/privacy/export`),
    deleteAccount: () => f<void>("/privacy/account", { method: "DELETE" }),
  },
};
export default api;
