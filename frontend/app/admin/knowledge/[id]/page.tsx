import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  ClipboardCheck,
  FileImage,
  ImageOff,
} from "lucide-react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import Link from "next/link";

import { KnowledgeReviewForm } from "./KnowledgeReviewForm";

export const metadata: Metadata = {
  title: "Tudaselem ellenorzes",
};

type KnowledgeStatus =
  | "pending_review"
  | "approved"
  | "needs_revision"
  | "rejected";

type KnowledgeType =
  | "styling_rule"
  | "eye_shape_rule"
  | "lashmap_pattern"
  | "curl_recommendation"
  | "warning";

type ExtractedKnowledgeItem = {
  id: number;
  source_document_id: number;
  extracted_page_id: number | null;
  rendered_page_id: number | null;
  source_page: number;
  item_type: KnowledgeType;
  status: KnowledgeStatus;
  title: string;
  body: string;
  source_quote: string | null;
  review_notes: string | null;
  source_document_name: string | null;
  rendered_page_image_path: string | null;
  metadata: Record<string, unknown>;
};

type KnowledgeReviewIssueSeverity = "action" | "warning" | "info";

type KnowledgeReviewIssue = {
  issue_type: string;
  severity: KnowledgeReviewIssueSeverity;
  title: string;
  message: string;
  item_id: number | null;
  item_title: string | null;
  item_type: KnowledgeType | null;
  status: KnowledgeStatus | null;
  source_document_name: string | null;
  source_page: number | null;
  related_item_ids: number[];
};

type ItemKnowledgeReviewIssue = KnowledgeReviewIssue & {
  item_id: number;
};

type KnowledgeReviewReport = {
  issue_count: number;
  returned_issue_count: number;
  issues: KnowledgeReviewIssue[];
};

type KnowledgeDetailPageProps = {
  params: Promise<{ id: string }>;
};

const API_BASE_URL =
  process.env.BACKEND_URL ??
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://127.0.0.1:8010";

const typeLabelByValue: Record<KnowledgeType, string> = {
  styling_rule: "Styling szabaly",
  eye_shape_rule: "Szemforma szabaly",
  lashmap_pattern: "Lashmap minta",
  curl_recommendation: "Iv ajanlas",
  warning: "Figyelmeztetes",
};

export default async function KnowledgeDetailPage({ params }: KnowledgeDetailPageProps) {
  const { id } = await params;
  const itemId = Number.parseInt(id, 10);
  if (!Number.isInteger(itemId) || itemId < 1) {
    notFound();
  }

  const [itemResult, reviewReportResult] = await Promise.all([
    fetchKnowledgeItem(itemId),
    fetchKnowledgeAdminReviewReport(),
  ]);
  const { item, error } = itemResult;
  const reviewReport = reviewReportResult.report;
  const nextReviewIssue = reviewReport
    ? findNextReviewIssue(reviewReport, itemId)
    : null;
  const currentReviewIssueCount =
    reviewReport?.issues.filter((issue) => issue.item_id === itemId).length ?? 0;
  const sourceImageUrl = item?.rendered_page_id
    ? new URL(`/knowledge/rendered-pages/${item.rendered_page_id}/image`, API_BASE_URL).toString()
    : null;

  return (
    <main className="admin-shell" aria-labelledby="knowledge-detail-title">
      <header className="admin-header">
        <Link
          aria-label="Vissza a tudaselemekhez"
          className="admin-back-link"
          href="/admin/knowledge"
        >
          <ArrowLeft aria-hidden="true" size={19} strokeWidth={1.9} />
        </Link>
        <div>
          <p className="eyebrow">Tudaselem ellenorzes</p>
          <h1 id="knowledge-detail-title">Kinyert szabaly</h1>
        </div>
        <div className="admin-count" aria-label="Azonosito">
          <strong>#{itemId}</strong>
          <span>ID</span>
        </div>
      </header>

      {error ? (
        <section className="admin-empty-state" aria-live="polite">
          <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Tudaselem nem elerheto</h2>
          <p>{error}</p>
        </section>
      ) : item ? (
        <>
          {reviewReport ? (
            <section className="knowledge-next-task-panel" aria-label="Kovetkezo admin teendo">
              <div className="knowledge-next-task-copy">
                <ClipboardCheck aria-hidden="true" size={19} strokeWidth={1.9} />
                <div>
                  <span>Admin review queue</span>
                  <strong>
                    {currentReviewIssueCount > 0
                      ? `${currentReviewIssueCount} teendo ezen az elemen`
                      : "Nincs jelzett teendo ezen az elemen"}
                  </strong>
                  <p>
                    {nextReviewIssue
                      ? `Kovetkezo: ${nextReviewIssue.title}. ${reviewIssueMeta(nextReviewIssue)}`
                      : "Nincs masik kattinthato teendo a jelenlegi riportban."}
                  </p>
                </div>
              </div>
              {nextReviewIssue ? (
                <Link
                  className="review-action-button review-action-primary knowledge-next-task-link"
                  href={`/admin/knowledge/${nextReviewIssue.item_id}`}
                >
                  <ArrowRight aria-hidden="true" size={17} strokeWidth={1.9} />
                  Kovetkezo teendo
                </Link>
              ) : (
                <Link className="review-action-button" href="/admin/knowledge">
                  Review queue
                </Link>
              )}
            </section>
          ) : reviewReportResult.error ? (
            <section className="knowledge-next-task-panel" aria-live="polite">
              <div className="knowledge-next-task-copy">
                <AlertTriangle aria-hidden="true" size={19} strokeWidth={1.9} />
                <div>
                  <span>Admin review queue</span>
                  <strong>Kovetkezo teendo nem elerheto</strong>
                  <p>{reviewReportResult.error}</p>
                </div>
              </div>
              <Link className="review-action-button" href="/admin/knowledge">
                Review queue
              </Link>
            </section>
          ) : null}

          <section className="knowledge-detail-grid" aria-label="Tudaselem reszletek">
            <KnowledgeReviewForm
              apiBaseUrl={API_BASE_URL}
              item={item}
              nextReviewHref={
                nextReviewIssue
                  ? `/admin/knowledge/${nextReviewIssue.item_id}`
                  : "/admin/knowledge?status=pending_review"
              }
            />

            <aside className="source-preview-panel" aria-label="Forras PDF oldal">
              <div className="source-preview-topline">
                <FileImage aria-hidden="true" size={19} strokeWidth={1.9} />
                <div className="source-preview-title">
                  <strong>{item.source_document_name ?? "Ismeretlen PDF"}</strong>
                  <span>{item.source_page}. oldal</span>
                </div>
              </div>

              <div className="source-preview-frame">
                {sourceImageUrl ? (
                  <img
                    alt={`${item.source_document_name ?? "PDF"} ${item.source_page}. oldal`}
                    src={sourceImageUrl}
                  />
                ) : (
                  <div className="source-preview-empty">
                    <ImageOff aria-hidden="true" size={24} strokeWidth={1.9} />
                    <p>Nincs renderelt oldalkep.</p>
                  </div>
                )}
              </div>

              <div>
                <span className="source-meta-label">Kep fajlut</span>
                <p className="review-message">
                  {item.rendered_page_image_path ?? "Nincs kepfajl hozzarendelve."}
                </p>
              </div>
            </aside>
          </section>
        </>
      ) : null}
    </main>
  );
}

