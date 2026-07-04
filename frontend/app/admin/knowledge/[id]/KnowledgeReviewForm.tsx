"use client";

import {
  CheckCircle2,
  ClipboardCheck,
  RotateCcw,
  Save,
  XCircle,
} from "lucide-react";
import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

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

type KnowledgeReviewFormProps = {
  apiBaseUrl: string;
  item: ExtractedKnowledgeItem;
  nextReviewHref: string | null;
};

type ChecklistState = "pass" | "warning" | "fail";

type ChecklistItem = {
  label: string;
  detail: string;
  state: ChecklistState;
};

type ChecklistSummary = {
  items: ChecklistItem[];
  failedCount: number;
  warningCount: number;
  suggestedStatus: KnowledgeStatus;
  suggestedReason: string;
};

const statusLabelByValue: Record<KnowledgeStatus, string> = {
  pending_review: "Ellenorzesre var",
  approved: "Jovahagyva",
  needs_revision: "Javitando",
  rejected: "Elutasitva",
};

const typeLabelByValue: Record<KnowledgeType, string> = {
  styling_rule: "Styling szabaly",
  eye_shape_rule: "Szemforma szabaly",
  lashmap_pattern: "Lashmap minta",
  curl_recommendation: "Iv ajanlas",
  warning: "Figyelmeztetes",
};

