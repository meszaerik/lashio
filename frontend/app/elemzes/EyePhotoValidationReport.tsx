"use client";

import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  Eye,
  RefreshCw,
  Trash2,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { buildClientApiUrl } from "@/lib/client-api";
import { readApiError } from "@/lib/api-errors";

type ReviewStatus = "pending_review" | "approved" | "corrected" | "rejected";

type ValidationSummary = {
  workspace_id: number;
  total_analyses: number;
  pending_review_count: number;
  approved_count: number;
  corrected_count: number;
  rejected_count: number;
  needs_new_photo_count: number;
  warning_analysis_count: number;
  can_start_styling_count: number;
  blocked_count: number;
  high_confidence_unreviewed_count: number;
  ai_human_mismatch_count: number;
  average_confidence?: number | null;
};

type ValidationItem = {
  analysis_id: number;
  workspace_id: number;
  client_id: number;
  client_name: string;
  created_at: string;
  review_status: ReviewStatus;
  confidence?: number | null;
  ai_suggested_eye_shape?: string | null;
  human_corrected_eye_shape?: string | null;
  effective_eye_shape?: string | null;
  ai_human_mismatch: boolean;
  needs_new_photo: boolean;
  can_start_styling: boolean;
  decision_basis: string;
  requires_caution: boolean;
  block_reason?: string | null;
  warning_count: number;
  retake_reason_count: number;
  warnings: string[];
  retake_reasons: string[];
  reviewer_notes?: string | null;
};

type ValidationReport = {
  workspace_id: number;
  summary: ValidationSummary;
  items: ValidationItem[];
};

const reviewStatusLabels: Record<ReviewStatus, string> = {
  pending_review: "Ellenőrzésre vár",
  approved: "Jóváhagyva",
  corrected: "Javítva",
  rejected: "Elutasítva",
};

const decisionBasisLabels: Record<string, string> = {
  human_approved: "AI javaslat jóváhagyva",
  human_corrected: "Emberi javítás",
  high_confidence_unreviewed: "Magas bizonyosságú, de nem review-zott",
  pending_review: "Review-re vár",
  rejected: "Elutasítva",
  needs_new_photo: "Új fotó kell",
  missing_eye_shape: "Hiányzó döntési szemforma",
};

