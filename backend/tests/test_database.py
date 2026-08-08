from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import BASE_TABLES, connect, initialize_database, table_counts
from app.eye_shape_guides import (
    add_eye_shape_guide_knowledge_link,
    get_eye_shape_guide,
    list_eye_shape_guides,
    remove_eye_shape_guide_knowledge_link,
    update_eye_shape_guide,
)
from app.knowledge import (
    get_approved_knowledge_coverage,
    get_extracted_knowledge_item,
    get_knowledge_admin_review_report,
    get_rendered_page_image_path,
    RenderedPageImage,
    create_extracted_knowledge_item,
    extract_registered_source_page_texts,
    list_approved_knowledge_items,
    list_extracted_knowledge_items,
    list_extracted_pages,
    list_rendered_pages,
    list_source_documents,
    register_source_documents,
    render_registered_source_documents,
    update_extracted_knowledge_item,
)
from app.lashmaps import create_lashmap, get_lashmap, list_lashmaps, update_lashmap
from app.main import create_app
from app.models import (
    EyeDistanceType,
    EyeShapeGuideStatus,
    EyeShapeGuideUpdate,
    EyeShapeType,
    ExtractedPageStatus,
    LashmapCreate,
    LashmapSource,
    LashmapSubzone,
    LashmapUpdate,
    KnowledgeItemStatus,
    KnowledgeItemType,
    KnowledgeReviewIssueType,
    RenderedPageStatus,
    SourceDocumentMetadata,
    SourceDocumentStatus,
    StylingType,
)
from app.templates import get_lashmap_template, list_lashmap_templates


EXPECTED_BUILTIN_TEMPLATE_COUNT = 70


def test_initialize_database_creates_schema_and_demo_data(tmp_path: Path) -> None:
    database_path = tmp_path / "dreamlashes.sqlite3"
    database_url = f"sqlite:///{database_path}"

    created_path = initialize_database(database_url, seed_demo=True, project_root=tmp_path)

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
            ("Demo Vendég",),
        ).fetchone()
        counts = table_counts(connection)
        demo_extracted_items = list_extracted_knowledge_items(connection)
        lashmap_templates = list_lashmap_templates(connection)
        demo_lashmaps = list_lashmaps(connection)
        eye_shape_guides = list_eye_shape_guides(connection)
    finally:
        connection.close()

    expected_template_count = EXPECTED_BUILTIN_TEMPLATE_COUNT
    assert demo_user["name"] == "Demo Szakember"
    assert demo_client["workspace_name"] == "Dreamlashes Demo Studio"
    assert counts["users"] == 1
    assert counts["clients"] == 1
    assert counts["lashmaps"] == 1
    assert counts["knowledge_items"] == 1
    assert counts["lashmap_templates"] == expected_template_count
    assert counts["eye_shape_guides"] == 16
    assert counts["eye_shape_guide_knowledge_links"] == 0
    assert counts["source_documents"] == 1
    assert counts["rendered_pages"] == 3
    assert counts["extracted_pages"] == 3
    assert counts["extracted_knowledge_items"] == 5
    assert len(lashmap_templates) == expected_template_count
    assert all(
        template.eye_shape_type != EyeShapeType.ASYMMETRIC
        for template in lashmap_templates
    )
    assert all(
        template.eye_shape_type not in {EyeShapeType.CLOSE_SET, EyeShapeType.WIDE_SET}
        for template in lashmap_templates
    )
    assert {template.eye_distance_type for template in lashmap_templates} == {
        EyeDistanceType.CLOSE_SET,
        EyeDistanceType.NORMAL,
        EyeDistanceType.WIDE_SET,
    }
    assert len(eye_shape_guides) == 16
    assert {guide.slug for guide in eye_shape_guides} >= {
        "wide_set",
        "close_set",
        "normal",
        "normal_eyelid",
        "normal_depth",
        "almond",
        "upturned",
        "hooded",
        "low_brow",
    }
    assert lashmap_templates[0].is_builtin is True
    assert lashmap_templates[0].metadata == {
        "seed": "built_in_template_catalog",
        "version": 4,
        "manual_review_required": True,
        "symmetry_policy": "templates_are_symmetric_starting_points",
    }
    assert len(lashmap_templates[0].zones) == 4
    assert lashmap_templates[0].zones[0].start_percent == 0
    assert lashmap_templates[0].zones[-1].end_percent == 100
    assert "manual_review_required" in lashmap_templates[0].recommendation_tags
    assert len(demo_lashmaps) == 1
    assert demo_lashmaps[0].name == "Demo Cat Eye alap lashmap"
    assert demo_lashmaps[0].source == LashmapSource.TEMPLATE
    assert len(demo_lashmaps[0].zones) == 4
    assert demo_lashmaps[0].zones[0].length_mm == 8
    assert demo_lashmaps[0].is_asymmetric is False
    assert demo_lashmaps[0].left_zones is None
    assert [item.status for item in demo_extracted_items] == [
        KnowledgeItemStatus.PENDING_REVIEW,
        KnowledgeItemStatus.PENDING_REVIEW,
        KnowledgeItemStatus.NEEDS_REVISION,
        KnowledgeItemStatus.APPROVED,
        KnowledgeItemStatus.REJECTED,
    ]
    assert (tmp_path / "data/rendered-pages/source-demo-admin-workflow/page-0001.png").exists()


