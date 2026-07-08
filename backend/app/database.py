from collections.abc import Iterable
import json
from pathlib import Path
import sqlite3
import struct
from typing import Any
import zlib

from app.config import get_settings
from app.models import (
    ClientIntegrationStatus,
    EyePhotoReviewStatus,
    EyeShapeGuideStatus,
    EyeShapeType,
    ExtractedPageStatus,
    LashmapSource,
    KnowledgeItemStatus,
    KnowledgeItemType,
    RenderedPageStatus,
    SourceDocumentStatus,
    StylingType,
    UserRole,
    WorkspaceType,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

SCHEMA_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'owner',
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS workspaces (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        type TEXT NOT NULL DEFAULT 'individual',
        owner_user_id INTEGER NOT NULL,
        subscription_status TEXT NOT NULL DEFAULT 'prototype',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(owner_user_id, name),
        FOREIGN KEY(owner_user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS clients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        workspace_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        email TEXT,
        phone TEXT,
        notes TEXT,
        external_source TEXT,
        external_client_id TEXT,
        external_salon_id TEXT,
        integration_status TEXT NOT NULL DEFAULT 'unlinked',
        last_synced_at TEXT,
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY(workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS photos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        workspace_id INTEGER NOT NULL,
        client_id INTEGER NOT NULL,
        file_path TEXT NOT NULL,
        photo_type TEXT NOT NULL,
        metadata_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY(workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE,
        FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS analyses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        workspace_id INTEGER NOT NULL,
        client_id INTEGER NOT NULL,
        full_face_photo_id INTEGER,
        eye_closeup_photo_id INTEGER,
        side_profile_photo_id INTEGER,
        status TEXT NOT NULL DEFAULT 'draft',
        confidence REAL,
        ai_suggested_eye_shape TEXT,
        human_corrected_eye_shape TEXT,
        review_status TEXT NOT NULL DEFAULT 'pending_review',
        reviewer_notes TEXT,
        eye_features_json TEXT NOT NULL DEFAULT '{}',
        recommendations_json TEXT NOT NULL DEFAULT '[]',
        warnings_json TEXT NOT NULL DEFAULT '[]',
        needs_new_photo INTEGER NOT NULL DEFAULT 0,
        retake_reasons_json TEXT NOT NULL DEFAULT '[]',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY(workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE,
        FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE CASCADE,
        FOREIGN KEY(full_face_photo_id) REFERENCES photos(id) ON DELETE SET NULL,
        FOREIGN KEY(eye_closeup_photo_id) REFERENCES photos(id) ON DELETE SET NULL,
        FOREIGN KEY(side_profile_photo_id) REFERENCES photos(id) ON DELETE SET NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS lashmaps (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        workspace_id INTEGER NOT NULL,
        client_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        styling_type TEXT NOT NULL,
        source TEXT NOT NULL DEFAULT 'manual',
        version INTEGER NOT NULL DEFAULT 1,
        notes TEXT,
        zones_json TEXT NOT NULL DEFAULT '[]',
        is_asymmetric INTEGER NOT NULL DEFAULT 0,
        left_zones_json TEXT,
        source_template_id INTEGER,
        source_analysis_id INTEGER,
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY(workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE,
        FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE CASCADE,
        FOREIGN KEY(source_template_id) REFERENCES lashmap_templates(id) ON DELETE SET NULL,
        FOREIGN KEY(source_analysis_id) REFERENCES analyses(id) ON DELETE SET NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS lashmap_templates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        styling_type TEXT NOT NULL,
        eye_shape_type TEXT NOT NULL,
        description TEXT NOT NULL,
        rationale TEXT NOT NULL,
        map_notes TEXT,
        is_builtin INTEGER NOT NULL DEFAULT 1,
        metadata_json TEXT NOT NULL DEFAULT '{}',
        zones_json TEXT NOT NULL DEFAULT '[]',
        is_asymmetric INTEGER NOT NULL DEFAULT 0,
        left_zones_json TEXT,
        recommendation_tags_json TEXT NOT NULL DEFAULT '[]',
        caution_tags_json TEXT NOT NULL DEFAULT '[]',
        avoid_tags_json TEXT NOT NULL DEFAULT '[]',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(styling_type, eye_shape_type)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS eye_shape_guides (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        eye_shape_type TEXT NOT NULL,
        slug TEXT NOT NULL UNIQUE,
        name_hu TEXT NOT NULL,
        recognition_notes TEXT,
        styling_goal TEXT,
        recommended_stylings_json TEXT NOT NULL DEFAULT '[]',
        avoid_stylings_json TEXT NOT NULL DEFAULT '[]',
        recommended_curls_json TEXT NOT NULL DEFAULT '[]',
        avoid_curls_json TEXT NOT NULL DEFAULT '[]',
        length_logic TEXT,
        mapping_direction TEXT,
        preferred_effect TEXT,
        warnings_json TEXT NOT NULL DEFAULT '[]',
        status TEXT NOT NULL DEFAULT 'draft',
        review_notes TEXT,
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS eye_shape_guide_knowledge_links (
        guide_id INTEGER NOT NULL,
        knowledge_item_id INTEGER NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        PRIMARY KEY (guide_id, knowledge_item_id),
        FOREIGN KEY(guide_id) REFERENCES eye_shape_guides(id) ON DELETE CASCADE,
        FOREIGN KEY(knowledge_item_id) REFERENCES extracted_knowledge_items(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS source_documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT NOT NULL,
        display_name TEXT NOT NULL,
        file_path TEXT NOT NULL UNIQUE,
        version TEXT NOT NULL DEFAULT 'local',
        page_count INTEGER NOT NULL,
        file_size_bytes INTEGER NOT NULL,
        status TEXT NOT NULL DEFAULT 'registered',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS rendered_pages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source_document_id INTEGER NOT NULL,
        page_number INTEGER NOT NULL,
        image_path TEXT NOT NULL,
        width_px INTEGER NOT NULL DEFAULT 0,
        height_px INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'rendered',
        error_message TEXT,
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(source_document_id, page_number),
        FOREIGN KEY(source_document_id) REFERENCES source_documents(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS extracted_pages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source_document_id INTEGER NOT NULL,
        rendered_page_id INTEGER,
        page_number INTEGER NOT NULL,
        raw_text TEXT NOT NULL DEFAULT '',
        cleaned_text TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'extracted',
        error_message TEXT,
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(source_document_id, page_number),
        FOREIGN KEY(source_document_id) REFERENCES source_documents(id) ON DELETE CASCADE,
        FOREIGN KEY(rendered_page_id) REFERENCES rendered_pages(id) ON DELETE SET NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS extracted_knowledge_items (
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
        review_notes TEXT,
        metadata_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY(source_document_id) REFERENCES source_documents(id) ON DELETE CASCADE,
        FOREIGN KEY(extracted_page_id) REFERENCES extracted_pages(id) ON DELETE SET NULL,
        FOREIGN KEY(rendered_page_id) REFERENCES rendered_pages(id) ON DELETE SET NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS knowledge_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        workspace_id INTEGER,
        item_type TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending_review',
        title TEXT NOT NULL,
        body TEXT NOT NULL,
        source_document TEXT,
        source_page INTEGER,
        metadata_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY(workspace_id) REFERENCES workspaces(id) ON DELETE SET NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ai_usage_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        workspace_id INTEGER,
        user_id INTEGER,
        feature TEXT NOT NULL,
        model TEXT NOT NULL,
        input_tokens INTEGER NOT NULL DEFAULT 0,
        cached_input_tokens INTEGER NOT NULL DEFAULT 0,
        output_tokens INTEGER NOT NULL DEFAULT 0,
        total_tokens INTEGER NOT NULL DEFAULT 0,
        estimated_cost_usd REAL NOT NULL DEFAULT 0,
        credits_charged INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL,
        error_message TEXT,
        metadata_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY(workspace_id) REFERENCES workspaces(id) ON DELETE SET NULL,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE SET NULL
    )
    """,
)

BASE_TABLES: tuple[str, ...] = (
    "users",
    "workspaces",
    "clients",
    "photos",
    "analyses",
    "lashmaps",
    "lashmap_templates",
    "eye_shape_guides",
    "eye_shape_guide_knowledge_links",
    "source_documents",
    "rendered_pages",
    "extracted_pages",
    "extracted_knowledge_items",
    "knowledge_items",
    "ai_usage_events",
)

DEMO_EXTRACTED_SOURCE_FILE_PATH = "knowledge/sources/demo-admin-workflow.pdf"
DEMO_RENDERED_PAGE_DIR = "data/rendered-pages/source-demo-admin-workflow"

STYLING_TYPE_LABELS: dict[StylingType, str] = {
    StylingType.DOLL: "Doll",
    StylingType.CAT_EYE: "Cat Eye",
    StylingType.SQUIRREL: "Squirrel",
    StylingType.WET: "Wet",
    StylingType.LAMI: "Lami",
    StylingType.ANIME: "Anime",
    StylingType.FOX: "Fox",
    StylingType.EYELINER: "Eyeliner",
}

EYE_SHAPE_TYPE_LABELS: dict[EyeShapeType, str] = {
    EyeShapeType.FLAT_ALMOND: "laposabb mandula",
    EyeShapeType.ROUND_ALMOND: "kerekebb mandula",
    EyeShapeType.ROUND: "kerek",
    EyeShapeType.HOODED: "rejtett szemheju",
    EyeShapeType.DEEP_SET: "melyen ulo",
    EyeShapeType.DOWNTURNED: "lefele ivelo",
    EyeShapeType.WIDE_SET: "tavol ulo",
    EyeShapeType.CLOSE_SET: "kozel ulo",
    EyeShapeType.PROTRUDING: "kidulledo",
    EyeShapeType.SAGGING_LID: "megereszkedett szemheju",
    EyeShapeType.SMALL_NARROW: "kicsi/keskeny",
    EyeShapeType.ASYMMETRIC: "aszimmetrikus szem",
    EyeShapeType.LOW_BROW: "alacsony szemoldok",
}

DEFAULT_EYE_SHAPE_GUIDES: tuple[dict[str, str], ...] = (
    {
        "eye_shape_type": "wide_set",
        "slug": "wide_set",
        "name_hu": "tavol ulo szem",
    },
    {
        "eye_shape_type": "close_set",
        "slug": "close_set",
        "name_hu": "kozel ulo szem",
    },
    {
        "eye_shape_type": "almond",
        "slug": "almond",
        "name_hu": "mandula szem",
    },
    {
        "eye_shape_type": "small_narrow",
        "slug": "small_narrow",
        "name_hu": "kicsi/keskeny szem",
    },
    {
        "eye_shape_type": "round",
        "slug": "round",
        "name_hu": "kerek szem",
    },
    {
        "eye_shape_type": "protruding",
        "slug": "protruding",
        "name_hu": "kidulledo szem",
    },
    {
        "eye_shape_type": "deep_set",
        "slug": "deep_set",
        "name_hu": "melyen ulo szem",
    },
    {
        "eye_shape_type": "downturned",
        "slug": "downturned",
        "name_hu": "szomoru/lefele ivelo szem",
    },
    {
        "eye_shape_type": "upturned",
        "slug": "upturned",
        "name_hu": "felfele ivelo szem",
    },
    {
        "eye_shape_type": "asymmetric",
        "slug": "asymmetric",
        "name_hu": "aszimmetrikus szem",
    },
    {
        "eye_shape_type": "sagging_lid",
        "slug": "sagging_lid",
        "name_hu": "megereszkedett szemhej",
    },
)

DEMO_LASHMAP_NAME = "Demo Cat Eye alap lashmap"

DEMO_LASHMAP_ZONES: tuple[dict[str, Any], ...] = (
    {
        "zone_index": 1,
        "name": "1. zona",
        "start_percent": 0,
        "end_percent": 25,
        "length_mm": 8,
        "curl": "C",
    },
    {
        "zone_index": 2,
        "name": "2. zona",
        "start_percent": 25,
        "end_percent": 50,
        "length_mm": 9,
        "curl": "C",
    },
    {
        "zone_index": 3,
        "name": "3. zona",
        "start_percent": 50,
        "end_percent": 75,
        "length_mm": 11,
        "curl": "CC",
    },
    {
        "zone_index": 4,
        "name": "4. zona",
        "start_percent": 75,
        "end_percent": 100,
        "length_mm": 10,
        "curl": "C",
    },
)

TEMPLATE_ZONE_LAYOUT: tuple[tuple[str, int, int], ...] = (
    ("Belso zona", 0, 25),
    ("Kozep-belso zona", 25, 50),
    ("Kozep-kulso zona", 50, 75),
    ("Kulso zona", 75, 100),
)

TEMPLATE_LENGTH_PROFILES: dict[StylingType, tuple[int, int, int, int]] = {
    StylingType.DOLL: (7, 9, 11, 9),
    StylingType.CAT_EYE: (7, 8, 10, 11),
    StylingType.SQUIRREL: (7, 9, 11, 9),
    StylingType.WET: (7, 8, 9, 10),
    StylingType.LAMI: (7, 8, 10, 9),
    StylingType.ANIME: (7, 10, 11, 9),
    StylingType.FOX: (7, 8, 10, 11),
    StylingType.EYELINER: (6, 7, 9, 10),
}

TEMPLATE_CURL_PROFILES: dict[StylingType, tuple[str, str, str, str]] = {
    StylingType.DOLL: ("C", "CC", "CC", "C"),
    StylingType.CAT_EYE: ("C", "C", "CC", "CC"),
    StylingType.SQUIRREL: ("C", "C", "CC", "C"),
    StylingType.WET: ("C", "C", "C", "C"),
    StylingType.LAMI: ("C", "C", "CC", "C"),
    StylingType.ANIME: ("C", "CC", "CC", "C"),
    StylingType.FOX: ("C", "C", "CC", "CC"),
    StylingType.EYELINER: ("C", "C", "M", "M"),
}

DEMO_EXTRACTED_PAGES: tuple[dict[str, str | int], ...] = (
    {
        "page_number": 1,
        "raw_text": "Cat Eye es kerek szem: a kulso harmad tulhuzasa nyujthat, de lefele allo szemnel ovatosan hasznalando.",
        "cleaned_text": "Cat Eye es kerek szem: a kulso harmad tulhuzasa nyujthat, de lefele allo szemnel ovatosan hasznalando.",
    },
    {
        "page_number": 2,
        "raw_text": "Squirrel atmenetnel a leghosszabb zona nem feltetlenul a legkulso ponton van. Ivek: C, CC vagy D a szemformahoz igazodva.",
        "cleaned_text": "Squirrel atmenetnel a leghosszabb zona nem feltetlenul a legkulso ponton van. Ivek: C, CC vagy D a szemformahoz igazodva.",
    },
    {
        "page_number": 3,
        "raw_text": "Altalanos figyelmeztetes: minden vendegre ugyanaz a styling nem alkalmazhato forras es szemforma ellenorzes nelkul.",
        "cleaned_text": "Altalanos figyelmeztetes: minden vendegre ugyanaz a styling nem alkalmazhato forras es szemforma ellenorzes nelkul.",
    },
)

DEMO_EXTRACTED_KNOWLEDGE_ITEMS: tuple[dict[str, Any], ...] = (
    {
        "demo_key": "pending-cat-eye-round-eye",
        "source_page": 1,
        "item_type": KnowledgeItemType.STYLING_RULE,
        "status": KnowledgeItemStatus.PENDING_REVIEW,
        "title": "Cat Eye kerek szemnel",
        "body": "Kerek szemnel a Cat Eye csak akkor legyen erosen kulso hangsulyos, ha nem huzza le optikailag a tekintetet.",
        "source_quote": "a kulso harmad tulhuzasa nyujthat, de lefele allo szemnel ovatosan hasznalando",
    },
    {
        "demo_key": "pending-drooping-eye-lift",
        "source_page": 1,
        "item_type": KnowledgeItemType.EYE_SHAPE_RULE,
        "status": KnowledgeItemStatus.PENDING_REVIEW,
        "title": "Lefele ivelo szem emelese",
        "body": "Lefele ivelo szemnel a kulso sarok tulhosszabbitasa helyett emelo atmenetet kell ellenorizni.",
        "source_quote": "lefele allo szemnel ovatosan hasznalando",
    },
    {
        "demo_key": "needs-revision-squirrel-zones",
        "source_page": 2,
        "item_type": KnowledgeItemType.LASHMAP_PATTERN,
        "status": KnowledgeItemStatus.NEEDS_REVISION,
        "title": "Squirrel zona bizonytalan forrasbol",
        "body": "Squirrel mintanal a leghosszabb zona beljebb kerulhet, de a pontos zonaelosztas tovabbi forrasellenorzest igenyel.",
        "source_quote": "a leghosszabb zona nem feltetlenul a legkulso ponton van",
    },
    {
        "demo_key": "approved-d-curl-deep-set",
        "source_page": 2,
        "item_type": KnowledgeItemType.CURL_RECOMMENDATION,
        "status": KnowledgeItemStatus.APPROVED,
        "title": "D iv nyito hatasa",
        "body": "D iv akkor hasznos, ha nyitottabb optikai hatas kell, de a szemhelyzet es termeszetes pillairany dont.",
        "source_quote": "Ivek: C, CC vagy D a szemformahoz igazodva",
    },
    {
        "demo_key": "rejected-one-size-fits-all",
        "source_page": 3,
        "item_type": KnowledgeItemType.WARNING,
        "status": KnowledgeItemStatus.REJECTED,
        "title": "Tul altalanos styling allitas",
        "body": "Elutasitando allitas: minden vendegre ugyanaz a styling hasznalhato. Ez szakmailag nem eleg konkret.",
        "source_quote": "minden vendegre ugyanaz a styling nem alkalmazhato",
    },
)


def database_path_from_url(database_url: str) -> Path | str:
    if not database_url.startswith("sqlite:///"):
        raise ValueError("Only sqlite:/// database URLs are supported in the local prototype.")

    raw_path = database_url.removeprefix("sqlite:///")
    if raw_path == ":memory:":
        return raw_path

    path = Path(raw_path)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path


def connect(database_url: str | None = None) -> sqlite3.Connection:
    settings = get_settings()
    resolved_url = database_url or settings.database_url
    database_path = database_path_from_url(resolved_url)

    if isinstance(database_path, Path):
        database_path.parent.mkdir(parents=True, exist_ok=True)
        connection_target = str(database_path)
    else:
        connection_target = database_path

    connection = sqlite3.connect(connection_target)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_schema(connection: sqlite3.Connection) -> None:
    for statement in SCHEMA_STATEMENTS:
        connection.execute(statement)
    _ensure_client_integration_columns(connection)
    _ensure_clients_allow_duplicate_names(connection)
    _ensure_client_indexes(connection)
    _ensure_photo_indexes(connection)
    _ensure_analysis_photo_columns(connection)
    _ensure_lashmap_asymmetry_columns(connection)
    _ensure_lashmap_template_recommendation_columns(connection)
    _ensure_extracted_knowledge_review_columns(connection)
    _seed_default_eye_shape_guides(connection)
    connection.commit()


def _ensure_client_integration_columns(connection: sqlite3.Connection) -> None:
    columns = {
        str(row["name"])
        for row in connection.execute("PRAGMA table_info(clients)").fetchall()
    }
    additions = [
        ("external_source", "TEXT"),
        ("external_client_id", "TEXT"),
        ("external_salon_id", "TEXT"),
        (
            "integration_status",
            "TEXT NOT NULL DEFAULT "
            f"'{ClientIntegrationStatus.UNLINKED.value}'",
        ),
        ("last_synced_at", "TEXT"),
    ]
    for column_name, declaration in additions:
        if column_name not in columns:
            connection.execute(f"ALTER TABLE clients ADD COLUMN {column_name} {declaration}")


def _ensure_clients_allow_duplicate_names(connection: sqlite3.Connection) -> None:
    if not _clients_table_has_legacy_name_unique(connection):
        return

    connection.commit()
    try:
        connection.execute("PRAGMA foreign_keys = OFF")
        connection.execute(
            """
            CREATE TABLE clients_next (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workspace_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                email TEXT,
                phone TEXT,
                notes TEXT,
                external_source TEXT,
                external_client_id TEXT,
                external_salon_id TEXT,
                integration_status TEXT NOT NULL DEFAULT 'unlinked',
                last_synced_at TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY(workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            """
            INSERT INTO clients_next (
                id,
                workspace_id,
                name,
                email,
                phone,
                notes,
                external_source,
                external_client_id,
                external_salon_id,
                integration_status,
                last_synced_at,
                created_at,
                updated_at
            )
            SELECT
                id,
                workspace_id,
                name,
                email,
                phone,
                notes,
                external_source,
                external_client_id,
                external_salon_id,
                COALESCE(integration_status, 'unlinked'),
                last_synced_at,
                created_at,
                updated_at
            FROM clients
            """
        )
        connection.execute("DROP TABLE clients")
        connection.execute("ALTER TABLE clients_next RENAME TO clients")
        connection.commit()
    finally:
        connection.execute("PRAGMA foreign_keys = ON")


def _clients_table_has_legacy_name_unique(connection: sqlite3.Connection) -> bool:
    indexes = connection.execute("PRAGMA index_list(clients)").fetchall()
    for index in indexes:
        if int(index["unique"]) != 1:
            continue
        columns = [
            str(row["name"])
            for row in connection.execute(
                f"PRAGMA index_info({str(index['name'])})"
            ).fetchall()
        ]
        if columns == ["workspace_id", "name"]:
            return True
    return False


def _ensure_client_indexes(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_clients_workspace_external_link
        ON clients(workspace_id, external_source, external_client_id)
        WHERE external_source IS NOT NULL AND external_client_id IS NOT NULL
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_clients_workspace_phone
        ON clients(workspace_id, phone)
        WHERE phone IS NOT NULL AND phone != ''
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_clients_workspace_email
        ON clients(workspace_id, email)
        WHERE email IS NOT NULL AND email != ''
        """
    )


def _ensure_photo_indexes(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_photos_workspace_client_created
        ON photos(workspace_id, client_id, created_at DESC, id DESC)
        """
    )


def _ensure_analysis_photo_columns(connection: sqlite3.Connection) -> None:
    columns = {
        str(row["name"])
        for row in connection.execute("PRAGMA table_info(analyses)").fetchall()
    }
    if "full_face_photo_id" not in columns:
        connection.execute("ALTER TABLE analyses ADD COLUMN full_face_photo_id INTEGER")
    if "eye_closeup_photo_id" not in columns:
        connection.execute("ALTER TABLE analyses ADD COLUMN eye_closeup_photo_id INTEGER")
    if "side_profile_photo_id" not in columns:
        connection.execute("ALTER TABLE analyses ADD COLUMN side_profile_photo_id INTEGER")
    if "needs_new_photo" not in columns:
        connection.execute(
            "ALTER TABLE analyses ADD COLUMN needs_new_photo INTEGER NOT NULL DEFAULT 0"
        )
    if "retake_reasons_json" not in columns:
        connection.execute(
            "ALTER TABLE analyses ADD COLUMN retake_reasons_json TEXT NOT NULL DEFAULT '[]'"
        )
    if "ai_suggested_eye_shape" not in columns:
        connection.execute("ALTER TABLE analyses ADD COLUMN ai_suggested_eye_shape TEXT")
    if "human_corrected_eye_shape" not in columns:
        connection.execute("ALTER TABLE analyses ADD COLUMN human_corrected_eye_shape TEXT")
    if "review_status" not in columns:
        connection.execute(
            "ALTER TABLE analyses ADD COLUMN review_status TEXT NOT NULL DEFAULT "
            f"'{EyePhotoReviewStatus.PENDING_REVIEW.value}'"
        )
    if "reviewer_notes" not in columns:
        connection.execute("ALTER TABLE analyses ADD COLUMN reviewer_notes TEXT")


def _ensure_lashmap_asymmetry_columns(connection: sqlite3.Connection) -> None:
    columns = {
        str(row["name"])
        for row in connection.execute("PRAGMA table_info(lashmaps)").fetchall()
    }
    if "is_asymmetric" not in columns:
        connection.execute(
            "ALTER TABLE lashmaps ADD COLUMN is_asymmetric INTEGER NOT NULL DEFAULT 0"
        )
    if "left_zones_json" not in columns:
        connection.execute("ALTER TABLE lashmaps ADD COLUMN left_zones_json TEXT")
    if "source_template_id" not in columns:
        connection.execute("ALTER TABLE lashmaps ADD COLUMN source_template_id INTEGER")
    if "source_analysis_id" not in columns:
        connection.execute("ALTER TABLE lashmaps ADD COLUMN source_analysis_id INTEGER")


def _ensure_lashmap_template_recommendation_columns(
    connection: sqlite3.Connection,
) -> None:
    columns = {
        str(row["name"])
        for row in connection.execute("PRAGMA table_info(lashmap_templates)").fetchall()
    }
    if "zones_json" not in columns:
        connection.execute(
            "ALTER TABLE lashmap_templates ADD COLUMN zones_json TEXT NOT NULL DEFAULT '[]'"
        )
    if "is_asymmetric" not in columns:
        connection.execute(
            "ALTER TABLE lashmap_templates ADD COLUMN is_asymmetric INTEGER NOT NULL DEFAULT 0"
        )
    if "left_zones_json" not in columns:
        connection.execute("ALTER TABLE lashmap_templates ADD COLUMN left_zones_json TEXT")
    if "recommendation_tags_json" not in columns:
        connection.execute(
            "ALTER TABLE lashmap_templates ADD COLUMN recommendation_tags_json TEXT NOT NULL DEFAULT '[]'"
        )
    if "caution_tags_json" not in columns:
        connection.execute(
            "ALTER TABLE lashmap_templates ADD COLUMN caution_tags_json TEXT NOT NULL DEFAULT '[]'"
        )
    if "avoid_tags_json" not in columns:
        connection.execute(
            "ALTER TABLE lashmap_templates ADD COLUMN avoid_tags_json TEXT NOT NULL DEFAULT '[]'"
        )


def _ensure_extracted_knowledge_review_columns(connection: sqlite3.Connection) -> None:
    columns = {
        str(row["name"])
        for row in connection.execute("PRAGMA table_info(extracted_knowledge_items)").fetchall()
    }
    if "review_notes" not in columns:
        connection.execute("ALTER TABLE extracted_knowledge_items ADD COLUMN review_notes TEXT")


def _seed_default_eye_shape_guides(connection: sqlite3.Connection) -> None:
    for guide in DEFAULT_EYE_SHAPE_GUIDES:
        connection.execute(
            """
            INSERT INTO eye_shape_guides (
                eye_shape_type,
                slug,
                name_hu,
                status
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(slug) DO NOTHING
            """,
            (
                guide["eye_shape_type"],
                guide["slug"],
                guide["name_hu"],
                EyeShapeGuideStatus.DRAFT.value,
            ),
        )


def initialize_database(
    database_url: str | None = None,
    *,
    seed_demo: bool = False,
    project_root: Path = PROJECT_ROOT,
) -> Path | str:
    resolved_url = database_url or get_settings().database_url
    database_path = database_path_from_url(resolved_url)
    connection = connect(resolved_url)
    try:
        initialize_schema(connection)
        if seed_demo:
            seed_demo_data(connection, project_root=project_root)
    finally:
        connection.close()
    return database_path


def seed_demo_data(
    connection: sqlite3.Connection,
    *,
    project_root: Path = PROJECT_ROOT,
) -> dict[str, int]:
    user_id = _upsert_demo_user(connection)
    workspace_id = _upsert_demo_workspace(connection, user_id)
    client_id = _upsert_demo_client(connection, workspace_id)
    knowledge_item_id = _upsert_demo_knowledge_item(connection, workspace_id)
    extracted_knowledge_item_ids = _seed_demo_extracted_knowledge_items(
        connection,
        project_root=project_root,
    )
    lashmap_template_ids = _seed_builtin_lashmap_templates(connection)
    lashmap_id = _upsert_demo_lashmap(connection, workspace_id, client_id)
    eye_shape_guide_count = int(
        connection.execute("SELECT COUNT(*) AS count FROM eye_shape_guides").fetchone()[
            "count"
        ]
    )
    connection.commit()
    return {
        "user_id": user_id,
        "workspace_id": workspace_id,
        "client_id": client_id,
        "knowledge_item_id": knowledge_item_id,
        "lashmap_id": lashmap_id,
        "extracted_knowledge_item_count": len(extracted_knowledge_item_ids),
        "lashmap_template_count": len(lashmap_template_ids),
        "eye_shape_guide_count": eye_shape_guide_count,
    }


def table_counts(connection: sqlite3.Connection, tables: Iterable[str] = BASE_TABLES) -> dict[str, int]:
    counts: dict[str, int] = {}
    for table in tables:
        row = connection.execute(f"SELECT COUNT(*) AS count FROM {table}").fetchone()
        counts[table] = int(row["count"])
    return counts


def _upsert_demo_user(connection: sqlite3.Connection) -> int:
    connection.execute(
        """
        INSERT INTO users (name, email, password_hash, role, is_active)
        VALUES (?, ?, ?, ?, 1)
        ON CONFLICT(email) DO UPDATE SET
            name = excluded.name,
            role = excluded.role,
            is_active = excluded.is_active,
            updated_at = datetime('now')
        """,
        (
            "Demo Szakember",
            "demo@dreamlashes.local",
            "not-for-login",
            UserRole.OWNER.value,
        ),
    )
    row = connection.execute(
        "SELECT id FROM users WHERE email = ?",
        ("demo@dreamlashes.local",),
    ).fetchone()
    return int(row["id"])


def _upsert_demo_workspace(connection: sqlite3.Connection, user_id: int) -> int:
    connection.execute(
        """
        INSERT INTO workspaces (name, type, owner_user_id, subscription_status)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(owner_user_id, name) DO UPDATE SET
            type = excluded.type,
            subscription_status = excluded.subscription_status,
            updated_at = datetime('now')
        """,
        (
            "Dreamlashes Demo Studio",
            WorkspaceType.INDIVIDUAL.value,
            user_id,
            "prototype",
        ),
    )
    row = connection.execute(
        "SELECT id FROM workspaces WHERE owner_user_id = ? AND name = ?",
        (user_id, "Dreamlashes Demo Studio"),
    ).fetchone()
    return int(row["id"])


def _upsert_demo_client(connection: sqlite3.Connection, workspace_id: int) -> int:
    row = connection.execute(
        "SELECT id FROM clients WHERE workspace_id = ? AND name = ?",
        (workspace_id, "Demo Vendeg"),
    ).fetchone()
    if row is not None:
        client_id = int(row["id"])
        connection.execute(
            """
            UPDATE clients
            SET
                email = ?,
                phone = ?,
                notes = ?,
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (
                "vendeg@dreamlashes.local",
                "+36 30 000 0000",
                "Lokalis prototipus tesztvendeg.",
                client_id,
            ),
        )
        return client_id

    connection.execute(
        """
        INSERT INTO clients (workspace_id, name, email, phone, notes)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            workspace_id,
            "Demo Vendeg",
            "vendeg@dreamlashes.local",
            "+36 30 000 0000",
            "Lokalis prototipus tesztvendeg.",
        ),
    )
    row = connection.execute("SELECT last_insert_rowid() AS id").fetchone()
    return int(row["id"])


def _upsert_demo_knowledge_item(connection: sqlite3.Connection, workspace_id: int) -> int:
    connection.execute(
        """
        INSERT INTO knowledge_items (
            workspace_id,
            item_type,
            status,
            title,
            body,
            source_document,
            source_page
        )
        SELECT ?, ?, ?, ?, ?, ?, ?
        WHERE NOT EXISTS (
            SELECT 1 FROM knowledge_items
            WHERE workspace_id = ? AND title = ?
        )
        """,
        (
            workspace_id,
            KnowledgeItemType.STYLING_RULE.value,
            KnowledgeItemStatus.PENDING_REVIEW.value,
            "Demo styling szabaly",
            "Minden PDF-bol kinyert szakmai elem emberi ellenorzesre var.",
            "demo",
            1,
            workspace_id,
            "Demo styling szabaly",
        ),
    )
    row = connection.execute(
        """
        SELECT id FROM knowledge_items
        WHERE workspace_id = ? AND title = ?
        """,
        (workspace_id, "Demo styling szabaly"),
    ).fetchone()
    return int(row["id"])


def _upsert_demo_lashmap(
    connection: sqlite3.Connection,
    workspace_id: int,
    client_id: int,
) -> int:
    zones_json = json.dumps(DEMO_LASHMAP_ZONES, ensure_ascii=False, sort_keys=True)
    existing = connection.execute(
        """
        SELECT id
        FROM lashmaps
        WHERE workspace_id = ? AND client_id = ? AND name = ?
        ORDER BY id
        LIMIT 1
        """,
        (workspace_id, client_id, DEMO_LASHMAP_NAME),
    ).fetchone()
    if existing is not None:
        lashmap_id = int(existing["id"])
        connection.execute(
            """
            UPDATE lashmaps
            SET
                styling_type = ?,
                source = ?,
                version = ?,
                notes = ?,
                zones_json = ?,
                is_asymmetric = ?,
                left_zones_json = ?,
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (
                StylingType.CAT_EYE.value,
                LashmapSource.TEMPLATE.value,
                1,
                "Demo tobb zonas lashmap a 3.2 adatmodell ellenorzesehez.",
                zones_json,
                0,
                None,
                lashmap_id,
            ),
        )
        return lashmap_id

    connection.execute(
        """
        INSERT INTO lashmaps (
            workspace_id,
            client_id,
            name,
            styling_type,
            source,
            version,
            notes,
            zones_json,
            is_asymmetric,
            left_zones_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            workspace_id,
            client_id,
            DEMO_LASHMAP_NAME,
            StylingType.CAT_EYE.value,
            LashmapSource.TEMPLATE.value,
            1,
            "Demo tobb zonas lashmap a 3.2 adatmodell ellenorzesehez.",
            zones_json,
            0,
            None,
        ),
    )
    row = connection.execute("SELECT last_insert_rowid() AS id").fetchone()
    return int(row["id"])


def _seed_builtin_lashmap_templates(connection: sqlite3.Connection) -> list[int]:
    template_ids: list[int] = []
    for styling_type, styling_label in STYLING_TYPE_LABELS.items():
        for eye_shape_type, eye_shape_label in EYE_SHAPE_TYPE_LABELS.items():
            template_ids.append(
                _upsert_builtin_lashmap_template(
                    connection,
                    styling_type=styling_type,
                    styling_label=styling_label,
                    eye_shape_type=eye_shape_type,
                    eye_shape_label=eye_shape_label,
                )
            )
    return template_ids


def _upsert_builtin_lashmap_template(
    connection: sqlite3.Connection,
    *,
    styling_type: StylingType,
    styling_label: str,
    eye_shape_type: EyeShapeType,
    eye_shape_label: str,
) -> int:
    metadata = {
        "seed": "built_in_template_catalog",
        "version": 2,
        "manual_review_required": True,
    }
    zones = _template_zones_for(styling_type)
    recommendation_tags = _template_recommendation_tags(styling_type, eye_shape_type)
    caution_tags = _template_caution_tags(styling_type, eye_shape_type)
    avoid_tags = _template_avoid_tags(styling_type, eye_shape_type)
    connection.execute(
        """
        INSERT INTO lashmap_templates (
            name,
            styling_type,
            eye_shape_type,
            description,
            rationale,
            map_notes,
            is_builtin,
            metadata_json,
            zones_json,
            is_asymmetric,
            left_zones_json,
            recommendation_tags_json,
            caution_tags_json,
            avoid_tags_json
        )
        VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?, 0, ?, ?, ?, ?)
        ON CONFLICT(styling_type, eye_shape_type) DO UPDATE SET
            name = excluded.name,
            description = excluded.description,
            rationale = excluded.rationale,
            map_notes = excluded.map_notes,
            is_builtin = excluded.is_builtin,
            metadata_json = excluded.metadata_json,
            zones_json = excluded.zones_json,
            is_asymmetric = excluded.is_asymmetric,
            left_zones_json = excluded.left_zones_json,
            recommendation_tags_json = excluded.recommendation_tags_json,
            caution_tags_json = excluded.caution_tags_json,
            avoid_tags_json = excluded.avoid_tags_json,
            updated_at = datetime('now')
        """,
        (
            f"{styling_label} - {eye_shape_label}",
            styling_type.value,
            eye_shape_type.value,
            f"Beepitett {styling_label} kiindulo sablon {eye_shape_label} szemformahoz.",
            (
                f"{styling_label} styling alapvaltozat {eye_shape_label} szemformahoz; "
                "a vegso hossz, iv es zona szakemberi ellenorzest igenyel."
            ),
            "Technikai indulo zonavaz. Kezi szakmai sablonfinomitas szukseges.",
            json.dumps(metadata, ensure_ascii=False, sort_keys=True),
            json.dumps(zones, ensure_ascii=False, sort_keys=True),
            None,
            json.dumps(recommendation_tags, ensure_ascii=False, sort_keys=True),
            json.dumps(caution_tags, ensure_ascii=False, sort_keys=True),
            json.dumps(avoid_tags, ensure_ascii=False, sort_keys=True),
        ),
    )
    row = connection.execute(
        """
        SELECT id
        FROM lashmap_templates
        WHERE styling_type = ? AND eye_shape_type = ?
        """,
        (styling_type.value, eye_shape_type.value),
    ).fetchone()
    return int(row["id"])


def _template_zones_for(styling_type: StylingType) -> list[dict[str, Any]]:
    lengths = TEMPLATE_LENGTH_PROFILES[styling_type]
    curls = TEMPLATE_CURL_PROFILES[styling_type]
    zones: list[dict[str, Any]] = []
    for index, (name, start, end) in enumerate(TEMPLATE_ZONE_LAYOUT):
        zones.append(
            {
                "zone_index": index + 1,
                "name": name,
                "start_percent": start,
                "end_percent": end,
                "length_mm": lengths[index],
                "curl": curls[index],
                "notes": "Technikai indulo zona; kezi szakmai ellenorzes szukseges.",
                "subzones": [],
            }
        )
    return zones


def _template_recommendation_tags(
    styling_type: StylingType,
    eye_shape_type: EyeShapeType,
) -> list[str]:
    return [
        f"styling:{styling_type.value}",
        f"eye_shape:{eye_shape_type.value}",
        "manual_review_required",
    ]


def _template_caution_tags(
    styling_type: StylingType,
    eye_shape_type: EyeShapeType,
) -> list[str]:
    tags: list[str] = []
    if eye_shape_type in {
        EyeShapeType.DOWNTURNED,
        EyeShapeType.SAGGING_LID,
        EyeShapeType.LOW_BROW,
    }:
        tags.append("outer_corner_caution")
    if eye_shape_type in {EyeShapeType.DEEP_SET, EyeShapeType.PROTRUDING}:
        tags.append("profile_depth_caution")
    if eye_shape_type == EyeShapeType.SMALL_NARROW:
        tags.append("short_length_caution")
    if styling_type in {
        StylingType.CAT_EYE,
        StylingType.FOX,
        StylingType.EYELINER,
    }:
        tags.append("outer_emphasis_caution")
    return tags


def _template_avoid_tags(
    styling_type: StylingType,
    eye_shape_type: EyeShapeType,
) -> list[str]:
    if (
        eye_shape_type in {EyeShapeType.DOWNTURNED, EyeShapeType.SAGGING_LID}
        and styling_type in {StylingType.FOX, StylingType.EYELINER}
    ):
        return ["strong_outer_pull"]
    return []


def _seed_demo_extracted_knowledge_items(
    connection: sqlite3.Connection,
    *,
    project_root: Path,
) -> list[int]:
    source_document_id = _upsert_demo_source_document(connection)
    page_links: dict[int, tuple[int, int]] = {}

    for page in DEMO_EXTRACTED_PAGES:
        page_number = int(page["page_number"])
        rendered_page_id = _upsert_demo_rendered_page(
            connection,
            source_document_id,
            page_number,
            project_root=project_root,
        )
        extracted_page_id = _upsert_demo_extracted_page(
            connection,
            source_document_id,
            rendered_page_id,
            page,
        )
        page_links[page_number] = (extracted_page_id, rendered_page_id)

    item_ids: list[int] = []
    for item in DEMO_EXTRACTED_KNOWLEDGE_ITEMS:
        source_page = int(item["source_page"])
        extracted_page_id, rendered_page_id = page_links[source_page]
        item_ids.append(
            _insert_demo_extracted_knowledge_item_if_missing(
                connection,
                source_document_id=source_document_id,
                extracted_page_id=extracted_page_id,
                rendered_page_id=rendered_page_id,
                item=item,
            )
        )
    return item_ids


def _upsert_demo_source_document(connection: sqlite3.Connection) -> int:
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
            "demo-admin-workflow.pdf",
            "Demo admin workflow",
            DEMO_EXTRACTED_SOURCE_FILE_PATH,
            "demo",
            len(DEMO_EXTRACTED_PAGES),
            0,
            SourceDocumentStatus.REGISTERED.value,
        ),
    )
    row = connection.execute(
        "SELECT id FROM source_documents WHERE file_path = ?",
        (DEMO_EXTRACTED_SOURCE_FILE_PATH,),
    ).fetchone()
    return int(row["id"])


def _upsert_demo_rendered_page(
    connection: sqlite3.Connection,
    source_document_id: int,
    page_number: int,
    *,
    project_root: Path,
) -> int:
    image_path = f"{DEMO_RENDERED_PAGE_DIR}/page-{page_number:04d}.png"
    _write_demo_rendered_page_image(project_root / image_path, page_number)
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
        VALUES (?, ?, ?, ?, ?, ?, NULL)
        ON CONFLICT(source_document_id, page_number) DO UPDATE SET
            image_path = excluded.image_path,
            width_px = excluded.width_px,
            height_px = excluded.height_px,
            status = excluded.status,
            error_message = excluded.error_message,
            updated_at = datetime('now')
        """,
        (
            source_document_id,
            page_number,
            image_path,
            360,
            520,
            RenderedPageStatus.RENDERED.value,
        ),
    )
    row = connection.execute(
        """
        SELECT id
        FROM rendered_pages
        WHERE source_document_id = ? AND page_number = ?
        """,
        (source_document_id, page_number),
    ).fetchone()
    return int(row["id"])


def _upsert_demo_extracted_page(
    connection: sqlite3.Connection,
    source_document_id: int,
    rendered_page_id: int,
    page: dict[str, str | int],
) -> int:
    page_number = int(page["page_number"])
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
        VALUES (?, ?, ?, ?, ?, ?, NULL)
        ON CONFLICT(source_document_id, page_number) DO UPDATE SET
            rendered_page_id = excluded.rendered_page_id,
            raw_text = excluded.raw_text,
            cleaned_text = excluded.cleaned_text,
            status = excluded.status,
            error_message = excluded.error_message,
            updated_at = datetime('now')
        """,
        (
            source_document_id,
            rendered_page_id,
            page_number,
            str(page["raw_text"]),
            str(page["cleaned_text"]),
            ExtractedPageStatus.EXTRACTED.value,
        ),
    )
    row = connection.execute(
        """
        SELECT id
        FROM extracted_pages
        WHERE source_document_id = ? AND page_number = ?
        """,
        (source_document_id, page_number),
    ).fetchone()
    return int(row["id"])


def _insert_demo_extracted_knowledge_item_if_missing(
    connection: sqlite3.Connection,
    *,
    source_document_id: int,
    extracted_page_id: int,
    rendered_page_id: int,
    item: dict[str, Any],
) -> int:
    demo_key = str(item["demo_key"])
    existing = connection.execute(
        """
        SELECT id
        FROM extracted_knowledge_items
        WHERE source_document_id = ? AND metadata_json LIKE ?
        ORDER BY id
        LIMIT 1
        """,
        (source_document_id, f'%"demo_key": "{demo_key}"%'),
    ).fetchone()
    if existing is not None:
        return int(existing["id"])

    metadata = {
        "demo": True,
        "demo_key": demo_key,
        "seed": "admin_workflow",
    }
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
            metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            source_document_id,
            extracted_page_id,
            rendered_page_id,
            int(item["source_page"]),
            item["item_type"].value,
            item["status"].value,
            str(item["title"]),
            str(item["body"]),
            str(item["source_quote"]),
            json.dumps(metadata, ensure_ascii=False, sort_keys=True),
        ),
    )
    row = connection.execute("SELECT last_insert_rowid() AS id").fetchone()
    return int(row["id"])


def _write_demo_rendered_page_image(output_path: Path, page_number: int) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(_build_demo_rendered_page_png(page_number))


def _build_demo_rendered_page_png(page_number: int) -> bytes:
    width = 360
    height = 520
    accents = {
        1: (82, 128, 106),
        2: (151, 108, 120),
        3: (96, 103, 112),
    }
    accent = accents.get(page_number, (82, 128, 106))
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            pixel = _demo_page_pixel(x, y, width, height, accent, page_number)
            raw.extend(pixel)

    signature = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"".join(
        [
            signature,
            _png_chunk(b"IHDR", ihdr),
            _png_chunk(b"IDAT", zlib.compress(bytes(raw), level=9)),
            _png_chunk(b"IEND", b""),
        ]
    )


def _demo_page_pixel(
    x: int,
    y: int,
    width: int,
    height: int,
    accent: tuple[int, int, int],
    page_number: int,
) -> tuple[int, int, int]:
    if x < 16 or x >= width - 16 or y < 16 or y >= height - 16:
        return (222, 226, 220)
    if 44 <= y <= 92 and 36 <= x <= width - 36:
        return accent
    if 126 <= y <= 138 and 44 <= x <= width - 44:
        return (174, 184, 174)
    if 170 <= y <= 410 and 44 <= x <= width - 44 and (y - 170) % 42 < 7:
        shade = 202 - (page_number * 8)
        return (shade, shade + 6, shade)
    if 428 <= y <= 466 and 48 <= x <= width - 48:
        return (236, 232, 224)
    return (250, 250, 246)


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    checksum = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", checksum)
