import { NextRequest, NextResponse } from "next/server";

const SUPABASE_URL = process.env.SUPABASE_URL;
const SUPABASE_ANON_KEY = process.env.SUPABASE_ANON_KEY;

export async function POST(request: NextRequest) {
  if (!SUPABASE_URL || !SUPABASE_ANON_KEY) {
    return NextResponse.json({ error: "Storage gateway is not configured." }, { status: 503 });
  }

  const authorization = request.headers.get("authorization");
  if (!authorization?.startsWith("Bearer ")) {
    return NextResponse.json({ error: "Sign in is required." }, { status: 401 });
  }

  let payload: { objectKey?: unknown };
  try {
    payload = await request.json();
  } catch {
    return NextResponse.json({ error: "Invalid JSON request." }, { status: 400 });
  }

  const objectKey = payload.objectKey;
  if (typeof objectKey !== "string" || !objectKey || objectKey.startsWith("/") || objectKey.includes("..") || objectKey.includes("\\") || objectKey.length > 1024) {
    return NextResponse.json({ error: "Invalid objectKey." }, { status: 400 });
  }

  try {
    const response = await fetch(
      `${SUPABASE_URL.replace(/\/$/, "")}/functions/v1/blomp-textbook-download-url`,
      {
        method: "POST",
        headers: {
          "content-type": "application/json",
          apikey: SUPABASE_ANON_KEY,
          authorization,
        },
        body: JSON.stringify({ objectKey }),
        cache: "no-store",
      },
    );
    const data = await response.json().catch(() => ({}));
    return NextResponse.json(data, { status: response.status });
  } catch {
    return NextResponse.json({ error: "Blomp storage gateway is temporarily unavailable." }, { status: 502 });
  }
}
