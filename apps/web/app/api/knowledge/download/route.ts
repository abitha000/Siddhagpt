import { NextRequest, NextResponse } from "next/server";

const API_BASE_URL = process.env.API_BASE_URL ?? "http://localhost:8000";

export async function POST(request: NextRequest) {
  let payload: { objectKey?: unknown };
  try {
    payload = await request.json();
  } catch {
    return NextResponse.json({ error: "Invalid JSON request." }, { status: 400 });
  }

  const objectKey = payload.objectKey;
  if (
    typeof objectKey !== "string" ||
    !objectKey ||
    objectKey.startsWith("/") ||
    objectKey.includes("..") ||
    objectKey.includes("\\") ||
    objectKey.length > 1024
  ) {
    return NextResponse.json({ error: "Invalid objectKey." }, { status: 400 });
  }

  const headers: Record<string, string> = {
    "content-type": "application/json",
  };
  const adminKey = request.headers.get("x-admin-api-key");
  if (adminKey) {
    headers["x-admin-api-key"] = adminKey;
  }

  try {
    const response = await fetch(new URL("/v1/storage/download-url", API_BASE_URL), {
      method: "POST",
      headers,
      body: JSON.stringify({ object_key: objectKey }),
      cache: "no-store",
    });
    const data = await response.json().catch(() => ({}));
    return NextResponse.json(data, { status: response.status });
  } catch {
    return NextResponse.json(
      { error: "Backblaze B2 storage gateway is temporarily unavailable." },
      { status: 502 },
    );
  }
}
