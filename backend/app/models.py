from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class UserRole(StrEnum):
    OWNER = "owner"
    PROFESSIONAL = "professional"
    ADMIN = "admin"


class WorkspaceType(StrEnum):
    INDIVIDUAL = "individual"
    STUDIO = "studio"


class PhotoType(StrEnum):
    FULL_FACE = "full_face"
    EYE_CLOSEUP = "eye_closeup"
    SIDE_PROFILE = "side_profile"
    BEFORE = "before"
    AFTER = "after"


class AnalysisStatus(StrEnum):
    DRAFT = "draft"
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class LashmapSource(StrEnum):
    AI = "ai"
    TEMPLATE = "template"
    MANUAL = "manual"


class StylingType(StrEnum):
    DOLL = "doll"
    CAT_EYE = "cat_eye"
    SQUIRREL = "squirrel"
    WET = "wet"
    LAMI = "lami"
    ANIME = "anime"
    FOX = "fox"
    EYELINER = "eyeliner"


class EyeShapeType(StrEnum):
    ALMOND = "almond"
    FLAT_ALMOND = "flat_almond"
    NORMAL_ALMOND = "normal_almond"
    ROUND_ALMOND = "round_almond"
    ROUND = "round"
    HOODED = "hooded"
    DEEP_SET = "deep_set"
    DOWNTURNED = "downturned"
    WIDE_SET = "wide_set"
    CLOSE_SET = "close_set"
    PROTRUDING = "protruding"
    SAGGING_LID = "sagging_lid"
    SMALL_NARROW = "small_narrow"
    ASYMMETRIC = "asymmetric"
    LOW_BROW = "low_brow"


class EyeDistanceType(StrEnum):
    CLOSE_SET = "close_set"
    NORMAL = "normal"
    WIDE_SET = "wide_set"


class KnowledgeItemStatus(StrEnum):
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    NEEDS_REVISION = "needs_revision"
    REJECTED = "rejected"


class EyePhotoReviewStatus(StrEnum):
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    CORRECTED = "corrected"
    REJECTED = "rejected"


class EyePhotoAnalysisMode(StrEnum):
    MANUAL = "manual"
    AI = "ai"
    AI_CORRECTED = "ai_corrected"


class ClientIntegrationStatus(StrEnum):
    UNLINKED = "unlinked"
    LINKED = "linked"
    IMPORTED = "imported"
    CONFLICT = "conflict"


class EyeShapeGuideStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    NEEDS_REVISION = "needs_revision"


class StylingRecommendationStatus(StrEnum):
    READY = "ready"
    CAUTION = "caution"
    FALLBACK = "fallback"
    BLOCKED = "blocked"


class LashmapTemplateRecommendationStatus(StrEnum):
    READY = "ready"
    CAUTION = "caution"
    FALLBACK = "fallback"
    BLOCKED = "blocked"


class LashmapDraftStatus(StrEnum):
    READY = "ready"
    CAUTION = "caution"
    FALLBACK = "fallback"
    BLOCKED = "blocked"



class KnowledgeItemType(StrEnum):
    STYLING_RULE = "styling_rule"
    EYE_SHAPE_RULE = "eye_shape_rule"
    LASHMAP_PATTERN = "lashmap_pattern"
    CURL_RECOMMENDATION = "curl_recommendation"
    WARNING = "warning"


class KnowledgeReviewIssueSeverity(StrEnum):
    ACTION = "action"
    WARNING = "warning"
    INFO = "info"


class KnowledgeReviewIssueType(StrEnum):
    MISSING_REQUIRED_TYPE = "missing_required_type"
    MISSING_SOURCE_QUOTE = "missing_source_quote"
    WEAK_SOURCE_QUOTE = "weak_source_quote"
    APPROVED_TOO_SHORT = "approved_too_short"
    DUPLICATE_APPROVED_TITLE = "duplicate_approved_title"
    PENDING_REVIEW = "pending_review"
    NEEDS_REVISION = "needs_revision"
    REJECTED = "rejected"


class SourceDocumentStatus(StrEnum):
    REGISTERED = "registered"
    FAILED = "failed"
    MISSING = "missing"


class RenderedPageStatus(StrEnum):
    RENDERED = "rendered"
    FAILED = "failed"


class ExtractedPageStatus(StrEnum):
    EXTRACTED = "extracted"
    EMPTY = "empty"
    FAILED = "failed"


class AIUsageFeature(StrEnum):
    SMOKE_TEST = "smoke_test"
    PDF_PAGE_ANALYSIS = "pdf_page_analysis"
    EYE_PHOTO_ROLE_VALIDATION = "eye_photo_role_validation"
    EYE_PHOTO_ANALYSIS = "eye_photo_analysis"
    STYLING_RECOMMENDATION = "styling_recommendation"
    LASHMAP_GENERATION = "lashmap_generation"


class AIUsageStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class User(BaseModel):
    id: int
    name: str
    email: str
    role: UserRole = UserRole.OWNER
    is_active: bool = True


class Workspace(BaseModel):
    id: int
    name: str
    type: WorkspaceType = WorkspaceType.INDIVIDUAL
    owner_user_id: int


class Client(BaseModel):
    id: int
    workspace_id: int
    name: str
    email: str | None = None
    phone: str | None = None
    notes: str | None = None
    external_source: str | None = None
    external_client_id: str | None = None
    external_salon_id: str | None = None
    integration_status: ClientIntegrationStatus = ClientIntegrationStatus.UNLINKED
    last_synced_at: str | None = None


