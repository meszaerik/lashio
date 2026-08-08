export type ReviewStatus = "pending_review" | "approved" | "corrected" | "rejected";
export type StylingRecommendationStatus = "ready" | "caution" | "fallback" | "blocked";
export type LashmapTemplateRecommendationStatus =
  | "ready"
  | "caution"
  | "fallback"
  | "blocked";
export type StylingType =
  | "doll"
  | "cat_eye"
  | "squirrel"
  | "wet"
  | "lami"
  | "anime"
  | "fox"
  | "eyeliner";

export type EyePhotoFeatureSet = {
  ai_suggested_eye_shape: string;
  primary_eye_shape?: string | null;
  eye_shape_category?: string | null;
  almond_variant?: string | null;
  secondary_traits?: string[];
  eye_distance_category?: string | null;
  eyelid_category?: string | null;
  eye_depth_category?: string | null;
  symmetry_category?: string | null;
  asymmetry_score?: number | null;
  brow_height_category?: string | null;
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

export type StylingReadiness = {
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

export type HumanCorrectedFeatures = {
  eye_shape_category?: string | null;
  eye_distance_category?: string | null;
  eyelid_category?: string | null;
  eye_depth_category?: string | null;
  symmetry_category?: string | null;
  brow_height_category?: string | null;
};

export type HumanCorrectedFeatureKey = keyof HumanCorrectedFeatures;

export type AnalysisResponse = {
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
  human_corrected_features?: HumanCorrectedFeatures | null;
  review_status: ReviewStatus;
  reviewer_notes?: string | null;
  side_profile_photo_id?: number | null;
  features: EyePhotoFeatureSet;
  warnings: string[];
  styling_recommendation?: StylingRecommendationResponse | null;
};

export type ReviewResponse = {
  analysis_id: number;
  ai_suggested_eye_shape?: string | null;
  human_corrected_eye_shape?: string | null;
  human_corrected_features?: HumanCorrectedFeatures | null;
  review_status: ReviewStatus;
  reviewer_notes?: string | null;
  styling_readiness: StylingReadiness;
};

export type EyeShapeGuideSourcePage = {
  source_document_id: number;
  source_document_name: string;
  source_page: number;
};

export type EyeShapeGuideLinkedKnowledgeItem = {
  id: number;
  item_type: string;
  title: string;
  body: string;
  source_quote?: string | null;
  source_document_name?: string | null;
  source_page: number;
};

export type StylingRecommendationOption = {
  rank: number;
  styling: string;
  rationale: string;
  guest_explanation: string;
  recommended_curls: string[];
  conditional_curls?: string[];
  avoid_curls?: string[];
  length_logic?: string | null;
  mapping_direction?: string | null;
  preferred_effect?: string | null;
  warnings: string[];
};

export type StylingRecommendationResponse = {
  analysis_id: number;
  workspace_id: number;
  client_id: number;
  status: StylingRecommendationStatus;
  decision_basis: string;
  eye_shape_input?: string | null;
  effective_eye_shape?: string | null;
  guide_id?: number | null;
  guide_slug?: string | null;
  guide_name_hu?: string | null;
  styling_goal?: string | null;
  recommended_stylings: string[];
  avoid_stylings: string[];
  recommended_curls: string[];
  conditional_curls?: string[];
  avoid_curls: string[];
  length_logic?: string | null;
  mapping_direction?: string | null;
  preferred_effect?: string | null;
  warnings: string[];
  source_pages: EyeShapeGuideSourcePage[];
  linked_knowledge_items: EyeShapeGuideLinkedKnowledgeItem[];
  recommendations: StylingRecommendationOption[];
  requires_caution: boolean;
  fallback_reason?: string | null;
};

export type LashmapTemplateRecommendationZone = {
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

export type LashmapTemplateRecommendationOption = {
  rank: number;
  score: number;
  template_id: number;
  template_name: string;
  styling_type: StylingType;
  eye_shape_type: string;
  eye_distance_type: string;
  rationale: string;
  guest_explanation: string;
  warnings: string[];
  zones: LashmapTemplateRecommendationZone[];
  is_asymmetric: boolean;
  left_zones: LashmapTemplateRecommendationZone[] | null;
  recommendation_tags: string[];
  caution_tags: string[];
  avoid_tags: string[];
};

export type LashmapTemplateRecommendationResponse = {
  analysis_id: number;
  workspace_id: number;
  client_id: number;
  status: LashmapTemplateRecommendationStatus;
  decision_basis: string;
  effective_eye_shape?: string | null;
  guide_id?: number | null;
  guide_slug?: string | null;
  guide_name_hu?: string | null;
  selected_styling?: string | null;
  warnings: string[];
  source_pages: EyeShapeGuideSourcePage[];
  linked_knowledge_items: EyeShapeGuideLinkedKnowledgeItem[];
  recommendations: LashmapTemplateRecommendationOption[];
  requires_caution: boolean;
  fallback_reason?: string | null;
};

export type CreatedLashmapResponse = {
  id: number;
};

export type ClientOption = {
  id: number;
  workspace_id: number;
  name: string;
  email: string | null;
  phone: string | null;
  notes: string | null;
  external_source: string | null;
  external_client_id: string | null;
  external_salon_id: string | null;
  integration_status: "unlinked" | "linked" | "imported" | "conflict";
  last_synced_at: string | null;
};

export type AnalysisSelectedEventDetail = {
  analysisId: number;
  workspaceId: number;
};

export type AnalysisDeletedEventDetail = {
  analysisId: number;
  workspaceId: number;
};

export const reviewStatusLabels: Record<ReviewStatus, string> = {
  pending_review: "Ellenőrzésre vár",
  approved: "Jóváhagyva",
  corrected: "Javítva",
  rejected: "Elutasítva",
};

export const recommendationStatusLabels: Record<
  StylingRecommendationStatus,
  string
> = {
  ready: "Ajánlás kész",
  caution: "Óvatos ajánlás",
  fallback: "Óvatos fallback",
  blocked: "Blokkolva",
};

export const templateRecommendationStatusLabels: Record<
  LashmapTemplateRecommendationStatus,
  string
> = {
  ready: "Sablonajánlás kész",
  caution: "Óvatos sablonajánlás",
  fallback: "Óvatos fallback",
  blocked: "Blokkolva",
};

export const maxEyePhotoUploadBytes = 12 * 1024 * 1024;

export const humanCorrectedCategoryFields: {
  key: HumanCorrectedFeatureKey;
  label: string;
  options: string[];
}[] = [
  {
    key: "eye_shape_category",
    label: "Szemforma kategória",
    options: [
      "mandula szem",
      "kicsi/keskeny szem",
      "kerek szem",
      "szomorú/lefelé ívelő szem",
      "felfelé ívelő szem",
      "aszimmetrikus szem",
      "alacsony szemöldök",
    ],
  },
  {
    key: "eye_distance_category",
    label: "Szemköz kategória",
    options: ["közel ülő szem", "normál szemköz", "távol ülő szem"],
  },
  {
    key: "eyelid_category",
    label: "Szemhéj kategória",
    options: ["normál/látszó szemhéj", "rejtett szemhéjú", "megereszkedett szemhéj"],
  },
  {
    key: "eye_depth_category",
    label: "Szemmélység kategória",
    options: ["mélyen ülő szem", "normál mélységű szem", "kidülledő szem"],
  },
  {
    key: "symmetry_category",
    label: "Szimmetria",
    options: ["szimmetrikus", "aszimmetrikus"],
  },
  {
    key: "brow_height_category",
    label: "Szemöldök magasság",
    options: ["alacsony szemöldök", "normál szemöldök", "magas szemöldök"],
  },
];
