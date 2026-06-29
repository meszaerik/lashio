from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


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


class KnowledgeItemStatus(StrEnum):
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    NEEDS_REVISION = "needs_revision"
    REJECTED = "rejected"


class KnowledgeItemType(StrEnum):
    STYLING_RULE = "styling_rule"
    EYE_SHAPE_RULE = "eye_shape_rule"
    LASHMAP_PATTERN = "lashmap_pattern"
    CURL_RECOMMENDATION = "curl_recommendation"
    WARNING = "warning"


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


class Photo(BaseModel):
    id: int
    workspace_id: int
    client_id: int
    file_path: str
    photo_type: PhotoType
    metadata: dict[str, Any] = Field(default_factory=dict)


class Analysis(BaseModel):
    id: int
    workspace_id: int
    client_id: int
    status: AnalysisStatus = AnalysisStatus.DRAFT
    confidence: float | None = None
    eye_features: dict[str, Any] = Field(default_factory=dict)
    recommendations: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class Lashmap(BaseModel):
    id: int
    workspace_id: int
    client_id: int
    name: str
    styling_type: str
    source: LashmapSource = LashmapSource.MANUAL
    version: int = 1
    notes: str | None = None
    zones: list[dict[str, Any]] = Field(default_factory=list)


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
    source_document_name: str | None = None
    rendered_page_image_path: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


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
