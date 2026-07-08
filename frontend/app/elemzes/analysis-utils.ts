import type {
  AnalysisDeletedEventDetail,
  AnalysisSelectedEventDetail,
  EyeShapeGuideSourcePage,
  LashmapTemplateRecommendationZone,
  StylingRecommendationStatus,
} from "./analysis-models";

export function notifyValidationReportChanged() {
  window.dispatchEvent(new Event("eye-photo-validation-changed"));
}

export function isAnalysisSelectedEvent(
  event: Event,
): event is CustomEvent<AnalysisSelectedEventDetail> {
  if (!("detail" in event)) {
    return false;
  }
  const detail = (event as CustomEvent<Partial<AnalysisSelectedEventDetail>>).detail;
  return (
    typeof detail?.analysisId === "number" &&
    typeof detail.workspaceId === "number"
  );
}

export function isAnalysisDeletedEvent(
  event: Event,
): event is CustomEvent<AnalysisDeletedEventDetail> {
  if (!("detail" in event)) {
    return false;
  }
  const detail = (event as CustomEvent<Partial<AnalysisDeletedEventDetail>>).detail;
  return (
    typeof detail?.analysisId === "number" &&
    typeof detail.workspaceId === "number"
  );
}

export function normalizeTemplateZoneForSave(
  zone: LashmapTemplateRecommendationZone,
) {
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

export function recommendationStatusClass(
  status: StylingRecommendationStatus,
): string {
  if (status === "ready") {
    return "status-approved";
  }
  if (status === "blocked") {
    return "status-rejected";
  }
  return "status-needs_revision";
}

export function sourcePageSummary(
  sourcePages: EyeShapeGuideSourcePage[],
): string {
  if (sourcePages.length === 0) {
    return "";
  }
  const firstPages = sourcePages
    .slice(0, 3)
    .map((source) => `${source.source_document_name} ${source.source_page}. oldal`);
  const suffix = sourcePages.length > 3 ? ` +${sourcePages.length - 3}` : "";
  return `${firstPages.join(", ")}${suffix}`;
}
