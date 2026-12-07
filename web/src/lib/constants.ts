// Shared, non-secret constants (safe to import from proxy.ts / client code).
export const COOKIE_NAME = "aim_token";
export const COOKIE_MAX_AGE_SECONDS = 60 * 60 * 8; // matches backend JWT lifetime (480 min)
