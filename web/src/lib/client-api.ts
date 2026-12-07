"use client";

/** Client-side helper that talks to the same-origin mutation proxy (token stays in an httpOnly cookie). */
export async function api<T>(
  path: string,
  init: { method?: "POST" | "PATCH"; body?: unknown } = {},
): Promise<T> {
  const res = await fetch(path, {
    method: init.method ?? "POST",
    headers: { "Content-Type": "application/json" },
    body: init.body === undefined ? undefined : JSON.stringify(init.body),
    credentials: "same-origin",
  });
  const payload = (await res.json().catch(() => null)) as (T & { error?: string }) | null;
  if (res.status === 401) {
    window.location.replace("/login"); // full reload so all client state is dropped
    throw new Error("Your session has expired. Please sign in again.");
  }
  if (!res.ok) {
    throw new Error(payload && typeof payload.error === "string" ? payload.error : "Something went wrong.");
  }
  return payload as T;
}