async function fetchKnowledgeItem(
  itemId: number,
): Promise<{ item: ExtractedKnowledgeItem | null; error: string | null }> {
  const url = new URL(`/knowledge/extracted-items/${itemId}`, API_BASE_URL);

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (response.status === 404) {
      return {
        item: null,
        error: "Ez a kinyert tudaselem nem talalhato.",
      };
    }
    if (!response.ok) {
      return {
        item: null,
        error: `API valasz: ${response.status}`,
      };
    }
    const item = (await response.json()) as ExtractedKnowledgeItem;
    return { item, error: null };
  } catch {
    return {
      item: null,
      error: "A FastAPI backend jelenleg nem valaszol.",
    };
  }
}

async function fetchKnowledgeAdminReviewReport(): Promise<{
  report: KnowledgeReviewReport | null;
  error: string | null;
}> {
  const url = new URL("/knowledge/admin-review-report", API_BASE_URL);
  url.searchParams.set("issue_limit", "50");

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return {
        report: null,
        error: `API valasz: ${response.status}`,
      };
    }
    const report = (await response.json()) as KnowledgeReviewReport;
    return { report, error: null };
  } catch {
    return {
      report: null,
      error: "A FastAPI backend jelenleg nem valaszol.",
    };
  }
}

function findNextReviewIssue(
  report: KnowledgeReviewReport,
  currentItemId: number,
): ItemKnowledgeReviewIssue | null {
  const itemIssues = report.issues.filter(hasItemId);
  if (itemIssues.length === 0) {
    return null;
  }

  const currentIndex = itemIssues.findIndex((issue) => issue.item_id === currentItemId);
  const searchStartIndex = currentIndex >= 0 ? currentIndex + 1 : 0;
  const laterIssue = itemIssues
    .slice(searchStartIndex)
    .find((issue) => issue.item_id !== currentItemId);

  return laterIssue ?? itemIssues.find((issue) => issue.item_id !== currentItemId) ?? null;
}

function hasItemId(issue: KnowledgeReviewIssue): issue is ItemKnowledgeReviewIssue {
  return typeof issue.item_id === "number";
}

function reviewIssueMeta(issue: ItemKnowledgeReviewIssue): string {
  const parts: string[] = [];
  if (issue.item_title) {
    parts.push(issue.item_title);
  }
  if (issue.item_type) {
    parts.push(typeLabelByValue[issue.item_type]);
  }
  if (issue.source_document_name && issue.source_page) {
    parts.push(`${issue.source_document_name}, ${issue.source_page}. oldal`);
  }
  return parts.join(" / ") || `#${issue.item_id}`;
}
