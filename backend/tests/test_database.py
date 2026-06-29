from pathlib import Path

from app.database import BASE_TABLES, connect, initialize_database, table_counts
from app.knowledge import (
    RenderedPageImage,
    list_rendered_pages,
    list_source_documents,
    register_source_documents,
    render_registered_source_documents,
)
from app.models import RenderedPageStatus, SourceDocumentMetadata, SourceDocumentStatus


def test_initialize_database_creates_schema_and_demo_data(tmp_path: Path) -> None:
    database_path = tmp_path / "dreamlashes.sqlite3"
    database_url = f"sqlite:///{database_path}"

    created_path = initialize_database(database_url, seed_demo=True)

    assert created_path == database_path
    assert database_path.exists()

    connection = connect(database_url)
    try:
        table_rows = connection.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        ).fetchall()
        table_names = {row["name"] for row in table_rows}

        assert set(BASE_TABLES).issubset(table_names)

        demo_user = connection.execute(
            "SELECT name, email FROM users WHERE email = ?",
            ("demo@dreamlashes.local",),
        ).fetchone()
        demo_client = connection.execute(
            """
            SELECT clients.name AS client_name, workspaces.name AS workspace_name
            FROM clients
            JOIN workspaces ON workspaces.id = clients.workspace_id
            WHERE clients.name = ?
            """,
            ("Demo Vendeg",),
        ).fetchone()
        counts = table_counts(connection)
    finally:
        connection.close()

    assert demo_user["name"] == "Demo Szakember"
    assert demo_client["workspace_name"] == "Dreamlashes Demo Studio"
    assert counts["users"] == 1
    assert counts["clients"] == 1
    assert counts["knowledge_items"] == 1