export function EyePhotoValidationReport() {
  const workspaceId = "1";
  const [report, setReport] = useState<ValidationReport | null>(null);
  const [message, setMessage] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [deletingAnalysisId, setDeletingAnalysisId] = useState<number | null>(null);

  const metrics = useMemo(() => {
    if (!report) {
      return [];
    }
    const summary = report.summary;
    return [
      ["Összes", summary.total_analyses],
      ["Jóváhagyva", summary.approved_count],
      ["Review-re vár", summary.pending_review_count],
      ["Javítva", summary.corrected_count],
      ["Új fotó", summary.needs_new_photo_count],
      ["Styling indulhat", summary.can_start_styling_count],
      ["AI/ember eltérés", summary.ai_human_mismatch_count],
    ] as const;
  }, [report]);

  const refreshReport = useCallback(async (targetWorkspaceId = workspaceId) => {
    const numericWorkspaceId = targetWorkspaceId.trim();
    if (!numericWorkspaceId) {
      setMessage("Adj meg workspace ID-t.");
      return;
    }

    setIsLoading(true);
    setMessage("Validációs riport frissítése...");
    try {
      const response = await fetch(
        buildClientApiUrl(
          `/ai/eye-photos/analyses/validation-report?workspace_id=${numericWorkspaceId}&limit=50`,
        ),
        { cache: "no-store" },
      );
      if (!response.ok) {
        setMessage(await readApiError(response));
        setReport(null);
        return;
      }
      const result = (await response.json()) as ValidationReport;
      setReport(result);
      setMessage(
        result.summary.total_analyses > 0
          ? "Validációs riport frissítve."
          : "Még nincs fotóelemzés ehhez a workspace-hez.",
      );
    } catch {
      setReport(null);
      setMessage("A validációs riport frissítése nem sikerült. Ellenőrizd a backend kapcsolatot.");
    } finally {
      setIsLoading(false);
    }
  }, [workspaceId]);

  useEffect(() => {
    void refreshReport();

    function handleValidationChange() {
      void refreshReport();
    }

    window.addEventListener("eye-photo-validation-changed", handleValidationChange);
    return () => {
      window.removeEventListener("eye-photo-validation-changed", handleValidationChange);
    };
  }, [refreshReport]);

  function openAnalysis(item: ValidationItem) {
    window.dispatchEvent(
      new CustomEvent("eye-photo-analysis-selected", {
        detail: {
          analysisId: item.analysis_id,
          workspaceId: item.workspace_id,
        },
      }),
    );
    setMessage(`#${item.analysis_id} elemzés megnyitasa fent...`);
  }

  async function deleteAnalysis(item: ValidationItem) {
    const confirmed = window.confirm(
      `Toroljem a #${item.analysis_id} elemzést? Ez a művelet nem vonhato vissza.`,
    );
    if (!confirmed) {
      return;
    }

    setDeletingAnalysisId(item.analysis_id);
    setMessage(`#${item.analysis_id} elemzés törlése...`);
    try {
      const response = await fetch(
        buildClientApiUrl(
          `/ai/eye-photos/analyses/${item.analysis_id}?workspace_id=${item.workspace_id}`,
        ),
        { method: "DELETE" },
      );
      if (!response.ok) {
        setMessage(await readApiError(response));
        return;
      }

      window.dispatchEvent(
        new CustomEvent("eye-photo-analysis-deleted", {
          detail: {
            analysisId: item.analysis_id,
            workspaceId: item.workspace_id,
          },
        }),
      );
      await refreshReport(String(item.workspace_id));
      setMessage(`#${item.analysis_id} elemzés törölve.`);
    } finally {
      setDeletingAnalysisId(null);
    }
  }

  return (
    <section className="validation-panel" aria-label="Fotóelemzés validációs riport">
      <div className="validation-header">
        <div>
          <span className="knowledge-status">Validáció</span>
          <h2>Fotóelemzés riport</h2>
        </div>
        <BarChart3 aria-hidden="true" size={22} strokeWidth={2} />
      </div>

      <div className="validation-controls">
        <button
          className="review-action-button review-action-primary"
          disabled={isLoading}
          onClick={() => void refreshReport()}
          type="button"
        >
          <RefreshCw
            aria-hidden="true"
            className={isLoading ? "is-spinning" : undefined}
            size={17}
            strokeWidth={2}
          />
          {isLoading ? "Frissítés..." : "Frissítés"}
        </button>
        {message ? (
          <p
            aria-live="polite"
            className={isReportErrorMessage(message) ? "review-message error" : "review-message"}
          >
            {message}
          </p>
        ) : null}
      </div>

      {report ? (
        <>
          <div className="validation-metrics">
            {metrics.map(([label, value]) => (
              <div className="validation-metric" key={label}>
                <span>{label}</span>
                <strong>{value}</strong>
              </div>
            ))}
          </div>

          <div className="analysis-readiness validation-summary">
            <CheckCircle2 aria-hidden="true" size={18} strokeWidth={2} />
            <div>
              <strong>
                Átlagos bizonyosság:{" "}
                {report.summary.average_confidence === null ||
                report.summary.average_confidence === undefined
                  ? "nincs adat"
                  : `${Math.round(report.summary.average_confidence * 100)}%`}
              </strong>
              <span>
                Blokkolt: {report.summary.blocked_count} | warningos:{" "}
                {report.summary.warning_analysis_count} | óvatos fallback:{" "}
                {report.summary.high_confidence_unreviewed_count}
              </span>
            </div>
          </div>

          <div className="validation-list">
            {report.items.length > 0 ? (
              report.items.map((item) => (
                <article className="validation-row" key={item.analysis_id}>
                  <div className="validation-row-main">
                    <div>
                      <span className="knowledge-status">
                        {reviewStatusLabels[item.review_status]}
                      </span>
                      {item.needs_new_photo ? (
                        <span className="knowledge-status status-rejected">
                          Új fotó kell
                        </span>
                      ) : null}
                      {item.ai_human_mismatch ? (
                        <span className="knowledge-status status-needs_revision">
                          AI/ember eltérés
                        </span>
                      ) : null}
                    </div>
                    <strong>
                      #{item.analysis_id} - {item.client_name}
                    </strong>
                    <span>
                      {formatConfidence(item.confidence)} |{" "}
                      {decisionBasisLabels[item.decision_basis] ?? item.decision_basis}
                    </span>
                  </div>

                  <dl className="validation-row-facts">
                    <div>
                      <dt>AI</dt>
                      <dd>{item.ai_suggested_eye_shape ?? "nincs adat"}</dd>
                    </div>
                    <div>
                      <dt>Emberi</dt>
                      <dd>{item.human_corrected_eye_shape ?? "nincs javítás"}</dd>
                    </div>
                    <div>
                      <dt>Döntési</dt>
                      <dd>{item.effective_eye_shape ?? "nem használható"}</dd>
                    </div>
                    <div>
                      <dt>Jelzés</dt>
                      <dd>
                        {item.warning_count} warning, {item.retake_reason_count} újrafotó ok
                      </dd>
                    </div>
                  </dl>

                  {item.reviewer_notes ? (
                    <p className="validation-note">{item.reviewer_notes}</p>
                  ) : null}
                  {item.block_reason ? (
                    <p className="validation-note">{item.block_reason}</p>
                  ) : null}
                  <div className="review-actions validation-row-actions">
                    <button
                      className="review-action-button"
                      onClick={() => openAnalysis(item)}
                      type="button"
                    >
                      <Eye aria-hidden="true" size={17} strokeWidth={2} />
                      Megnyitás
                    </button>
                    <button
                      className="review-action-button review-action-danger"
                      disabled={deletingAnalysisId === item.analysis_id}
                      onClick={() => void deleteAnalysis(item)}
                      type="button"
                    >
                      <Trash2 aria-hidden="true" size={17} strokeWidth={2} />
                      {deletingAnalysisId === item.analysis_id ? "Törlés..." : "Törlés"}
                    </button>
                  </div>
                </article>
              ))
            ) : (
              <div className="source-preview-empty validation-empty">
                <AlertTriangle aria-hidden="true" size={26} strokeWidth={2} />
                <p>Még nincs validálható fotóelemzés.</p>
              </div>
            )}
          </div>
        </>
      ) : null}

    </section>
  );
}

function formatConfidence(confidence?: number | null): string {
  if (confidence === null || confidence === undefined) {
    return "nincs bizonyosság";
  }
  return `${Math.round(confidence * 100)}%`;
}

function isReportErrorMessage(message: string): boolean {
  const normalized = message.toLocaleLowerCase("hu-HU");
  return (
    normalized.includes("hiba") ||
    normalized.includes("nem sikerült") ||
    normalized.includes("nem válaszol")
  );
}
