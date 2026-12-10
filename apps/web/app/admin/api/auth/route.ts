import { NextRequest, NextResponse } from "next/server";

const COOKIE = "siddhagpt_admin_session";

export async function POST(request: NextRequest) {
  let body: { password?: unknown };
  try { body = await request.json(); } catch {
    return NextResponse.json({ error: "Invalid request." }, { status: 400 });
  }
  const expected = process.env.ADMIN_DASHBOARD_PASSWORD;
  if (!expected) return NextResponse.json({ error: "Admin dashboard is not configured." }, { status: 503 });
  if (typeof body.password !== "string" || body.password.length === 0 ||
      body.password.length !== expected.length ||
      ![...body.password].every((char, i) => char === expected[i])) {
    return NextResponse.json({ error: "Incorrect password." }, { status: 401 });
  }
  const response = NextResponse.json({ authenticated: true });
  response.cookies.set(COOKIE, expected, {
    httpOnly: true, secure: process.env.NODE_ENV === "production",
    sameSite: "strict", path: "/admin", maxAge: 60 * 60 * 8,
  });
  return response;
}

export async function DELETE() {
  const response = NextResponse.json({ authenticated: false });
  response.cookies.set(COOKIE, "", { httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "strict", path: "/admin", maxAge: 0 });
  return response;
}