def test_database_seed_is_idempotent(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"

    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        counts = table_counts(connection)
    finally:
        connection.close()

    assert counts["users"] == 1
    assert counts["workspaces"] == 1
    assert counts["clients"] == 1
    assert counts["lashmaps"] == 1
    assert counts["lashmap_templates"] == EXPECTED_BUILTIN_TEMPLATE_COUNT
    assert counts["eye_shape_guides"] == 16
    assert counts["source_documents"] == 1
    assert counts["rendered_pages"] == 3
    assert counts["extracted_pages"] == 3
    assert counts["extracted_knowledge_items"] == 5


def test_initialize_database_adds_extracted_knowledge_review_notes_column(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"

    connection = connect(database_url)
    try:
        connection.execute(
            """
            CREATE TABLE extracted_knowledge_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_document_id INTEGER NOT NULL,
                extracted_page_id INTEGER,
                rendered_page_id INTEGER,
                source_page INTEGER NOT NULL,
                item_type TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending_review',
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                source_quote TEXT,
                metadata_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        connection.commit()
    finally:
        connection.close()

    initialize_database(database_url)

    connection = connect(database_url)
    try:
        columns = {
            str(row["name"])
            for row in connection.execute(
                "PRAGMA table_info(extracted_knowledge_items)"
            ).fetchall()
        }
    finally:
        connection.close()

    assert "review_notes" in columns


def test_initialize_database_adds_human_corrected_features_json_column(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"

    connection = connect(database_url)
    try:
        connection.execute(
            """
            CREATE TABLE analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workspace_id INTEGER NOT NULL,
                client_id INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'draft'
            )
            """
        )
        connection.commit()
    finally:
        connection.close()

    initialize_database(database_url)

    connection = connect(database_url)
    try:
        columns = {
            str(row["name"])
            for row in connection.execute("PRAGMA table_info(analyses)").fetchall()
        }
        connection.execute(
            "INSERT INTO analyses (workspace_id, client_id) VALUES (1, 1)"
        )
        default_value = connection.execute(
            "SELECT human_corrected_features_json FROM analyses LIMIT 1"
        ).fetchone()["human_corrected_features_json"]
    finally:
        connection.close()

    assert "human_corrected_features_json" in columns
    assert default_value == "{}"


def test_approved_knowledge_coverage_reports_missing_styling_inputs(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        coverage = get_approved_knowledge_coverage(connection)
    finally:
        connection.close()

    by_type = {item.item_type: item for item in coverage.by_type}
    assert coverage.total_approved_count == 1
    assert coverage.ready_for_styling_recommendation is False
    assert coverage.required_item_types == [
        KnowledgeItemType.STYLING_RULE,
        KnowledgeItemType.EYE_SHAPE_RULE,
        KnowledgeItemType.CURL_RECOMMENDATION,
        KnowledgeItemType.WARNING,
    ]
    assert coverage.missing_required_item_types == [
        KnowledgeItemType.STYLING_RULE,
        KnowledgeItemType.EYE_SHAPE_RULE,
        KnowledgeItemType.WARNING,
    ]
    assert by_type[KnowledgeItemType.CURL_RECOMMENDATION].approved_count == 1
    assert by_type[KnowledgeItemType.CURL_RECOMMENDATION].source_document_count == 1
    assert by_type[KnowledgeItemType.STYLING_RULE].approved_count == 0


def test_eye_shape_guides_save_fields_and_link_only_approved_items(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        guides = list_eye_shape_guides(connection)
        wide_set_guide = next(guide for guide in guides if guide.slug == "wide_set")
        approved_item = list_approved_knowledge_items(connection)[0]
        pending_item = list_extracted_knowledge_items(
            connection,
            status=KnowledgeItemStatus.PENDING_REVIEW,
        )[0]

        updated = update_eye_shape_guide(
            connection,
            wide_set_guide.id,
            EyeShapeGuideUpdate(
                recognition_notes="A ket szem kozotti távolság láthatóan nagyobb.",
                styling_goal="Optikailag kozeliteni kell a tekintetet.",
                recommended_stylings=["Squirrel", "Doll"],
                avoid_stylings=["eros külső Cat Eye"],
                recommended_curls=["C", "CC"],
                avoid_curls=["túl eros külső D"],
                length_logic="A hossz ne fusson ki túl erosen a külső sarokra.",
                mapping_direction="Belső es középso zóna kapjön tobb hangsulyt.",
                preferred_effect="közelítő, harmonizalo hatás",
                warnings=["Ne szélesítse tovabb optikailag a szemállást."],
                status=EyeShapeGuideStatus.NEEDS_REVISION,
                review_notes="Első szakmai vaz, forráslink ellenőrzés utan jóváhagyható.",
            ),
        )
        linked = add_eye_shape_guide_knowledge_link(
            connection,
            wide_set_guide.id,
            approved_item.id,
        )
        with pytest.raises(ValueError, match="Only approved knowledge items"):
            add_eye_shape_guide_knowledge_link(
                connection,
                wide_set_guide.id,
                pending_item.id,
            )
        unlinked = remove_eye_shape_guide_knowledge_link(
            connection,
            wide_set_guide.id,
            approved_item.id,
        )
        reopened = get_eye_shape_guide(connection, wide_set_guide.id)
    finally:
        connection.close()

    assert updated.status == EyeShapeGuideStatus.NEEDS_REVISION
    assert updated.recommended_stylings == ["Squirrel", "Doll"]
    assert updated.warnings == ["Ne szélesítse tovabb optikailag a szemállást."]
    assert [item.id for item in linked.linked_knowledge_items] == [approved_item.id]
    assert [page.model_dump() for page in linked.source_pages] == [
        {
            "source_document_id": approved_item.source_document_id,
            "source_document_name": approved_item.source_document_name,
            "source_page": approved_item.source_page,
        }
    ]
    assert unlinked.linked_knowledge_items == []
    assert reopened.linked_knowledge_items == []


def test_eye_shape_guides_api_crud_and_linking(tmp_path: Path, monkeypatch) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        approved_item = list_approved_knowledge_items(connection)[0]
        pending_item = list_extracted_knowledge_items(
            connection,
            status=KnowledgeItemStatus.PENDING_REVIEW,
        )[0]
    finally:
        connection.close()

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        list_response = client.get("/eye-shape-guides")
        create_response = client.post(
            "/eye-shape-guides",
            json={
                "eye_shape_type": "test_shape",
                "slug": "test_shape",
                "name_hu": "teszt szemforma",
                "styling_goal": "Teszt cel.",
                "recommended_stylings": ["Doll"],
            },
        )
        created = create_response.json()
        patch_response = client.patch(
            f"/eye-shape-guides/{created['id']}",
            json={
                "status": "needs_revision",
                "review_notes": "API teszt jegyzet.",
            },
        )
        link_response = client.post(
            f"/eye-shape-guides/{created['id']}/knowledge-links",
            json={"knowledge_item_id": approved_item.id},
        )
        invalid_link_response = client.post(
            f"/eye-shape-guides/{created['id']}/knowledge-links",
            json={"knowledge_item_id": pending_item.id},
        )
        unlink_response = client.delete(
            f"/eye-shape-guides/{created['id']}/knowledge-links/{approved_item.id}"
        )
        delete_response = client.delete(f"/eye-shape-guides/{created['id']}")
    finally:
        get_settings.cache_clear()

    assert list_response.status_code == 200
    assert len(list_response.json()) == 16
    assert create_response.status_code == 201
    assert created["slug"] == "test_shape"
    assert patch_response.status_code == 200
    assert patch_response.json()["status"] == "needs_revision"
    assert link_response.status_code == 200
    assert link_response.json()["linked_knowledge_items"][0]["id"] == approved_item.id
    assert invalid_link_response.status_code == 422
    assert unlink_response.status_code == 200
    assert unlink_response.json()["linked_knowledge_items"] == []
    assert delete_response.status_code == 204


def test_approved_knowledge_coverage_endpoint_returns_summary(
    tmp_path: Path,
    monkeypatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        response = client.get("/knowledge/approved-coverage")
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_approved_count"] == 1
    assert payload["ready_for_styling_recommendation"] is False
    assert payload["missing_required_item_types"] == [
        "styling_rule",
        "eye_shape_rule",
        "warning",
    ]
    assert payload["by_type"][3] == {
        "item_type": "curl_recommendation",
        "approved_count": 1,
        "source_document_count": 1,
    }


def test_list_lashmap_templates_filters_by_styling_and_eye_shape(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        cat_eye_templates = list_lashmap_templates(
            connection,
            styling_type=StylingType.CAT_EYE,
        )
        round_eye_templates = list_lashmap_templates(
            connection,
            eye_shape_type=EyeShapeType.ROUND,
        )
        combined_templates = list_lashmap_templates(
            connection,
            styling_type=StylingType.CAT_EYE,
            eye_shape_type=EyeShapeType.ROUND,
        )
        close_set_templates = list_lashmap_templates(
            connection,
            styling_type=StylingType.CAT_EYE,
            eye_shape_type=EyeShapeType.ROUND,
            eye_distance_type=EyeDistanceType.CLOSE_SET,
        )
        wide_set_templates = list_lashmap_templates(
            connection,
            styling_type=StylingType.CAT_EYE,
            eye_shape_type=EyeShapeType.ROUND,
            eye_distance_type=EyeDistanceType.WIDE_SET,
        )
        normal_templates = list_lashmap_templates(
            connection,
            styling_type=StylingType.CAT_EYE,
            eye_shape_type=EyeShapeType.ROUND,
            eye_distance_type=EyeDistanceType.NORMAL,
        )
        almond_templates = list_lashmap_templates(
            connection,
            styling_type=StylingType.CAT_EYE,
            eye_shape_type=EyeShapeType.ALMOND,
            eye_distance_type=EyeDistanceType.NORMAL,
        )
        asymmetric_templates = list_lashmap_templates(
            connection,
            eye_shape_type=EyeShapeType.ASYMMETRIC,
        )
    finally:
        connection.close()

    assert len(cat_eye_templates) == 6
    assert {template.styling_type for template in cat_eye_templates} == {StylingType.CAT_EYE}
    assert len(round_eye_templates) == 6
    assert {template.eye_shape_type for template in round_eye_templates} == {EyeShapeType.ROUND}
    assert len(combined_templates) == 2
    assert {template.eye_distance_type for template in combined_templates} == {
        EyeDistanceType.CLOSE_SET,
        EyeDistanceType.NORMAL,
    }
    assert len(close_set_templates) == 1
    assert len(normal_templates) == 1
    assert len(almond_templates) == 1
    assert wide_set_templates == []
    assert asymmetric_templates == []
    assert close_set_templates[0].name == "Cat Eye - kerek - közel ülő"
    assert close_set_templates[0].styling_type == StylingType.CAT_EYE
    assert close_set_templates[0].eye_shape_type == EyeShapeType.ROUND
    assert close_set_templates[0].eye_distance_type == EyeDistanceType.CLOSE_SET
    assert normal_templates[0].name == "Cat Eye - kerek - normál"
    assert normal_templates[0].styling_type == StylingType.CAT_EYE
    assert normal_templates[0].eye_shape_type == EyeShapeType.ROUND
    assert normal_templates[0].eye_distance_type == EyeDistanceType.NORMAL
    assert (
        almond_templates[0].name
        == "Cat Eye - mandula - normál"
    )
    assert almond_templates[0].eye_shape_type == EyeShapeType.ALMOND


def test_lashmap_templates_api_filters_items(tmp_path: Path, monkeypatch) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        response = client.get(
            "/templates/lashmaps",
            params={
                "styling_type": StylingType.EYELINER.value,
                "eye_shape_type": EyeShapeType.ROUND.value,
                "eye_distance_type": EyeDistanceType.CLOSE_SET.value,
            },
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 1
    template = payload[0]
    assert template["name"] == "Eyeliner - kerek - közel ülő"
    assert template["styling_type"] == "eyeliner"
    assert template["eye_shape_type"] == "round"
    assert template["eye_distance_type"] == "close_set"
    assert template["map_notes"] == (
        "Szimmetrikus sablon. Bal-jobb eltérés csak konkrét vendég "
        "lashmap szerkesztésekor kerüljön bele."
    )
    assert template["metadata"] == {
        "manual_review_required": True,
        "seed": "built_in_template_catalog",
        "symmetry_policy": "templates_are_symmetric_starting_points",
        "version": 4,
    }
    assert len(template["zones"]) == 4
    assert template["zones"][0]["start_percent"] == 0
    assert template["zones"][-1]["end_percent"] == 100
    assert "manual_review_required" in template["recommendation_tags"]
    assert template["is_asymmetric"] is False
    assert template["left_zones"] is None


def test_lashmap_template_api_updates_builtin_template_and_preserves_manual_edit(
    tmp_path: Path,
    monkeypatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        list_response = client.get(
            "/templates/lashmaps",
            params={
                "styling_type": StylingType.CAT_EYE.value,
                "eye_shape_type": EyeShapeType.ROUND.value,
                "eye_distance_type": EyeDistanceType.CLOSE_SET.value,
            },
        )
        assert list_response.status_code == 200
        template = list_response.json()[0]
        zones = template["zones"]
        zones[0]["length_mm"] = 9

        response = client.patch(
            f"/templates/lashmaps/{template['id']}",
            json={
                "name": "Fő Cat Eye - kerek próba",
                "map_notes": "Kézzel finomított fő sablon.",
                "zones": zones,
            },
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "Fő Cat Eye - kerek próba"
    assert payload["map_notes"] == "Kézzel finomított fő sablon."
    assert payload["zones"][0]["length_mm"] == 9
    assert payload["metadata"]["manual_template_edit"] is True
    assert payload["metadata"]["manual_template_edit_source"] == "template_editor"

    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    connection = connect(database_url)
    try:
        preserved_template = get_lashmap_template(connection, int(template["id"]))
    finally:
        connection.close()

    assert preserved_template.name == "Fő Cat Eye - kerek próba"
    assert preserved_template.map_notes == "Kézzel finomított fő sablon."
    assert preserved_template.zones[0].length_mm == 9
    assert preserved_template.metadata["manual_template_edit"] is True


def test_create_lashmap_saves_zones_and_reopens_for_client(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        demo_context = connection.execute(
            """
            SELECT workspaces.id AS workspace_id, clients.id AS client_id
            FROM clients
            JOIN workspaces ON workspaces.id = clients.workspace_id
            WHERE clients.name = ?
            """,
            ("Demo Vendég",),
        ).fetchone()
        payload = LashmapCreate(
            workspace_id=int(demo_context["workspace_id"]),
            client_id=int(demo_context["client_id"]),
            name="Mentett Wet lashmap",
            styling_type=StylingType.WET,
            source=LashmapSource.MANUAL,
            notes="Kezzel rögzített teszt lashmap.",
            zones=[
                {
                    "zone_index": 1,
                    "name": "1. zóna",
                    "start_percent": 0,
                    "end_percent": 25,
                    "length_mm": 8,
                    "curl": "C",
                },
                {
                    "zone_index": 2,
                    "name": "2. zóna",
                    "start_percent": 25,
                    "end_percent": 50,
                    "length_mm": 10,
                    "curl": "CC",
                },
                {
                    "zone_index": 3,
                    "name": "3. zóna",
                    "start_percent": 50,
                    "end_percent": 75,
                    "length_mm": 11,
                    "curl": "CC",
                },
                {
                    "zone_index": 4,
                    "name": "4. zóna",
                    "start_percent": 75,
                    "end_percent": 100,
                    "length_mm": 9,
                    "curl": "C",
                },
            ],
        )

        saved = create_lashmap(connection, payload)
        reopened = get_lashmap(connection, saved.id)
        client_lashmaps = list_lashmaps(
            connection,
            workspace_id=int(demo_context["workspace_id"]),
            client_id=int(demo_context["client_id"]),
        )
    finally:
        connection.close()

    assert saved.name == "Mentett Wet lashmap"
    assert reopened.zones == saved.zones
    assert reopened.zones[1].curl == "CC"
    assert reopened.zones[1].length_mm == 10
    assert reopened.is_asymmetric is False
    assert reopened.left_zones is None
    assert {lashmap.name for lashmap in client_lashmaps} == {
        "Demo Cat Eye alap lashmap",
        "Mentett Wet lashmap",
    }


def test_list_lashmaps_filters_by_source_and_styling(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        demo_context = connection.execute(
            """
            SELECT workspaces.id AS workspace_id, clients.id AS client_id
            FROM clients
            JOIN workspaces ON workspaces.id = clients.workspace_id
            WHERE clients.name = ?
            """,
            ("Demo Vendég",),
        ).fetchone()
        demo_lashmap = list_lashmaps(connection)[0]
        create_lashmap(
            connection,
            LashmapCreate(
                workspace_id=int(demo_context["workspace_id"]),
                client_id=int(demo_context["client_id"]),
                name="Saját Wet vendég lashmap",
                styling_type=StylingType.WET,
                source=LashmapSource.MANUAL,
                notes=None,
                zones=[zone.model_copy(deep=True) for zone in demo_lashmap.zones],
            ),
        )
        create_lashmap(
            connection,
            LashmapCreate(
                workspace_id=int(demo_context["workspace_id"]),
                client_id=int(demo_context["client_id"]),
                name="Saját Wet lashmap sablon",
                styling_type=StylingType.WET,
                source=LashmapSource.TEMPLATE,
                notes=None,
                zones=[zone.model_copy(deep=True) for zone in demo_lashmap.zones],
            ),
        )

        manual_lashmaps = list_lashmaps(connection, source=LashmapSource.MANUAL)
        wet_templates = list_lashmaps(
            connection,
            source=LashmapSource.TEMPLATE,
            styling_type=StylingType.WET,
        )
    finally:
        connection.close()

    assert [lashmap.name for lashmap in manual_lashmaps] == [
        "Saját Wet vendég lashmap"
    ]
    assert [lashmap.name for lashmap in wet_templates] == [
        "Saját Wet lashmap sablon"
    ]


def test_update_lashmap_saves_manual_zone_edits(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        demo_lashmap = list_lashmaps(connection)[0]
        edited_zones = [zone.model_copy() for zone in demo_lashmap.zones]
        edited_zones[2].length_mm = 12
        edited_zones[2].curl = "D"

        updated = update_lashmap(
            connection,
            demo_lashmap.id,
            LashmapUpdate(
                name="Modositott Cat Eye lashmap",
                notes="Vendéghez mentett kezi modositas.",
                zones=edited_zones,
            ),
        )
        reopened = get_lashmap(connection, demo_lashmap.id)
    finally:
        connection.close()

    assert updated.name == "Modositott Cat Eye lashmap"
    assert updated.notes == "Vendéghez mentett kezi modositas."
    assert reopened.zones[2].length_mm == 12
    assert reopened.zones[2].curl == "D"


def test_update_lashmap_can_move_to_client_in_same_workspace(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        demo_lashmap = list_lashmaps(connection)[0]
        connection.execute(
            """
            INSERT INTO clients (workspace_id, name, email, phone)
            VALUES (?, 'Masik Vendég', 'masik@dreamlashes.local', '+36 30 111 1111')
            """,
            (demo_lashmap.workspace_id,),
        )
        target_client_id = int(
            connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        )
        connection.commit()

        updated = update_lashmap(
            connection,
            demo_lashmap.id,
            LashmapUpdate(client_id=target_client_id),
        )
        reopened = get_lashmap(connection, demo_lashmap.id)
    finally:
        connection.close()

    assert updated.client_id == target_client_id
    assert reopened.client_id == target_client_id


def test_update_lashmap_rejects_client_from_other_workspace(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        demo_lashmap = list_lashmaps(connection)[0]
        owner_user_id = int(
            connection.execute("SELECT id FROM users ORDER BY id LIMIT 1").fetchone()["id"]
        )
        connection.execute(
            """
            INSERT INTO workspaces (name, type, owner_user_id)
            VALUES ('Masik Studio', 'individual', ?)
            """,
            (owner_user_id,),
        )
        other_workspace_id = int(
            connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        )
        connection.execute(
            """
            INSERT INTO clients (workspace_id, name, email, phone)
            VALUES (?, 'Idegen Vendég', 'idegen@dreamlashes.local', '+36 30 222 2222')
            """,
            (other_workspace_id,),
        )
        other_client_id = int(
            connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        )
        connection.commit()

        with pytest.raises(ValueError, match="does not belong to workspace"):
            update_lashmap(
                connection,
                demo_lashmap.id,
                LashmapUpdate(client_id=other_client_id),
            )
        reopened = get_lashmap(connection, demo_lashmap.id)
    finally:
        connection.close()

    assert reopened.client_id == demo_lashmap.client_id


def test_update_lashmap_saves_subzones(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        demo_lashmap = list_lashmaps(connection)[0]
        edited_zones = [zone.model_copy() for zone in demo_lashmap.zones]
        edited_zones[2].subzones = [
            LashmapSubzone(subzone_index=1, length_mm=9, curl="C"),
            LashmapSubzone(subzone_index=2, length_mm=10, curl="CC"),
            LashmapSubzone(subzone_index=3, length_mm=11, curl="D"),
        ]

        updated = update_lashmap(
            connection,
            demo_lashmap.id,
            LashmapUpdate(zones=edited_zones),
        )
        reopened = get_lashmap(connection, demo_lashmap.id)
    finally:
        connection.close()

    assert len(updated.zones[2].subzones) == 3
    assert reopened.zones[2].subzones[0].length_mm == 9
    assert reopened.zones[2].subzones[1].curl == "CC"
    assert reopened.zones[2].subzones[2].subzone_index == 3


def test_update_lashmap_saves_asymmetric_left_eye(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        demo_lashmap = list_lashmaps(connection)[0]
        left_zones = [zone.model_copy(deep=True) for zone in demo_lashmap.zones]
        left_zones[1].length_mm = 12
        left_zones[1].curl = "D"
        left_zones[1].subzones = [
            LashmapSubzone(subzone_index=1, length_mm=11, curl="CC"),
            LashmapSubzone(subzone_index=2, length_mm=12, curl="D"),
        ]

        updated = update_lashmap(
            connection,
            demo_lashmap.id,
            LashmapUpdate(
                is_asymmetric=True,
                left_zones=left_zones,
            ),
        )
        reopened = get_lashmap(connection, demo_lashmap.id)

        symmetric = update_lashmap(
            connection,
            demo_lashmap.id,
            LashmapUpdate(is_asymmetric=False),
        )
    finally:
        connection.close()

    assert updated.is_asymmetric is True
    assert reopened.left_zones is not None
    assert reopened.left_zones[1].length_mm == 12
    assert reopened.left_zones[1].curl == "D"
    assert reopened.left_zones[1].subzones[1].subzone_index == 2
    assert symmetric.is_asymmetric is False
    assert symmetric.left_zones is None


def test_lashmap_api_creates_and_reopens_client_lashmap(
    tmp_path: Path,
    monkeypatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        demo_context = connection.execute(
            """
            SELECT workspaces.id AS workspace_id, clients.id AS client_id
            FROM clients
            JOIN workspaces ON workspaces.id = clients.workspace_id
            WHERE clients.name = ?
            """,
            ("Demo Vendég",),
        ).fetchone()
    finally:
        connection.close()

    payload = {
        "workspace_id": int(demo_context["workspace_id"]),
        "client_id": int(demo_context["client_id"]),
        "name": "API Squirrel lashmap",
        "styling_type": StylingType.SQUIRREL.value,
        "source": LashmapSource.MANUAL.value,
        "notes": "API-n mentett teszt lashmap.",
        "zones": [
            {
                "zone_index": 1,
                "name": "1. zóna",
                "start_percent": 0,
                "end_percent": 25,
                "length_mm": 8,
                "curl": "C",
            },
            {
                "zone_index": 2,
                "name": "2. zóna",
                "start_percent": 25,
                "end_percent": 50,
                "length_mm": 10,
                "curl": "CC",
            },
            {
                "zone_index": 3,
                "name": "3. zóna",
                "start_percent": 50,
                "end_percent": 75,
                "length_mm": 11,
                "curl": "CC",
            },
            {
                "zone_index": 4,
                "name": "4. zóna",
                "start_percent": 75,
                "end_percent": 100,
                "length_mm": 9,
                "curl": "C",
            },
        ],
    }

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        create_response = client.post("/lashmaps", json=payload)
        created = create_response.json()
        detail_response = client.get(f"/lashmaps/{created['id']}")
        list_response = client.get(
            "/lashmaps",
            params={
                "workspace_id": payload["workspace_id"],
                "client_id": payload["client_id"],
            },
        )
    finally:
        get_settings.cache_clear()

    assert create_response.status_code == 201
    assert created["name"] == "API Squirrel lashmap"
    assert created["styling_type"] == "squirrel"
    assert created["zones"][1]["name"] == "2. zóna"
    assert created["zones"][1]["length_mm"] == 10

    assert detail_response.status_code == 200
    assert detail_response.json()["zones"] == created["zones"]

    assert list_response.status_code == 200
    assert {item["name"] for item in list_response.json()} == {
        "Demo Cat Eye alap lashmap",
        "API Squirrel lashmap",
    }


def test_clients_api_creates_updates_and_lists_client_lashmaps(
    tmp_path: Path,
    monkeypatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
    finally:
        connection.close()

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        create_response = client.post(
            "/clients",
            json={
                "workspace_id": workspace_id,
                "name": "Anna Teszt",
                "email": "anna@example.local",
                "phone": "+36 30 111 1111",
                "notes": "Erzekeny szem, óvatos külső zóna.",
                "external_source": "vendégkezelo",
                "external_client_id": "42",
                "external_salon_id": "1",
                "integration_status": "linked",
            },
        )
        created = create_response.json()
        same_name_response = client.post(
            "/clients",
            json={
                "workspace_id": workspace_id,
                "name": "Anna Teszt",
                "email": "masik-anna@example.local",
                "phone": "+36 30 222 2222",
                "notes": "Azonos nev, mas vendégkezelo rekord.",
                "external_source": "vendégkezelo",
                "external_client_id": "43",
                "external_salon_id": "1",
                "integration_status": "imported",
            },
        )
        patch_response = client.patch(
            f"/clients/{created['id']}",
            params={"workspace_id": workspace_id},
            json={
                "notes": "Frissitett konzultacios jegyzet.",
                "last_synced_at": "2026-07-08T09:15:00+02:00",
            },
        )
        list_response = client.get("/clients", params={"workspace_id": workspace_id})
        detail_response = client.get(
            f"/clients/{created['id']}",
            params={"workspace_id": workspace_id},
        )
        lashmap_response = client.post(
            "/lashmaps",
            json={
                "workspace_id": workspace_id,
                "client_id": created["id"],
                "name": "Anna Squirrel lashmap",
                "styling_type": StylingType.SQUIRREL.value,
                "source": LashmapSource.TEMPLATE.value,
                "notes": "Vendégprofil teszt lashmap.",
                "zones": [
                    {
                        "zone_index": 1,
                        "name": "1. zóna",
                        "start_percent": 0,
                        "end_percent": 25,
                        "length_mm": 7,
                        "curl": "C",
                    },
                    {
                        "zone_index": 2,
                        "name": "2. zóna",
                        "start_percent": 25,
                        "end_percent": 50,
                        "length_mm": 9,
                        "curl": "C",
                    },
                    {
                        "zone_index": 3,
                        "name": "3. zóna",
                        "start_percent": 50,
                        "end_percent": 75,
                        "length_mm": 10,
                        "curl": "CC",
                    },
                    {
                        "zone_index": 4,
                        "name": "4. zóna",
                        "start_percent": 75,
                        "end_percent": 100,
                        "length_mm": 9,
                        "curl": "C",
                    },
                ],
            },
        )
        client_lashmaps_response = client.get(
            "/lashmaps",
            params={"workspace_id": workspace_id, "client_id": created["id"]},
        )
    finally:
        get_settings.cache_clear()

    assert create_response.status_code == 201
    assert same_name_response.status_code == 201
    assert created["name"] == "Anna Teszt"
    assert created["external_source"] == "vendégkezelo"
    assert created["external_client_id"] == "42"
    assert created["external_salon_id"] == "1"
    assert created["integration_status"] == "linked"
    assert patch_response.status_code == 200
    assert patch_response.json()["notes"] == "Frissitett konzultacios jegyzet."
    assert patch_response.json()["last_synced_at"] == "2026-07-08T09:15:00+02:00"
    assert detail_response.status_code == 200
    assert detail_response.json()["email"] == "anna@example.local"
    assert list_response.status_code == 200
    assert [item["name"] for item in list_response.json()].count("Anna Teszt") == 2
    assert lashmap_response.status_code == 201
    assert client_lashmaps_response.status_code == 200
    assert [item["name"] for item in client_lashmaps_response.json()] == [
        "Anna Squirrel lashmap"
    ]


def test_client_photos_api_lists_photos_for_client(
    tmp_path: Path,
    monkeypatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        connection.execute(
            """
            INSERT INTO clients (workspace_id, name, email, phone, notes)
            VALUES (?, 'Masik Fotós Vendég', NULL, NULL, NULL)
            """,
            (workspace_id,),
        )
        other_client_id = int(
            connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        )
        photo_rows = [
            (
                client_id,
                "data/uploads/full-face.png",
                "full_face",
                '{"content_type":"image/png","original_filename":"teljes-arc.png","size_bytes":321,"upload_batch_id":"batch-1"}',
                "2026-07-06 10:00:00",
            ),
            (
                client_id,
                "data/uploads/eye-closeup.png",
                "eye_closeup",
                '{"content_type":"image/png","original_filename":"szemközeli.png","size_bytes":654,"upload_batch_id":"batch-1"}',
                "2026-07-06 10:01:00",
            ),
            (
                client_id,
                "data/uploads/profile.png",
                "side_profile",
                '{"content_type":"image/png","original_filename":"profil.png","size_bytes":987,"upload_batch_id":"batch-1"}',
                "2026-07-06 10:02:00",
            ),
            (
                other_client_id,
                "data/uploads/other.png",
                "full_face",
                '{"original_filename":"masik.png"}',
                "2026-07-06 10:03:00",
            ),
        ]
        photo_ids: list[int] = []
        for row in photo_rows:
            connection.execute(
                """
                INSERT INTO photos (
                    workspace_id,
                    client_id,
                    file_path,
                    photo_type,
                    metadata_json,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (workspace_id, *row),
            )
            photo_ids.append(
                int(connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"])
            )

        connection.execute(
            """
            INSERT INTO analyses (
                workspace_id,
                client_id,
                full_face_photo_id,
                eye_closeup_photo_id,
                side_profile_photo_id,
                status,
                review_status,
                eye_features_json,
                warnings_json,
                needs_new_photo,
                retake_reasons_json
            )
            VALUES (?, ?, ?, ?, ?, 'completed', 'pending_review', '{}', '[]', 0, '[]')
            """,
            (workspace_id, client_id, photo_ids[0], photo_ids[1], photo_ids[2]),
        )
        analysis_id = int(
            connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        )
        connection.commit()
    finally:
        connection.close()

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        response = client.get(
            f"/clients/{client_id}/photos",
            params={"workspace_id": workspace_id, "limit": 2},
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    payload = response.json()
    assert [item["id"] for item in payload] == [photo_ids[2], photo_ids[1]]
    assert {item["client_id"] for item in payload} == {client_id}
    assert payload[0]["photo_type"] == "side_profile"
    assert payload[0]["original_filename"] == "profil.png"
    assert payload[0]["content_type"] == "image/png"
    assert payload[0]["size_bytes"] == 987
    assert payload[0]["upload_batch_id"] == "batch-1"
    assert payload[0]["source_analysis_id"] == analysis_id


def test_client_photo_image_api_serves_stored_photo(
    tmp_path: Path,
    monkeypatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    photo_path = tmp_path / "data" / "uploads" / "client-photo.png"
    photo_path.parent.mkdir(parents=True)
    photo_path.write_bytes(b"stored-photo")

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        connection.execute(
            """
            INSERT INTO photos (
                workspace_id,
                client_id,
                file_path,
                photo_type,
                metadata_json
            )
            VALUES (?, ?, ?, 'full_face', ?)
            """,
            (
                workspace_id,
                client_id,
                "data/uploads/client-photo.png",
                '{"content_type":"image/png","original_filename":"eredeti.png"}',
            ),
        )
        photo_id = int(
            connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        )
        connection.commit()
    finally:
        connection.close()

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        response = client.get(
            f"/clients/{client_id}/photos/{photo_id}/image",
            params={"workspace_id": workspace_id},
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    assert response.content == b"stored-photo"
    assert response.headers["content-type"] == "image/png"
    assert "inline" in response.headers["content-disposition"]
    assert "eredeti.png" in response.headers["content-disposition"]


def test_client_photo_image_api_prefers_thumbnail(
    tmp_path: Path,
    monkeypatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    original_path = tmp_path / "data" / "uploads" / "original-photo.png"
    thumbnail_path = tmp_path / "data" / "uploads" / "thumbnail-photo.webp"
    original_path.parent.mkdir(parents=True)
    original_path.write_bytes(b"original-photo")
    thumbnail_path.write_bytes(b"thumbnail-photo")

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        connection.execute(
            """
            INSERT INTO photos (
                workspace_id,
                client_id,
                file_path,
                photo_type,
                metadata_json
            )
            VALUES (?, ?, ?, 'full_face', ?)
            """,
            (
                workspace_id,
                client_id,
                "data/uploads/original-photo.png",
                """
                {
                    "content_type": "image/png",
                    "size_bytes": 0,
                    "thumbnail_content_type": "image/webp",
                    "thumbnail_path": "data/uploads/thumbnail-photo.webp",
                    "thumbnail_size_bytes": 15
                }
                """,
            ),
        )
        photo_id = int(
            connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        )
        connection.commit()
    finally:
        connection.close()

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        image_response = client.get(
            f"/clients/{client_id}/photos/{photo_id}/image",
            params={"workspace_id": workspace_id},
        )
        list_response = client.get(
            f"/clients/{client_id}/photos",
            params={"workspace_id": workspace_id},
        )
    finally:
        get_settings.cache_clear()

    assert image_response.status_code == 200
    assert image_response.content == b"thumbnail-photo"
    assert image_response.headers["content-type"] == "image/webp"
    assert "inline" in image_response.headers["content-disposition"]
    assert "teljes-arc-elonezet.webp" in image_response.headers["content-disposition"]
    assert list_response.status_code == 200
    assert list_response.json()[0]["content_type"] == "image/webp"
    assert list_response.json()[0]["size_bytes"] == 15
    assert list_response.json()[0]["original_filename"] is None


def test_lashmap_api_updates_and_saves_copy_as_template(
    tmp_path: Path,
    monkeypatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        detail_response = client.get("/lashmaps/1")
        current = detail_response.json()
        edited_zones = current["zones"]
        edited_zones[3]["length_mm"] = 12
        edited_zones[3]["curl"] = "D"
        edited_zones[3]["subzones"] = [
            {"subzone_index": 1, "length_mm": 10, "curl": "CC"},
            {"subzone_index": 2, "length_mm": 12, "curl": "D"},
        ]
        left_zones = [dict(zone) for zone in edited_zones]
        left_zones[0] = {
            **left_zones[0],
            "length_mm": 9,
            "curl": "D",
        }

        patch_response = client.patch(
            "/lashmaps/1",
            json={
                "name": "API-val modositott lashmap",
                "notes": "Vendéghez mentett API modositas.",
                "zones": edited_zones,
                "is_asymmetric": True,
                "left_zones": left_zones,
            },
        )
        reopened_response = client.get("/lashmaps/1")
        template_response = client.post(
            "/lashmaps",
            json={
                "workspace_id": current["workspace_id"],
                "client_id": current["client_id"],
                "name": "API-val modositott lashmap sablon",
                "styling_type": current["styling_type"],
                "source": "template",
                "notes": "Sablonkent mentett masolat.",
                "zones": edited_zones,
                "is_asymmetric": True,
                "left_zones": left_zones,
            },
        )
        template_list_response = client.get(
            "/lashmaps",
            params={
                "source": LashmapSource.TEMPLATE.value,
                "styling_type": current["styling_type"],
            },
        )
    finally:
        get_settings.cache_clear()

    assert detail_response.status_code == 200
    assert patch_response.status_code == 200
    assert patch_response.json()["zones"][3]["length_mm"] == 12
    assert patch_response.json()["zones"][3]["curl"] == "D"
    assert patch_response.json()["zones"][3]["subzones"][1]["curl"] == "D"
    assert patch_response.json()["is_asymmetric"] is True
    assert patch_response.json()["left_zones"][0]["length_mm"] == 9

    assert reopened_response.status_code == 200
    assert reopened_response.json()["name"] == "API-val modositott lashmap"
    assert reopened_response.json()["zones"] == patch_response.json()["zones"]
    assert reopened_response.json()["left_zones"] == patch_response.json()["left_zones"]

    assert template_response.status_code == 201
    assert template_response.json()["source"] == "template"
    assert template_response.json()["name"] == "API-val modositott lashmap sablon"
    assert template_response.json()["is_asymmetric"] is False
    assert template_response.json()["left_zones"] is None

    assert template_list_response.status_code == 200
    assert {item["name"] for item in template_list_response.json()} == {
        "API-val modositott lashmap",
        "API-val modositott lashmap sablon",
    }


def test_lashmap_api_rejects_single_subzone(
    tmp_path: Path,
    monkeypatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        detail_response = client.get("/lashmaps/1")
        current = detail_response.json()
        edited_zones = current["zones"]
        edited_zones[0]["subzones"] = [
            {"subzone_index": 1, "length_mm": 8, "curl": "C"},
        ]

        patch_response = client.patch(
            "/lashmaps/1",
            json={"zones": edited_zones},
        )
    finally:
        get_settings.cache_clear()

    assert detail_response.status_code == 200
    assert patch_response.status_code == 422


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
    page_text = "Első verzio"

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
            page_text_extractor=lambda pdf_path, page_number: "Cat eye rövid belső ivvel.",
            project_root=tmp_path,
        )
        document = list_source_documents(connection)[0]
        item = create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=1,
            item_type=KnowledgeItemType.STYLING_RULE,
            title="Cat eye alap szabaly",
            body="A cat eye külső irányba nyujtja a tekintetet.",
            source_quote="Cat eye rövid belső ivvel.",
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
            title="Ív ajánlás",
            body="Ív tartalom.",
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


def test_list_extracted_knowledge_items_filters_by_generated_metadata(
    tmp_path: Path,
) -> None:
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
            title="Styling detail jelolt: Doll",
            body="Doll styling szakmai reszlet.",
            metadata={"generated_by": "styling_detail_candidates"},
        )
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=2,
            item_type=KnowledgeItemType.STYLING_RULE,
            status=KnowledgeItemStatus.PENDING_REVIEW,
            title="Kezi styling szabaly",
            body="Normal kinyert styling szabaly.",
            metadata={"generated_by": "pdf_page_analysis"},
        )

        generated_items = list_extracted_knowledge_items(
            connection,
            status=KnowledgeItemStatus.PENDING_REVIEW,
            item_type=KnowledgeItemType.STYLING_RULE,
            generated_by="styling_detail_candidates",
        )
    finally:
        connection.close()

    assert [item.title for item in generated_items] == ["Styling detail jelolt: Doll"]
    assert generated_items[0].metadata["generated_by"] == "styling_detail_candidates"


def test_list_approved_knowledge_items_filters_status_type_and_query(tmp_path: Path) -> None:
    database_url = _prepare_rendered_source_document(tmp_path, page_count=3)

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
            status=KnowledgeItemStatus.APPROVED,
            title="TitleKulcs cat eye szabaly",
            body="Styling tartalom.",
            review_notes="ReviewKulcs forrás alapjan elfogadva.",
        )
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=2,
            item_type=KnowledgeItemType.EYE_SHAPE_RULE,
            status=KnowledgeItemStatus.APPROVED,
            title="Szemforma szabaly",
            body="BodyKulcs mandula szemhez.",
        )
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=3,
            item_type=KnowledgeItemType.WARNING,
            status=KnowledgeItemStatus.APPROVED,
            title="Terhelesi figyelmeztetes",
            body="Figyelmezteto tartalom.",
            source_quote="QuoteKulcs forrás idézet.",
        )
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=1,
            item_type=KnowledgeItemType.WARNING,
            status=KnowledgeItemStatus.PENDING_REVIEW,
            title="TitleKulcs pending elem",
            body="Nem jelenhet meg.",
        )
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=2,
            item_type=KnowledgeItemType.WARNING,
            status=KnowledgeItemStatus.NEEDS_REVISION,
            title="BodyKulcs javítandó elem",
            body="Nem jelenhet meg.",
        )
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=3,
            item_type=KnowledgeItemType.WARNING,
            status=KnowledgeItemStatus.REJECTED,
            title="QuoteKulcs elutasitott elem",
            body="Nem jelenhet meg.",
        )

        approved_items = list_approved_knowledge_items(connection)
        styling_items = list_approved_knowledge_items(
            connection,
            item_type=KnowledgeItemType.STYLING_RULE,
        )
        title_matches = list_approved_knowledge_items(connection, q="titlekulcs")
        body_matches = list_approved_knowledge_items(connection, q="BodyKulcs")
        quote_matches = list_approved_knowledge_items(connection, q="QuoteKulcs")
        review_note_matches = list_approved_knowledge_items(connection, q="ReviewKulcs")
        source_matches = list_approved_knowledge_items(
            connection,
            source_document_id=document.id,
        )
        missing_source_matches = list_approved_knowledge_items(
            connection,
            source_document_id=document.id + 999,
        )
        limited_items = list_approved_knowledge_items(connection, limit=2)
    finally:
        connection.close()

    assert [item.status for item in approved_items] == [
        KnowledgeItemStatus.APPROVED,
        KnowledgeItemStatus.APPROVED,
        KnowledgeItemStatus.APPROVED,
    ]
    assert {item.title for item in approved_items} == {
        "TitleKulcs cat eye szabaly",
        "Szemforma szabaly",
        "Terhelesi figyelmeztetes",
    }
    assert [item.item_type for item in styling_items] == [KnowledgeItemType.STYLING_RULE]
    assert [item.title for item in title_matches] == ["TitleKulcs cat eye szabaly"]
    assert [item.title for item in body_matches] == ["Szemforma szabaly"]
    assert [item.title for item in quote_matches] == ["Terhelesi figyelmeztetes"]
    assert [item.title for item in review_note_matches] == ["TitleKulcs cat eye szabaly"]
    assert len(source_matches) == 3
    assert missing_source_matches == []
    assert len(limited_items) == 2
    assert approved_items[0].source_document_name == "Alap oktatas"
    assert approved_items[0].source_page == 1


