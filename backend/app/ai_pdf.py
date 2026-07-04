from collections.abc import Callable, Sequence
from dataclasses import dataclass
import base64
import mimetypes
from pathlib import Path
import sqlite3
from typing import Any

from app.ai import AIClient
from app.config import get_settings
from app.database import PROJECT_ROOT, connect, database_path_from_url
from app.knowledge import create_extracted_knowledge_item, get_rendered_page_image_path
from app.models import (
    AIPDFPageAnalysisOutput,
    AIPDFPageAnalysisRequest,
    AIPDFPageAnalysisResponse,
    AIUsageContext,
    AIUsageFeature,
    ExtractedKnowledgeItem,
    KnowledgeItemStatus,
    RenderedPageStatus,
)


AIClientFactory = Callable[[], AIClient]


class PDFPageAnalysisNotFoundError(ValueError):
    pass


@dataclass(frozen=True)
class PDFPageAnalysisContext:
    rendered_page_id: int
    source_document_id: int
    source_document_name: str
    source_page: int
    image_path: Path
    extracted_page_id: int | None
    extracted_text: str


PDF_PAGE_ANALYSIS_SYSTEM_PROMPT = (
    "Te a Dreamlashes ONE szakmai tudaskinyero AI modulja vagy. "
    "Egy szempilla styling oktatasi PDF oldal szoveget es renderelt kepet kapsz. "
    "Csak a megadott oldalbol dolgozz, ne talalj ki forrast. "
    "Strukturaltan nyerj ki styling szabalyokat, szemforma szabalyokat, lashmap "
    "mintakat, iv ajanlasokat es szakmai figyelmezteteseket. "
    "Csak onallo, szakmailag alkalmazhato allitast tegyel a findings listaba. "
    "Cimlapbol, tartalomjegyzekbol, fejezetlistabol, oldalszambol, dekoraciobol vagy "
    "puszta temamegjelolesbol ne hozz letre tudaselemet. "
    "Ha az oldalon nincs konkret szakmai szabaly, a findings legyen ures. "
    "Ne hozz letre olyan warning elemet, amely csak azt mondja, hogy nincs kinyerheto "
    "tartalom; warning csak valodi szakmai ovatositas vagy kontraindikacio lehet. "
    "A findings mezoben csak ezek az item_type ertekek szerepelhetnek: "
    "styling_rule, eye_shape_rule, lashmap_pattern, curl_recommendation, warning. "
    "Ha latsz lashmapot, zonat, hosszt, ivet, diagramot vagy abrat, jelold a "
    "has_lashmap_diagram mezoben. "
    "A valasz magyar legyen, rovid, szakmai, es emberi jovahagyasra alkalmas."
)


def create_pdf_analysis_ai_client() -> AIClient:
    return AIClient(model=get_settings().openai_pdf_analysis_model)


def run_pdf_page_analysis(
    rendered_page_id: int,
    payload: AIPDFPageAnalysisRequest,
    *,
    client_factory: AIClientFactory = create_pdf_analysis_ai_client,
) -> AIPDFPageAnalysisResponse:
    connection = connect()
    try:
        return analyze_pdf_page(
            connection,
            rendered_page_id,
            payload,
            client_factory=client_factory,
        )
    finally:
        connection.close()


def analyze_pdf_page(
    connection: sqlite3.Connection,
    rendered_page_id: int,
    payload: AIPDFPageAnalysisRequest,
    *,
    client_factory: AIClientFactory = create_pdf_analysis_ai_client,
    project_roots: Sequence[Path] | None = None,
) -> AIPDFPageAnalysisResponse:
    context = _get_pdf_page_analysis_context(
        connection,
        rendered_page_id,
        project_roots=project_roots,
    )
    image_data_url = _image_data_url(context.image_path)
    client = client_factory()
    analysis = client.parse_structured_response(
        response_model=AIPDFPageAnalysisOutput,
        system_prompt=PDF_PAGE_ANALYSIS_SYSTEM_PROMPT,
        user_prompt=_build_pdf_page_user_content(
            context,
            image_data_url=image_data_url,
            image_detail=payload.image_detail,
        ),
        usage_context=AIUsageContext(
            workspace_id=payload.workspace_id,
            user_id=payload.user_id,
            feature=AIUsageFeature.PDF_PAGE_ANALYSIS,
            metadata={
                "rendered_page_id": context.rendered_page_id,
                "source_document_id": context.source_document_id,
                "source_page": context.source_page,
                "image_detail": payload.image_detail,
            },
        ),
    )
    extracted_items = _create_extracted_items_from_analysis(
        connection,
        context,
        analysis,
        model=client.model,
    )
    return AIPDFPageAnalysisResponse(
        source_document_id=context.source_document_id,
        source_document_name=context.source_document_name,
        rendered_page_id=context.rendered_page_id,
        extracted_page_id=context.extracted_page_id,
        source_page=context.source_page,
        image_detail=payload.image_detail,
        summary=analysis.summary,
        has_lashmap_diagram=analysis.has_lashmap_diagram,
        diagram_notes=analysis.diagram_notes,
        extracted_items=extracted_items,
        warnings=analysis.warnings,
    )


