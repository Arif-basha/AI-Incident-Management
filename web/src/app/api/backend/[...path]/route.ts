import { NextResponse } from "next/server";
import { backendFetch } from "@/lib/backend";
import { isSameOrigin } from "@/lib/csrf";

/**
 * Authenticated mutation proxy for client components.
 * The session token lives in an httpOnly cookie, so the browser cannot call FastAPI directly.
 * Only the explicit allowlist below is forwarded.
 */
const ID = "[A-Za-z0-9-]{1,64}";
const ROUTES: { method: string; pattern: RegExp; timeoutMs: number }[] = [
  { method: "POST", pattern: /^incidents$/, timeoutMs: 180_000 },
  { method: "POST", pattern: new RegExp(`^incidents/${ID}/resume$`), timeoutMs: 180_000 },
  { method: "POST", pattern: new RegExp(`^admin/incidents/${ID}/(take-ownership|resolve|notes)$`), timeoutMs: 20_000 },
  { method: "PATCH", pattern: /^admin\/users\/\d{1,9}$/, timeoutMs: 20_000 },
  { method: "POST", pattern: /^admin\/evaluations\/run$/, timeoutMs: 600_000 },
];

async function handle(req: Request, ctx: { params: Promise<{ path: string[] }> }) {
  if (!isSameOrigin(req)) return NextResponse.json({ error: "Forbidden" }, { status: 403 });

  const { path } = await ctx.params;
  const joined = path.join("/");
  const route = ROUTES.find((r) => r.method === req.method && r.pattern.test(joined));
  if (!route) return NextResponse.json({ error: "Not found" }, { status: 404 });

  let body: unknown;
  if (req.method !== "GET") {
    const text = await req.text();
    if (text.length > 64_000) return NextResponse.json({ error: "Payload too large" }, { status: 413 });
    if (text) {
      try {
        body = JSON.parse(text);
      } catch {
        return NextResponse.json({ error: "Invalid JSON" }, { status: 400 });
      }
    }
  }

  const res = await backendFetch<unknown>(`/${joined}`, { method: req.method as "POST" | "PATCH", body, timeoutMs: route.timeoutMs });
  if (!res.ok) {
    return NextResponse.json({ error: res.error }, { status: res.status === 0 ? 503 : res.status });
  }
  return NextResponse.json(res.data ?? { ok: true }, { status: res.status });
}

export const POST = handle;
export const PATCH = handle;