def test_update_extracted_knowledge_item_saves_review_fields(tmp_path: Path) -> None:
    database_url = _prepare_rendered_source_document(tmp_path, page_count=1)

    connection = connect(database_url)
    try:
        extract_registered_source_page_texts(
            connection,
            page_text_extractor=lambda pdf_path, page_number: "Cat eye forrás idézet.",
            project_root=tmp_path,
        )
        document = list_source_documents(connection)[0]
        item = create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=1,
            item_type=KnowledgeItemType.STYLING_RULE,
            title="Cat eye draft",
            body="Draft tartalom.",
        )

        updated = update_extracted_knowledge_item(
            connection,
            item.id,
            {
                "status": KnowledgeItemStatus.APPROVED,
                "title": "Cat eye jóváhagyott szabaly",
                "body": "A külső harmad hosszabb lehet, ha nem huzza le a szemet.",
                "source_quote": "Cat eye forrás idézet.",
                "review_notes": "Forrásoldal alapjan helyes, approved maradhat.",
            },
        )
        fetched = get_extracted_knowledge_item(connection, item.id)
        image_path = get_rendered_page_image_path(
            connection,
            item.rendered_page_id or 0,
            project_root=tmp_path,
        )
    finally:
        connection.close()

    assert updated.status == KnowledgeItemStatus.APPROVED
    assert updated.title == "Cat eye jóváhagyott szabaly"
    assert updated.body == "A külső harmad hosszabb lehet, ha nem huzza le a szemet."
    assert updated.source_quote == "Cat eye forrás idézet."
    assert updated.review_notes == "Forrásoldal alapjan helyes, approved maradhat."
    assert fetched.status == KnowledgeItemStatus.APPROVED
    assert fetched.review_notes == "Forrásoldal alapjan helyes, approved maradhat."
    assert image_path is not None
    assert image_path.name == "page-0001.png"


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
            title="Jóváhagyott figyelmeztetes",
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
            "title": "Jóváhagyott figyelmeztetes",
            "body": "Figyelmezteto tartalom.",
            "source_quote": None,
            "review_notes": None,
            "source_document_name": "Alap oktatas",
            "rendered_page_image_path": (
                "data/rendered-pages/source-1-alap-oktatas/page-0002.png"
            ),
            "metadata": {},
        }
    ]