class ClientCreate(BaseModel):
    workspace_id: int = Field(ge=1)
    name: str = Field(min_length=1, max_length=180)
    email: str | None = Field(default=None, max_length=180)
    phone: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=2000)
    external_source: str | None = Field(default=None, max_length=80)
    external_client_id: str | None = Field(default=None, max_length=120)
    external_salon_id: str | None = Field(default=None, max_length=120)
    integration_status: ClientIntegrationStatus = ClientIntegrationStatus.UNLINKED
    last_synced_at: str | None = Field(default=None, max_length=80)


class ClientUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=180)
    email: str | None = Field(default=None, max_length=180)
    phone: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=2000)
    external_source: str | None = Field(default=None, max_length=80)
    external_client_id: str | None = Field(default=None, max_length=120)
    external_salon_id: str | None = Field(default=None, max_length=120)
    integration_status: ClientIntegrationStatus | None = None
    last_synced_at: str | None = Field(default=None, max_length=80)


class Photo(BaseModel):
    id: int
    workspace_id: int
    client_id: int
    file_path: str
    photo_type: PhotoType
    metadata: dict[str, Any] = Field(default_factory=dict)


class ClientPhoto(BaseModel):
    id: int = Field(ge=1)
    workspace_id: int = Field(ge=1)
    client_id: int = Field(ge=1)
    photo_type: PhotoType
    created_at: str
    original_filename: str | None = Field(default=None, max_length=240)
    content_type: str | None = Field(default=None, max_length=120)
    size_bytes: int | None = Field(default=None, ge=0)
    upload_batch_id: str | None = Field(default=None, max_length=120)
    source_analysis_id: int | None = Field(default=None, ge=1)


class Analysis(BaseModel):
    id: int
    workspace_id: int
    client_id: int
    full_face_photo_id: int | None = None
    eye_closeup_photo_id: int | None = None
    side_profile_photo_id: int | None = None
    status: AnalysisStatus = AnalysisStatus.DRAFT
    confidence: float | None = None
    ai_suggested_eye_shape: str | None = None
    human_corrected_eye_shape: str | None = None
    review_status: EyePhotoReviewStatus = EyePhotoReviewStatus.PENDING_REVIEW
    reviewer_notes: str | None = None
    analysis_mode: EyePhotoAnalysisMode = EyePhotoAnalysisMode.AI
    eye_features: dict[str, Any] = Field(default_factory=dict)
    recommendations: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    needs_new_photo: bool = False
    retake_reasons: list[str] = Field(default_factory=list)


class AIUsageContext(BaseModel):
    feature: AIUsageFeature
    workspace_id: int | None = Field(default=None, ge=1)
    user_id: int | None = Field(default=None, ge=1)
    metadata: dict[str, Any] = Field(default_factory=dict)


class AIUsageCreate(BaseModel):
    feature: AIUsageFeature
    status: AIUsageStatus
    model: str = Field(min_length=1)
    workspace_id: int | None = Field(default=None, ge=1)
    user_id: int | None = Field(default=None, ge=1)
    input_tokens: int = Field(default=0, ge=0)
    cached_input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    estimated_cost_usd: float = Field(default=0, ge=0)
    credits_charged: int = Field(default=0, ge=0)
    error_message: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class AIUsageEvent(BaseModel):
    id: int
    feature: AIUsageFeature
    status: AIUsageStatus
    model: str
    workspace_id: int | None = None
    user_id: int | None = None
    input_tokens: int = 0
    cached_input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0
    credits_charged: int = 0
    error_message: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str


class AIUsageSummary(BaseModel):
    workspace_id: int = Field(ge=1)
    billing_month: str = Field(pattern=r"^\d{4}-\d{2}$")
    monthly_credit_limit: int = Field(ge=0)
    credits_used: int = Field(ge=0)
    credits_remaining: int = Field(ge=0)
    event_count: int = Field(ge=0)
    failed_event_count: int = Field(ge=0)
    estimated_cost_usd: float = Field(ge=0)


class AIPDFPageAnalysisRequest(BaseModel):
    workspace_id: int = Field(ge=1)
    user_id: int | None = Field(default=None, ge=1)
    image_detail: Literal["low", "high", "auto", "original"] = "high"


class AIPDFPageFinding(BaseModel):
    item_type: KnowledgeItemType
    title: str = Field(min_length=1, max_length=180)
    body: str = Field(min_length=1, max_length=1200)
    source_quote: str | None = Field(default=None, max_length=500)
    confidence: float = Field(ge=0, le=1)


class AIPDFPageAnalysisOutput(BaseModel):
    summary: str = Field(min_length=1, max_length=1200)
    has_lashmap_diagram: bool
    diagram_notes: str | None = Field(default=None, max_length=1000)
    findings: list[AIPDFPageFinding] = Field(default_factory=list, max_length=12)
    warnings: list[str] = Field(default_factory=list, max_length=8)


