export type EyeShapeGuideStatus = "draft" | "approved" | "needs_revision";

export type KnowledgeType =
  | "styling_rule"
  | "eye_shape_rule"
  | "lashmap_pattern"
  | "curl_recommendation"
  | "warning";

export type EyeShapeGuideSourcePage = {
  source_document_id: number;
  source_document_name: string;
  source_page: number;
};

export type EyeShapeGuideLinkedKnowledgeItem = {
  id: number;
  item_type: KnowledgeType;
  title: string;
  body: string;
  source_quote: string | null;
  source_document_name: string | null;
  source_page: number;
};

export type EyeShapeGuideSummary = {
  id: number;
  eye_shape_type: string;
  slug: string;
  name_hu: string;
  status: EyeShapeGuideStatus;
  styling_goal: string | null;
  linked_knowledge_item_count: number;
  source_pages: EyeShapeGuideSourcePage[];
};

export type EyeShapeGuide = {
  id: number;
  eye_shape_type: string;
  slug: string;
  name_hu: string;
  recognition_notes: string | null;
  styling_goal: string | null;
  recommended_stylings: string[];
  avoid_stylings: string[];
  recommended_curls: string[];
  avoid_curls: string[];
  length_logic: string | null;
  mapping_direction: string | null;
  preferred_effect: string | null;
  warnings: string[];
  status: EyeShapeGuideStatus;
  review_notes: string | null;
  linked_knowledge_items: EyeShapeGuideLinkedKnowledgeItem[];
  source_pages: EyeShapeGuideSourcePage[];
};

export type ApprovedKnowledgeItem = {
  id: number;
  source_document_id: number;
  source_page: number;
  item_type: KnowledgeType;
  status: "approved";
  title: string;
  body: string;
  source_quote: string | null;
  review_notes: string | null;
  source_document_name: string | null;
};

export const guideStatusOptions: Array<{
  value: EyeShapeGuideStatus;
  label: string;
}> = [
  { value: "draft", label: "Vazlat" },
  { value: "needs_revision", label: "Javitando" },
  { value: "approved", label: "Jovahagyva" },
];

export const guideStatusLabelByValue: Record<EyeShapeGuideStatus, string> = {
  draft: "Vazlat",
  needs_revision: "Javitando",
  approved: "Jovahagyva",
};

export const knowledgeTypeLabelByValue: Record<KnowledgeType, string> = {
  styling_rule: "Styling szabaly",
  eye_shape_rule: "Szemforma szabaly",
  lashmap_pattern: "Lashmap minta",
  curl_recommendation: "Iv ajanlas",
  warning: "Figyelmeztetes",
};

export const curlOptions = ["J", "B", "C", "CC", "D", "V", "M", "L", "L+"] as const;

export function multilineToList(value: string): string[] {
  return value
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

export function listToMultiline(value: string[]): string {
  return value.join("\n");
}

export function normalizeCurlList(value: string[]): string[] {
  const selected = new Set<string>();

  for (const rawValue of value) {
    const normalizedValue = rawValue.trim().toUpperCase();

    for (const option of curlOptions) {
      const escapedOption = option.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      const optionPattern = new RegExp(
        `(^|[^A-Z0-9+])${escapedOption}([^A-Z0-9+]|$)`,
      );

      if (optionPattern.test(normalizedValue)) {
        selected.add(option);
      }
    }
  }

  return curlOptions.filter((option) => selected.has(option));
}

export { API_BASE_URL, buildApiUrl } from "./api";
