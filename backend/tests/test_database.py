from pathlib import Path

from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import BASE_TABLES, connect, initialize_database, table_counts
from app.knowledge import (
    RenderedPageImage,
    create_extracted_knowledge_item,
    extract_registered_source_page_texts,
    list_extracted_knowledge_items,
    list_extracted_pages,
    list_rendered_pages,
    list_source_documents,
    register_source_documents,
    render_registered_source_documents,
)
from app.main import create_app
from app.models import (
    ExtractedPageStatus,
    KnowledgeItemStatus,
    KnowledgeItemType,
    RenderedPageStatus,
    SourceDocumentMetadata,
    SourceDocumentStatus,
)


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


def test_extract_registered_source_page_texts_stores_page_text_and_render_link(
    tmp_path: Path,
) -> None:
    database_url = _prepare_rendered_source_document(tmp_path, page_count=2)

    def fake_text_extractor(pdf_path: Path, page_number: int) -> str:
        page_texts = {
            1: "S T Y L I N G\n\n  sok    hezag",
            2: "Masodik oldal",
        }
        return page_texts[page_number]

    connection = connect(database_url)
    try:
        extracted = extract_registered_source_page_texts(
            connection,
            page_text_extractor=fake_text_extractor,
            project_root=tmp_path,
        )
        listed = list_extracted_pages(connection)
        first_page_with_image = connection.execute(
            """
            SELECT extracted_pages.cleaned_text, rendered_pages.image_path
            FROM extracted_pages
            JOIN rendered_pages ON rendered_pages.id = extracted_pages.rendered_page_id
            WHERE extracted_pages.page_number = 1
            """
        ).fetchone()
    finally:
        connection.close()

    assert len(extracted) == 2
    assert [page.page_number for page in listed] == [1, 2]
    assert listed[0].cleaned_text == "STYLING\nsok hezag"
    assert listed[0].status == ExtractedPageStatus.EXTRACTED
    assert listed[0].rendered_page_id is not None
    assert first_page_with_image["cleaned_text"] == "STYLING\nsok hezag"
    assert first_page_with_image["image_path"].endswith("page-0001.png")


def test_extract_registered_source_page_texts_marks_empty_pages(tmp_path: Path) -> None:
    database_url = _prepare_rendered_source_document(tmp_path, page_count=1)

    connection = connect(database_url)
    try:
        extract_registered_source_page_texts(
            connection,
            page_text_extractor=lambda pdf_path, page_number: " \n\t ",
            project_root=tmp_path,
        )
        extracted_pages = list_extracted_pages(connection)
    finally:
        connection.close()

    assert len(extracted_pages) == 1
    assert extracted_pages[0].raw_text == " \n\t "
    assert extracted_pages[0].cleaned_text == ""
    assert extracted_pages[0].status == ExtractedPageStatus.EMPTY


def test_extract_registered_source_page_texts_is_idempotent(tmp_path: Path) -> None:
    database_url = _prepare_rendered_source_document(tmp_path, page_count=1)
    page_text = "Elso verzio"

    def fake_text_extractor(pdf_path: Path, page_number: int) -> str:
        return page_text

    connection = connect(database_url)
    try:
        extract_registered_source_page_texts(
            connection,
            page_text_extractor=fake_text_extractor,
            project_root=tmp_path,
        )
        page_text = "Frissitett verzio"
        extract_registered_source_page_texts(
            connection,
            page_text_extractor=fake_text_extractor,
            project_root=tmp_path,
        )
        extracted_pages = list_extracted_pages(connection)
        counts = table_counts(connection)
    finally:
        connection.close()

    assert counts["extracted_pages"] == 1
    assert extracted_pages[0].raw_text == "Frissitett verzio"
    assert extracted_pages[0].cleaned_text == "Frissitett verzio"


def test_extract_registered_source_page_texts_marks_failed_pages(tmp_path: Path) -> None:
    database_url = _prepare_rendered_source_document(tmp_path, page_count=3)

    def fake_text_extractor(pdf_path: Path, page_number: int) -> str:
        if page_number == 2:
            raise RuntimeError("page 2 text could not be extracted")
        return f"page {page_number}"

    connection = connect(database_url)
    try:
        extract_registered_source_page_texts(
            connection,
            page_text_extractor=fake_text_extractor,
            project_root=tmp_path,
        )
        extracted_pages = list_extracted_pages(connection)
    finally:
        connection.close()

    assert [page.status for page in extracted_pages] == [
        ExtractedPageStatus.EXTRACTED,
        ExtractedPageStatus.FAILED,
        ExtractedPageStatus.EXTRACTED,
    ]
    assert extracted_pages[1].raw_text == ""
    assert extracted_pages[1].cleaned_text == ""
    assert extracted_pages[1].error_message == "page 2 text could not be extracted"


