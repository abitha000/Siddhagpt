import { NextRequest, NextResponse } from "next/server";

import {
  ADMIN_COOKIE,
  ADMIN_SESSION_TTL_SECONDS,
  createSessionToken,
  passwordMatches,
} from "../../session";
import {
  clearLoginFailures,
  loginLockRemaining,
  recordLoginFailure,
} from "../../login-lockout";

function clientIp(request: NextRequest): string {
  const forwarded = request.headers.get("x-forwarded-for");
  if (forwarded) return forwarded.split(",")[0].trim() || "unknown";
  return "unknown";
}

export async function POST(request: NextRequest) {
  const ip = clientIp(request);
  const locked = loginLockRemaining(ip);
  if (locked > 0) {
    return NextResponse.json(
      { error: "Too many failed attempts. Try again later." },
      { status: 429, headers: { "Retry-After": String(locked) } },
    );
  }
  let body: { password?: unknown };
  try { body = await request.json(); } catch {
    return NextResponse.json({ error: "Invalid request." }, { status: 400 });
  }
  const expected = process.env.ADMIN_DASHBOARD_PASSWORD;
  if (!expected) return NextResponse.json({ error: "Admin dashboard is not configured." }, { status: 503 });
  if (!passwordMatches(body.password, expected)) {
    const lockedFor = recordLoginFailure(ip);
    if (lockedFor > 0) {
      return NextResponse.json(
        { error: "Too many failed attempts. Try again later." },
        { status: 429, headers: { "Retry-After": String(lockedFor) } },
      );
    }
    return NextResponse.json({ error: "Incorrect password." }, { status: 401 });
  }
  clearLoginFailures(ip);
  const token = createSessionToken();
  if (!token) return NextResponse.json({ error: "Admin dashboard is not configured." }, { status: 503 });
  const response = NextResponse.json({ authenticated: true });
  response.cookies.set(ADMIN_COOKIE, token, {
    httpOnly: true, secure: process.env.NODE_ENV === "production",
    sameSite: "strict", path: "/admin", maxAge: ADMIN_SESSION_TTL_SECONDS,
  });
  return response;
}

export async function DELETE() {
  const response = NextResponse.json({ authenticated: false });
  response.cookies.set(ADMIN_COOKIE, "", { httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "strict", path: "/admin", maxAge: 0 });
  return response;
}
