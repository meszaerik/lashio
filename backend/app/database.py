from collections.abc import Iterable
from pathlib import Path
import sqlite3

from app.config import get_settings
from app.models import (
    KnowledgeItemStatus,
    KnowledgeItemType,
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
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(workspace_id, name),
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
        status TEXT NOT NULL DEFAULT 'draft',
        confidence REAL,
        eye_features_json TEXT NOT NULL DEFAULT '{}',
        recommendations_json TEXT NOT NULL DEFAULT '[]',
        warnings_json TEXT NOT NULL DEFAULT '[]',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY(workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE,
        FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE CASCADE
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
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY(workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE,
        FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE CASCADE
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
)

BASE_TABLES: tuple[str, ...] = (
    "users",
    "workspaces",
    "clients",
    "photos",
    "analyses",
    "lashmaps",
    "source_documents",
    "rendered_pages",
    "extracted_pages",
    "extracted_knowledge_items",
    "knowledge_items",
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
    connection.commit()


def initialize_database(database_url: str | None = None, *, seed_demo: bool = False) -> Path | str:
    resolved_url = database_url or get_settings().database_url
    database_path = database_path_from_url(resolved_url)
    connection = connect(resolved_url)
    try:
        initialize_schema(connection)
        if seed_demo:
            seed_demo_data(connection)
    finally:
        connection.close()
    return database_path


def seed_demo_data(connection: sqlite3.Connection) -> dict[str, int]:
    user_id = _upsert_demo_user(connection)
    workspace_id = _upsert_demo_workspace(connection, user_id)
    client_id = _upsert_demo_client(connection, workspace_id)
    knowledge_item_id = _upsert_demo_knowledge_item(connection, workspace_id)
    connection.commit()
    return {
        "user_id": user_id,
        "workspace_id": workspace_id,
        "client_id": client_id,
        "knowledge_item_id": knowledge_item_id,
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
    connection.execute(
        """
        INSERT INTO clients (workspace_id, name, email, phone, notes)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(workspace_id, name) DO UPDATE SET
            email = excluded.email,
            phone = excluded.phone,
            notes = excluded.notes,
            updated_at = datetime('now')
        """,
        (
            workspace_id,
            "Demo Vendeg",
            "vendeg@dreamlashes.local",
            "+36 30 000 0000",
            "Lokalis prototipus tesztvendeg.",
        ),
    )
    row = connection.execute(
        "SELECT id FROM clients WHERE workspace_id = ? AND name = ?",
        (workspace_id, "Demo Vendeg"),
    ).fetchone()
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
