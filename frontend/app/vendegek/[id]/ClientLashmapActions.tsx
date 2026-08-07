"use client";

import { Loader2, Plus, Sparkles } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { readApiError } from "@/lib/api-errors";
import { buildClientApiUrl } from "@/lib/client-api";
import type { Lashmap, LashmapZone, StylingType } from "@/lib/lashmaps";

type ReviewStatus = "pending_review" | "approved" | "corrected" | "rejected";
type RecommendationStatus = "ready" | "caution" | "fallback" | "blocked";

type ClientLashmapAnalysis = {
  analysis_id: number;
  can_start_styling: boolean;
  created_at: string;
  effective_eye_shape?: string | null;
  review_status: ReviewStatus;
};

type RecommendationZone = {
  zone_index: number;
  name: string;
  start_percent: number;
  end_percent: number;
  length_mm: number;
  curl: string;
  notes?: string | null;
  subzones?: Array<{
    subzone_index: number;
    length_mm: number;
    curl: string;
  }>;
};

type RecommendationOption = {
  template_id: number;
  template_name: string;
  styling_type: StylingType;
  rationale: string;
  warnings: string[];
  zones: RecommendationZone[];
  is_asymmetric: boolean;
  left_zones: RecommendationZone[] | null;
};

type RecommendationResponse = {
  analysis_id: number;
  workspace_id: number;
  client_id: number;
  status: RecommendationStatus;
  fallback_reason?: string | null;
  recommendations: RecommendationOption[];
};

type ClientLashmapActionsProps = {
  analyses: ClientLashmapAnalysis[];
  clientId: number;
  workspaceId: number;
};

const DEFAULT_MANUAL_ZONES: LashmapZone[] = [
  {
    zone_index: 1,
    name: "1. zóna",
    start_percent: 0,
    end_percent: 25,
    length_mm: 8,
    curl: "C",
    notes: null,
    subzones: [],
  },
  {
    zone_index: 2,
    name: "2. zóna",
    start_percent: 25,
    end_percent: 50,
    length_mm: 9,
    curl: "C",
    notes: null,
    subzones: [],
  },
  {
    zone_index: 3,
    name: "3. zóna",
    start_percent: 50,
    end_percent: 75,
    length_mm: 10,
    curl: "C",
    notes: null,
    subzones: [],
  },
  {
    zone_index: 4,
    name: "4. zóna",
    start_percent: 75,
    end_percent: 100,
    length_mm: 9,
    curl: "C",
    notes: null,
    subzones: [],
  },
];

const READY_RECOMMENDATION_STATUSES = new Set<RecommendationStatus>([
  "ready",
  "caution",
]);

