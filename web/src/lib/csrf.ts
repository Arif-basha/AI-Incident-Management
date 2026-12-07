/** Reject cross-site state-changing requests. Browsers always send Origin on these. */
export function isSameOrigin(req: Request): boolean {
  const origin = req.headers.get("origin");
  if (!origin) return true; // non-browser client: no ambient cookie to abuse
  try {
    return new URL(origin).host === req.headers.get("host");
  } catch {
    return false;
  }
}
