import { NextRequest, NextResponse } from "next/server";

import { ADMIN_COOKIE, verifySessionToken } from "../../session";

const API_BASE_URL = process.env.API_BASE_URL ?? "http://localhost:8000";
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const RIGHTS = ["public_domain", "licensed", "permission_granted", "restricted", "unknown"];
const REVIEW_STATUSES = ["pending", "needs_review", "verified", "rejected"];

function authorized(request: NextRequest) {
  return verifySessionToken(request.cookies.get(ADMIN_COOKIE)?.value);
}

function isUuid(value: unknown): value is string {
  return typeof value === "string" && UUID_PATTERN.test(value);
}

async function proxyApi(path: string, init: RequestInit = {}) {
  const key = process.env.ADMIN_API_KEY;
  if (!key) return NextResponse.json({ error: "Backend admin key is not configured." }, { status: 503 });

  try {
    const response = await fetch(new URL(path, API_BASE_URL), {
      ...init,
      headers: { ...(init.headers || {}), "x-admin-api-key": key },
      cache: "no-store",
    });
    const data = await response.json().catch(() => ({}));
    if (response.status === 401) {
      return NextResponse.json({
        error: "The admin session is valid, but the SiddhaGPT API rejected the Preview backend key. Check the Preview ADMIN_API_KEY against the Production API configuration.",
      }, { status: 502 });
    }
    return NextResponse.json(data, { status: response.status });
  } catch {
    return NextResponse.json({ error: "Could not connect to SiddhaGPT API." }, { status: 502 });
  }
}

export async function GET(request: NextRequest) {
  if (!authorized(request)) return NextResponse.json({ error: "Admin session expired or missing. Please sign in again." }, { status: 401 });
  const params = request.nextUrl.searchParams;
  const view = params.get("view");

  if (view === "versions") return proxyApi("/api/v1/knowledge/versions");

  const versionId = params.get("version_id");
  if (!isUuid(versionId)) return NextResponse.json({ error: "Select a valid book version." }, { status: 400 });

  if (view === "summary") {
    return proxyApi(`/api/v1/knowledge/versions/${versionId}/review-summary`);
  }
  if (view === "pages") {
    const status = params.get("review_status");
    const limit = Math.min(Math.max(Number(params.get("limit") ?? 20) || 20, 1), 50);
    const offset = Math.max(Number(params.get("offset") ?? 0) || 0, 0);
    const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    if (status && REVIEW_STATUSES.includes(status)) query.set("review_status", status);
    return proxyApi(`/api/v1/knowledge/versions/${versionId}/pages?${query.toString()}`);
  }
  return NextResponse.json({ error: "Unknown knowledge view." }, { status: 400 });
}

export async function POST(request: NextRequest) {
  if (!authorized(request)) return NextResponse.json({ error: "Admin session expired or missing. Please sign in again." }, { status: 401 });

  let body: Record<string, unknown>;
  try { body = await request.json(); } catch {
    return NextResponse.json({ error: "Invalid request." }, { status: 400 });
  }
  const action = body.action;

  if (action === "verify-all") {
    if (!isUuid(body.version_id)) return NextResponse.json({ error: "Select a valid book version." }, { status: 400 });
    return proxyApi(`/api/v1/knowledge/versions/${body.version_id}/pages/verify-all`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ reviewed_by: typeof body.reviewed_by === "string" && body.reviewed_by.trim() ? body.reviewed_by.trim() : "admin" }),
    });
  }

  if (action === "review-page") {
    if (!isUuid(body.page_id)) return NextResponse.json({ error: "Select a valid page." }, { status: 400 });
    const reviewStatus = typeof body.review_status === "string" && REVIEW_STATUSES.includes(body.review_status) ? body.review_status : "verified";
    const finalText = typeof body.final_text === "string" ? body.final_text : "";
    if (reviewStatus === "verified" && !finalText.trim()) {
      return NextResponse.json({ error: "Page text is empty. Type the corrected page text before you verify it." }, { status: 400 });
    }
    return proxyApi(`/api/v1/knowledge/pages/${body.page_id}/review`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        review_status: reviewStatus,
        final_text: finalText,
        reviewed_by: typeof body.reviewed_by === "string" && body.reviewed_by.trim() ? body.reviewed_by.trim() : "admin",
        review_notes: typeof body.review_notes === "string" ? body.review_notes : undefined,
      }),
    });
  }

  if (action === "rights") {
    if (!isUuid(body.source_id)) return NextResponse.json({ error: "Select a valid book." }, { status: 400 });
    if (typeof body.rights_status !== "string" || !RIGHTS.includes(body.rights_status)) {
      return NextResponse.json({ error: "Select a valid rights status." }, { status: 400 });
    }
    return proxyApi(`/api/v1/knowledge/sources/${body.source_id}/rights`, {
      method: "PUT",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ rights_status: body.rights_status }),
    });
  }

  return NextResponse.json({ error: "Unknown knowledge action." }, { status: 400 });
}