export function ClientLashmapActions({
  analyses,
  clientId,
  workspaceId,
}: ClientLashmapActionsProps) {
  const router = useRouter();
  const sortedAnalyses = useMemo(
    () =>
      [...analyses].sort((first, second) => {
        if (first.can_start_styling !== second.can_start_styling) {
          return first.can_start_styling ? -1 : 1;
        }
        return second.analysis_id - first.analysis_id;
      }),
    [analyses],
  );
  const initialAnalysisId = sortedAnalyses[0]?.analysis_id
    ? String(sortedAnalyses[0].analysis_id)
    : "";
  const [selectedAnalysisId, setSelectedAnalysisId] = useState(initialAnalysisId);
  const [isCreatingManual, setIsCreatingManual] = useState(false);
  const [isGeneratingFromAnalysis, setIsGeneratingFromAnalysis] = useState(false);
  const [message, setMessage] = useState("");
  const [isError, setIsError] = useState(false);

  useEffect(() => {
    setSelectedAnalysisId((current) =>
      sortedAnalyses.some((analysis) => String(analysis.analysis_id) === current)
        ? current
        : initialAnalysisId,
    );
  }, [initialAnalysisId, sortedAnalyses]);

  const selectedAnalysis = sortedAnalyses.find(
    (analysis) => String(analysis.analysis_id) === selectedAnalysisId,
  );

  async function createManualLashmap() {
    setIsCreatingManual(true);
    setIsError(false);
    setMessage("Kézi lashmap indítása...");

    try {
      const response = await fetch("/api/lashmaps", {
        body: JSON.stringify({
          workspace_id: workspaceId,
          client_id: clientId,
          name: `Új kézi lashmap - ${formatDateForName(new Date())}`,
          styling_type: "doll",
          source: "manual",
          version: 1,
          notes: "Nulláról indított, kézzel szerkeszthető lashmap.",
          zones: cloneDefaultManualZones(),
          is_asymmetric: false,
          left_zones: null,
        }),
        headers: {
          "content-type": "application/json",
        },
        method: "POST",
      });

      if (!response.ok) {
        setIsError(true);
        setMessage(await readApiError(response));
        return;
      }

      const created = (await response.json()) as Lashmap;
      if (!Number.isInteger(created.id) || created.id < 1) {
        setIsError(true);
        setMessage("A lashmap létrehozása sikertelen: hiányzó azonosító.");
        return;
      }

      setMessage("Kézi lashmap megnyitása...");
      router.push(`/lashmaps/${created.id}`);
    } catch {
      setIsError(true);
      setMessage("A backend jelenleg nem válaszol.");
    } finally {
      setIsCreatingManual(false);
    }
  }

  async function generateFromAnalysis() {
    if (!selectedAnalysis) {
      router.push(`/elemzes?client_id=${clientId}`);
      return;
    }

    setIsGeneratingFromAnalysis(true);
    setIsError(false);
    setMessage(`#${selectedAnalysis.analysis_id} elemzésből lashmap készül...`);

    try {
      const recommendationResponse = await fetch(
        buildClientApiUrl(
          `/ai/eye-photos/analyses/${selectedAnalysis.analysis_id}/lashmap-template-recommendations`,
        ),
        {
          body: JSON.stringify({
            workspace_id: workspaceId,
            limit: 5,
          }),
          headers: {
            "content-type": "application/json",
          },
          method: "POST",
        },
      );

      if (!recommendationResponse.ok) {
        setIsError(true);
        setMessage(await readApiError(recommendationResponse));
        return;
      }

      const recommendation =
        (await recommendationResponse.json()) as RecommendationResponse;
      const option = recommendation.recommendations[0];
      if (
        !READY_RECOMMENDATION_STATUSES.has(recommendation.status) ||
        !option ||
        option.zones.length === 0
      ) {
        setIsError(true);
        setMessage(
          recommendation.fallback_reason ??
            "Ehhez az elemzéshez nincs menthető lashmap sablonajánlat.",
        );
        return;
      }

      const createResponse = await fetch("/api/lashmaps", {
        body: JSON.stringify({
          workspace_id: recommendation.workspace_id,
          client_id: recommendation.client_id,
          name: `${option.template_name} - elemzés #${recommendation.analysis_id}`,
          styling_type: option.styling_type,
          source: "template",
          version: 1,
          notes: [option.rationale, ...option.warnings].join(" "),
          zones: option.zones.map(normalizeRecommendationZoneForSave),
          is_asymmetric: option.is_asymmetric,
          left_zones: option.left_zones?.map(normalizeRecommendationZoneForSave) ?? null,
          source_template_id: option.template_id,
          source_analysis_id: recommendation.analysis_id,
        }),
        headers: {
          "content-type": "application/json",
        },
        method: "POST",
      });

      if (!createResponse.ok) {
        setIsError(true);
        setMessage(await readApiError(createResponse));
        return;
      }

      const created = (await createResponse.json()) as Lashmap;
      if (!Number.isInteger(created.id) || created.id < 1) {
        setIsError(true);
        setMessage("A lashmap mentése sikertelen: hiányzó azonosító.");
        return;
      }

      setMessage("Lashmap mentve, szerkesztő megnyitása...");
      router.push(`/lashmaps/${created.id}`);
    } catch {
      setIsError(true);
      setMessage("A backend jelenleg nem válaszol.");
    } finally {
      setIsGeneratingFromAnalysis(false);
    }
  }

  return (
    <div className="client-lashmap-actions" aria-label="Lashmap indítása">
      {sortedAnalyses.length > 0 ? (
        <label className="review-field client-lashmap-analysis-picker">
          <span>Elemzés alapja</span>
          <select
            className="analysis-select"
            onChange={(event) => setSelectedAnalysisId(event.target.value)}
            value={selectedAnalysisId}
          >
            {sortedAnalyses.map((analysis) => (
              <option key={analysis.analysis_id} value={analysis.analysis_id}>
                {formatAnalysisOption(analysis)}
              </option>
            ))}
          </select>
        </label>
      ) : null}

      <div className="review-actions client-lashmap-action-buttons">
        <button
          className="review-action-button review-action-primary"
          disabled={isGeneratingFromAnalysis || isCreatingManual}
          onClick={() => void generateFromAnalysis()}
          type="button"
        >
          {isGeneratingFromAnalysis ? (
            <Loader2
              aria-hidden="true"
              className="is-spinning"
              size={16}
              strokeWidth={2}
            />
          ) : (
            <Sparkles aria-hidden="true" size={16} strokeWidth={2} />
          )}
          {sortedAnalyses.length > 0 ? "Elemzésből generálás" : "Új elemzés"}
        </button>
        <button
          className="review-action-button"
          disabled={isGeneratingFromAnalysis || isCreatingManual}
          onClick={() => void createManualLashmap()}
          type="button"
        >
          {isCreatingManual ? (
            <Loader2
              aria-hidden="true"
              className="is-spinning"
              size={16}
              strokeWidth={2}
            />
          ) : (
            <Plus aria-hidden="true" size={16} strokeWidth={2} />
          )}
          Lashmap készítő
        </button>
      </div>

      {message ? (
        <p className={`review-message${isError ? " error" : ""}`} aria-live="polite">
          {message}
        </p>
      ) : null}
    </div>
  );
}

function cloneDefaultManualZones(): LashmapZone[] {
  return DEFAULT_MANUAL_ZONES.map((zone) => ({
    ...zone,
    subzones: zone.subzones.map((subzone) => ({ ...subzone })),
  }));
}

function normalizeRecommendationZoneForSave(zone: RecommendationZone): LashmapZone {
  return {
    zone_index: zone.zone_index,
    name: zone.name,
    start_percent: zone.start_percent,
    end_percent: zone.end_percent,
    length_mm: zone.length_mm,
    curl: zone.curl,
    notes: zone.notes ?? null,
    subzones: zone.subzones ?? [],
  };
}

function formatAnalysisOption(analysis: ClientLashmapAnalysis): string {
  const status = analysis.can_start_styling ? "használható" : "review kell";
  const eyeShape = analysis.effective_eye_shape ?? "nincs szemforma";
  return `#${analysis.analysis_id} - ${formatAnalysisDate(analysis.created_at)} - ${eyeShape} - ${status}`;
}

function formatAnalysisDate(value: string): string {
  const [date, time] = value.replace("T", " ").split(" ");
  return time ? `${date} ${time.slice(0, 5)}` : value;
}

function formatDateForName(value: Date): string {
  return value.toLocaleDateString("hu-HU", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
}