def test_database_seed_is_idempotent(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"

    initialize_database(database_url, seed_demo=True)
    initialize_database(database_url, seed_demo=True)

    connection = connect(database_url)
    try:
        counts = table_counts(connection)
    finally:
        connection.close()

    assert counts["users"] == 1
    assert counts["workspaces"] == 1
    assert counts["clients"] == 1


def test_register_source_documents_stores_pdf_metadata(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    source_dir = tmp_path / "knowledge" / "sources"
    source_dir.mkdir(parents=True)
    first_pdf = source_dir / "Alap oktatas.pdf"
    second_pdf = source_dir / "Wet KimK.pdf"
    first_pdf.write_bytes(b"%PDF-1.4 first")
    second_pdf.write_bytes(b"%PDF-1.4 second")

    initialize_database(database_url)

    def fake_metadata_reader(pdf_path: Path) -> SourceDocumentMetadata:
        page_counts = {
            "Alap oktatas.pdf": 12,
            "Wet KimK.pdf": 7,
        }
        return SourceDocumentMetadata(
            page_count=page_counts[pdf_path.name],
            file_size_bytes=pdf_path.stat().st_size,
        )

    connection = connect(database_url)
    try:
        registered = register_source_documents(
            connection,
            source_dir,
            metadata_reader=fake_metadata_reader,
            project_root=tmp_path,
        )
        listed = list_source_documents(connection, status=SourceDocumentStatus.REGISTERED)
    finally:
        connection.close()

    assert [document.filename for document in registered] == ["Alap oktatas.pdf", "Wet KimK.pdf"]
    assert [document.page_count for document in listed] == [12, 7]
    assert listed[0].file_path == "knowledge/sources/Alap oktatas.pdf"
    assert listed[0].status == SourceDocumentStatus.REGISTERED


def test_register_source_documents_is_idempotent(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    source_dir = tmp_path / "knowledge" / "sources"
    source_dir.mkdir(parents=True)
    source_pdf = source_dir / "Fox eyeliner.pdf"
    source_pdf.write_bytes(b"%PDF-1.4")

    initialize_database(database_url)

    connection = connect(database_url)
    try:
        register_source_documents(
            connection,
            source_dir,
            metadata_reader=lambda path: SourceDocumentMetadata(page_count=5, file_size_bytes=100),
            project_root=tmp_path,
        )
        register_source_documents(
            connection,
            source_dir,
            metadata_reader=lambda path: SourceDocumentMetadata(page_count=6, file_size_bytes=120),
            project_root=tmp_path,
        )
        documents = list_source_documents(connection)
        counts = table_counts(connection)
    finally:
        connection.close()

    assert len(documents) == 1
    assert documents[0].page_count == 6
    assert documents[0].file_size_bytes == 120
    assert counts["source_documents"] == 1


def test_render_registered_source_documents_stores_page_records(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    source_dir = tmp_path / "knowledge" / "sources"
    output_dir = tmp_path / "data" / "rendered-pages"
    source_dir.mkdir(parents=True)
    source_pdf = source_dir / "Alap oktatas.pdf"
    source_pdf.write_bytes(b"%PDF-1.4")

    initialize_database(database_url)

    def fake_renderer(
        pdf_path: Path,
        page_number: int,
        output_path: Path,
        dpi: int,
    ) -> RenderedPageImage:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(f"{pdf_path.name}:{page_number}:{dpi}".encode())
        return RenderedPageImage(width_px=page_number * 100, height_px=page_number * 200)

    connection = connect(database_url)
    try:
        register_source_documents(
            connection,
            source_dir,
            metadata_reader=lambda path: SourceDocumentMetadata(page_count=2, file_size_bytes=100),
            project_root=tmp_path,
        )
        rendered = render_registered_source_documents(
            connection,
            output_dir,
            dpi=144,
            page_renderer=fake_renderer,
            project_root=tmp_path,
        )
        listed = list_rendered_pages(connection)
    finally:
        connection.close()

    assert len(rendered) == 2
    assert [page.page_number for page in listed] == [1, 2]
    assert [page.status for page in listed] == [
        RenderedPageStatus.RENDERED,
        RenderedPageStatus.RENDERED,
    ]
    assert listed[0].image_path == "data/rendered-pages/source-1-alap-oktatas/page-0001.png"
    assert listed[0].width_px == 100
    assert listed[1].height_px == 400
    assert (tmp_path / listed[0].image_path).exists()


def test_render_registered_source_documents_is_idempotent(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    source_dir = tmp_path / "knowledge" / "sources"
    output_dir = tmp_path / "data" / "rendered-pages"
    source_dir.mkdir(parents=True)
    source_pdf = source_dir / "Wet KimK.pdf"
    source_pdf.write_bytes(b"%PDF-1.4")
    render_width = 100

    initialize_database(database_url)

    def fake_renderer(
        pdf_path: Path,
        page_number: int,
        output_path: Path,
        dpi: int,
    ) -> RenderedPageImage:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(f"{render_width}:{page_number}".encode())
        return RenderedPageImage(width_px=render_width + page_number, height_px=200)

    connection = connect(database_url)
    try:
        register_source_documents(
            connection,
            source_dir,
            metadata_reader=lambda path: SourceDocumentMetadata(page_count=2, file_size_bytes=100),
            project_root=tmp_path,
        )
        render_registered_source_documents(
            connection,
            output_dir,
            page_renderer=fake_renderer,
            project_root=tmp_path,
        )
        render_width = 300
        render_registered_source_documents(
            connection,
            output_dir,
            page_renderer=fake_renderer,
            project_root=tmp_path,
        )
        rendered_pages = list_rendered_pages(connection)
        counts = table_counts(connection)
    finally:
        connection.close()

    assert counts["rendered_pages"] == 2
    assert [page.width_px for page in rendered_pages] == [301, 302]


def test_render_registered_source_documents_marks_failed_pages(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    source_dir = tmp_path / "knowledge" / "sources"
    output_dir = tmp_path / "data" / "rendered-pages"
    source_dir.mkdir(parents=True)
    source_pdf = source_dir / "Fox eyeliner.pdf"
    source_pdf.write_bytes(b"%PDF-1.4")

    initialize_database(database_url)

    def fake_renderer(
        pdf_path: Path,
        page_number: int,
        output_path: Path,
        dpi: int,
    ) -> RenderedPageImage:
        if page_number == 2:
            raise RuntimeError("page 2 could not be rendered")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"ok")
        return RenderedPageImage(width_px=100, height_px=200)

    connection = connect(database_url)
    try:
        register_source_documents(
            connection,
            source_dir,
            metadata_reader=lambda path: SourceDocumentMetadata(page_count=3, file_size_bytes=100),
            project_root=tmp_path,
        )
        render_registered_source_documents(
            connection,
            output_dir,
            page_renderer=fake_renderer,
            project_root=tmp_path,
        )
        rendered_pages = list_rendered_pages(connection)
    finally:
        connection.close()

    assert [page.status for page in rendered_pages] == [
        RenderedPageStatus.RENDERED,
        RenderedPageStatus.FAILED,
        RenderedPageStatus.RENDERED,
    ]
    assert rendered_pages[1].width_px == 0
    assert rendered_pages[1].height_px == 0
    assert rendered_pages[1].error_message == "page 2 could not be rendered"