class AIPDFPageAnalysisResponse(BaseModel):
    source_document_id: int = Field(ge=1)
    source_document_name: str
    rendered_page_id: int = Field(ge=1)
    extracted_page_id: int | None = Field(default=None, ge=1)
    source_page: int = Field(ge=1)
    image_detail: Literal["low", "high", "auto", "original"]
    summary: str
    has_lashmap_diagram: bool
    diagram_notes: str | None = None
    extracted_items: list["ExtractedKnowledgeItem"] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class EyePhotoFeatureSet(BaseModel):
    ai_suggested_eye_shape: str = Field(min_length=1, max_length=160)
    primary_eye_shape: str | None = Field(default=None, max_length=160)
    eye_shape_category: str | None = Field(default=None, max_length=160)
    almond_variant: str | None = Field(default=None, max_length=120)
    secondary_traits: list[str] = Field(default_factory=list, max_length=8)
    eye_distance_category: str | None = Field(default=None, max_length=120)
    eyelid_category: str | None = Field(default=None, max_length=120)
    eye_depth_category: str | None = Field(default=None, max_length=120)
    symmetry_category: str | None = Field(default=None, max_length=60)
    asymmetry_score: float | None = Field(default=None, ge=0)
    brow_height_category: str | None = Field(default=None, max_length=60)
    eye_spacing: str = Field(min_length=1, max_length=160)
    outer_corner_direction: str = Field(min_length=1, max_length=160)
    eyelid_state: str = Field(min_length=1, max_length=160)
    orbital_depth: str | None = Field(default=None, max_length=180)
    profile_depth_notes: str | None = Field(default=None, max_length=400)
    brow_position: str | None = Field(default=None, max_length=180)
    natural_lash_density: str | None = Field(default=None, max_length=180)
    natural_lash_direction: str | None = Field(default=None, max_length=180)
    natural_lash_load_capacity: str | None = Field(default=None, max_length=180)
    asymmetry_notes: str | None = Field(default=None, max_length=400)
    visible_constraints: list[str] = Field(default_factory=list, max_length=8)

    @model_validator(mode="before")
    @classmethod
    def migrate_legacy_eye_shape(cls, data: Any) -> Any:
        if isinstance(data, dict) and "ai_suggested_eye_shape" not in data:
            legacy_eye_shape = data.get("eye_shape")
            if legacy_eye_shape is not None:
                return {**data, "ai_suggested_eye_shape": legacy_eye_shape}
        return data

    @property
    def eye_shape(self) -> str:
        return self.ai_suggested_eye_shape


class AIEyePhotoAnalysisRequest(BaseModel):
    workspace_id: int = Field(ge=1)
    client_id: int = Field(ge=1)
    user_id: int | None = Field(default=None, ge=1)
    image_detail: Literal["low", "high", "auto", "original"] = "high"


class ManualEyePhotoAnalysisRequest(BaseModel):
    workspace_id: int = Field(ge=1)
    client_id: int = Field(ge=1)
    user_id: int | None = Field(default=None, ge=1)
    eye_shape_category: str = Field(min_length=1, max_length=160)
    eye_distance_category: str = Field(min_length=1, max_length=160)
    eyelid_category: str = Field(min_length=1, max_length=160)
    eye_depth_category: str = Field(min_length=1, max_length=160)
    symmetry_category: str | None = Field(default=None, max_length=160)
    brow_height_category: str | None = Field(default=None, max_length=160)
    full_face_photo_id: int | None = Field(default=None, ge=1)
    eye_closeup_photo_id: int | None = Field(default=None, ge=1)
    side_profile_photo_id: int | None = Field(default=None, ge=1)
    reviewer_notes: str | None = Field(default=None, max_length=800)


class AIEyePhotoAnalysisOutput(BaseModel):
    photo_quality: str = Field(min_length=1, max_length=300)
    is_photo_suitable: bool
    needs_new_photo: bool
    retake_reasons: list[str] = Field(default_factory=list, max_length=8)
    confidence: float = Field(ge=0, le=1)
    features: EyePhotoFeatureSet
    warnings: list[str] = Field(default_factory=list, max_length=8)


EyePhotoSubmittedSlot = Literal["full_face", "eye_closeup", "side_profile"]
EyePhotoDetectedRole = Literal[
    "full_face",
    "eye_closeup",
    "side_profile",
    "unknown",
    "unusable",
]


class EyePhotoRoleAssessment(BaseModel):
    submitted_slot: EyePhotoSubmittedSlot
    detected_role: EyePhotoDetectedRole
    confidence: float = Field(ge=0, le=1)
    rationale: str = Field(min_length=1, max_length=300)


class AIEyePhotoRoleValidationOutput(BaseModel):
    assessments: list[EyePhotoRoleAssessment] = Field(min_length=3, max_length=3)
    can_auto_reorder: bool
    should_request_new_photo: bool
    warnings: list[str] = Field(default_factory=list, max_length=8)


class EyePhotoOuterCornerValidationOutput(BaseModel):
    validated_outer_corner_direction: str = Field(min_length=1, max_length=160)
    confidence: float = Field(ge=0, le=1)
    should_override_current: bool
    rationale: str = Field(min_length=1, max_length=300)