export function KnowledgeReviewForm({
  apiBaseUrl,
  item,
  nextReviewHref,
}: KnowledgeReviewFormProps) {
  const router = useRouter();
  const [status, setStatus] = useState<KnowledgeStatus>(item.status);
  const [title, setTitle] = useState(item.title);
  const [body, setBody] = useState(item.body);
  const [sourceQuote, setSourceQuote] = useState(item.source_quote ?? "");
  const [reviewNotes, setReviewNotes] = useState(item.review_notes ?? "");
  const [isSaving, setIsSaving] = useState(false);
  const [message, setMessage] = useState("Mentesre kesz.");
  const [isError, setIsError] = useState(false);

  useEffect(() => {
    setStatus(item.status);
    setTitle(item.title);
    setBody(item.body);
    setSourceQuote(item.source_quote ?? "");
    setReviewNotes(item.review_notes ?? "");
    setMessage("Mentesre kesz.");
    setIsError(false);
  }, [item]);

  const checklist = buildChecklistSummary({
    item,
    status,
    title,
    body,
    sourceQuote,
  });

  async function submitReview(nextStatus?: KnowledgeStatus) {
    const nextTitle = title.trim();
    const nextBody = body.trim();
    const nextSourceQuote = sourceQuote.trim();
    const nextReviewNotes = reviewNotes.trim();

    if (!nextTitle || !nextBody) {
      setIsError(true);
      setMessage("A cim es a torzs nem lehet ures.");
      return;
    }

    setIsSaving(true);
    setIsError(false);
    setMessage("Mentes folyamatban...");

    try {
      const response = await fetch(
        new URL(`/knowledge/extracted-items/${item.id}`, apiBaseUrl),
        {
          method: "PATCH",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            status: nextStatus ?? status,
            title: nextTitle,
            body: nextBody,
            source_quote: nextSourceQuote || null,
            review_notes: nextReviewNotes || null,
          }),
        },
      );

      if (!response.ok) {
        setIsError(true);
        setMessage(`API valasz: ${response.status}`);
        return;
      }

      const updated = (await response.json()) as ExtractedKnowledgeItem;
      setStatus(updated.status);
      setTitle(updated.title);
      setBody(updated.body);
      setSourceQuote(updated.source_quote ?? "");
      setReviewNotes(updated.review_notes ?? "");
      if (nextStatus) {
        setMessage("Modositasok mentve, kovetkezo elem nyilik...");
        router.push(nextReviewHref ?? "/admin/knowledge?status=pending_review");
        router.refresh();
        return;
      }

      setMessage("Modositasok mentve.");
      router.refresh();
    } catch {
      setIsError(true);
      setMessage("A backend jelenleg nem valaszol.");
    } finally {
      setIsSaving(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submitReview();
  }

  return (
    <form className="review-editor" onSubmit={handleSubmit}>
      <div className="review-editor-topline">
        <span className={`knowledge-status status-${status}`}>
          {statusLabelByValue[status]}
        </span>
        <span className="knowledge-type">{typeLabelByValue[item.item_type]}</span>
      </div>

      <div className="review-field">
        <label htmlFor="knowledge-title">Cim</label>
        <input
          id="knowledge-title"
          name="title"
          onChange={(event) => setTitle(event.target.value)}
          value={title}
        />
      </div>

      <div className="review-field">
        <label htmlFor="knowledge-body">Kinyert szabaly</label>
        <textarea
          id="knowledge-body"
          name="body"
          onChange={(event) => setBody(event.target.value)}
          value={body}
        />
      </div>

      <div className="review-field">
        <label htmlFor="knowledge-source-quote">Forras idezet</label>
        <textarea
          className="short-textarea"
          id="knowledge-source-quote"
          name="source_quote"
          onChange={(event) => setSourceQuote(event.target.value)}
          value={sourceQuote}
        />
      </div>

      <div className="review-field">
        <label htmlFor="knowledge-review-notes">Review jegyzet</label>
        <textarea
          className="short-textarea"
          id="knowledge-review-notes"
          name="review_notes"
          onChange={(event) => setReviewNotes(event.target.value)}
          placeholder="Peldaul: forrasoldal alapjan helyes, vagy pontositas kell."
          value={reviewNotes}
        />
      </div>

      <section className="knowledge-checklist-panel" aria-label="Admin ellenorzes">
        <div className="knowledge-checklist-header">
          <ClipboardCheck aria-hidden="true" size={18} strokeWidth={1.9} />
          <div>
            <span>Admin ellenorzes</span>
            <strong>{statusLabelByValue[checklist.suggestedStatus]}</strong>
          </div>
        </div>

        <div className="knowledge-checklist-summary">
          <span>
            {checklist.failedCount} hiba / {checklist.warningCount} figyelmeztetes
          </span>
          <p>{checklist.suggestedReason}</p>
        </div>

        <div className="knowledge-checklist-list">
          {checklist.items.map((checkItem) => (
            <div
              className={`knowledge-checklist-item checklist-${checkItem.state}`}
              key={checkItem.label}
            >
              <span>{checkItem.label}</span>
              <p>{checkItem.detail}</p>
            </div>
          ))}
        </div>
      </section>

      <div className="review-actions" aria-label="Jovahagyasi muveletek">
        <button
          className="review-action-button review-action-primary"
          disabled={isSaving}
          type="submit"
        >
          <Save aria-hidden="true" size={17} strokeWidth={1.9} />
          Csak mentes
        </button>
        <button
          className="review-action-button review-action-approve"
          disabled={isSaving}
          onClick={() => void submitReview("approved")}
          type="button"
        >
          <CheckCircle2 aria-hidden="true" size={17} strokeWidth={1.9} />
          Jovahagyas es tovabb
        </button>
        <button
          className="review-action-button review-action-revision"
          disabled={isSaving}
          onClick={() => void submitReview("needs_revision")}
          type="button"
        >
          <RotateCcw aria-hidden="true" size={17} strokeWidth={1.9} />
          Javitando es tovabb
        </button>
        <button
          className="review-action-button review-action-reject"
          disabled={isSaving}
          onClick={() => void submitReview("rejected")}
          type="button"
        >
          <XCircle aria-hidden="true" size={17} strokeWidth={1.9} />
          Elutasitas es tovabb
        </button>
      </div>

      <p className={`review-message${isError ? " error" : ""}`} aria-live="polite">
        {message}
      </p>
    </form>
  );
}

