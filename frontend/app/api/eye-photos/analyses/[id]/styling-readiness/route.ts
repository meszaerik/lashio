import { NextRequest, NextResponse } from "next/server";
import { buildApiUrl } from "@/lib/api";

export const dynamic = "force-dynamic";

type StylingReadinessRouteContext = {
  params: Promise<{
    id: string;
  }>;
};

export async function GET(
  request: NextRequest,
  { params }: StylingReadinessRouteContext,
) {
  const { id } = await params;
  try {
    const response = await fetch(
      buildApiUrl(
        `/ai/eye-photos/analyses/${id}/styling-readiness${request.nextUrl.search}`,
      ),
      {
        cache: "no-store",
      },
    );
    const body = await response.text();
    return new NextResponse(body, {
      headers: {
        "content-type": response.headers.get("content-type") ?? "application/json",
      },
      status: response.status,
    });
  } catch {
    return NextResponse.json(
      { detail: "A Dreamlashes backend jelenleg nem valaszol." },
      { status: 502 },
    );
  }
}