class HumanCorrectedFeatures(BaseModel):
    """Per-category overrides supplied by the reviewer during human review.

    Stored as JSON on the analyses row. Any subset of fields can be present;
    each one, when non-null, overrides the AI's decision for that category
    when downstream code needs a "final" label. Kept narrow (4 fields) to
    match the calibration taxonomy; extending later is a schema-less change.
    """

    eye_shape_category: str | None = Field(default=None, max_length=160)
    eye_distance_category: str | None = Field(default=None, max_length=160)
    eyelid_category: str | None = Field(default=None, max_length=160)
    eye_depth_category: str | None = Field(default=None, max_length=160)
    symmetry_category: str | None = Field(default=None, max_length=160)
    brow_height_category: str | None = Field(default=None, max_length=160)

    def is_empty(self) -> bool:
        return all(
            value is None
            for value in (
                self.eye_shape_category,
                self.eye_distance_category,
                self.eyelid_category,
                self.eye_depth_category,
                self.symmetry_category,
                self.brow_height_category,
            )
        )


class AIEyePhotoAnalysisResponse(BaseModel):
    analysis_id: int = Field(ge=1)
    workspace_id: int = Field(ge=1)
    client_id: int = Field(ge=1)
    full_face_photo_id: int = Field(ge=1)
    eye_closeup_photo_id: int = Field(ge=1)
    side_profile_photo_id: int | None = Field(default=None, ge=1)
    status: AnalysisStatus
    image_detail: Literal["low", "high", "auto", "original"]
    photo_quality: str
    is_photo_suitable: bool
    needs_new_photo: bool
    retake_reasons: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    ai_suggested_eye_shape: str = Field(min_length=1, max_length=160)
    human_corrected_eye_shape: str | None = Field(default=None, max_length=160)
    human_corrected_features: HumanCorrectedFeatures = Field(
        default_factory=HumanCorrectedFeatures
    )
    review_status: EyePhotoReviewStatus = EyePhotoReviewStatus.PENDING_REVIEW
    reviewer_notes: str | None = Field(default=None, max_length=800)
    analysis_mode: EyePhotoAnalysisMode = EyePhotoAnalysisMode.AI
    features: EyePhotoFeatureSet
    warnings: list[str] = Field(default_factory=list)


class EyePhotoAnalysisDetailResponse(BaseModel):
    analysis_id: int = Field(ge=1)
    workspace_id: int = Field(ge=1)
    client_id: int = Field(ge=1)
    full_face_photo_id: int | None = Field(default=None, ge=1)
    eye_closeup_photo_id: int | None = Field(default=None, ge=1)
    side_profile_photo_id: int | None = Field(default=None, ge=1)
    status: AnalysisStatus
    image_detail: Literal["low", "high", "auto", "original"] = "high"
    photo_quality: str
    is_photo_suitable: bool
    needs_new_photo: bool
    retake_reasons: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    ai_suggested_eye_shape: str = Field(min_length=1, max_length=160)
    human_corrected_eye_shape: str | None = Field(default=None, max_length=160)
    human_corrected_features: HumanCorrectedFeatures = Field(
        default_factory=HumanCorrectedFeatures
    )
    review_status: EyePhotoReviewStatus = EyePhotoReviewStatus.PENDING_REVIEW
    reviewer_notes: str | None = Field(default=None, max_length=800)
    analysis_mode: EyePhotoAnalysisMode = EyePhotoAnalysisMode.AI
    features: EyePhotoFeatureSet
    warnings: list[str] = Field(default_factory=list)
    styling_recommendation: "StylingRecommendationResponse | None" = None


class EyePhotoAnalysisReviewRequest(BaseModel):
    workspace_id: int = Field(ge=1)
    review_status: EyePhotoReviewStatus
    human_corrected_eye_shape: str | None = Field(default=None, max_length=160)
    human_corrected_features: HumanCorrectedFeatures | None = None
    reviewer_notes: str | None = Field(default=None, max_length=800)

    @model_validator(mode="after")
    def validate_review_payload(self) -> "EyePhotoAnalysisReviewRequest":
        corrected = _normalized_optional_text(self.human_corrected_eye_shape)
        notes = _normalized_optional_text(self.reviewer_notes)
        features = self.human_corrected_features
        features_empty = features is None or features.is_empty()
        if self.review_status == EyePhotoReviewStatus.CORRECTED:
            if corrected is None and features_empty:
                raise ValueError(
                    "At least one of human_corrected_eye_shape or "
                    "human_corrected_features is required for corrected reviews."
                )
        else:
            if corrected is not None:
                raise ValueError(
                    "human_corrected_eye_shape can only be set when review_status is corrected."
                )
            if not features_empty:
                raise ValueError(
                    "human_corrected_features can only be set when review_status is corrected."
                )
        self.human_corrected_eye_shape = corrected
        self.reviewer_notes = notes
        if features_empty:
            self.human_corrected_features = None
        return self


class EyePhotoAnalysisStylingReadiness(BaseModel):
    analysis_id: int = Field(ge=1)
    workspace_id: int = Field(ge=1)
    client_id: int = Field(ge=1)
    can_start_styling: bool
    decision_basis: Literal[
        "human_approved",
        "human_corrected",
        "high_confidence_unreviewed",
        "manual",
        "pending_review",
        "rejected",
        "needs_new_photo",
        "missing_eye_shape",
    ]
    effective_eye_shape: str | None = Field(default=None, max_length=160)
    review_status: EyePhotoReviewStatus
    confidence: float | None = Field(default=None, ge=0, le=1)
    needs_new_photo: bool = False
    warnings: list[str] = Field(default_factory=list)
    requires_caution: bool = False
    block_reason: str | None = None


