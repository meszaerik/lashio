import { NextRequest, NextResponse } from "next/server";
import { buildApiUrl } from "@/lib/api";

export const dynamic = "force-dynamic";

export async function POST(request: NextRequest) {
  try {
    const formData = await request.formData();
    const response = await fetch(buildApiUrl("/ai/eye-photos/analyze"), {
      body: formData,
      cache: "no-store",
      method: "POST",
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
