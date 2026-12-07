import "server-only";
import { cookies } from "next/headers";
import { BACKEND_URL } from "./config";
import { COOKIE_NAME } from "./constants";

export type ApiResult<T> =
  | { ok: true; status: number; data: T }
  | { ok: false; status: number; error: string };

interface FetchOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  timeoutMs?: number;
  /** Override the token (used by the login flow). Defaults to the session cookie. */
  token?: string | null;
}

/** Turn FastAPI error payloads (string or validation array) into one readable string. */
export function extractError(payload: unknown, fallback: string): string {
  if (payload && typeof payload === "object" && "detail" in payload) {
    const detail = (payload as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      const msgs = detail
        .map((d) => (d && typeof d === "object" && "msg" in d ? String((d as { msg: unknown }).msg) : ""))
        .filter(Boolean)
        .map((m) => m.replace(/^Value error, /, ""));
      if (msgs.length) return msgs.join(". ");
    }
  }
  return fallback;
}

export async function backendFetch<T>(path: string, opts: FetchOptions = {}): Promise<ApiResult<T>> {
  const { method = "GET", body, timeoutMs = 15_000 } = opts;
  const token = opts.token === undefined ? (await cookies()).get(COOKIE_NAME)?.value : opts.token;

  const headers: Record<string, string> = { Accept: "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  try {
    const res = await fetch(`${BACKEND_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store",
      signal: AbortSignal.timeout(timeoutMs),
    });
    const text = await res.text();
    let payload: unknown = null;
    if (text) {
      try {
        payload = JSON.parse(text);
      } catch {
        payload = null;
      }
    }
    if (!res.ok) {
      return { ok: false, status: res.status, error: extractError(payload, `Request failed (${res.status})`) };
    }
    return { ok: true, status: res.status, data: payload as T };
  } catch (err) {
    const timedOut = err instanceof Error && (err.name === "TimeoutError" || err.name === "AbortError");
    return {
      ok: false,
      status: 0,
      error: timedOut ? "The backend took too long to respond." : "The backend is unreachable.",
    };
  }
}

/** Convenience for server components: returns data or a fallback when the call fails. */
export async function backendData<T>(path: string, fallback: T, opts?: FetchOptions): Promise<T> {
  const res = await backendFetch<T>(path, opts);
  return res.ok ? res.data : fallback;
}