def _get_pdf_page_analysis_context(
    connection: sqlite3.Connection,
    rendered_page_id: int,
    *,
    project_roots: Sequence[Path] | None,
) -> PDFPageAnalysisContext:
    row = connection.execute(
        """
        SELECT
            rendered_pages.id AS rendered_page_id,
            rendered_pages.page_number,
            rendered_pages.status AS rendered_page_status,
            source_documents.id AS source_document_id,
            source_documents.display_name AS source_document_name,
            extracted_pages.id AS extracted_page_id,
            extracted_pages.raw_text,
            extracted_pages.cleaned_text
        FROM rendered_pages
        JOIN source_documents
            ON source_documents.id = rendered_pages.source_document_id
        LEFT JOIN extracted_pages
            ON extracted_pages.source_document_id = rendered_pages.source_document_id
           AND extracted_pages.page_number = rendered_pages.page_number
        WHERE rendered_pages.id = ?
        """,
        (rendered_page_id,),
    ).fetchone()
    if row is None:
        raise PDFPageAnalysisNotFoundError(
            f"Rendered page {rendered_page_id} does not exist."
        )
    if str(row["rendered_page_status"]) != RenderedPageStatus.RENDERED.value:
        raise PDFPageAnalysisNotFoundError(
            f"Rendered page {rendered_page_id} is not available for AI analysis."
        )

    image_path = _find_rendered_page_image_path(
        connection,
        rendered_page_id,
        project_roots=project_roots,
    )
    if image_path is None:
        raise PDFPageAnalysisNotFoundError(
            f"Rendered page image {rendered_page_id} does not exist."
        )

    extracted_page_id = row["extracted_page_id"]
    extracted_text = str(row["cleaned_text"] or row["raw_text"] or "").strip()
    return PDFPageAnalysisContext(
        rendered_page_id=int(row["rendered_page_id"]),
        source_document_id=int(row["source_document_id"]),
        source_document_name=str(row["source_document_name"]),
        source_page=int(row["page_number"]),
        image_path=image_path,
        extracted_page_id=int(extracted_page_id) if extracted_page_id is not None else None,
        extracted_text=extracted_text,
    )


def _find_rendered_page_image_path(
    connection: sqlite3.Connection,
    rendered_page_id: int,
    *,
    project_roots: Sequence[Path] | None,
) -> Path | None:
    roots = tuple(project_roots) if project_roots is not None else _candidate_project_roots()
    for project_root in roots:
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


def _image_data_url(image_path: Path) -> str:
    mime_type = mimetypes.guess_type(image_path.name)[0] or "image/png"
    encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def _build_pdf_page_user_content(
    context: PDFPageAnalysisContext,
    *,
    image_data_url: str,
    image_detail: str,
) -> list[dict[str, Any]]:
    extracted_text = context.extracted_text or "[Nincs kinyert szoveg ezen az oldalon.]"
    task_text = (
        f"Forras PDF: {context.source_document_name}\n"
        f"Forras dokumentum ID: {context.source_document_id}\n"
        f"Forras oldalszam: {context.source_page}\n"
        f"Rendered page ID: {context.rendered_page_id}\n\n"
        "Kinyert oldalszoveg:\n"
        "---\n"
        f"{extracted_text}\n"
        "---\n\n"
        "Feladat: nyerd ki az oldalon talalhato szakmai tudaselemeket. "
        "Minden finding legyen onallo, ellenorizheto allitas. "
        "Ha a szovegben talalsz rovid bizonyito idezetet, tedd a source_quote mezobe. "
        "Ha csak az abran latszik az informacio, a source_quote lehet null."
    )
    return [
        {"type": "input_text", "text": task_text},
        {"type": "input_image", "image_url": image_data_url, "detail": image_detail},
    ]


def _create_extracted_items_from_analysis(
    connection: sqlite3.Connection,
    context: PDFPageAnalysisContext,
    analysis: AIPDFPageAnalysisOutput,
    *,
    model: str,
) -> list[ExtractedKnowledgeItem]:
    extracted_items: list[ExtractedKnowledgeItem] = []
    for finding in analysis.findings:
        extracted_items.append(
            create_extracted_knowledge_item(
                connection,
                source_document_id=context.source_document_id,
                source_page=context.source_page,
                item_type=finding.item_type,
                title=finding.title,
                body=finding.body,
                status=KnowledgeItemStatus.PENDING_REVIEW,
                extracted_page_id=context.extracted_page_id,
                rendered_page_id=context.rendered_page_id,
                source_quote=finding.source_quote,
                metadata={
                    "ai_generated": True,
                    "feature": AIUsageFeature.PDF_PAGE_ANALYSIS.value,
                    "model": model,
                    "confidence": finding.confidence,
                    "has_lashmap_diagram": analysis.has_lashmap_diagram,
                    "diagram_notes": analysis.diagram_notes,
                    "rendered_page_id": context.rendered_page_id,
                },
            )
        )
    return extracted_items
