import { AlertTriangle, ArrowLeft, FileText } from "lucide-react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import Link from "next/link";

import {
  API_BASE_URL,
  ApprovedKnowledgeItem,
  EyeShapeGuide,
  buildApiUrl,
} from "@/lib/eye-shape-guides";
import { EyeShapeGuideEditor } from "./EyeShapeGuideEditor";

export const metadata: Metadata = {
  title: "Szemforma utmutato",
};

type EyeShapeGuideDetailPageProps = {
  params: Promise<{ id: string }>;
  searchParams?: Promise<{ knowledge_q?: string | string[] }>;
};

export default async function EyeShapeGuideDetailPage({
  params,
  searchParams,
}: EyeShapeGuideDetailPageProps) {
  const { id } = await params;
  const guideId = Number.parseInt(id, 10);
  if (!Number.isInteger(guideId) || guideId < 1) {
    notFound();
  }

  const resolvedSearchParams = (await searchParams) ?? {};
  const knowledgeQuery = normalizeQuery(firstParam(resolvedSearchParams.knowledge_q));
  const [guideResult, approvedKnowledgeResult] = await Promise.all([
    fetchEyeShapeGuide(guideId),
    fetchApprovedKnowledgeItems(knowledgeQuery),
  ]);

  return (
    <main className="admin-shell guide-shell" aria-labelledby="eye-shape-guide-detail-title">
      <header className="admin-header">
        <Link
          aria-label="Vissza a szemforma utmutatokhoz"
          className="admin-back-link"
          href="/admin/eye-shape-guides"
        >
          <ArrowLeft aria-hidden="true" size={19} strokeWidth={1.9} />
        </Link>
        <div>
          <p className="eyebrow">Szemforma utmutato</p>
          <h1 id="eye-shape-guide-detail-title">
            {guideResult.guide?.name_hu ?? "Guide"}
          </h1>
        </div>
        <div className="admin-count" aria-label="Azonosito">
          <strong>#{guideId}</strong>
          <span>ID</span>
        </div>
      </header>

      {guideResult.error ? (
        <section className="admin-empty-state" aria-live="polite">
          <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Szemforma utmutato nem elerheto</h2>
          <p>{guideResult.error}</p>
        </section>
      ) : guideResult.guide ? (
        <>
          {approvedKnowledgeResult.error ? (
            <section className="knowledge-next-task-panel" aria-live="polite">
              <div className="knowledge-next-task-copy">
                <AlertTriangle aria-hidden="true" size={19} strokeWidth={1.9} />
                <div>
                  <span>Approved tudastar</span>
                  <strong>Kereses nem elerheto</strong>
                  <p>{approvedKnowledgeResult.error}</p>
                </div>
              </div>
              <Link className="review-action-button" href="/admin/knowledge">
                Tudastar
              </Link>
            </section>
          ) : approvedKnowledgeResult.items.length === 0 ? (
            <section className="knowledge-next-task-panel" aria-live="polite">
              <div className="knowledge-next-task-copy">
                <FileText aria-hidden="true" size={19} strokeWidth={1.9} />
                <div>
                  <span>Approved tudastar</span>
                  <strong>Nincs valaszthato approved elem</strong>
                  <p>
                    {knowledgeQuery
                      ? "A keresesi kifejezesre nincs approved talalat."
                      : "A kapcsolashoz eloszor approved tudaselem kell."}
                  </p>
                </div>
              </div>
              <Link className="review-action-button" href="/admin/knowledge">
                Tudastar
              </Link>
            </section>
          ) : null}

          <section className="guide-detail-grid" aria-label="Szemforma utmutato szerkesztes">
            <EyeShapeGuideEditor
              apiBaseUrl={API_BASE_URL}
              approvedKnowledgeItems={approvedKnowledgeResult.items}
              guide={guideResult.guide}
              knowledgeQuery={knowledgeQuery}
            />
          </section>
        </>
      ) : null}
    </main>
  );
}

async function fetchEyeShapeGuide(
  guideId: number,
): Promise<{ guide: EyeShapeGuide | null; error: string | null }> {
  const url = buildApiUrl(`/eye-shape-guides/${guideId}`);

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (response.status === 404) {
      return {
        guide: null,
        error: "Ez a szemforma utmutato nem talalhato.",
      };
    }
    if (!response.ok) {
      return {
        guide: null,
        error: `API valasz: ${response.status}`,
      };
    }
    const guide = (await response.json()) as EyeShapeGuide;
    return { guide, error: null };
  } catch {
    return {
      guide: null,
      error: "A FastAPI backend jelenleg nem valaszol.",
    };
  }
}

async function fetchApprovedKnowledgeItems(
  q: string | undefined,
): Promise<{ items: ApprovedKnowledgeItem[]; error: string | null }> {
  const url = buildApiUrl("/knowledge/approved-items");
  url.searchParams.set("limit", "200");
  if (q) {
    url.searchParams.set("q", q);
  }

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return {
        items: [],
        error: `API valasz: ${response.status}`,
      };
    }
    const items = (await response.json()) as ApprovedKnowledgeItem[];
    return { items, error: null };
  } catch {
    return {
      items: [],
      error: "A FastAPI backend jelenleg nem valaszol.",
    };
  }
}

function firstParam(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function normalizeQuery(value: string | undefined): string | undefined {
  const trimmedValue = value?.trim();
  return trimmedValue ? trimmedValue : undefined;
}
