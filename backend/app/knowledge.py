from collections.abc import Callable
from dataclasses import dataclass
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
from typing import Any
import unicodedata

from app.database import PROJECT_ROOT
from app.models import (
    ApprovedKnowledgeCoverage,
    ApprovedKnowledgeTypeCoverage,
    ExtractedPage,
    ExtractedPageStatus,
    ExtractedKnowledgeItem,
    KnowledgeItemStatus,
    KnowledgeItemType,
    KnowledgeReviewIssue,
    KnowledgeReviewIssueSeverity,
    KnowledgeReviewIssueType,
    KnowledgeReviewReport,
    KnowledgeStatusCount,
    RenderedPage,
    RenderedPageStatus,
    SourceDocument,
    SourceDocumentMetadata,
    SourceDocumentStatus,
)


DEFAULT_SOURCE_DIR = PROJECT_ROOT / "knowledge" / "sources"
DEFAULT_RENDERED_PAGES_DIR = PROJECT_ROOT / "data" / "rendered-pages"
REQUIRED_APPROVED_TYPES_FOR_STYLING: tuple[KnowledgeItemType, ...] = (
    KnowledgeItemType.STYLING_RULE,
    KnowledgeItemType.EYE_SHAPE_RULE,
    KnowledgeItemType.CURL_RECOMMENDATION,
    KnowledgeItemType.WARNING,
)
MetadataReader = Callable[[Path], SourceDocumentMetadata]
PageRenderer = Callable[[Path, int, Path, int], "RenderedPageImage"]
PageTextExtractor = Callable[[Path, int], str | None]


@dataclass(frozen=True)
class RenderedPageImage:
    width_px: int
    height_px: int


def list_source_pdf_paths(source_dir: Path | str | None = None) -> list[Path]:
    root = Path(source_dir) if source_dir is not None else DEFAULT_SOURCE_DIR
    if not root.exists():
        return []

    return sorted(
        (path for path in root.iterdir() if path.is_file() and path.suffix.lower() == ".pdf"),
        key=lambda path: path.name.lower(),
    )


def read_pdf_metadata(pdf_path: Path) -> SourceDocumentMetadata:
    file_size_bytes = pdf_path.stat().st_size
    page_count = _read_page_count_with_pymupdf(pdf_path)
    if page_count is None:
        page_count = _read_page_count_with_pdfinfo(pdf_path)

    return SourceDocumentMetadata(
        page_count=page_count,
        file_size_bytes=file_size_bytes,
    )


def register_source_documents(
    connection: sqlite3.Connection,
    source_dir: Path | str | None = None,
    *,
    metadata_reader: MetadataReader = read_pdf_metadata,
    project_root: Path = PROJECT_ROOT,
) -> list[SourceDocument]:
    documents: list[SourceDocument] = []
    for pdf_path in list_source_pdf_paths(source_dir):
        metadata = metadata_reader(pdf_path)
        file_path = _project_relative_path(pdf_path, project_root)
        filename = _document_filename(pdf_path)

        connection.execute(
            """
            INSERT INTO source_documents (
                filename,
                display_name,
                file_path,
                version,
                page_count,
                file_size_bytes,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(file_path) DO UPDATE SET
                filename = excluded.filename,
                display_name = excluded.display_name,
                version = excluded.version,
                page_count = excluded.page_count,
                file_size_bytes = excluded.file_size_bytes,
                status = excluded.status,
                updated_at = datetime('now')
            """,
            (
                filename,
                Path(filename).stem,
                file_path,
                "local",
                metadata.page_count,
                metadata.file_size_bytes,
                SourceDocumentStatus.REGISTERED.value,
            ),
        )
        row = connection.execute(
            "SELECT * FROM source_documents WHERE file_path = ?",
            (file_path,),
        ).fetchone()
        documents.append(_source_document_from_row(row))

    connection.commit()
    return documents


def list_source_documents(
    connection: sqlite3.Connection,
    *,
    status: SourceDocumentStatus | None = None,
) -> list[SourceDocument]:
    parameters: tuple[str, ...] = ()
    where_clause = ""
    if status is not None:
        where_clause = "WHERE status = ?"
        parameters = (status.value,)

    rows = connection.execute(
        f"""
        SELECT *
        FROM source_documents
        {where_clause}
        ORDER BY display_name COLLATE NOCASE
        """,
        parameters,
    ).fetchall()
    return [_source_document_from_row(row) for row in rows]


def render_registered_source_documents(
    connection: sqlite3.Connection,
    output_dir: Path | str | None = None,
    *,
    dpi: int = 180,
    page_renderer: PageRenderer | None = None,
    project_root: Path = PROJECT_ROOT,
) -> list[RenderedPage]:
    rendered_pages: list[RenderedPage] = []
    documents = list_source_documents(connection, status=SourceDocumentStatus.REGISTERED)
    for document in documents:
        rendered_pages.extend(
            render_source_document_pages(
                connection,
                document,
                output_dir,
                dpi=dpi,
                page_renderer=page_renderer,
                project_root=project_root,
            )
        )
    return rendered_pages