def test_extracted_knowledge_items_api_filters_generated_metadata(
    tmp_path: Path,
    monkeypatch,
) -> None:
    database_url = _prepare_rendered_source_document(tmp_path, page_count=2)

    connection = connect(database_url)
    try:
        extract_registered_source_page_texts(
            connection,
            page_text_extractor=lambda pdf_path, page_number: f"Oldal {page_number}",
            project_root=tmp_path,
        )
        document = list_source_documents(connection)[0]
        expected = create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=1,
            item_type=KnowledgeItemType.STYLING_RULE,
            status=KnowledgeItemStatus.PENDING_REVIEW,
            title="Styling detail jelolt: Cat Eye",
            body="Cat Eye styling detail.",
            metadata={"generated_by": "styling_detail_candidates"},
        )
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=2,
            item_type=KnowledgeItemType.STYLING_RULE,
            status=KnowledgeItemStatus.PENDING_REVIEW,
            title="Masik styling szabaly",
            body="Nem styling detail candidate.",
            metadata={"generated_by": "pdf_page_analysis"},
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
                "status": KnowledgeItemStatus.PENDING_REVIEW.value,
                "item_type": KnowledgeItemType.STYLING_RULE.value,
                "generated_by": "styling_detail_candidates",
            },
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    assert response.json() == [expected.model_dump(mode="json")]


