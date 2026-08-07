import { NextRequest, NextResponse } from "next/server";
import { buildApiUrl } from "@/lib/api";

export const dynamic = "force-dynamic";

type ReviewRouteContext = {
  params: Promise<{
    id: string;
  }>;
};

export async function PATCH(
  request: NextRequest,
  { params }: ReviewRouteContext,
) {
  const { id } = await params;
  try {
    const response = await fetch(
      buildApiUrl(`/ai/eye-photos/analyses/${id}/review`),
      {
        body: await request.text(),
        cache: "no-store",
        headers: {
          "content-type": request.headers.get("content-type") ?? "application/json",
        },
        method: "PATCH",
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
      { detail: "A Dreamlashes backend jelenleg nem válaszol." },
      { status: 502 },
    );
  }
}