def test_create_extracted_knowledge_item_preserves_source_page_links(tmp_path: Path) -> None:
    database_url = _prepare_rendered_source_document(tmp_path, page_count=1)

    connection = connect(database_url)
    try:
        extract_registered_source_page_texts(
            connection,
            page_text_extractor=lambda pdf_path, page_number: "Cat eye rovid belso ivvel.",
            project_root=tmp_path,
        )
        document = list_source_documents(connection)[0]
        item = create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=1,
            item_type=KnowledgeItemType.STYLING_RULE,
            title="Cat eye alap szabaly",
            body="A cat eye kulso iranyba nyujtja a tekintetet.",
            source_quote="Cat eye rovid belso ivvel.",
            metadata={"confidence": "manual-test"},
        )
        listed = list_extracted_knowledge_items(connection)
    finally:
        connection.close()

    assert len(listed) == 1
    assert item.extracted_page_id is not None
    assert item.rendered_page_id is not None
    assert item.source_document_name == "Alap oktatas"
    assert item.source_page == 1
    assert item.rendered_page_image_path is not None
    assert item.rendered_page_image_path.endswith("page-0001.png")
    assert listed[0].metadata == {"confidence": "manual-test"}


def test_list_extracted_knowledge_items_filters_by_status_and_type(tmp_path: Path) -> None:
    database_url = _prepare_rendered_source_document(tmp_path, page_count=2)

    connection = connect(database_url)
    try:
        extract_registered_source_page_texts(
            connection,
            page_text_extractor=lambda pdf_path, page_number: f"Oldal {page_number}",
            project_root=tmp_path,
        )
        document = list_source_documents(connection)[0]
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=1,
            item_type=KnowledgeItemType.STYLING_RULE,
            status=KnowledgeItemStatus.PENDING_REVIEW,
            title="Styling szabaly",
            body="Styling tartalom.",
        )
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=2,
            item_type=KnowledgeItemType.CURL_RECOMMENDATION,
            status=KnowledgeItemStatus.NEEDS_REVISION,
            title="Iv ajanlas",
            body="Iv tartalom.",
        )
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=2,
            item_type=KnowledgeItemType.WARNING,
            status=KnowledgeItemStatus.APPROVED,
            title="Figyelmeztetes",
            body="Figyelmezteto tartalom.",
        )

        pending_items = list_extracted_knowledge_items(
            connection,
            status=KnowledgeItemStatus.PENDING_REVIEW,
        )
        warning_items = list_extracted_knowledge_items(
            connection,
            item_type=KnowledgeItemType.WARNING,
        )
        approved_warnings = list_extracted_knowledge_items(
            connection,
            status=KnowledgeItemStatus.APPROVED,
            item_type=KnowledgeItemType.WARNING,
            source_document_id=document.id,
        )
    finally:
        connection.close()

    assert [item.title for item in pending_items] == ["Styling szabaly"]
    assert [item.status for item in warning_items] == [KnowledgeItemStatus.APPROVED]
    assert [item.item_type for item in approved_warnings] == [KnowledgeItemType.WARNING]
    assert approved_warnings[0].source_page == 2


def test_extracted_knowledge_items_api_filters_items(tmp_path: Path, monkeypatch) -> None:
    database_url = _prepare_rendered_source_document(tmp_path, page_count=2)

    connection = connect(database_url)
    try:
        extract_registered_source_page_texts(
            connection,
            page_text_extractor=lambda pdf_path, page_number: f"Oldal {page_number}",
            project_root=tmp_path,
        )
        document = list_source_documents(connection)[0]
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=1,
            item_type=KnowledgeItemType.EYE_SHAPE_RULE,
            status=KnowledgeItemStatus.PENDING_REVIEW,
            title="Szemforma szabaly",
            body="Szemforma tartalom.",
        )
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=2,
            item_type=KnowledgeItemType.WARNING,
            status=KnowledgeItemStatus.APPROVED,
            title="Jovahagyott figyelmeztetes",
            body="Figyelmezteto tartalom.",
        )
    finally:
        connection.close()

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        response = client.get(
            "/knowledge/extracted-items",
            params={
                "status": KnowledgeItemStatus.APPROVED.value,
                "item_type": KnowledgeItemType.WARNING.value,
            },
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": 2,
            "source_document_id": document.id,
            "extracted_page_id": 2,
            "rendered_page_id": 2,
            "source_page": 2,
            "item_type": "warning",
            "status": "approved",
            "title": "Jovahagyott figyelmeztetes",
            "body": "Figyelmezteto tartalom.",
            "source_quote": None,
            "source_document_name": "Alap oktatas",
            "rendered_page_image_path": (
                "data/rendered-pages/source-1-alap-oktatas/page-0002.png"
            ),
            "metadata": {},
        }
    ]


def _prepare_rendered_source_document(
    tmp_path: Path,
    *,
    page_count: int,
    filename: str = "Alap oktatas.pdf",
) -> str:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    source_dir = tmp_path / "knowledge" / "sources"
    output_dir = tmp_path / "data" / "rendered-pages"
    source_dir.mkdir(parents=True)
    source_pdf = source_dir / filename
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
        return RenderedPageImage(width_px=100, height_px=200)

    connection = connect(database_url)
    try:
        register_source_documents(
            connection,
            source_dir,
            metadata_reader=lambda path: SourceDocumentMetadata(
                page_count=page_count,
                file_size_bytes=100,
            ),
            project_root=tmp_path,
        )
        render_registered_source_documents(
            connection,
            output_dir,
            page_renderer=fake_renderer,
            project_root=tmp_path,
        )
    finally:
        connection.close()

    return database_url
