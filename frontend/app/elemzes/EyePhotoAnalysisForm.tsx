"use client";

import { AlertTriangle, CheckCircle2, Loader2, RefreshCw, Save } from "lucide-react";
import { FormEvent, useMemo, useState } from "react";
import { buildClientApiUrl } from "@/lib/client-api";

type ReviewStatus = "pending_review" | "approved" | "corrected" | "rejected";

type EyePhotoFeatureSet = {
  ai_suggested_eye_shape: string;
  eye_spacing: string;
  outer_corner_direction: string;
  eyelid_state: string;
  orbital_depth?: string | null;
  profile_depth_notes?: string | null;
  brow_position?: string | null;
  natural_lash_density?: string | null;
  natural_lash_direction?: string | null;
  natural_lash_load_capacity?: string | null;
  asymmetry_notes?: string | null;
  visible_constraints: string[];
};

type StylingReadiness = {
  can_start_styling: boolean;
  decision_basis: string;
  effective_eye_shape?: string | null;
  review_status: ReviewStatus;
  confidence?: number | null;
  needs_new_photo: boolean;
  warnings: string[];
  requires_caution: boolean;
  block_reason?: string | null;
};

type AnalysisResponse = {
  analysis_id: number;
  workspace_id: number;
  client_id: number;
  photo_quality: string;
  is_photo_suitable: boolean;
  needs_new_photo: boolean;
  retake_reasons: string[];
  confidence: number;
  ai_suggested_eye_shape: string;
  human_corrected_eye_shape?: string | null;
  review_status: ReviewStatus;
  reviewer_notes?: string | null;
  side_profile_photo_id?: number | null;
  features: EyePhotoFeatureSet;
  warnings: string[];
};

type ReviewResponse = {
  analysis_id: number;
  ai_suggested_eye_shape?: string | null;
  human_corrected_eye_shape?: string | null;
  review_status: ReviewStatus;
  reviewer_notes?: string | null;
  styling_readiness: StylingReadiness;
};

const reviewStatusLabels: Record<ReviewStatus, string> = {
  pending_review: "Ellenorzesre var",
  approved: "Jovahagyva",
  corrected: "Javitva",
  rejected: "Elutasitva",
};

const maxEyePhotoUploadBytes = 12 * 1024 * 1024;

function notifyValidationReportChanged() {
  window.dispatchEvent(new Event("eye-photo-validation-changed"));
}