class EyePhotoAnalysisReviewResponse(BaseModel):
    analysis_id: int = Field(ge=1)
    workspace_id: int = Field(ge=1)
    client_id: int = Field(ge=1)
    ai_suggested_eye_shape: str | None = Field(default=None, max_length=160)
    human_corrected_eye_shape: str | None = Field(default=None, max_length=160)
    human_corrected_features: HumanCorrectedFeatures = Field(
        default_factory=HumanCorrectedFeatures
    )
    review_status: EyePhotoReviewStatus
    reviewer_notes: str | None = Field(default=None, max_length=800)
    analysis_mode: EyePhotoAnalysisMode = EyePhotoAnalysisMode.AI
    styling_readiness: EyePhotoAnalysisStylingReadiness


class StylingRecommendationRequest(BaseModel):
    workspace_id: int = Field(ge=1)
    user_id: int | None = Field(default=None, ge=1)
    eye_shape_type: str | None = Field(default=None, max_length=160)


class StylingRecommendationOption(BaseModel):
    rank: int = Field(ge=1)
    styling: str = Field(min_length=1, max_length=120)
    rationale: str = Field(min_length=1, max_length=1200)
    guest_explanation: str = Field(min_length=1, max_length=1200)
    recommended_curls: list[str] = Field(default_factory=list)
    conditional_curls: list[str] = Field(default_factory=list)
    avoid_curls: list[str] = Field(default_factory=list)
    length_logic: str | None = Field(default=None, max_length=2400)
    mapping_direction: str | None = Field(default=None, max_length=2000)
    preferred_effect: str | None = Field(default=None, max_length=1600)
    warnings: list[str] = Field(default_factory=list)


class StylingRecommendationResponse(BaseModel):
    analysis_id: int = Field(ge=1)
    workspace_id: int = Field(ge=1)
    client_id: int = Field(ge=1)
    status: StylingRecommendationStatus
    decision_basis: str = Field(min_length=1, max_length=80)
    eye_shape_input: str | None = Field(default=None, max_length=160)
    effective_eye_shape: str | None = Field(default=None, max_length=160)
    guide_id: int | None = Field(default=None, ge=1)
    guide_slug: str | None = Field(default=None, max_length=80)
    guide_name_hu: str | None = Field(default=None, max_length=120)
    styling_goal: str | None = Field(default=None, max_length=1600)
    recommended_stylings: list[str] = Field(default_factory=list)
    conditional_stylings: list[str] = Field(default_factory=list)
    avoid_stylings: list[str] = Field(default_factory=list)
    recommended_curls: list[str] = Field(default_factory=list)
    conditional_curls: list[str] = Field(default_factory=list)
    avoid_curls: list[str] = Field(default_factory=list)
    length_logic: str | None = Field(default=None, max_length=2400)
    mapping_direction: str | None = Field(default=None, max_length=2000)
    preferred_effect: str | None = Field(default=None, max_length=1600)
    warnings: list[str] = Field(default_factory=list)
    source_pages: list["EyeShapeGuideSourcePage"] = Field(default_factory=list)
    linked_knowledge_items: list["EyeShapeGuideLinkedKnowledgeItem"] = Field(
        default_factory=list
    )
    recommendations: list[StylingRecommendationOption] = Field(default_factory=list)
    requires_caution: bool = False
    fallback_reason: str | None = Field(default=None, max_length=500)


class LashmapDraftRequest(BaseModel):
    workspace_id: int = Field(ge=1)
    user_id: int | None = Field(default=None, ge=1)
    selected_styling: str | None = Field(default=None, max_length=120)
    eye_shape_type: str | None = Field(default=None, max_length=160)


class LashmapDraftResponse(BaseModel):
    analysis_id: int = Field(ge=1)
    workspace_id: int = Field(ge=1)
    client_id: int = Field(ge=1)
    status: LashmapDraftStatus
    decision_basis: str = Field(min_length=1, max_length=80)
    effective_eye_shape: str | None = Field(default=None, max_length=160)
    guide_id: int | None = Field(default=None, ge=1)
    guide_slug: str | None = Field(default=None, max_length=80)
    guide_name_hu: str | None = Field(default=None, max_length=120)
    selected_styling: str | None = Field(default=None, max_length=120)
    styling_type: StylingType | None = None
    name: str = Field(min_length=1, max_length=180)
    source: LashmapSource = LashmapSource.AI
    notes: str | None = Field(default=None, max_length=4000)
    zones: list["LashmapZone"] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    source_pages: list["EyeShapeGuideSourcePage"] = Field(default_factory=list)
    linked_knowledge_items: list["EyeShapeGuideLinkedKnowledgeItem"] = Field(
        default_factory=list
    )
    requires_caution: bool = False
    fallback_reason: str | None = Field(default=None, max_length=500)


class LashmapTemplateRecommendationRequest(BaseModel):
    workspace_id: int = Field(ge=1)
    user_id: int | None = Field(default=None, ge=1)
    selected_styling: str | None = Field(default=None, max_length=120)
    eye_shape_type: str | None = Field(default=None, max_length=160)
    limit: int = Field(default=5, ge=1, le=5)


