import json
import sqlite3
from typing import Any

from app.models import (
    Client,
    ClientCreate,
    ClientIntegrationStatus,
    ClientPhoto,
    ClientUpdate,
    PhotoType,
)


def list_clients(
    connection: sqlite3.Connection,
    *,
    workspace_id: int | None = None,
) -> list[Client]:
    clauses: list[str] = []
    parameters: list[int] = []
    if workspace_id is not None:
        clauses.append("workspace_id = ?")
        parameters.append(workspace_id)

    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = connection.execute(
        f"""
        SELECT *
        FROM clients
        {where_clause}
        ORDER BY updated_at DESC, id DESC
        """,
        parameters,
    ).fetchall()
    return [_client_from_row(row) for row in rows]


def get_client(
    connection: sqlite3.Connection,
    client_id: int,
    *,
    workspace_id: int | None = None,
) -> Client:
    clauses = ["id = ?"]
    parameters: list[int] = [client_id]
    if workspace_id is not None:
        clauses.append("workspace_id = ?")
        parameters.append(workspace_id)

    row = connection.execute(
        f"""
        SELECT *
        FROM clients
        WHERE {' AND '.join(clauses)}
        """,
        parameters,
    ).fetchone()
    if row is None:
        raise ValueError(f"Client {client_id} does not exist.")
    return _client_from_row(row)


def list_client_photos(
    connection: sqlite3.Connection,
    *,
    workspace_id: int,
    client_id: int,
    limit: int = 60,
) -> list[ClientPhoto]:
    get_client(connection, client_id, workspace_id=workspace_id)
    rows = connection.execute(
        """
        SELECT
            photos.*,
            (
                SELECT analyses.id
                FROM analyses
                WHERE analyses.workspace_id = photos.workspace_id
                    AND analyses.client_id = photos.client_id
                    AND (
                        analyses.full_face_photo_id = photos.id
                        OR analyses.eye_closeup_photo_id = photos.id
                        OR analyses.side_profile_photo_id = photos.id
                    )
                ORDER BY analyses.created_at DESC, analyses.id DESC
                LIMIT 1
            ) AS source_analysis_id
        FROM photos
        WHERE photos.workspace_id = ? AND photos.client_id = ?
        ORDER BY photos.created_at DESC, photos.id DESC
        LIMIT ?
        """,
        (workspace_id, client_id, limit),
    ).fetchall()
    return [_client_photo_from_row(row) for row in rows]


def create_client(
    connection: sqlite3.Connection,
    payload: ClientCreate,
) -> Client:
    _ensure_workspace_exists(connection, payload.workspace_id)
    try:
        connection.execute(
            """
            INSERT INTO clients (
                workspace_id,
                name,
                email,
                phone,
                notes,
                external_source,
                external_client_id,
                external_salon_id,
                integration_status,
                last_synced_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.workspace_id,
                payload.name.strip(),
                _optional_email(payload.email),
                _optional_text(payload.phone),
                _optional_text(payload.notes),
                _optional_text(payload.external_source),
                _optional_text(payload.external_client_id),
                _optional_text(payload.external_salon_id),
                payload.integration_status.value,
                _optional_text(payload.last_synced_at),
            ),
        )
    except sqlite3.IntegrityError as exc:
        raise ValueError("External client link already exists in this workspace.") from exc

    row = connection.execute("SELECT last_insert_rowid() AS id").fetchone()
    connection.commit()
    return get_client(connection, int(row["id"]))


def update_client(
    connection: sqlite3.Connection,
    client_id: int,
    payload: ClientUpdate,
    *,
    workspace_id: int | None = None,
) -> Client:
    current = get_client(connection, client_id, workspace_id=workspace_id)
    changes = payload.model_dump(exclude_unset=True)
    assignments: list[str] = []
    parameters: list[str | int | None] = []

    if "name" in changes:
        assignments.append("name = ?")
        parameters.append(str(changes["name"]).strip())
    if "email" in changes:
        assignments.append("email = ?")
        parameters.append(_optional_email(payload.email))
    if "phone" in changes:
        assignments.append("phone = ?")
        parameters.append(_optional_text(payload.phone))
    if "notes" in changes:
        assignments.append("notes = ?")
        parameters.append(_optional_text(payload.notes))
    if "external_source" in changes:
        assignments.append("external_source = ?")
        parameters.append(_optional_text(payload.external_source))
    if "external_client_id" in changes:
        assignments.append("external_client_id = ?")
        parameters.append(_optional_text(payload.external_client_id))
    if "external_salon_id" in changes:
        assignments.append("external_salon_id = ?")
        parameters.append(_optional_text(payload.external_salon_id))
    if "integration_status" in changes:
        integration_status = payload.integration_status
        if integration_status is not None:
            assignments.append("integration_status = ?")
            parameters.append(integration_status.value)
    if "last_synced_at" in changes:
        assignments.append("last_synced_at = ?")
        parameters.append(_optional_text(payload.last_synced_at))

    if not assignments:
        return current

    try:
        connection.execute(
            f"""
            UPDATE clients
            SET {', '.join([*assignments, "updated_at = datetime('now')"])}
            WHERE id = ?
            """,
            (*parameters, client_id),
        )
    except sqlite3.IntegrityError as exc:
        raise ValueError("External client link already exists in this workspace.") from exc
    connection.commit()
    return get_client(connection, client_id)


def _ensure_workspace_exists(connection: sqlite3.Connection, workspace_id: int) -> None:
    row = connection.execute(
        """
        SELECT id
        FROM workspaces
        WHERE id = ?
        """,
        (workspace_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"Workspace {workspace_id} does not exist.")


def _client_from_row(row: sqlite3.Row) -> Client:
    return Client(
        id=int(row["id"]),
        workspace_id=int(row["workspace_id"]),
        name=str(row["name"]),
        email=row["email"],
        phone=row["phone"],
        notes=row["notes"],
        external_source=row["external_source"],
        external_client_id=row["external_client_id"],
        external_salon_id=row["external_salon_id"],
        integration_status=ClientIntegrationStatus(
            str(row["integration_status"] or ClientIntegrationStatus.UNLINKED.value)
        ),
        last_synced_at=row["last_synced_at"],
    )


def _client_photo_from_row(row: sqlite3.Row) -> ClientPhoto:
    metadata = _metadata_from_json(row["metadata_json"])
    return ClientPhoto(
        id=int(row["id"]),
        workspace_id=int(row["workspace_id"]),
        client_id=int(row["client_id"]),
        photo_type=PhotoType(str(row["photo_type"])),
        created_at=str(row["created_at"]),
        original_filename=_optional_text(metadata.get("original_filename")),
        content_type=_optional_text(metadata.get("content_type")),
        size_bytes=_optional_int(metadata.get("size_bytes")),
        upload_batch_id=_optional_text(metadata.get("upload_batch_id")),
        source_analysis_id=_optional_int(row["source_analysis_id"]),
    )


def _metadata_from_json(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    try:
        parsed = json.loads(str(value))
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _optional_email(value: Any) -> str | None:
    text = _optional_text(value)
    return text.lower() if text else None


def _optional_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
