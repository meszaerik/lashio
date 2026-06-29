from collections.abc import Callable
from pathlib import Path
import shutil
import sqlite3
import subprocess

from app.database import PROJECT_ROOT
from app.models import SourceDocument, SourceDocumentMetadata, SourceDocumentStatus


DEFAULT_SOURCE_DIR = PROJECT_ROOT / "knowledge" / "sources"
MetadataReader = Callable[[Path], SourceDocumentMetadata]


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


def _read_page_count_with_pymupdf(pdf_path: Path) -> int | None:
    try:
        import fitz
    except ModuleNotFoundError:
        return None

    with fitz.open(pdf_path) as document:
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