function buildChecklistSummary({
  item,
  status,
  title,
  body,
  sourceQuote,
}: {
  item: ExtractedKnowledgeItem;
  status: KnowledgeStatus;
  title: string;
  body: string;
  sourceQuote: string;
}): ChecklistSummary {
  const normalizedTitle = normalizeReviewText(title);
  const normalizedBody = normalizeReviewText(body);
  const normalizedSourceQuote = normalizeReviewText(sourceQuote);
  const hasSourceReference = Boolean(item.source_document_name && item.source_page);
  const hasRenderedPage = Boolean(item.rendered_page_id || item.rendered_page_image_path);
  const items: ChecklistItem[] = [
    {
      label: "Forras PDF es oldalszam",
      detail: hasSourceReference
        ? `${item.source_document_name}, ${item.source_page}. oldal`
        : "Hianyzik a forras PDF vagy az oldalszam.",
      state: hasSourceReference ? "pass" : "fail",
    },
    {
      label: "Renderelt oldal",
      detail: hasRenderedPage
        ? "Van renderelt PDF-oldal, visszaellenorizheto a forras."
        : "Nincs renderelt PDF-oldal az admin ellenorzeshez.",
      state: hasRenderedPage ? "pass" : "warning",
    },
    {
      label: "Forras idezet",
      detail: normalizedSourceQuote
        ? "Van source_quote az oldalon beluli visszakereseshez."
        : "Approved elott kell ellenorizheto source_quote.",
      state: normalizedSourceQuote ? "pass" : "fail",
    },
    {
      label: "Idezet erossege",
      detail:
        normalizedSourceQuote.length >= 18
          ? "Az idezet eleg hosszu az ellenorzeshez."
          : "Az idezet tul rovid vagy hianyzik.",
      state:
        normalizedSourceQuote.length >= 18
          ? "pass"
          : normalizedSourceQuote
            ? "warning"
            : "fail",
    },
    {
      label: "Cim",
      detail: normalizedTitle
        ? "A cim kitoltott."
        : "Cim nelkul nem mentheto es nem jovahagyhato.",
      state: normalizedTitle ? "pass" : "fail",
    },
    {
      label: "Szakmai konkretum",
      detail:
        normalizedBody.length >= 70
          ? "A torzs eleg reszletes ahhoz, hogy dontesi alap lehessen."
          : "A torzs tul rovid; legyen benne feltetel, kontextus vagy szakmai korlat.",
      state:
        normalizedBody.length >= 70
          ? "pass"
          : normalizedBody.length >= 30
            ? "warning"
            : "fail",
    },
    {
      label: "Approved ovatos hasznalat",
      detail:
        status === "approved"
          ? "Approved statusznal minden hibat kulon ellenorizni kell."
          : "Meg nem approved, ezert nem hasznalhato 4.4 dontesi alapnak.",
      state: "pass",
    },
  ];
  const failedCount = items.filter((checkItem) => checkItem.state === "fail").length;
  const warningCount = items.filter((checkItem) => checkItem.state === "warning").length;
  const suggestedStatus = suggestChecklistStatus(
    failedCount,
    warningCount,
    Boolean(normalizedTitle && normalizedBody),
  );
  return {
    items,
    failedCount,
    warningCount,
    suggestedStatus,
    suggestedReason: suggestedStatusReason(suggestedStatus, failedCount, warningCount),
  };
}

function suggestChecklistStatus(
  failedCount: number,
  warningCount: number,
  hasRequiredText: boolean,
): KnowledgeStatus {
  if (!hasRequiredText || failedCount >= 3) {
    return "rejected";
  }
  if (failedCount > 0) {
    return "needs_revision";
  }
  if (warningCount > 0) {
    return "needs_revision";
  }
  return "approved";
}

function suggestedStatusReason(
  suggestedStatus: KnowledgeStatus,
  failedCount: number,
  warningCount: number,
): string {
  if (suggestedStatus === "approved") {
    return "Automatikus admin ellenorzes alapjan jovahagyhato, szakmai review utan.";
  }
  if (suggestedStatus === "rejected") {
    return "Javasolt statusz: elutasitva, mert a tartalom vagy a forras ellenorzes tul hianyos.";
  }
  if (failedCount > 0) {
    return "Elobb javitas kell: hianyzo forras, idezet vagy konkret tartalom van.";
  }
  if (warningCount > 0) {
    return "Javasolt statusz: javitando, mert van gyenge pont az approved hasznalathoz.";
  }
  return "Szakmai dontes szukseges.";
}

function normalizeReviewText(value: string): string {
  return value.replace(/\s+/g, " ").trim();
}
