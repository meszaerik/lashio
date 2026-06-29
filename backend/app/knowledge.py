from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
from typing import Any
import unicodedata

from app.database import PROJECT_ROOT
from app.models import (
    RenderedPage,
    RenderedPageStatus,
    SourceDocument,
    SourceDocumentMetadata,
    SourceDocumentStatus,
)


DEFAULT_SOURCE_DIR = PROJECT_ROOT / "knowledge" / "sources"
DEFAULT_RENDERED_PAGES_DIR = PROJECT_ROOT / "data" / "rendered-pages"
MetadataReader = Callable[[Path], SourceDocumentMetadata]
PageRenderer = Callable[[Path, int, Path, int], "RenderedPageImage"]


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
