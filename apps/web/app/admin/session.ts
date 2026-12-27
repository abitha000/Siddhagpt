import { createHash, createHmac, timingSafeEqual } from "crypto";

export const ADMIN_COOKIE = "siddhagpt_admin_session";
export const ADMIN_SESSION_TTL_SECONDS = 60 * 60 * 8;

function sessionKey(): string | null {
  return process.env.ADMIN_SESSION_SECRET || process.env.ADMIN_DASHBOARD_PASSWORD || null;
}

function safeEqualStrings(a: string, b: string): boolean {
  const left = createHash("sha256").update(a).digest();
  const right = createHash("sha256").update(b).digest();
  return timingSafeEqual(left, right);
}

export function passwordMatches(supplied: unknown, expected: string): boolean {
  if (typeof supplied !== "string") return false;
  return safeEqualStrings(supplied, expected);
}

function sign(payload: string, key: string): string {
  return createHmac("sha256", key).update(payload).digest("base64url");
}

export function createSessionToken(): string | null {
  const key = sessionKey();
  if (!key) return null;
  const expires = Math.floor(Date.now() / 1000) + ADMIN_SESSION_TTL_SECONDS;
  const payload = String(expires);
  return `${payload}.${sign(payload, key)}`;
}

export function verifySessionToken(token: string | undefined): boolean {
  const key = sessionKey();
  if (!key || !token) return false;
  const parts = token.split(".");
  if (parts.length !== 2) return false;
  const [payload, signature] = parts;
  if (!/^\d+$/.test(payload) || !signature) return false;
  const expires = Number(payload);
  if (!Number.isSafeInteger(expires) || expires * 1000 <= Date.now()) return false;
  const expected = Buffer.from(sign(payload, key));
  const supplied = Buffer.from(signature);
  return expected.length === supplied.length && timingSafeEqual(expected, supplied);
}