def render_source_document_pages(
    connection: sqlite3.Connection,
    document: SourceDocument,
    output_dir: Path | str | None = None,
    *,
    dpi: int = 180,
    page_renderer: PageRenderer | None = None,
    project_root: Path = PROJECT_ROOT,
) -> list[RenderedPage]:
    output_root = _resolve_output_dir(output_dir, project_root)
    pdf_path = _resolve_project_path(document.file_path, project_root)

    if not pdf_path.exists():
        rendered_pages = _record_failed_document_pages(
            connection,
            document,
            output_root,
            project_root,
            "Source PDF file is missing.",
        )
        connection.commit()
        return rendered_pages

    if page_renderer is not None:
        rendered_pages = _render_with_page_renderer(
            connection,
            document,
            pdf_path,
            output_root,
            dpi,
            page_renderer,
            project_root,
        )
        connection.commit()
        return rendered_pages

    rendered_pages = _render_with_pymupdf(
        connection,
        document,
        pdf_path,
        output_root,
        dpi,
        project_root,
    )
    connection.commit()
    return rendered_pages


def render_pdf_page_to_png(
    pdf_path: Path,
    page_number: int,
    output_path: Path,
    dpi: int = 180,
) -> RenderedPageImage:
    pymupdf = _require_pymupdf()
    with pymupdf.open(pdf_path) as pdf_document:
        page = pdf_document.load_page(page_number - 1)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        pixmap = page.get_pixmap(dpi=dpi)
        pixmap.save(output_path)
        return RenderedPageImage(width_px=int(pixmap.width), height_px=int(pixmap.height))


def extract_registered_source_page_texts(
    connection: sqlite3.Connection,
    *,
    page_text_extractor: PageTextExtractor | None = None,
    project_root: Path = PROJECT_ROOT,
) -> list[ExtractedPage]:
    extracted_pages: list[ExtractedPage] = []
    documents = list_source_documents(connection, status=SourceDocumentStatus.REGISTERED)
    for document in documents:
        extracted_pages.extend(
            extract_source_document_page_texts(
                connection,
                document,
                page_text_extractor=page_text_extractor,
                project_root=project_root,
            )
        )
    return extracted_pages


def extract_source_document_page_texts(
    connection: sqlite3.Connection,
    document: SourceDocument,
    *,
    page_text_extractor: PageTextExtractor | None = None,
    project_root: Path = PROJECT_ROOT,
) -> list[ExtractedPage]:
    pdf_path = _resolve_project_path(document.file_path, project_root)
    rendered_pages = list_rendered_pages(connection, source_document_id=document.id)

    if not rendered_pages:
        return []

    if not pdf_path.exists():
        extracted_pages = _record_failed_extracted_document_pages(
            connection,
            document,
            rendered_pages,
            "Source PDF file is missing.",
        )
        connection.commit()
        return extracted_pages

    if page_text_extractor is not None:
        extracted_pages = _extract_with_page_text_extractor(
            connection,
            document,
            pdf_path,
            rendered_pages,
            page_text_extractor,
        )
        connection.commit()
        return extracted_pages

    extracted_pages = _extract_with_pdfplumber(connection, document, pdf_path, rendered_pages)
    connection.commit()
    return extracted_pages


def extract_pdf_page_text_with_pdfplumber(pdf_path: Path, page_number: int) -> str:
    pdfplumber = _require_pdfplumber()
    with pdfplumber.open(pdf_path) as pdf_document:
        page_index = page_number - 1
        if page_index < 0 or page_index >= len(pdf_document.pages):
            raise IndexError(f"PDF page {page_number} is outside the document page range.")
        return pdf_document.pages[page_index].extract_text() or ""


def clean_extracted_pdf_text(raw_text: str | None) -> str:
    if not raw_text:
        return ""

    normalized = raw_text.replace("\x00", "")
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")

    cleaned_lines: list[str] = []
    for raw_line in normalized.split("\n"):
        line = _clean_pdf_text_line(raw_line)
        if not line:
            continue
        cleaned_lines.append(line)

    return "\n".join(cleaned_lines).strip()


def list_rendered_pages(
    connection: sqlite3.Connection,
    *,
    source_document_id: int | None = None,
    status: RenderedPageStatus | None = None,
) -> list[RenderedPage]:
    clauses: list[str] = []
    parameters: list[int | str] = []
    if source_document_id is not None:
        clauses.append("source_document_id = ?")
        parameters.append(source_document_id)
    if status is not None:
        clauses.append("status = ?")
        parameters.append(status.value)

    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = connection.execute(
        f"""
        SELECT *
        FROM rendered_pages
        {where_clause}
        ORDER BY source_document_id, page_number
        """,
        parameters,
    ).fetchall()
    return [_rendered_page_from_row(row) for row in rows]


def list_extracted_pages(
    connection: sqlite3.Connection,
    *,
    source_document_id: int | None = None,
    status: ExtractedPageStatus | None = None,
) -> list[ExtractedPage]:
    clauses: list[str] = []
    parameters: list[int | str] = []
    if source_document_id is not None:
        clauses.append("source_document_id = ?")
        parameters.append(source_document_id)
    if status is not None:
        clauses.append("status = ?")
        parameters.append(status.value)

    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = connection.execute(
        f"""
        SELECT *
        FROM extracted_pages
        {where_clause}
        ORDER BY source_document_id, page_number
        """,
        parameters,
    ).fetchall()
    return [_extracted_page_from_row(row) for row in rows]


