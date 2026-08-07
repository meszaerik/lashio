import json
import sqlite3
from typing import Any

from app.models import (
    Lashmap,
    LashmapCreate,
    LashmapSource,
    LashmapUpdate,
    LashmapZone,
    StylingType,
)


def create_lashmap(
    connection: sqlite3.Connection,
    payload: LashmapCreate,
) -> Lashmap:
    _ensure_client_belongs_to_workspace(
        connection,
        workspace_id=payload.workspace_id,
        client_id=payload.client_id,
    )
    is_template = payload.source == LashmapSource.TEMPLATE
    is_asymmetric = False if is_template else payload.is_asymmetric
    left_zones = None if is_template else payload.left_zones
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
            left_zones_json,
            source_template_id,
            source_analysis_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payload.workspace_id,
            payload.client_id,
            payload.name.strip(),
            payload.styling_type.value,
            payload.source.value,
            payload.version,
            _optional_text(payload.notes),
            _zones_to_json(payload.zones),
            int(is_asymmetric),
            _optional_zones_to_json(left_zones if is_asymmetric else None),
            payload.source_template_id,
            payload.source_analysis_id,
        ),
    )
    row = connection.execute("SELECT last_insert_rowid() AS id").fetchone()
    connection.commit()
    return get_lashmap(connection, int(row["id"]))


def get_lashmap(connection: sqlite3.Connection, lashmap_id: int) -> Lashmap:
    row = connection.execute(
        """
        SELECT *
        FROM lashmaps
        WHERE id = ?
        """,
        (lashmap_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"Lashmap {lashmap_id} does not exist.")
    return _lashmap_from_row(row)


def update_lashmap(
    connection: sqlite3.Connection,
    lashmap_id: int,
    payload: LashmapUpdate,
) -> Lashmap:
    current_lashmap = get_lashmap(connection, lashmap_id)
    changes = payload.model_dump(exclude_unset=True)
    assignments: list[str] = []
    parameters: list[str | int | None] = []

    if "client_id" in changes:
        client_id = payload.client_id
        if client_id is not None:
            _ensure_client_belongs_to_workspace(
                connection,
                workspace_id=current_lashmap.workspace_id,
                client_id=client_id,
            )
            assignments.append("client_id = ?")
            parameters.append(client_id)

    if "name" in changes:
        assignments.append("name = ?")
        parameters.append(str(changes["name"]).strip())

    if "styling_type" in changes:
        styling_type = payload.styling_type
        if styling_type is not None:
            assignments.append("styling_type = ?")
            parameters.append(styling_type.value)

    if "source" in changes:
        source = payload.source
        if source is not None:
            assignments.append("source = ?")
            parameters.append(source.value)

    if "version" in changes:
        version = payload.version
        if version is not None:
            assignments.append("version = ?")
            parameters.append(version)

    if "notes" in changes:
        assignments.append("notes = ?")
        parameters.append(_optional_text(payload.notes))

    if "zones" in changes:
        zones = payload.zones
        if zones is not None:
            assignments.append("zones_json = ?")
            parameters.append(_zones_to_json(zones))

    if "is_asymmetric" in changes:
        assignments.append("is_asymmetric = ?")
        parameters.append(int(bool(payload.is_asymmetric)))
        if payload.is_asymmetric is False and "left_zones" not in changes:
            assignments.append("left_zones_json = ?")
            parameters.append(None)

    if "left_zones" in changes:
        assignments.append("left_zones_json = ?")
        parameters.append(_optional_zones_to_json(payload.left_zones))

    if "source_template_id" in changes:
        assignments.append("source_template_id = ?")
        parameters.append(payload.source_template_id)

    if "source_analysis_id" in changes:
        assignments.append("source_analysis_id = ?")
        parameters.append(payload.source_analysis_id)

    if not assignments:
        return get_lashmap(connection, lashmap_id)

    set_clause = ",\n            ".join([*assignments, "updated_at = datetime('now')"])
    connection.execute(
        f"""
        UPDATE lashmaps
        SET {set_clause}
        WHERE id = ?
        """,
        (*parameters, lashmap_id),
    )
    connection.commit()
    return get_lashmap(connection, lashmap_id)

def list_lashmaps(
    connection: sqlite3.Connection,
    *,
    workspace_id: int | None = None,
    client_id: int | None = None,
    source: LashmapSource | None = None,
    styling_type: StylingType | None = None,
) -> list[Lashmap]:
    clauses: list[str] = []
    parameters: list[int | str] = []
    if workspace_id is not None:
        clauses.append("workspace_id = ?")
        parameters.append(workspace_id)
    if client_id is not None:
        clauses.append("client_id = ?")
        parameters.append(client_id)
    if source is not None:
        clauses.append("source = ?")
        parameters.append(source.value)
    if styling_type is not None:
        clauses.append("styling_type = ?")
        parameters.append(styling_type.value)

    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = connection.execute(
        f"""
        SELECT *
        FROM lashmaps
        {where_clause}
        ORDER BY
            updated_at DESC,
            id DESC
        """,
        parameters,
    ).fetchall()
    return [_lashmap_from_row(row) for row in rows]


def _ensure_client_belongs_to_workspace(
    connection: sqlite3.Connection,
    *,
    workspace_id: int,
    client_id: int,
) -> None:
    row = connection.execute(
        """
        SELECT id
        FROM clients
        WHERE id = ? AND workspace_id = ?
        """,
        (client_id, workspace_id),
    ).fetchone()
    if row is None:
        raise ValueError(
            f"Client {client_id} does not belong to workspace {workspace_id}."
        )


def _lashmap_from_row(row: sqlite3.Row) -> Lashmap:
    return Lashmap(
        id=int(row["id"]),
        workspace_id=int(row["workspace_id"]),
        client_id=int(row["client_id"]),
        name=str(row["name"]),
        styling_type=StylingType(str(row["styling_type"])),
        source=LashmapSource(str(row["source"])),
        version=int(row["version"]),
        notes=row["notes"],
        zones=_zones_from_json(str(row["zones_json"])),
        is_asymmetric=bool(row["is_asymmetric"]),
        left_zones=_optional_zones_from_json(row["left_zones_json"]),
        source_template_id=row["source_template_id"],
        source_analysis_id=row["source_analysis_id"],
    )


def _zones_to_json(zones: list[LashmapZone]) -> str:
    return json.dumps(
        [zone.model_dump(mode="json") for zone in zones],
        ensure_ascii=False,
        sort_keys=True,
    )


def _optional_zones_to_json(zones: list[LashmapZone] | None) -> str | None:
    if zones is None:
        return None
    return _zones_to_json(zones)


def _zones_from_json(value: str) -> list[LashmapZone]:
    decoded = json.loads(value or "[]")
    if not isinstance(decoded, list):
        return []
    return [LashmapZone.model_validate(zone) for zone in decoded if isinstance(zone, dict)]


def _optional_zones_from_json(value: Any) -> list[LashmapZone] | None:
    if value is None:
        return None
    zones = _zones_from_json(str(value))
    return zones or None


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
