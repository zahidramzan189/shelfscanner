/**
 * Typed fetch wrapper for the ShelfScanner API.
 * - Same-origin requests (Next rewrites /api → FastAPI), so HTTP-only auth cookies are sent automatically.
 * - Sends the double-submit CSRF token on state-changing requests.
 * - On 401 it tries one silent refresh (rotating refresh token) and replays the request.
 */
export const API = "/api/v1";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details?: unknown,
  ) {
    super(message);
  }
  fieldErrors(): Record<string, string> {
    const out: Record<string, string> = {};
    if (Array.isArray(this.details)) {
      for (const d of this.details as { field?: string; message?: string }[]) {
        if (d.field && d.message && !out[d.field]) out[d.field] = d.message.replace(/^Value error, /, "");
      }
    }
    return out;
  }
}

export function getCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const m = document.cookie.match(new RegExp("(?:^|; )" + name.replace(/[.$?*|{}()[\]\\/+^]/g, "\\$&") + "=([^;]*)"));
  return m ? decodeURIComponent(m[1]) : null;
}

let refreshing: Promise<boolean> | null = null;

async function tryRefresh(): Promise<boolean> {
  if (!getCookie("ss_csrf")) return false;
  refreshing ??= fetch(`${API}/auth/refresh`, {
    method: "POST",
    credentials: "same-origin",
    headers: { "X-CSRF-Token": getCookie("ss_csrf") ?? "" },
  })
    .then((r) => r.ok)
    .catch(() => false)
    .finally(() => setTimeout(() => (refreshing = null), 0));
  return refreshing;
}

type Options = Omit<RequestInit, "body"> & { body?: unknown; query?: Record<string, unknown>; noRefresh?: boolean };

export function qs(query?: Record<string, unknown>): string {
  if (!query) return "";
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(query)) {
    if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  }
  const s = p.toString();
  return s ? `?${s}` : "";
}

export async function api<T = unknown>(path: string, opts: Options = {}): Promise<T> {
  const { body, query, noRefresh, headers, ...rest } = opts;
  const method = (rest.method ?? "GET").toUpperCase();
  const h = new Headers(headers);
  let payload: BodyInit | undefined;
  if (body instanceof FormData) payload = body;
  else if (body !== undefined) {
    h.set("Content-Type", "application/json");
    payload = JSON.stringify(body);
  }
  if (!["GET", "HEAD"].includes(method)) h.set("X-CSRF-Token", getCookie("ss_csrf") ?? "");

  const res = await fetch(`${API}${path}${qs(query)}`, { ...rest, method, headers: h, body: payload, credentials: "same-origin" });
  if (res.status === 401 && !noRefresh && !path.startsWith("/auth/")) {
    if (await tryRefresh()) return api<T>(path, { ...opts, noRefresh: true });
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const e = data?.error;
    throw new ApiError(res.status, e?.code ?? "http_error", e?.message ?? `Request failed (${res.status})`, e?.details);
  }
  return data as T;
}

export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) return e.message;
  if (e instanceof TypeError) return "Can't reach the server. Check your connection and try again.";
  return "Something went wrong. Please try again.";
}
