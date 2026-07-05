from pathlib import Path
from sqlite3 import Connection

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from app.config import get_settings
from app.database import PROJECT_ROOT, connect, database_path_from_url
from app.knowledge import (
    get_approved_knowledge_coverage,
    get_extracted_knowledge_item,
    get_knowledge_admin_review_report,
    get_rendered_page_image_path,
    list_approved_knowledge_items,
    list_extracted_knowledge_items,
    update_extracted_knowledge_item,
)
from app.models import (
    ApprovedKnowledgeCoverage,
    ExtractedKnowledgeItem,
    ExtractedKnowledgeItemUpdate,
    KnowledgeItemStatus,
    KnowledgeItemType,
    KnowledgeReviewReport,
)


router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.get("/approved-coverage", response_model=ApprovedKnowledgeCoverage)
def get_approved_knowledge_coverage_endpoint() -> ApprovedKnowledgeCoverage:
    connection = connect()
    try:
        return get_approved_knowledge_coverage(connection)
    finally:
        connection.close()


@router.get("/approved-items", response_model=list[ExtractedKnowledgeItem])
def get_approved_knowledge_items(
    item_type: KnowledgeItemType | None = None,
    source_document_id: int | None = Query(default=None, ge=1),
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[ExtractedKnowledgeItem]:
    connection = connect()
    try:
        return list_approved_knowledge_items(
            connection,
            item_type=item_type,
            source_document_id=source_document_id,
            q=q,
            limit=limit,
        )
    finally:
        connection.close()


@router.get("/admin-review-report", response_model=KnowledgeReviewReport)
def get_knowledge_admin_review_report_endpoint(
    issue_limit: int = Query(default=50, ge=1, le=200),
) -> KnowledgeReviewReport:
    connection = connect()
    try:
        return get_knowledge_admin_review_report(
            connection,
            issue_limit=issue_limit,
        )
    finally:
        connection.close()


@router.get("/extracted-items", response_model=list[ExtractedKnowledgeItem])
def get_extracted_knowledge_items(
    status: KnowledgeItemStatus | None = None,
    item_type: KnowledgeItemType | None = None,
    source_document_id: int | None = Query(default=None, ge=1),
    generated_by: str | None = Query(default=None, max_length=80),
) -> list[ExtractedKnowledgeItem]:
    connection = connect()
    try:
        return list_extracted_knowledge_items(
            connection,
            status=status,
            item_type=item_type,
            source_document_id=source_document_id,
            generated_by=generated_by,
        )
    finally:
        connection.close()


@router.get("/extracted-items/{item_id}", response_model=ExtractedKnowledgeItem)
def get_extracted_knowledge_item_detail(item_id: int) -> ExtractedKnowledgeItem:
    connection = connect()
    try:
        try:
            return get_extracted_knowledge_item(connection, item_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        connection.close()


@router.patch("/extracted-items/{item_id}", response_model=ExtractedKnowledgeItem)
def patch_extracted_knowledge_item(
    item_id: int,
    payload: ExtractedKnowledgeItemUpdate,
) -> ExtractedKnowledgeItem:
    connection = connect()
    try:
        try:
            return update_extracted_knowledge_item(
                connection,
                item_id,
                payload.model_dump(exclude_unset=True),
            )
        except ValueError as exc:
            detail = str(exc)
            status_code = 404 if "does not exist" in detail else 422
            raise HTTPException(status_code=status_code, detail=detail) from exc
    finally:
        connection.close()


@router.get("/rendered-pages/{rendered_page_id}/image")
def get_rendered_page_image(rendered_page_id: int) -> FileResponse:
    connection = connect()
    try:
        try:
            image_path = _find_rendered_page_image_path(connection, rendered_page_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        if image_path is None:
            raise HTTPException(
                status_code=404,
                detail=f"Rendered page image {rendered_page_id} does not exist.",
            )
        return FileResponse(image_path, media_type="image/png")
    finally:
        connection.close()


def _find_rendered_page_image_path(
    connection: Connection,
    rendered_page_id: int,
) -> Path | None:
    for project_root in _candidate_project_roots():
        image_path = get_rendered_page_image_path(
            connection,
            rendered_page_id,
            project_root=project_root,
        )
        if image_path is not None:
            return image_path
    return None


def _candidate_project_roots() -> tuple[Path, ...]:
    roots = [PROJECT_ROOT]
    database_path = database_path_from_url(get_settings().database_url)
    if isinstance(database_path, Path):
        roots.append(database_path.parent)

    unique_roots: list[Path] = []
    for root in roots:
        resolved_root = root.resolve()
        if resolved_root not in unique_roots:
            unique_roots.append(resolved_root)
    return tuple(unique_roots)