class LashmapTemplateRecommendationOption(BaseModel):
    rank: int = Field(ge=1)
    score: int = Field(ge=0)
    template_id: int = Field(ge=1)
    template_name: str = Field(min_length=1, max_length=180)
    styling_type: StylingType
    eye_shape_type: EyeShapeType
    eye_distance_type: EyeDistanceType
    rationale: str = Field(min_length=1, max_length=1200)
    guest_explanation: str = Field(min_length=1, max_length=1200)
    warnings: list[str] = Field(default_factory=list)
    zones: list["LashmapZone"] = Field(default_factory=list)
    is_asymmetric: bool = False
    left_zones: list["LashmapZone"] | None = None
    recommendation_tags: list[str] = Field(default_factory=list)
    caution_tags: list[str] = Field(default_factory=list)
    avoid_tags: list[str] = Field(default_factory=list)


class LashmapTemplateRecommendationResponse(BaseModel):
    analysis_id: int = Field(ge=1)
    workspace_id: int = Field(ge=1)
    client_id: int = Field(ge=1)
    status: LashmapTemplateRecommendationStatus
    decision_basis: str = Field(min_length=1, max_length=80)
    effective_eye_shape: str | None = Field(default=None, max_length=160)
    selected_styling: str | None = Field(default=None, max_length=120)
    guide_id: int | None = Field(default=None, ge=1)
    guide_slug: str | None = Field(default=None, max_length=80)
    guide_name_hu: str | None = Field(default=None, max_length=120)
    warnings: list[str] = Field(default_factory=list)
    recommendations: list[LashmapTemplateRecommendationOption] = Field(default_factory=list)
    source_pages: list["EyeShapeGuideSourcePage"] = Field(default_factory=list)
    linked_knowledge_items: list["EyeShapeGuideLinkedKnowledgeItem"] = Field(
        default_factory=list
    )
    requires_caution: bool = False
    fallback_reason: str | None = Field(default=None, max_length=500)


class EyePhotoValidationSummary(BaseModel):
    workspace_id: int = Field(ge=1)
    total_analyses: int = Field(ge=0)
    pending_review_count: int = Field(ge=0)
    approved_count: int = Field(ge=0)
    corrected_count: int = Field(ge=0)
    rejected_count: int = Field(ge=0)
    needs_new_photo_count: int = Field(ge=0)
    warning_analysis_count: int = Field(ge=0)
    can_start_styling_count: int = Field(ge=0)
    blocked_count: int = Field(ge=0)
    high_confidence_unreviewed_count: int = Field(ge=0)
    ai_human_mismatch_count: int = Field(ge=0)
    average_confidence: float | None = Field(default=None, ge=0, le=1)


class EyePhotoValidationItem(BaseModel):
    analysis_id: int = Field(ge=1)
    workspace_id: int = Field(ge=1)
    client_id: int = Field(ge=1)
    client_name: str
    created_at: str
    review_status: EyePhotoReviewStatus
    confidence: float | None = Field(default=None, ge=0, le=1)
    ai_suggested_eye_shape: str | None = Field(default=None, max_length=160)
    human_corrected_eye_shape: str | None = Field(default=None, max_length=160)
    effective_eye_shape: str | None = Field(default=None, max_length=160)
    ai_human_mismatch: bool = False
    needs_new_photo: bool = False
    can_start_styling: bool = False
    decision_basis: str
    requires_caution: bool = False
    block_reason: str | None = None
    warning_count: int = Field(ge=0)
    retake_reason_count: int = Field(ge=0)
    warnings: list[str] = Field(default_factory=list)
    retake_reasons: list[str] = Field(default_factory=list)
    reviewer_notes: str | None = Field(default=None, max_length=800)


class EyePhotoValidationReport(BaseModel):
    workspace_id: int = Field(ge=1)
    summary: EyePhotoValidationSummary
    items: list[EyePhotoValidationItem] = Field(default_factory=list)


def _normalized_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    text = value.strip()
    return text or None


class LashmapSubzone(BaseModel):
    subzone_index: int = Field(ge=1, le=10)
    length_mm: int = Field(ge=1, le=25)
    curl: str = Field(min_length=1, max_length=12)


class LashmapZone(BaseModel):
    zone_index: int = Field(ge=1)
    name: str = Field(min_length=1)
    start_percent: int = Field(ge=0, le=100)
    end_percent: int = Field(ge=0, le=100)
    length_mm: int = Field(ge=1, le=25)
    curl: str = Field(min_length=1, max_length=12)
    notes: str | None = None
    subzones: list[LashmapSubzone] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def validate_zone_range(self) -> "LashmapZone":
        if self.end_percent <= self.start_percent:
            raise ValueError("end_percent must be greater than start_percent.")
        if len(self.subzones) == 1:
            raise ValueError("a zone must have either no subzones or at least two subzones.")
        subzone_indexes = [subzone.subzone_index for subzone in self.subzones]
        if len(subzone_indexes) != len(set(subzone_indexes)):
            raise ValueError("subzone_index values must be unique within a zone.")
        return self


class LashmapCreate(BaseModel):
    workspace_id: int = Field(ge=1)
    client_id: int = Field(ge=1)
    name: str = Field(min_length=1)
    styling_type: str = Field(min_length=1, max_length=60)
    source: LashmapSource = LashmapSource.MANUAL
    version: int = Field(default=1, ge=1)
    notes: str | None = None
    zones: list[LashmapZone] = Field(min_length=1)
    is_asymmetric: bool = False
    left_zones: list[LashmapZone] | None = Field(default=None, min_length=1)
    source_template_id: int | None = Field(default=None, ge=1)
    source_analysis_id: int | None = Field(default=None, ge=1)