def test_approved_knowledge_items_api_matches_approved_search(
    tmp_path: Path,
    monkeypatch,
) -> None:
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
            item_type=KnowledgeItemType.WARNING,
            status=KnowledgeItemStatus.PENDING_REVIEW,
            title="API keresett pending figyelmeztetes",
            body="APIKulcs nem johet vissza.",
        )
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=1,
            item_type=KnowledgeItemType.STYLING_RULE,
            status=KnowledgeItemStatus.APPROVED,
            title="Jóváhagyott styling",
            body="Masik approved elem.",
        )
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=2,
            item_type=KnowledgeItemType.WARNING,
            status=KnowledgeItemStatus.APPROVED,
            title="API keresett figyelmeztetes",
            body="APIKulcs approved tartalom.",
            source_quote="Forrás idézet APIKulcs.",
        )
        expected = list_approved_knowledge_items(
            connection,
            item_type=KnowledgeItemType.WARNING,
            source_document_id=document.id,
            q="APIKulcs",
            limit=10,
        )
    finally:
        connection.close()

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        response = client.get(
            "/knowledge/approved-items",
            params={
                "item_type": KnowledgeItemType.WARNING.value,
                "source_document_id": document.id,
                "q": "APIKulcs",
                "limit": 10,
            },
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    assert response.json() == [item.model_dump(mode="json") for item in expected]
    assert response.json()[0]["status"] == "approved"
    assert response.json()[0]["source_document_name"] == "Alap oktatas"
    assert response.json()[0]["source_page"] == 2


def test_knowledge_admin_review_report_flags_review_queue_items(tmp_path: Path) -> None:
    database_url = _prepare_rendered_source_document(tmp_path, page_count=3)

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
            status=KnowledgeItemStatus.APPROVED,
            title="Dupla cat eye szabaly",
            body="Rövid.",
        )
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=2,
            item_type=KnowledgeItemType.WARNING,
            status=KnowledgeItemStatus.APPROVED,
            title="Dupla cat eye szabaly",
            body=(
                "Ez a warning akkor hasznos, ha a külső szemzug lefelé tart, "
                "mert ilyenkor óvatosabb külső hossz kell."
            ),
            source_quote="rövid",
        )
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=3,
            item_type=KnowledgeItemType.LASHMAP_PATTERN,
            status=KnowledgeItemStatus.REJECTED,
            title="Elutasitott lashmap",
            body="Hibas kivonat.",
        )
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=1,
            item_type=KnowledgeItemType.EYE_SHAPE_RULE,
            status=KnowledgeItemStatus.PENDING_REVIEW,
            title="Pending szemforma",
            body="Meg ellenőrizni kell.",
        )
        create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=2,
            item_type=KnowledgeItemType.CURL_RECOMMENDATION,
            status=KnowledgeItemStatus.NEEDS_REVISION,
            title="Javítandó iv",
            body="Ív ajánlás pontosítás kell.",
        )

        report = get_knowledge_admin_review_report(connection, issue_limit=5)
        full_report = get_knowledge_admin_review_report(connection, issue_limit=20)
    finally:
        connection.close()

    issue_types = [issue.issue_type for issue in report.issues]
    open_or_audit_issue_types = {
        KnowledgeReviewIssueType.PENDING_REVIEW,
        KnowledgeReviewIssueType.NEEDS_REVISION,
        KnowledgeReviewIssueType.REJECTED,
    }
    status_issue_types = [
        issue.issue_type
        for issue in full_report.issues
        if issue.issue_type in open_or_audit_issue_types
    ]
    status_counts = {item.status: item.count for item in report.status_counts}

    assert report.total_item_count == 5
    assert report.approved_count == 2
    assert report.open_review_count == 2
    assert report.issue_count == 9
    assert report.returned_issue_count == 5
    assert report.missing_required_item_types == [
        KnowledgeItemType.EYE_SHAPE_RULE,
        KnowledgeItemType.CURL_RECOMMENDATION,
    ]
    assert status_counts[KnowledgeItemStatus.APPROVED] == 2
    assert status_counts[KnowledgeItemStatus.PENDING_REVIEW] == 1
    assert status_counts[KnowledgeItemStatus.NEEDS_REVISION] == 1
    assert status_counts[KnowledgeItemStatus.REJECTED] == 1
    assert issue_types == [
        KnowledgeReviewIssueType.MISSING_REQUIRED_TYPE,
        KnowledgeReviewIssueType.MISSING_REQUIRED_TYPE,
        KnowledgeReviewIssueType.MISSING_SOURCE_QUOTE,
        KnowledgeReviewIssueType.APPROVED_TOO_SHORT,
        KnowledgeReviewIssueType.WEAK_SOURCE_QUOTE,
    ]
    assert status_issue_types == [
        KnowledgeReviewIssueType.PENDING_REVIEW,
        KnowledgeReviewIssueType.NEEDS_REVISION,
        KnowledgeReviewIssueType.REJECTED,
    ]


