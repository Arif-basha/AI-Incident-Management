import { NextResponse } from "next/server";
import { COOKIE_NAME } from "@/lib/constants";
import { isSameOrigin } from "@/lib/csrf";

export async function POST(req: Request) {
  if (!isSameOrigin(req)) return NextResponse.json({ error: "Forbidden" }, { status: 403 });
  const response = NextResponse.json({ ok: true });
  response.cookies.delete(COOKIE_NAME);
  return response;
}