class LashmapUpdate(BaseModel):
    client_id: int | None = Field(default=None, ge=1)
    name: str | None = Field(default=None, min_length=1)
    styling_type: str | None = Field(default=None, min_length=1, max_length=60)
    source: LashmapSource | None = None
    version: int | None = Field(default=None, ge=1)
    notes: str | None = None
    zones: list[LashmapZone] | None = Field(default=None, min_length=1)
    is_asymmetric: bool | None = None
    left_zones: list[LashmapZone] | None = Field(default=None, min_length=1)
    source_template_id: int | None = Field(default=None, ge=1)
    source_analysis_id: int | None = Field(default=None, ge=1)


class Lashmap(BaseModel):
    id: int
    workspace_id: int
    client_id: int
    name: str
    styling_type: str = Field(min_length=1, max_length=60)
    source: LashmapSource = LashmapSource.MANUAL
    version: int = 1
    notes: str | None = None
    zones: list[LashmapZone] = Field(default_factory=list)
    is_asymmetric: bool = False
    left_zones: list[LashmapZone] | None = None
    source_template_id: int | None = None
    source_analysis_id: int | None = None


class LashmapTemplate(BaseModel):
    id: int
    name: str
    styling_type: StylingType
    eye_shape_type: EyeShapeType
    eye_distance_type: EyeDistanceType
    description: str
    rationale: str
    map_notes: str | None = None
    is_builtin: bool = True
    metadata: dict[str, Any] = Field(default_factory=dict)
    zones: list[LashmapZone] = Field(default_factory=list)
    is_asymmetric: bool = False
    left_zones: list[LashmapZone] | None = None
    recommendation_tags: list[str] = Field(default_factory=list)
    caution_tags: list[str] = Field(default_factory=list)
    avoid_tags: list[str] = Field(default_factory=list)


class LashmapTemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=180)
    description: str | None = Field(default=None, min_length=1, max_length=1000)
    rationale: str | None = Field(default=None, min_length=1, max_length=1600)
    map_notes: str | None = Field(default=None, max_length=1200)
    zones: list[LashmapZone] | None = Field(default=None, min_length=1)


class KnowledgeItem(BaseModel):
    id: int
    workspace_id: int | None = None
    item_type: KnowledgeItemType
    status: KnowledgeItemStatus = KnowledgeItemStatus.PENDING_REVIEW
    title: str
    body: str
    source_document: str | None = None
    source_page: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ExtractedKnowledgeItem(BaseModel):
    id: int
    source_document_id: int
    extracted_page_id: int | None = None
    rendered_page_id: int | None = None
    source_page: int = Field(ge=1)
    item_type: KnowledgeItemType
    status: KnowledgeItemStatus = KnowledgeItemStatus.PENDING_REVIEW
    title: str
    body: str
    source_quote: str | None = None
    review_notes: str | None = None
    source_document_name: str | None = None
    rendered_page_image_path: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ApprovedKnowledgeTypeCoverage(BaseModel):
    item_type: KnowledgeItemType
    approved_count: int = Field(ge=0)
    source_document_count: int = Field(ge=0)


class ApprovedKnowledgeCoverage(BaseModel):
    total_approved_count: int = Field(ge=0)
    ready_for_styling_recommendation: bool = False
    required_item_types: list[KnowledgeItemType] = Field(default_factory=list)
    missing_required_item_types: list[KnowledgeItemType] = Field(default_factory=list)
    by_type: list[ApprovedKnowledgeTypeCoverage] = Field(default_factory=list)


class KnowledgeStatusCount(BaseModel):
    status: KnowledgeItemStatus
    count: int = Field(ge=0)


class KnowledgeReviewIssue(BaseModel):
    issue_type: KnowledgeReviewIssueType
    severity: KnowledgeReviewIssueSeverity
    title: str
    message: str
    item_id: int | None = Field(default=None, ge=1)
    item_title: str | None = None
    item_type: KnowledgeItemType | None = None
    status: KnowledgeItemStatus | None = None
    source_document_name: str | None = None
    source_page: int | None = Field(default=None, ge=1)
    related_item_ids: list[int] = Field(default_factory=list)


class KnowledgeReviewReport(BaseModel):
    total_item_count: int = Field(ge=0)
    approved_count: int = Field(ge=0)
    open_review_count: int = Field(ge=0)
    issue_count: int = Field(ge=0)
    returned_issue_count: int = Field(ge=0)
    status_counts: list[KnowledgeStatusCount] = Field(default_factory=list)
    missing_required_item_types: list[KnowledgeItemType] = Field(default_factory=list)
    issues: list[KnowledgeReviewIssue] = Field(default_factory=list)


class EyeShapeGuideSourcePage(BaseModel):
    source_document_id: int = Field(ge=1)
    source_document_name: str
    source_page: int = Field(ge=1)


class EyeShapeGuideLinkedKnowledgeItem(BaseModel):
    id: int = Field(ge=1)
    item_type: KnowledgeItemType
    title: str
    body: str
    source_quote: str | None = None
    source_document_name: str | None = None
    source_page: int = Field(ge=1)


