export type EyeShapeGuideStatus = "draft" | "approved" | "needs_revision";
export type EyeShapeGuideCategory =
  | "eye_shape"
  | "eye_distance"
  | "eyelid"
  | "eye_depth"
  | "symmetry"
  | "brow_height";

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
  { value: "draft", label: "Vázlat" },
  { value: "needs_revision", label: "Javítandó" },
  { value: "approved", label: "Jóváhagyva" },
];

export const guideStatusLabelByValue: Record<EyeShapeGuideStatus, string> = {
  draft: "Vázlat",
  needs_revision: "Javítandó",
  approved: "Jóváhagyva",
};

export const guideCategoryOptions: Array<{
  value: EyeShapeGuideCategory;
  label: string;
}> = [
  { value: "eye_shape", label: "Szemforma" },
  { value: "eye_distance", label: "Szemtávolság" },
  { value: "eyelid", label: "Szemhéj" },
  { value: "eye_depth", label: "Szemmélység" },
  { value: "symmetry", label: "Szimmetria" },
  { value: "brow_height", label: "Szemöldök magasság" },
];

export const guideCategoryLabelByValue: Record<EyeShapeGuideCategory, string> = {
  eye_shape: "Szemforma",
  eye_distance: "Szemtávolság",
  eyelid: "Szemhéj",
  eye_depth: "Szemmélység",
  symmetry: "Szimmetria",
  brow_height: "Szemöldök magasság",
};

const eyeDistanceGuideTypes = new Set(["close_set", "normal", "wide_set"]);
const eyelidGuideTypes = new Set(["hooded", "sagging_lid", "normal_eyelid"]);
const eyeDepthGuideTypes = new Set(["deep_set", "protruding", "normal_depth"]);
const symmetryGuideTypes = new Set(["symmetric", "asymmetric"]);
const browHeightGuideTypes = new Set(["low_brow", "normal_brow", "high_brow"]);

export function guideCategoryForEyeShapeType(
  eyeShapeType: string,
): EyeShapeGuideCategory {
  if (eyeDistanceGuideTypes.has(eyeShapeType)) {
    return "eye_distance";
  }
  if (eyelidGuideTypes.has(eyeShapeType)) {
    return "eyelid";
  }
  if (eyeDepthGuideTypes.has(eyeShapeType)) {
    return "eye_depth";
  }
  if (symmetryGuideTypes.has(eyeShapeType)) {
    return "symmetry";
  }
  if (browHeightGuideTypes.has(eyeShapeType)) {
    return "brow_height";
  }
  return "eye_shape";
}

export function guideCategoryLabelForEyeShapeType(eyeShapeType: string): string {
  return guideCategoryLabelByValue[guideCategoryForEyeShapeType(eyeShapeType)];
}

export function guideTypeLabelForCategory(category: EyeShapeGuideCategory): string {
  if (category === "eye_distance") {
    return "Szemtávolság típusa";
  }
  if (category === "eyelid") {
    return "Szemhéj típusa";
  }
  if (category === "eye_depth") {
    return "Szemmélység típusa";
  }
  if (category === "symmetry") {
    return "Szimmetria típusa";
  }
  if (category === "brow_height") {
    return "Szemöldök magasság típusa";
  }
  return "Szemforma típusa";
}

export const knowledgeTypeLabelByValue: Record<KnowledgeType, string> = {
  styling_rule: "Styling szabaly",
  eye_shape_rule: "Szemforma szabaly",
  lashmap_pattern: "Lashmap minta",
  curl_recommendation: "Ív ajánlás",
  warning: "Figyelmeztetés",
};

export const stylingOptions = [
  {
    value: "Doll",
    label: "Doll / Baba",
    aliases: ["Doll", "Baba", "Natural", "Natur", "Natúr"],
  },
  { value: "Cat Eye", label: "Cat Eye / Cica", aliases: ["Cat Eye", "Cica"] },
  {
    value: "Squirrel",
    label: "Squirrel / Mokus",
    aliases: ["Squirrel", "Mokus", "Mókus"],
  },
  { value: "Wet", label: "Wet", aliases: ["Wet"] },
  { value: "Lami", label: "Lami", aliases: ["Lami"] },
  { value: "Anime", label: "Anime", aliases: ["Anime"] },
  { value: "Fox", label: "Fox", aliases: ["Fox"] },
  { value: "Eyeliner", label: "Eyeliner", aliases: ["Eyeliner"] },
  {
    value: "Sugaras / spiky",
    label: "Sugaras / spiky",
    aliases: ["Sugaras", "Spiky"],
  },
] as const;

export const curlOptions = ["J", "B", "C", "CC", "D", "M", "L", "L+"] as const;

export function multilineToList(value: string): string[] {
  return value
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

export function listToMultiline(value: string[]): string {
  return value.join("\n");
}

export function normalizeStylingList(value: string[]): string[] {
  const selected = new Set<string>();
  const unmapped: string[] = [];

  for (const rawValue of value) {
    const trimmedValue = rawValue.trim();
    const normalizedValue = normalizeForMatching(trimmedValue);
    let matched = false;

    for (const option of stylingOptions) {
      if (
        matchesAnyAlias(normalizedValue, [
          option.value,
          option.label,
          ...option.aliases,
        ])
      ) {
        selected.add(option.value);
        matched = true;
      }
    }

    if (trimmedValue && !matched && !unmapped.includes(trimmedValue)) {
      unmapped.push(trimmedValue);
    }
  }

  return [
    ...stylingOptions
      .map((option) => option.value)
      .filter((option) => selected.has(option)),
    ...unmapped,
  ];
}

export function normalizeCurlList(value: string[]): string[] {
  const selected = new Set<string>();

  for (const rawValue of value) {
    const normalizedValue = normalizeForMatching(rawValue);

    for (const option of curlOptions) {
      if (matchesAnyAlias(normalizedValue, [option])) {
        selected.add(option);
      }
    }
  }

  return curlOptions.filter((option) => selected.has(option));
}

function normalizeForMatching(value: string): string {
  return value
    .trim()
    .toUpperCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");
}

function matchesAnyAlias(normalizedValue: string, aliases: readonly string[]): boolean {
  return aliases.some((alias) => {
    const normalizedAlias = normalizeForMatching(alias);
    const escapedAlias = normalizedAlias.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const aliasPattern = new RegExp(
      `(^|[^A-Z0-9+])${escapedAlias}([^A-Z0-9+]|$)`,
    );

    return aliasPattern.test(normalizedValue);
  });
}

export { API_BASE_URL, buildApiUrl } from "./api";
