import { NextResponse } from "next/server";
import { backendFetch } from "@/lib/backend";
import { cookieSecure } from "@/lib/config";
import { COOKIE_MAX_AGE_SECONDS, COOKIE_NAME } from "@/lib/constants";
import { isSameOrigin } from "@/lib/csrf";
import type { TokenResponse } from "@/lib/types";

export async function POST(req: Request) {
  if (!isSameOrigin(req)) return NextResponse.json({ error: "Forbidden" }, { status: 403 });

  const body = (await req.json().catch(() => null)) as { username?: unknown; password?: unknown } | null;
  const username = typeof body?.username === "string" ? body.username.trim() : "";
  const password = typeof body?.password === "string" ? body.password : "";
  if (!username || !password || username.length > 254 || password.length > 256) {
    return NextResponse.json({ error: "Enter your username and password." }, { status: 400 });
  }

  const res = await backendFetch<TokenResponse>("/auth/login", {
    method: "POST",
    body: { username, password },
    token: null,
  });
  if (!res.ok) {
    const error =
      res.status === 0
        ? res.error
        : res.status === 401 || res.status === 403
          ? res.error
          : "Sign-in failed. Please try again.";
    return NextResponse.json({ error }, { status: res.status === 0 ? 503 : res.status });
  }

  const response = NextResponse.json({ role: res.data.role, username: res.data.username });
  response.cookies.set(COOKIE_NAME, res.data.access_token, {
    httpOnly: true,
    secure: cookieSecure(),
    sameSite: "lax",
    path: "/",
    maxAge: COOKIE_MAX_AGE_SECONDS,
  });
  return response;
}