export function EyePhotoAnalysisForm() {
  const [workspaceId, setWorkspaceId] = useState("1");
  const [clientId, setClientId] = useState("1");
  const [fullFacePhoto, setFullFacePhoto] = useState<File | null>(null);
  const [eyeCloseupPhoto, setEyeCloseupPhoto] = useState<File | null>(null);
  const [sideProfilePhoto, setSideProfilePhoto] = useState<File | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [readiness, setReadiness] = useState<StylingReadiness | null>(null);
  const [reviewStatus, setReviewStatus] = useState<ReviewStatus>("approved");
  const [correctedEyeShape, setCorrectedEyeShape] = useState("");
  const [reviewerNotes, setReviewerNotes] = useState("");
  const [message, setMessage] = useState("");
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isReviewing, setIsReviewing] = useState(false);

  const canSubmitAnalysis = useMemo(
    () =>
      workspaceId.trim() &&
      clientId.trim() &&
      fullFacePhoto &&
      eyeCloseupPhoto &&
      sideProfilePhoto,
    [clientId, eyeCloseupPhoto, fullFacePhoto, sideProfilePhoto, workspaceId],
  );

  async function submitAnalysis(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!fullFacePhoto || !eyeCloseupPhoto || !sideProfilePhoto) {
      setMessage("Tolts fel teljes arc, szemkozeli es oldal/profil fotot is.");
      return;
    }
    const oversizedPhoto = [fullFacePhoto, eyeCloseupPhoto, sideProfilePhoto].find(
      (photo) => photo.size > maxEyePhotoUploadBytes,
    );
    if (oversizedPhoto) {
      setMessage(
        `${oversizedPhoto.name} tul nagy. Egy foto legfeljebb 12 MB lehet a prototipusban.`,
      );
      return;
    }

    setIsAnalyzing(true);
    setMessage("Fotoelemzes folyamatban...");
    setAnalysis(null);
    setReadiness(null);

    const formData = new FormData();
    formData.set("workspace_id", workspaceId.trim());
    formData.set("client_id", clientId.trim());
    formData.set("image_detail", "high");
    formData.set("full_face_photo", fullFacePhoto);
    formData.set("eye_closeup_photo", eyeCloseupPhoto);
    formData.set("side_profile_photo", sideProfilePhoto);

    try {
      const response = await fetch(buildClientApiUrl("/ai/eye-photos/analyze"), {
        body: formData,
        method: "POST",
      });
      if (!response.ok) {
        setMessage(await readApiError(response));
        return;
      }

      const result = (await response.json()) as AnalysisResponse;
      setAnalysis(result);
      setReviewStatus(
        result.needs_new_photo ? "rejected" : result.review_status ?? "approved",
      );
      setCorrectedEyeShape("");
      setReviewerNotes(result.reviewer_notes ?? "");
      setMessage(
        result.needs_new_photo
          ? "Az AI uj fotot ker. A styling kapu blokkolni fog."
          : "Elemzes elkeszult, szakmai review szukseges.",
      );
      await refreshReadiness(result.analysis_id, result.workspace_id);
      notifyValidationReportChanged();
    } finally {
      setIsAnalyzing(false);
    }
  }

  async function submitReview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!analysis) {
      setMessage("Eloszor futtass fotoelemzest.");
      return;
    }
    if (reviewStatus === "corrected" && !correctedEyeShape.trim()) {
      setMessage("Javitott statuszhoz add meg a javitott szemformat.");
      return;
    }

    setIsReviewing(true);
    setMessage("Szakmai review mentese...");

    try {
      const response = await fetch(
        buildClientApiUrl(`/ai/eye-photos/analyses/${analysis.analysis_id}/review`),
        {
          body: JSON.stringify({
            workspace_id: analysis.workspace_id,
            review_status: reviewStatus,
            human_corrected_eye_shape:
              reviewStatus === "corrected" ? correctedEyeShape.trim() : null,
            reviewer_notes: reviewerNotes.trim() || null,
          }),
          headers: {
            "content-type": "application/json",
          },
          method: "PATCH",
        },
      );
      if (!response.ok) {
        setMessage(await readApiError(response));
        return;
      }

      const result = (await response.json()) as ReviewResponse;
      setAnalysis((current) =>
        current
          ? {
              ...current,
              human_corrected_eye_shape: result.human_corrected_eye_shape,
              review_status: result.review_status,
              reviewer_notes: result.reviewer_notes,
            }
          : current,
      );
      setReadiness(result.styling_readiness);
      setMessage("Review mentve.");
      notifyValidationReportChanged();
    } finally {
      setIsReviewing(false);
    }
  }

  async function refreshReadiness(analysisId: number, targetWorkspaceId: number) {
    const response = await fetch(
      buildClientApiUrl(
        `/ai/eye-photos/analyses/${analysisId}/styling-readiness?workspace_id=${targetWorkspaceId}`,
      ),
    );
    if (!response.ok) {
      return;
    }
    setReadiness((await response.json()) as StylingReadiness);
  }

  return (
    <div className="analysis-grid">
      <form className="review-editor analysis-form" onSubmit={submitAnalysis}>
        <div className="review-editor-topline">
          <span className="knowledge-status">Feltoltes</span>
          <span className="knowledge-type">AI fotoelemzes</span>
        </div>

        <div className="analysis-inline-fields">
          <label className="review-field">
            <span>Workspace ID</span>
            <input
              inputMode="numeric"
              min="1"
              onChange={(event) => setWorkspaceId(event.target.value)}
              type="number"
              value={workspaceId}
            />
          </label>
          <label className="review-field">
            <span>Vendeg ID</span>
            <input
              inputMode="numeric"
              min="1"
              onChange={(event) => setClientId(event.target.value)}
              type="number"
              value={clientId}
            />
          </label>
        </div>

        <label className="review-field">
          <span>Teljes arc foto</span>
          <input
            accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
            onChange={(event) => setFullFacePhoto(event.target.files?.[0] ?? null)}
            type="file"
          />
        </label>

        <label className="review-field">
          <span>Szemkozeli foto</span>
          <input
            accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
            onChange={(event) => setEyeCloseupPhoto(event.target.files?.[0] ?? null)}
            type="file"
          />
        </label>

        <label className="review-field">
          <span>Oldal/profil foto</span>
          <input
            accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
            onChange={(event) => setSideProfilePhoto(event.target.files?.[0] ?? null)}
            type="file"
          />
        </label>

        <div className="review-actions">
          <button
            className="review-action-button review-action-primary"
            disabled={!canSubmitAnalysis || isAnalyzing}
            type="submit"
          >
            {isAnalyzing ? (
              <Loader2 aria-hidden="true" size={17} strokeWidth={2} />
            ) : (
              <RefreshCw aria-hidden="true" size={17} strokeWidth={2} />
            )}
            Elemzes inditasa
          </button>
        </div>
      </form>

      <section className="source-preview-panel analysis-result-panel" aria-label="Elemzes eredmeny">
        <div className="source-preview-topline">
          <span className="knowledge-status">
            {analysis ? reviewStatusLabels[analysis.review_status] : "Nincs elemzes"}
          </span>
          {analysis?.needs_new_photo ? (
            <span className="knowledge-status status-rejected">Uj foto kell</span>
          ) : null}
        </div>

        {analysis ? (
          <>
            <div className="analysis-result-header">
              <strong>AI javasolt szemforma</strong>
              <span>{analysis.ai_suggested_eye_shape}</span>
            </div>
            <dl className="analysis-facts">
              <div>
                <dt>Bizonyossag</dt>
                <dd>{Math.round(analysis.confidence * 100)}%</dd>
              </div>
              <div>
                <dt>Foto minoseg</dt>
                <dd>{analysis.photo_quality}</dd>
              </div>
              <div>
                <dt>Kulso szemzug</dt>
                <dd>{analysis.features.outer_corner_direction}</dd>
              </div>
              <div>
                <dt>Szemhej</dt>
                <dd>{analysis.features.eyelid_state}</dd>
              </div>
              <div>
                <dt>Melyseg/profil</dt>
                <dd>{analysis.features.orbital_depth ?? "nincs adat"}</dd>
              </div>
              <div>
                <dt>Profil jegyzet</dt>
                <dd>{analysis.features.profile_depth_notes ?? "nincs adat"}</dd>
              </div>
              <div>
                <dt>Szemkoz</dt>
                <dd>{analysis.features.eye_spacing}</dd>
              </div>
              <div>
                <dt>Pillaallomany</dt>
                <dd>{analysis.features.natural_lash_density ?? "nincs adat"}</dd>
              </div>
            </dl>

            <MessageList title="Figyelmeztetesek" items={analysis.warnings} />
            <MessageList title="Ujrafoto okai" items={analysis.retake_reasons} />
          </>
        ) : (
          <div className="source-preview-empty">
            <AlertTriangle aria-hidden="true" size={28} strokeWidth={2} />
            <p>Meg nincs fotoelemzes. Tolts fel ket kepet a bal oldali panelen.</p>
          </div>
        )}
      </section>

      {analysis ? (
        <form className="review-editor analysis-review-panel" onSubmit={submitReview}>
          <div className="review-editor-topline">
            <span className="knowledge-status">Szakmai review</span>
            {readiness?.can_start_styling ? (
              <span className="knowledge-status status-approved">Styling indulhat</span>
            ) : (
              <span className="knowledge-status status-needs_revision">Styling blokkolt</span>
            )}
          </div>

          <label className="review-field">
            <span>Review statusz</span>
            <select
              className="analysis-select"
              onChange={(event) => setReviewStatus(event.target.value as ReviewStatus)}
              value={reviewStatus}
            >
              <option value="approved">Jovahagyva</option>
              <option value="corrected">Javitva</option>
              <option value="rejected">Elutasitva</option>
              <option value="pending_review">Ellenorzesre var</option>
            </select>
          </label>

          {reviewStatus === "corrected" ? (
            <label className="review-field">
              <span>Javitott szemforma</span>
              <input
                onChange={(event) => setCorrectedEyeShape(event.target.value)}
                placeholder="pl. rejtett szemheju"
                type="text"
                value={correctedEyeShape}
              />
            </label>
          ) : null}

          <label className="review-field">
            <span>Reviewer notes</span>
            <textarea
              className="short-textarea"
              onChange={(event) => setReviewerNotes(event.target.value)}
              value={reviewerNotes}
            />
          </label>

          <div className="analysis-readiness">
            <CheckCircle2 aria-hidden="true" size={18} strokeWidth={2} />
            <div>
              <strong>
                {readiness?.effective_eye_shape
                  ? `Dontesi szemforma: ${readiness.effective_eye_shape}`
                  : "Meg nincs hasznalhato dontesi szemforma"}
              </strong>
              <span>
                {readiness?.block_reason ??
                  `Dontesi alap: ${readiness?.decision_basis ?? "nincs adat"}`}
              </span>
            </div>
          </div>

          <div className="review-actions">
            <button
              className="review-action-button review-action-primary"
              disabled={isReviewing}
              type="submit"
            >
              {isReviewing ? (
                <Loader2 aria-hidden="true" size={17} strokeWidth={2} />
              ) : (
                <Save aria-hidden="true" size={17} strokeWidth={2} />
              )}
              Review mentese
            </button>
          </div>
        </form>
      ) : null}

      <p className={message.includes("hiba") ? "review-message error" : "review-message"}>
        {message}
      </p>
    </div>
  );
}

function MessageList({
  items,
  title,
}: {
  items: string[];
  title: string;
}) {
  if (items.length === 0) {
    return null;
  }

  return (
    <div className="analysis-message-list">
      <strong>{title}</strong>
      <ul>
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

async function readApiError(response: Response): Promise<string> {
  try {
    const data = (await response.clone().json()) as { detail?: unknown };
    if (typeof data.detail === "string") {
      return data.detail;
    }
    if (data.detail) {
      return JSON.stringify(data.detail);
    }
  } catch {
    // Fall through to raw text.
  }

  const text = await response.text();
  return text || "A muvelet nem sikerult.";
}
