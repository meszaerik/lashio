import { NextRequest, NextResponse } from "next/server";
import { buildApiUrl } from "@/lib/api";

export const dynamic = "force-dynamic";

type TemplateRouteContext = {
  params: Promise<{
    id: string;
  }>;
};

export async function GET(
  _request: NextRequest,
  { params }: TemplateRouteContext,
) {
  const { id } = await params;
  return proxyBackend(`/templates/lashmaps/${id}`);
}

export async function PATCH(
  request: NextRequest,
  { params }: TemplateRouteContext,
) {
  const { id } = await params;
  return proxyBackend(`/templates/lashmaps/${id}`, {
    body: await request.text(),
    headers: {
      "content-type": request.headers.get("content-type") ?? "application/json",
    },
    method: "PATCH",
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
