import { NextRequest, NextResponse } from "next/server";
import { buildApiUrl } from "@/lib/api";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  return proxyBackend(`/lashmaps${request.nextUrl.search}`);
}

export async function POST(request: NextRequest) {
  return proxyBackend("/lashmaps", {
    body: await request.text(),
    headers: {
      "content-type": request.headers.get("content-type") ?? "application/json",
    },
    method: "POST",
  });
}

async function proxyBackend(path: string, init?: RequestInit) {
  try {
    const response = await fetch(buildApiUrl(path), {
      ...init,
      cache: "no-store",
    });
    const body = await response.text();
    return new NextResponse(body, {
      headers: {
        "content-type": response.headers.get("content-type") ?? "application/json",
      },
      status: response.status,
    });
  } catch {
    return NextResponse.json(
      { detail: "A Dreamlashes backend jelenleg nem válaszol." },
      { status: 502 },
    );
  }
}