def create_extracted_knowledge_item(
    connection: sqlite3.Connection,
    *,
    source_document_id: int,
    source_page: int,
    item_type: KnowledgeItemType,
    title: str,
    body: str,
    status: KnowledgeItemStatus = KnowledgeItemStatus.PENDING_REVIEW,
    extracted_page_id: int | None = None,
    rendered_page_id: int | None = None,
    source_quote: str | None = None,
    review_notes: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> ExtractedKnowledgeItem:
    page_link = _find_extracted_page_link(connection, source_document_id, source_page)
    resolved_extracted_page_id = extracted_page_id
    if resolved_extracted_page_id is None and page_link is not None:
        resolved_extracted_page_id = int(page_link["id"])

    resolved_rendered_page_id = rendered_page_id
    if resolved_rendered_page_id is None and page_link is not None:
        linked_rendered_page_id = page_link["rendered_page_id"]
        if linked_rendered_page_id is not None:
            resolved_rendered_page_id = int(linked_rendered_page_id)

    connection.execute(
        """
        INSERT INTO extracted_knowledge_items (
            source_document_id,
            extracted_page_id,
            rendered_page_id,
            source_page,
            item_type,
            status,
            title,
            body,
            source_quote,
            review_notes,
            metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            source_document_id,
            resolved_extracted_page_id,
            resolved_rendered_page_id,
            source_page,
            item_type.value,
            status.value,
            title,
            body,
            source_quote,
            review_notes,
            json.dumps(metadata or {}, ensure_ascii=False, sort_keys=True),
        ),
    )
    item_id = int(connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"])
    connection.commit()
    return _get_extracted_knowledge_item(connection, item_id)


def get_extracted_knowledge_item(connection: sqlite3.Connection, item_id: int) -> ExtractedKnowledgeItem:
    return _get_extracted_knowledge_item(connection, item_id)


def list_extracted_knowledge_items(
    connection: sqlite3.Connection,
    *,
    status: KnowledgeItemStatus | None = None,
    item_type: KnowledgeItemType | None = None,
    source_document_id: int | None = None,
    generated_by: str | None = None,
) -> list[ExtractedKnowledgeItem]:
    clauses: list[str] = []
    parameters: list[int | str] = []
    if status is not None:
        clauses.append("extracted_knowledge_items.status = ?")
        parameters.append(status.value)
    if item_type is not None:
        clauses.append("extracted_knowledge_items.item_type = ?")
        parameters.append(item_type.value)
    if source_document_id is not None:
        clauses.append("extracted_knowledge_items.source_document_id = ?")
        parameters.append(source_document_id)
    generated_by_filter = generated_by.strip() if generated_by is not None else ""
    if generated_by_filter:
        clauses.append("json_extract(extracted_knowledge_items.metadata_json, '$.generated_by') = ?")
        parameters.append(generated_by_filter)

    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = connection.execute(
        f"""
        SELECT
            extracted_knowledge_items.*,
            source_documents.display_name AS source_document_name,
            rendered_pages.image_path AS rendered_page_image_path
        FROM extracted_knowledge_items
        JOIN source_documents
            ON source_documents.id = extracted_knowledge_items.source_document_id
        LEFT JOIN rendered_pages
            ON rendered_pages.id = extracted_knowledge_items.rendered_page_id
        {where_clause}
        ORDER BY
            source_documents.display_name COLLATE NOCASE,
            extracted_knowledge_items.source_page,
            extracted_knowledge_items.id
        """,
        parameters,
    ).fetchall()
    return [_extracted_knowledge_item_from_row(row) for row in rows]


def list_approved_knowledge_items(
    connection: sqlite3.Connection,
    *,
    item_type: KnowledgeItemType | None = None,
    source_document_id: int | None = None,
    q: str | None = None,
    limit: int | None = 100,
) -> list[ExtractedKnowledgeItem]:
    clauses: list[str] = ["extracted_knowledge_items.status = ?"]
    parameters: list[int | str] = [KnowledgeItemStatus.APPROVED.value]
    if item_type is not None:
        clauses.append("extracted_knowledge_items.item_type = ?")
        parameters.append(item_type.value)
    if source_document_id is not None:
        clauses.append("extracted_knowledge_items.source_document_id = ?")
        parameters.append(source_document_id)
    search_query = q.strip() if q is not None else ""
    if search_query:
        clauses.append(
            """
            (
                extracted_knowledge_items.title LIKE ? COLLATE NOCASE
                OR extracted_knowledge_items.body LIKE ? COLLATE NOCASE
                OR COALESCE(extracted_knowledge_items.source_quote, '') LIKE ? COLLATE NOCASE
                OR COALESCE(extracted_knowledge_items.review_notes, '') LIKE ? COLLATE NOCASE
            )
            """
        )
        search_pattern = f"%{search_query}%"
        parameters.extend([search_pattern, search_pattern, search_pattern, search_pattern])

    limit_clause = ""
    if limit is not None:
        limit_clause = "LIMIT ?"
        parameters.append(limit)

    rows = connection.execute(
        f"""
        SELECT
            extracted_knowledge_items.*,
            source_documents.display_name AS source_document_name,
            rendered_pages.image_path AS rendered_page_image_path
        FROM extracted_knowledge_items
        JOIN source_documents
            ON source_documents.id = extracted_knowledge_items.source_document_id
        LEFT JOIN rendered_pages
            ON rendered_pages.id = extracted_knowledge_items.rendered_page_id
        WHERE {' AND '.join(clauses)}
        ORDER BY
            source_documents.display_name COLLATE NOCASE,
            extracted_knowledge_items.source_page,
            extracted_knowledge_items.id
        {limit_clause}
        """,
        parameters,
    ).fetchall()
    return [_extracted_knowledge_item_from_row(row) for row in rows]


def get_approved_knowledge_coverage(
    connection: sqlite3.Connection,
) -> ApprovedKnowledgeCoverage:
    rows = connection.execute(
        """
        SELECT
            item_type,
            COUNT(*) AS approved_count,
            COUNT(DISTINCT source_document_id) AS source_document_count
        FROM extracted_knowledge_items
        WHERE status = ?
        GROUP BY item_type
        """,
        (KnowledgeItemStatus.APPROVED.value,),
    ).fetchall()
    coverage_by_type = {
        KnowledgeItemType(str(row["item_type"])): ApprovedKnowledgeTypeCoverage(
            item_type=KnowledgeItemType(str(row["item_type"])),
            approved_count=int(row["approved_count"]),
            source_document_count=int(row["source_document_count"]),
        )
        for row in rows
    }
    by_type = [
        coverage_by_type.get(
            item_type,
            ApprovedKnowledgeTypeCoverage(
                item_type=item_type,
                approved_count=0,
                source_document_count=0,
            ),
        )
        for item_type in KnowledgeItemType
    ]
    missing_required_item_types = [
        item_type
        for item_type in REQUIRED_APPROVED_TYPES_FOR_STYLING
        if coverage_by_type.get(item_type) is None
    ]
    return ApprovedKnowledgeCoverage(
        total_approved_count=sum(item.approved_count for item in by_type),
        ready_for_styling_recommendation=not missing_required_item_types,
        required_item_types=list(REQUIRED_APPROVED_TYPES_FOR_STYLING),
        missing_required_item_types=missing_required_item_types,
        by_type=by_type,
    )


def get_knowledge_admin_review_report(
    connection: sqlite3.Connection,
    *,
    issue_limit: int = 50,
) -> KnowledgeReviewReport:
    items = list_extracted_knowledge_items(connection)
    coverage = get_approved_knowledge_coverage(connection)
    status_counts_by_value = {
        status: sum(1 for item in items if item.status == status)
        for status in KnowledgeItemStatus
    }
    issues: list[KnowledgeReviewIssue] = []

    for item_type in coverage.missing_required_item_types:
        issues.append(
            KnowledgeReviewIssue(
                issue_type=KnowledgeReviewIssueType.MISSING_REQUIRED_TYPE,
                severity=KnowledgeReviewIssueSeverity.ACTION,
                title=f"Hianyzo minimum tipus: {item_type.value}",
                message="A 4.4 styling ajanlas elott ebbol a tipusbol kell legalabb egy jovahagyott elem.",
                item_type=item_type,
            )
        )

    approved_items = [
        item for item in items if item.status == KnowledgeItemStatus.APPROVED
    ]
    for item in approved_items:
        source_quote = _normalized_review_text(item.source_quote)
        body = _normalized_review_text(item.body)
        if not source_quote:
            issues.append(
                _knowledge_review_issue_from_item(
                    item,
                    issue_type=KnowledgeReviewIssueType.MISSING_SOURCE_QUOTE,
                    severity=KnowledgeReviewIssueSeverity.ACTION,
                    title="Hianyzo forras idezet",
                    message="Approved elemnel legyen ellenorizheto source_quote a forrasoldalrol.",
                )
            )
        elif len(source_quote) < 18:
            issues.append(
                _knowledge_review_issue_from_item(
                    item,
                    issue_type=KnowledgeReviewIssueType.WEAK_SOURCE_QUOTE,
                    severity=KnowledgeReviewIssueSeverity.WARNING,
                    title="Tul rovid forras idezet",
                    message="Az idezet tul rovid ahhoz, hogy kenyelmesen visszaellenorizheto legyen.",
                )
            )
        if len(body) < 70:
            issues.append(
                _knowledge_review_issue_from_item(
                    item,
                    issue_type=KnowledgeReviewIssueType.APPROVED_TOO_SHORT,
                    severity=KnowledgeReviewIssueSeverity.WARNING,
                    title="Tul rovid approved tartalom",
                    message="A szabaly valoszinuleg pontositasra szorul: legyen benne dontesi feltetel vagy szakmai kontextus.",
                )
            )

    for duplicate_items in _duplicate_approved_title_groups(approved_items):
        first_item = duplicate_items[0]
        issues.append(
            _knowledge_review_issue_from_item(
                first_item,
                issue_type=KnowledgeReviewIssueType.DUPLICATE_APPROVED_TITLE,
                severity=KnowledgeReviewIssueSeverity.WARNING,
                title="Duplikacio gyanus approved cim",
                message=f"{len(duplicate_items)} jovahagyott elem azonos vagy nagyon hasonlo cimmel szerepel.",
                related_item_ids=[item.id for item in duplicate_items],
            )
        )

    pending_review_items = [
        item for item in items if item.status == KnowledgeItemStatus.PENDING_REVIEW
    ]
    needs_revision_items = [
        item for item in items if item.status == KnowledgeItemStatus.NEEDS_REVISION
    ]
    rejected_items = [
        item for item in items if item.status == KnowledgeItemStatus.REJECTED
    ]

    for item in pending_review_items:
        issues.append(
            _knowledge_review_issue_from_item(
                item,
                issue_type=KnowledgeReviewIssueType.PENDING_REVIEW,
                severity=KnowledgeReviewIssueSeverity.ACTION,
                title="Ellenorzesre var",
                message="Szakmai/admin dontes kell: approved, needs_revision vagy rejected.",
            )
        )
    for item in needs_revision_items:
        issues.append(
            _knowledge_review_issue_from_item(
                item,
                issue_type=KnowledgeReviewIssueType.NEEDS_REVISION,
                severity=KnowledgeReviewIssueSeverity.ACTION,
                title="Javitando tudaselem",
                message="At kell irni, szet kell bontani, vagy pontosabb forrasidezetet kell adni.",
            )
        )
    for item in rejected_items:
        issues.append(
            _knowledge_review_issue_from_item(
                item,
                issue_type=KnowledgeReviewIssueType.REJECTED,
                severity=KnowledgeReviewIssueSeverity.INFO,
                title="Elutasitott tudaselem",
                message="Nem hasznalhato 4.4 dontesi alapnak; csak audit miatt latszik a riportban.",
            )
        )

    issue_count = len(issues)
    limited_issues = issues[:issue_limit]
    return KnowledgeReviewReport(
        total_item_count=len(items),
        approved_count=status_counts_by_value[KnowledgeItemStatus.APPROVED],
        open_review_count=(
            status_counts_by_value[KnowledgeItemStatus.PENDING_REVIEW]
            + status_counts_by_value[KnowledgeItemStatus.NEEDS_REVISION]
        ),
        issue_count=issue_count,
        returned_issue_count=len(limited_issues),
        status_counts=[
            KnowledgeStatusCount(status=status, count=status_counts_by_value[status])
            for status in KnowledgeItemStatus
        ],
        missing_required_item_types=coverage.missing_required_item_types,
        issues=limited_issues,
    )


def update_extracted_knowledge_item(
    connection: sqlite3.Connection,
    item_id: int,
    changes: dict[str, Any],
) -> ExtractedKnowledgeItem:
    item = _get_extracted_knowledge_item(connection, item_id)
    assignments: list[str] = []
    parameters: list[str | None] = []

    if "status" in changes:
        raw_status = changes["status"]
        status = (
            raw_status
            if isinstance(raw_status, KnowledgeItemStatus)
            else KnowledgeItemStatus(str(raw_status))
        )
        assignments.append("status = ?")
        parameters.append(status.value)

    if "title" in changes:
        assignments.append("title = ?")
        parameters.append(_required_review_text(changes["title"], "title"))

    if "body" in changes:
        assignments.append("body = ?")
        parameters.append(_required_review_text(changes["body"], "body"))

    if "source_quote" in changes:
        assignments.append("source_quote = ?")
        parameters.append(_optional_review_text(changes["source_quote"]))

    if "review_notes" in changes:
        assignments.append("review_notes = ?")
        parameters.append(_optional_review_text(changes["review_notes"]))

    if not assignments:
        return item

    set_clause = ",\n            ".join([*assignments, "updated_at = datetime('now')"])
    connection.execute(
        f"""
        UPDATE extracted_knowledge_items
        SET {set_clause}
        WHERE id = ?
        """,
        (*parameters, item_id),
    )
    connection.commit()
    return _get_extracted_knowledge_item(connection, item_id)


def get_rendered_page_image_path(
    connection: sqlite3.Connection,
    rendered_page_id: int,
    *,
    project_root: Path = PROJECT_ROOT,
) -> Path | None:
    row = connection.execute(
        """
        SELECT image_path
        FROM rendered_pages
        WHERE id = ? AND status = ?
        """,
        (rendered_page_id, RenderedPageStatus.RENDERED.value),
    ).fetchone()
    if row is None:
        return None

    image_path = _resolve_project_path(str(row["image_path"]), project_root)
    resolved_root = project_root.resolve()
    resolved_path = image_path.resolve()
    try:
        resolved_path.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError("Rendered page image path is outside the project root.") from exc

    if not resolved_path.is_file():
        return None
    return resolved_path


def _required_review_text(value: Any, field_name: str) -> str:
    text = str(value).strip()
    if not text:
        raise ValueError(f"{field_name} cannot be empty.")
    return text


def _optional_review_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _read_page_count_with_pymupdf(pdf_path: Path) -> int | None:
    pymupdf = _load_pymupdf()
    if pymupdf is None:
        return None

    with pymupdf.open(pdf_path) as document:
        return len(document)


def _read_page_count_with_pdfinfo(pdf_path: Path) -> int:
    pdfinfo_path = shutil.which("pdfinfo")
    if pdfinfo_path is None:
        raise RuntimeError("Install PyMuPDF or Poppler pdfinfo to read PDF page counts.")

    completed = subprocess.run(
        [pdfinfo_path, str(pdf_path)],
        check=False,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"Could not read PDF metadata for {pdf_path}: {completed.stderr.strip()}")

    for line in completed.stdout.splitlines():
        if line.startswith("Pages:"):
            return int(line.removeprefix("Pages:").strip())

    raise RuntimeError(f"Could not find page count in pdfinfo output for {pdf_path}.")


def _extract_with_page_text_extractor(
    connection: sqlite3.Connection,
    document: SourceDocument,
    pdf_path: Path,
    rendered_pages: list[RenderedPage],
    page_text_extractor: PageTextExtractor,
) -> list[ExtractedPage]:
    extracted_pages: list[ExtractedPage] = []
    for rendered_page in rendered_pages:
        try:
            raw_text = page_text_extractor(pdf_path, rendered_page.page_number) or ""
            cleaned_text = clean_extracted_pdf_text(raw_text)
            status = (
                ExtractedPageStatus.EXTRACTED
                if cleaned_text
                else ExtractedPageStatus.EMPTY
            )
            extracted_pages.append(
                _upsert_extracted_page(
                    connection,
                    document,
                    rendered_page,
                    raw_text,
                    cleaned_text,
                    status,
                    None,
                )
            )
        except Exception as exc:
            extracted_pages.append(
                _upsert_extracted_page(
                    connection,
                    document,
                    rendered_page,
                    "",
                    "",
                    ExtractedPageStatus.FAILED,
                    str(exc),
                )
            )
    return extracted_pages


def _extract_with_pdfplumber(
    connection: sqlite3.Connection,
    document: SourceDocument,
    pdf_path: Path,
    rendered_pages: list[RenderedPage],
) -> list[ExtractedPage]:
    try:
        pdfplumber = _require_pdfplumber()
        pdf_document = pdfplumber.open(pdf_path)
    except Exception as exc:
        return _record_failed_extracted_document_pages(
            connection,
            document,
            rendered_pages,
            str(exc),
        )

    extracted_pages: list[ExtractedPage] = []
    with pdf_document:
        for rendered_page in rendered_pages:
            try:
                page_index = rendered_page.page_number - 1
                if page_index < 0 or page_index >= len(pdf_document.pages):
                    raise IndexError(
                        f"PDF page {rendered_page.page_number} is outside the document page range."
                    )
                raw_text = pdf_document.pages[page_index].extract_text() or ""
                cleaned_text = clean_extracted_pdf_text(raw_text)
                status = (
                    ExtractedPageStatus.EXTRACTED
                    if cleaned_text
                    else ExtractedPageStatus.EMPTY
                )
                extracted_pages.append(
                    _upsert_extracted_page(
                        connection,
                        document,
                        rendered_page,
                        raw_text,
                        cleaned_text,
                        status,
                        None,
                    )
                )
            except Exception as exc:
                extracted_pages.append(
                    _upsert_extracted_page(
                        connection,
                        document,
                        rendered_page,
                        "",
                        "",
                        ExtractedPageStatus.FAILED,
                        str(exc),
                    )
                )
    return extracted_pages


def _record_failed_extracted_document_pages(
    connection: sqlite3.Connection,
    document: SourceDocument,
    rendered_pages: list[RenderedPage],
    error_message: str,
) -> list[ExtractedPage]:
    extracted_pages: list[ExtractedPage] = []
    for rendered_page in rendered_pages:
        extracted_pages.append(
            _upsert_extracted_page(
                connection,
                document,
                rendered_page,
                "",
                "",
                ExtractedPageStatus.FAILED,
                error_message,
            )
        )
    return extracted_pages


def _project_relative_path(path: Path, project_root: Path) -> str:
    absolute_path = path if path.is_absolute() else Path.cwd() / path
    absolute_root = project_root if project_root.is_absolute() else Path.cwd() / project_root
    try:
        return absolute_path.relative_to(absolute_root).as_posix()
    except ValueError:
        return absolute_path.as_posix()


def _document_filename(path: Path) -> str:
    if path.is_symlink():
        return path.resolve().name
    return path.name


def _render_with_page_renderer(
    connection: sqlite3.Connection,
    document: SourceDocument,
    pdf_path: Path,
    output_root: Path,
    dpi: int,
    page_renderer: PageRenderer,
    project_root: Path,
) -> list[RenderedPage]:
    rendered_pages: list[RenderedPage] = []
    for page_number in range(1, document.page_count + 1):
        output_path = _rendered_page_output_path(document, output_root, page_number)
        try:
            image = page_renderer(pdf_path, page_number, output_path, dpi)
            rendered_pages.append(
                _upsert_rendered_page(
                    connection,
                    document,
                    page_number,
                    output_path,
                    project_root,
                    image.width_px,
                    image.height_px,
                    RenderedPageStatus.RENDERED,
                    None,
                )
            )
        except Exception as exc:
            rendered_pages.append(
                _upsert_rendered_page(
                    connection,
                    document,
                    page_number,
                    output_path,
                    project_root,
                    0,
                    0,
                    RenderedPageStatus.FAILED,
                    str(exc),
                )
            )
    return rendered_pages


def _render_with_pymupdf(
    connection: sqlite3.Connection,
    document: SourceDocument,
    pdf_path: Path,
    output_root: Path,
    dpi: int,
    project_root: Path,
) -> list[RenderedPage]:
    try:
        pymupdf = _require_pymupdf()
        pdf_document = pymupdf.open(pdf_path)
    except Exception as exc:
        return _record_failed_document_pages(
            connection,
            document,
            output_root,
            project_root,
            str(exc),
        )

    rendered_pages: list[RenderedPage] = []
    with pdf_document:
        for page_number in range(1, document.page_count + 1):
            output_path = _rendered_page_output_path(document, output_root, page_number)
            try:
                page = pdf_document.load_page(page_number - 1)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                pixmap = page.get_pixmap(dpi=dpi)
                pixmap.save(output_path)
                rendered_pages.append(
                    _upsert_rendered_page(
                        connection,
                        document,
                        page_number,
                        output_path,
                        project_root,
                        int(pixmap.width),
                        int(pixmap.height),
                        RenderedPageStatus.RENDERED,
                        None,
                    )
                )
            except Exception as exc:
                rendered_pages.append(
                    _upsert_rendered_page(
                        connection,
                        document,
                        page_number,
                        output_path,
                        project_root,
                        0,
                        0,
                        RenderedPageStatus.FAILED,
                        str(exc),
                    )
                )
    return rendered_pages


def _record_failed_document_pages(
    connection: sqlite3.Connection,
    document: SourceDocument,
    output_root: Path,
    project_root: Path,
    error_message: str,
) -> list[RenderedPage]:
    rendered_pages: list[RenderedPage] = []
    for page_number in range(1, document.page_count + 1):
        output_path = _rendered_page_output_path(document, output_root, page_number)
        rendered_pages.append(
            _upsert_rendered_page(
                connection,
                document,
                page_number,
                output_path,
                project_root,
                0,
                0,
                RenderedPageStatus.FAILED,
                error_message,
            )
        )
    return rendered_pages


def _upsert_rendered_page(
    connection: sqlite3.Connection,
    document: SourceDocument,
    page_number: int,
    output_path: Path,
    project_root: Path,
    width_px: int,
    height_px: int,
    status: RenderedPageStatus,
    error_message: str | None,
) -> RenderedPage:
    image_path = _project_relative_path(output_path, project_root)
    connection.execute(
        """
        INSERT INTO rendered_pages (
            source_document_id,
            page_number,
            image_path,
            width_px,
            height_px,
            status,
            error_message
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(source_document_id, page_number) DO UPDATE SET
            image_path = excluded.image_path,
            width_px = excluded.width_px,
            height_px = excluded.height_px,
            status = excluded.status,
            error_message = excluded.error_message,
            updated_at = datetime('now')
        """,
        (
            document.id,
            page_number,
            image_path,
            width_px,
            height_px,
            status.value,
            error_message,
        ),
    )
    row = connection.execute(
        """
        SELECT *
        FROM rendered_pages
        WHERE source_document_id = ? AND page_number = ?
        """,
        (document.id, page_number),
    ).fetchone()
    return _rendered_page_from_row(row)


def _upsert_extracted_page(
    connection: sqlite3.Connection,
    document: SourceDocument,
    rendered_page: RenderedPage,
    raw_text: str,
    cleaned_text: str,
    status: ExtractedPageStatus,
    error_message: str | None,
) -> ExtractedPage:
    connection.execute(
        """
        INSERT INTO extracted_pages (
            source_document_id,
            rendered_page_id,
            page_number,
            raw_text,
            cleaned_text,
            status,
            error_message
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(source_document_id, page_number) DO UPDATE SET
            rendered_page_id = excluded.rendered_page_id,
            raw_text = excluded.raw_text,
            cleaned_text = excluded.cleaned_text,
            status = excluded.status,
            error_message = excluded.error_message,
            updated_at = datetime('now')
        """,
        (
            document.id,
            rendered_page.id,
            rendered_page.page_number,
            raw_text,
            cleaned_text,
            status.value,
            error_message,
        ),
    )
    row = connection.execute(
        """
        SELECT *
        FROM extracted_pages
        WHERE source_document_id = ? AND page_number = ?
        """,
        (document.id, rendered_page.page_number),
    ).fetchone()
    return _extracted_page_from_row(row)


def _rendered_page_output_path(
    document: SourceDocument,
    output_root: Path,
    page_number: int,
) -> Path:
    document_slug = _slugify(document.display_name or Path(document.filename).stem)
    return output_root / f"source-{document.id}-{document_slug}" / f"page-{page_number:04d}.png"


def _resolve_output_dir(output_dir: Path | str | None, project_root: Path) -> Path:
    if output_dir is None:
        return DEFAULT_RENDERED_PAGES_DIR
    return _resolve_project_path(output_dir, project_root)


def _resolve_project_path(path: Path | str, project_root: Path) -> Path:
    resolved = Path(path)
    if not resolved.is_absolute():
        resolved = project_root / resolved
    return resolved


def _slugify(value: str) -> str:
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_value).strip("-").lower()
    return slug or "document"


def _load_pymupdf() -> Any | None:
    try:
        import pymupdf

        return pymupdf
    except ModuleNotFoundError:
        try:
            import fitz

            return fitz
        except ModuleNotFoundError:
            return None


def _require_pymupdf() -> Any:
    pymupdf = _load_pymupdf()
    if pymupdf is None:
        raise RuntimeError("Install PyMuPDF to render PDF pages.")
    return pymupdf


def _load_pdfplumber() -> Any | None:
    try:
        import pdfplumber

        return pdfplumber
    except ModuleNotFoundError:
        return None


def _require_pdfplumber() -> Any:
    pdfplumber = _load_pdfplumber()
    if pdfplumber is None:
        raise RuntimeError("Install pdfplumber to extract PDF page text.")
    return pdfplumber


def _collapse_spaced_letters(line: str) -> str:
    tokens = line.split(" ")
    collapsed: list[str] = []
    letter_buffer: list[str] = []

    def flush_letters() -> None:
        if len(letter_buffer) >= 4:
            collapsed.append("".join(letter_buffer))
        else:
            collapsed.extend(letter_buffer)
        letter_buffer.clear()

    for token in tokens:
        if len(token) == 1 and token.isalpha():
            letter_buffer.append(token)
            continue

        flush_letters()
        collapsed.append(token)

    flush_letters()
    return " ".join(collapsed)


def _clean_pdf_text_line(raw_line: str) -> str:
    stripped = re.sub(r"[\t\f\v]+", " ", raw_line).strip()
    if not stripped:
        return ""

    chunks = re.split(r" {2,}", stripped)
    cleaned_chunks: list[str] = []
    for chunk in chunks:
        normalized_chunk = re.sub(r" +", " ", chunk).strip()
        if normalized_chunk:
            cleaned_chunks.append(_collapse_spaced_letters(normalized_chunk))
    return " ".join(cleaned_chunks)


def _find_extracted_page_link(
    connection: sqlite3.Connection,
    source_document_id: int,
    source_page: int,
) -> sqlite3.Row | None:
    return connection.execute(
        """
        SELECT id, rendered_page_id
        FROM extracted_pages
        WHERE source_document_id = ? AND page_number = ?
        """,
        (source_document_id, source_page),
    ).fetchone()


def _get_extracted_knowledge_item(
    connection: sqlite3.Connection,
    item_id: int,
) -> ExtractedKnowledgeItem:
    row = connection.execute(
        """
        SELECT
            extracted_knowledge_items.*,
            source_documents.display_name AS source_document_name,
            rendered_pages.image_path AS rendered_page_image_path
        FROM extracted_knowledge_items
        JOIN source_documents
            ON source_documents.id = extracted_knowledge_items.source_document_id
        LEFT JOIN rendered_pages
            ON rendered_pages.id = extracted_knowledge_items.rendered_page_id
        WHERE extracted_knowledge_items.id = ?
        """,
        (item_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"Extracted knowledge item {item_id} does not exist.")
    return _extracted_knowledge_item_from_row(row)


def _metadata_from_json(value: str) -> dict[str, Any]:
    decoded = json.loads(value or "{}")
    if isinstance(decoded, dict):
        return decoded
    return {}


def _source_document_from_row(row: sqlite3.Row) -> SourceDocument:
    return SourceDocument(
        id=int(row["id"]),
        filename=str(row["filename"]),
        display_name=str(row["display_name"]),
        file_path=str(row["file_path"]),
        version=str(row["version"]),
        page_count=int(row["page_count"]),
        file_size_bytes=int(row["file_size_bytes"]),
        status=SourceDocumentStatus(str(row["status"])),
    )


def _rendered_page_from_row(row: sqlite3.Row) -> RenderedPage:
    return RenderedPage(
        id=int(row["id"]),
        source_document_id=int(row["source_document_id"]),
        page_number=int(row["page_number"]),
        image_path=str(row["image_path"]),
        width_px=int(row["width_px"]),
        height_px=int(row["height_px"]),
        status=RenderedPageStatus(str(row["status"])),
        error_message=row["error_message"],
    )


def _extracted_page_from_row(row: sqlite3.Row) -> ExtractedPage:
    rendered_page_id = row["rendered_page_id"]
    return ExtractedPage(
        id=int(row["id"]),
        source_document_id=int(row["source_document_id"]),
        rendered_page_id=int(rendered_page_id) if rendered_page_id is not None else None,
        page_number=int(row["page_number"]),
        raw_text=str(row["raw_text"]),
        cleaned_text=str(row["cleaned_text"]),
        status=ExtractedPageStatus(str(row["status"])),
        error_message=row["error_message"],
    )


def _extracted_knowledge_item_from_row(row: sqlite3.Row) -> ExtractedKnowledgeItem:
    extracted_page_id = row["extracted_page_id"]
    rendered_page_id = row["rendered_page_id"]
    return ExtractedKnowledgeItem(
        id=int(row["id"]),
        source_document_id=int(row["source_document_id"]),
        extracted_page_id=int(extracted_page_id) if extracted_page_id is not None else None,
        rendered_page_id=int(rendered_page_id) if rendered_page_id is not None else None,
        source_page=int(row["source_page"]),
        item_type=KnowledgeItemType(str(row["item_type"])),
        status=KnowledgeItemStatus(str(row["status"])),
        title=str(row["title"]),
        body=str(row["body"]),
        source_quote=row["source_quote"],
        review_notes=row["review_notes"],
        source_document_name=row["source_document_name"],
        rendered_page_image_path=row["rendered_page_image_path"],
        metadata=_metadata_from_json(str(row["metadata_json"])),
    )


def _knowledge_review_issue_from_item(
    item: ExtractedKnowledgeItem,
    *,
    issue_type: KnowledgeReviewIssueType,
    severity: KnowledgeReviewIssueSeverity,
    title: str,
    message: str,
    related_item_ids: list[int] | None = None,
) -> KnowledgeReviewIssue:
    return KnowledgeReviewIssue(
        issue_type=issue_type,
        severity=severity,
        title=title,
        message=message,
        item_id=item.id,
        item_title=item.title,
        item_type=item.item_type,
        status=item.status,
        source_document_name=item.source_document_name,
        source_page=item.source_page,
        related_item_ids=related_item_ids or [],
    )


def _normalized_review_text(value: str | None) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def _duplicate_approved_title_groups(
    items: list[ExtractedKnowledgeItem],
) -> list[list[ExtractedKnowledgeItem]]:
    groups: dict[str, list[ExtractedKnowledgeItem]] = {}
    for item in items:
        key = _duplicate_title_key(item.title)
        if key:
            groups.setdefault(key, []).append(item)
    return [group for group in groups.values() if len(group) > 1]


def _duplicate_title_key(title: str) -> str:
    normalized = unicodedata.normalize("NFKD", title.casefold())
    ascii_title = "".join(character for character in normalized if not unicodedata.combining(character))
    return re.sub(r"[^a-z0-9]+", " ", ascii_title).strip()
