from pathlib import Path

from app.database import BASE_TABLES, connect, initialize_database, table_counts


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
