import "server-only";
import { cache } from "react";
import { redirect } from "next/navigation";
import { cookies } from "next/headers";
import { backendFetch } from "./backend";
import { COOKIE_NAME } from "./constants";
import type { SessionUser } from "./types";

export type Session =
  | { status: "ok"; user: SessionUser }
  | { status: "unauthenticated" }
  | { status: "offline" };

/** Validates the session cookie against the backend (deduplicated per request). */
export const getSession = cache(async (): Promise<Session> => {
  const token = (await cookies()).get(COOKIE_NAME)?.value;
  if (!token) return { status: "unauthenticated" };
  const res = await backendFetch<SessionUser>("/auth/me", { token, timeoutMs: 8_000 });
  if (res.ok) return { status: "ok", user: res.data };
  if (res.status === 0) return { status: "offline" };
  return { status: "unauthenticated" };
});

export async function requireUser(): Promise<SessionUser> {
  const session = await getSession();
  if (session.status === "ok") return session.user;
  redirect("/login");
}

export async function requireAdmin(): Promise<SessionUser> {
  const user = await requireUser();
  if (user.role !== "admin") redirect("/dashboard");
  return user;
}

export function homeFor(role: SessionUser["role"]): string {
  return role === "admin" ? "/admin" : "/dashboard";
}
