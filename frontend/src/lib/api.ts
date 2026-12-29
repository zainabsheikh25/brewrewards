import { decoyResponse } from "./decoy";

const DEFAULT_API = "http://localhost:8000";

export const API_URL = process.env.NEXT_PUBLIC_API_URL || DEFAULT_API;

const ACCESS_KEY = "br_access_token";
const REFRESH_KEY = "br_refresh_token";
const USER_KEY = "br_user";

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(ACCESS_KEY);
}

export function getRefreshToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(REFRESH_KEY);
}

export function saveSession(accessToken: string, refreshToken: string, user: unknown): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(ACCESS_KEY, accessToken);
  localStorage.setItem(REFRESH_KEY, refreshToken);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(USER_KEY);
}

export function getStoredUser<T>(): T | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

export function newIdempotencyKey(prefix = "req"): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return `${prefix}-${crypto.randomUUID()}`;
  }
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function tryRefresh(): Promise<string | null> {
  const refreshToken = getRefreshToken();
  if (!refreshToken) return null;
  const res = await fetch(`${API_URL}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refreshToken }),
  });
  if (!res.ok) {
    clearSession();
    return null;
  }
  const data = await res.json();
  saveSession(data.access_token, data.refresh_token, data.user);
  return data.access_token;
}

export function isDecoy(): boolean {
  try {
    const part = (getAccessToken() || "").split(".")[1];
    return JSON.parse(atob(part.replace(/-/g, "+").replace(/_/g, "/"))).type === "decoy";
  } catch {
    return false;
  }
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { auth?: boolean; idempotencyKey?: string } = {}
): Promise<T> {
  const { auth = false, idempotencyKey, headers, ...rest } = options;
  // Trapped session: the owner board is filled with dummy data and the real API is never asked.
  if ((auth || path === "/auth/me") && isDecoy()) {
    if (path === "/auth/me") return getStoredUser<T>() as T;
    const fake = decoyResponse(path, rest.method || "GET");
    if (fake?.section) {
      fetch(`${API_URL}/doppel/touch`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${getAccessToken()}` },
        body: JSON.stringify({ section: fake.section }),
      }).catch(() => {});
    }
    if (!fake || fake.data === null) throw new ApiError(503, "Service temporarily unavailable.");
    return fake.data as T;
  }

  const h: Record<string, string> = {
    ...(headers as Record<string, string>),
  };

  if (rest.body && !h["Content-Type"]) {
    h["Content-Type"] = "application/json";
  }
  if (idempotencyKey) {
    h["Idempotency-Key"] = idempotencyKey;
  }
  if (auth) {
    const token = getAccessToken();
    if (token) h["Authorization"] = `Bearer ${token}`;
  }

  let res = await fetch(`${API_URL}${path}`, { ...rest, headers: h });

  // Auto-refresh short-lived JWT once on 401
  if (res.status === 401 && auth && getRefreshToken()) {
    const newToken = await tryRefresh();
    if (newToken) {
      h["Authorization"] = `Bearer ${newToken}`;
      res = await fetch(`${API_URL}${path}`, { ...rest, headers: h });
    }
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const json = await res.json();
      if (typeof json.detail === "string") {
        detail = json.detail;
      } else if (Array.isArray(json.detail) && json.detail[0]?.msg) {
        detail = json.detail[0].msg;
      }
    } catch {
      // ignore JSON parse error
    }
    throw new ApiError(res.status, detail);
  }

  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return (await res.json()) as T;
  }
  return (await res.text()) as unknown as T;
}
