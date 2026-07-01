"use client";

import {
  CheckCircle2,
  RotateCcw,
  Save,
  XCircle,
} from "lucide-react";
import { FormEvent, useState } from "react";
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
  source_document_name: string | null;
  rendered_page_image_path: string | null;
  metadata: Record<string, unknown>;
};

type KnowledgeReviewFormProps = {
  apiBaseUrl: string;
  item: ExtractedKnowledgeItem;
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

export function KnowledgeReviewForm({ apiBaseUrl, item }: KnowledgeReviewFormProps) {
  const router = useRouter();
  const [status, setStatus] = useState<KnowledgeStatus>(item.status);
  const [title, setTitle] = useState(item.title);
  const [body, setBody] = useState(item.body);
  const [sourceQuote, setSourceQuote] = useState(item.source_quote ?? "");
  const [isSaving, setIsSaving] = useState(false);
  const [message, setMessage] = useState("Mentesre kesz.");
  const [isError, setIsError] = useState(false);

  async function submitReview(nextStatus?: KnowledgeStatus) {
    const nextTitle = title.trim();
    const nextBody = body.trim();
    const nextSourceQuote = sourceQuote.trim();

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

      <div className="review-actions" aria-label="Jovahagyasi muveletek">
        <button
          className="review-action-button review-action-primary"
          disabled={isSaving}
          type="submit"
        >
          <Save aria-hidden="true" size={17} strokeWidth={1.9} />
          Mentes
        </button>
        <button
          className="review-action-button review-action-approve"
          disabled={isSaving}
          onClick={() => void submitReview("approved")}
          type="button"
        >
          <CheckCircle2 aria-hidden="true" size={17} strokeWidth={1.9} />
          Jovahagyas
        </button>
        <button
          className="review-action-button review-action-revision"
          disabled={isSaving}
          onClick={() => void submitReview("needs_revision")}
          type="button"
        >
          <RotateCcw aria-hidden="true" size={17} strokeWidth={1.9} />
          Javitando
        </button>
        <button
          className="review-action-button review-action-reject"
          disabled={isSaving}
          onClick={() => void submitReview("rejected")}
          type="button"
        >
          <XCircle aria-hidden="true" size={17} strokeWidth={1.9} />
          Elutasitas
        </button>
      </div>

      <p className={`review-message${isError ? " error" : ""}`} aria-live="polite">
        {message}
      </p>
    </form>
  );
}