class EyeShapeGuideSummary(BaseModel):
    id: int = Field(ge=1)
    eye_shape_type: str = Field(min_length=1, max_length=80)
    slug: str = Field(min_length=1, max_length=80)
    name_hu: str = Field(min_length=1, max_length=120)
    status: EyeShapeGuideStatus = EyeShapeGuideStatus.DRAFT
    styling_goal: str | None = Field(default=None, max_length=1600)
    linked_knowledge_item_count: int = Field(default=0, ge=0)
    source_pages: list[EyeShapeGuideSourcePage] = Field(default_factory=list)


class EyeShapeGuide(BaseModel):
    id: int = Field(ge=1)
    eye_shape_type: str = Field(min_length=1, max_length=80)
    slug: str = Field(min_length=1, max_length=80)
    name_hu: str = Field(min_length=1, max_length=120)
    recognition_notes: str | None = Field(default=None, max_length=2400)
    styling_goal: str | None = Field(default=None, max_length=1600)
    recommended_stylings: list[str] = Field(default_factory=list, max_length=16)
    avoid_stylings: list[str] = Field(default_factory=list, max_length=16)
    recommended_curls: list[str] = Field(default_factory=list, max_length=16)
    avoid_curls: list[str] = Field(default_factory=list, max_length=16)
    length_logic: str | None = Field(default=None, max_length=2400)
    mapping_direction: str | None = Field(default=None, max_length=2000)
    preferred_effect: str | None = Field(default=None, max_length=1600)
    warnings: list[str] = Field(default_factory=list, max_length=16)
    status: EyeShapeGuideStatus = EyeShapeGuideStatus.DRAFT
    review_notes: str | None = Field(default=None, max_length=1200)
    linked_knowledge_items: list[EyeShapeGuideLinkedKnowledgeItem] = Field(default_factory=list)
    source_pages: list[EyeShapeGuideSourcePage] = Field(default_factory=list)


class EyeShapeGuideCreate(BaseModel):
    eye_shape_type: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9_]+$")
    slug: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9_]+$")
    name_hu: str = Field(min_length=1, max_length=120)
    recognition_notes: str | None = Field(default=None, max_length=2400)
    styling_goal: str | None = Field(default=None, max_length=1600)
    recommended_stylings: list[str] = Field(default_factory=list, max_length=16)
    avoid_stylings: list[str] = Field(default_factory=list, max_length=16)
    recommended_curls: list[str] = Field(default_factory=list, max_length=16)
    avoid_curls: list[str] = Field(default_factory=list, max_length=16)
    length_logic: str | None = Field(default=None, max_length=2400)
    mapping_direction: str | None = Field(default=None, max_length=2000)
    preferred_effect: str | None = Field(default=None, max_length=1600)
    warnings: list[str] = Field(default_factory=list, max_length=16)
    status: EyeShapeGuideStatus = EyeShapeGuideStatus.DRAFT
    review_notes: str | None = Field(default=None, max_length=1200)


class EyeShapeGuideUpdate(BaseModel):
    eye_shape_type: str | None = Field(default=None, min_length=1, max_length=80, pattern=r"^[a-z0-9_]+$")
    slug: str | None = Field(default=None, min_length=1, max_length=80, pattern=r"^[a-z0-9_]+$")
    name_hu: str | None = Field(default=None, min_length=1, max_length=120)
    recognition_notes: str | None = Field(default=None, max_length=2400)
    styling_goal: str | None = Field(default=None, max_length=1600)
    recommended_stylings: list[str] | None = Field(default=None, max_length=16)
    avoid_stylings: list[str] | None = Field(default=None, max_length=16)
    recommended_curls: list[str] | None = Field(default=None, max_length=16)
    avoid_curls: list[str] | None = Field(default=None, max_length=16)
    length_logic: str | None = Field(default=None, max_length=2400)
    mapping_direction: str | None = Field(default=None, max_length=2000)
    preferred_effect: str | None = Field(default=None, max_length=1600)
    warnings: list[str] | None = Field(default=None, max_length=16)
    status: EyeShapeGuideStatus | None = None
    review_notes: str | None = Field(default=None, max_length=1200)


class EyeShapeGuideKnowledgeLinkCreate(BaseModel):
    knowledge_item_id: int = Field(ge=1)


class ExtractedKnowledgeItemUpdate(BaseModel):
    status: KnowledgeItemStatus | None = None
    title: str | None = Field(default=None, min_length=1)
    body: str | None = Field(default=None, min_length=1)
    source_quote: str | None = None
    review_notes: str | None = None


class SourceDocumentMetadata(BaseModel):
    page_count: int = Field(ge=0)
    file_size_bytes: int = Field(ge=0)


class SourceDocument(BaseModel):
    id: int
    filename: str
    display_name: str
    file_path: str
    version: str = "local"
    page_count: int = Field(ge=0)
    file_size_bytes: int = Field(ge=0)
    status: SourceDocumentStatus = SourceDocumentStatus.REGISTERED


class RenderedPage(BaseModel):
    id: int
    source_document_id: int
    page_number: int = Field(ge=1)
    image_path: str
    width_px: int = Field(ge=0)
    height_px: int = Field(ge=0)
    status: RenderedPageStatus = RenderedPageStatus.RENDERED
    error_message: str | None = None


class ExtractedPage(BaseModel):
    id: int
    source_document_id: int
    rendered_page_id: int | None = None
    page_number: int = Field(ge=1)
    raw_text: str = ""
    cleaned_text: str = ""
    status: ExtractedPageStatus = ExtractedPageStatus.EXTRACTED
    error_message: str | None = None
