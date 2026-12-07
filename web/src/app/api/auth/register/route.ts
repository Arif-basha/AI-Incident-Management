import { NextResponse } from "next/server";
import { backendFetch } from "@/lib/backend";
import { isSameOrigin } from "@/lib/csrf";

export async function POST(req: Request) {
  if (!isSameOrigin(req)) return NextResponse.json({ error: "Forbidden" }, { status: 403 });

  const body = (await req.json().catch(() => null)) as
    | { username?: unknown; email?: unknown; password?: unknown }
    | null;
  const username = typeof body?.username === "string" ? body.username.trim() : "";
  const email = typeof body?.email === "string" ? body.email.trim() : "";
  const password = typeof body?.password === "string" ? body.password : "";

  if (username.length < 3 || username.length > 64) {
    return NextResponse.json({ error: "Username must be 3–64 characters." }, { status: 400 });
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || email.length > 254) {
    return NextResponse.json({ error: "Enter a valid email address." }, { status: 400 });
  }
  if (password.length < 8 || password.length > 256) {
    return NextResponse.json({ error: "Password must be at least 8 characters." }, { status: 400 });
  }

  const res = await backendFetch<unknown>("/auth/register", {
    method: "POST",
    body: { username, email, password },
    token: null,
  });
  if (!res.ok) {
    return NextResponse.json({ error: res.error }, { status: res.status === 0 ? 503 : res.status });
  }
  return NextResponse.json({ ok: true }, { status: 201 });
}
