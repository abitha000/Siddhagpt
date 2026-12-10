import { NextRequest, NextResponse } from "next/server";

const COOKIE = "siddhagpt_admin_session";
const API_BASE_URL = process.env.API_BASE_URL ?? "http://localhost:8000";

function authorized(request: NextRequest) {
  const expected = process.env.ADMIN_DASHBOARD_PASSWORD;
  const supplied = request.cookies.get(COOKIE)?.value;
  return Boolean(expected && supplied && expected.length === supplied.length &&
    [...expected].every((char, i) => char === supplied[i]));
}

function adminKey() {
  return process.env.ADMIN_API_KEY;
}

export async function GET(request: NextRequest) {
  if (!authorized(request)) return NextResponse.json({ error: "Unauthorized." }, { status: 401 });
  const key = adminKey();
  if (!key) return NextResponse.json({ error: "Backend admin key is not configured." }, { status: 503 });
  const jobId = request.nextUrl.searchParams.get("job_id");
  const path = jobId
    ? `/api/v1/knowledge/import-jobs/${encodeURIComponent(jobId)}`
    : "/api/v1/knowledge/b2-objects";
  try {
    const response = await fetch(new URL(path, API_BASE_URL), {
      headers: { "x-admin-api-key": key }, cache: "no-store",
    });
    const data = await response.json().catch(() => ({}));
    return NextResponse.json(data, { status: response.status });
  } catch {
    return NextResponse.json({ error: "Could not connect to SiddhaGPT API." }, { status: 502 });
  }
}

export async function POST(request: NextRequest) {
  if (!authorized(request)) return NextResponse.json({ error: "Unauthorized." }, { status: 401 });
  const key = adminKey();
  if (!key) return NextResponse.json({ error: "Backend admin key is not configured." }, { status: 503 });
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

  try {
    const response = await fetch(new URL(path, API_BASE_URL), {
      method: "POST",
      headers: { "content-type": "application/json", "x-admin-api-key": key },
      body: JSON.stringify(payload),
      cache: "no-store",
    });
    const data = await response.json().catch(() => ({}));
    return NextResponse.json(data, { status: response.status });
  } catch {
    return NextResponse.json({ error: "Could not connect to SiddhaGPT API." }, { status: 502 });
  }
}