def test_knowledge_admin_review_report_endpoint_returns_report(
    tmp_path: Path,
    monkeypatch,
) -> None:
    database_url = _prepare_rendered_source_document(tmp_path, page_count=1)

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
            title="API pending szabaly",
            body="API riportban latszania kell.",
        )
        expected = get_knowledge_admin_review_report(connection, issue_limit=10)
    finally:
        connection.close()

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        response = client.get(
            "/knowledge/admin-review-report",
            params={"issue_limit": 10},
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    assert response.json() == expected.model_dump(mode="json")
    assert response.json()["issues"][-1]["issue_type"] == "pending_review"


def test_extracted_knowledge_item_detail_patch_and_image_api(
    tmp_path: Path,
    monkeypatch,
) -> None:
    database_url = _prepare_rendered_source_document(tmp_path, page_count=1)

    connection = connect(database_url)
    try:
        extract_registered_source_page_texts(
            connection,
            page_text_extractor=lambda pdf_path, page_number: "Eredeti PDF oldal szoveg.",
            project_root=tmp_path,
        )
        document = list_source_documents(connection)[0]
        item = create_extracted_knowledge_item(
            connection,
            source_document_id=document.id,
            source_page=1,
            item_type=KnowledgeItemType.EYE_SHAPE_RULE,
            status=KnowledgeItemStatus.PENDING_REVIEW,
            title="Draft szemforma szabaly",
            body="Eredeti draft.",
            source_quote="Eredeti idézet.",
        )
    finally:
        connection.close()

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        detail_response = client.get(f"/knowledge/extracted-items/{item.id}")
        patch_response = client.patch(
            f"/knowledge/extracted-items/{item.id}",
            json={
                "status": "needs_revision",
                "title": "Javítandó szemforma szabaly",
                "body": "Pontosabb indoklas kell.",
                "source_quote": "",
                "review_notes": "Az idézet nem eleg eros a cimhez.",
            },
        )
        image_response = client.get(f"/knowledge/rendered-pages/{item.rendered_page_id}/image")
        missing_response = client.get("/knowledge/extracted-items/999")
    finally:
        get_settings.cache_clear()

    assert detail_response.status_code == 200
    assert detail_response.json()["title"] == "Draft szemforma szabaly"

    assert patch_response.status_code == 200
    assert patch_response.json() == {
        "id": item.id,
        "source_document_id": document.id,
        "extracted_page_id": item.extracted_page_id,
        "rendered_page_id": item.rendered_page_id,
        "source_page": 1,
        "item_type": "eye_shape_rule",
        "status": "needs_revision",
        "title": "Javítandó szemforma szabaly",
        "body": "Pontosabb indoklas kell.",
        "source_quote": None,
        "review_notes": "Az idézet nem eleg eros a cimhez.",
        "source_document_name": "Alap oktatas",
        "rendered_page_image_path": "data/rendered-pages/source-1-alap-oktatas/page-0001.png",
        "metadata": {},
    }
    assert image_response.status_code == 200
    assert image_response.headers["content-type"] == "image/png"
    assert image_response.content == b"Alap oktatas.pdf:1:180"
    assert missing_response.status_code == 404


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
