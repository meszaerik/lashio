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
  review_status: ReviewStatus;
  reviewer_notes?: string | null;
  side_profile_photo_id?: number | null;
  features: EyePhotoFeatureSet;
  warnings: string[];
};

export type ReviewResponse = {
  analysis_id: number;
  ai_suggested_eye_shape?: string | null;
  human_corrected_eye_shape?: string | null;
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
  pending_review: "Ellenorzesre var",
  approved: "Jovahagyva",
  corrected: "Javitva",
  rejected: "Elutasitva",
};

export const recommendationStatusLabels: Record<
  StylingRecommendationStatus,
  string
> = {
  ready: "Ajanlas kesz",
  caution: "Ovatos ajanlas",
  fallback: "Ovatos fallback",
  blocked: "Blokkolva",
};

export const templateRecommendationStatusLabels: Record<
  LashmapTemplateRecommendationStatus,
  string
> = {
  ready: "Sablonajanlas kesz",
  caution: "Ovatos sablonajanlas",
  fallback: "Ovatos fallback",
  blocked: "Blokkolva",
};

export const maxEyePhotoUploadBytes = 12 * 1024 * 1024;
