import { NextRequest, NextResponse } from "next/server";
import { ADMIN_SESSION_COOKIE, isValidAdminSession } from "../../../../lib/admin-session";

const API_BASE_URL = process.env.API_BASE_URL ?? "http://localhost:8000";

function authorized(request: NextRequest) {
  return isValidAdminSession(
    request.cookies.get(ADMIN_SESSION_COOKIE)?.value,
    process.env.ADMIN_DASHBOARD_PASSWORD,
  );
}

function adminKey() {
  return process.env.ADMIN_API_KEY;
}

async function proxyApi(path: string, init: RequestInit = {}) {
  const key = adminKey();
  if (!key) return NextResponse.json({ error: "Backend admin key is not configured." }, { status: 503 });

  try {
    const response = await fetch(new URL(path, API_BASE_URL), {
      ...init,
      headers: { ...(init.headers || {}), "x-admin-api-key": key },
      cache: "no-store",
    });
    const data = await response.json().catch(() => ({}));

    // Keep backend credential failures distinct from an expired browser session.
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
  const jobId = request.nextUrl.searchParams.get("job_id");
  const path = jobId
    ? `/api/v1/knowledge/import-jobs/${encodeURIComponent(jobId)}`
    : "/api/v1/knowledge/b2-objects";
  return proxyApi(path);
}

export async function POST(request: NextRequest) {
  if (!authorized(request)) return NextResponse.json({ error: "Admin session expired or missing. Please sign in again." }, { status: 401 });

  let body: { object_key?: unknown; title?: unknown; rights_status?: unknown; job_id?: unknown; action?: unknown };
  try { body = await request.json(); } catch {
    return NextResponse.json({ error: "Invalid request." }, { status: 400 });
  }

  const isProcess = typeof body.job_id === "string" && body.action === "process";
  if (!isProcess && (typeof body.object_key !== "string" || !body.object_key.toLowerCase().endsWith(".pdf"))) {
    return NextResponse.json({ error: "Select a valid PDF object." }, { status: 400 });
  }

  const path = isProcess
    ? `/api/v1/knowledge/import-jobs/${encodeURIComponent(body.job_id as string)}/process`
    : "/api/v1/knowledge/import-b2";
  const payload = isProcess ? {} : {
    object_key: body.object_key,
    title: typeof body.title === "string" ? body.title : undefined,
    rights_status: typeof body.rights_status === "string" ? body.rights_status : "unknown",
  };

  return proxyApi(path, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload),
  });
}
