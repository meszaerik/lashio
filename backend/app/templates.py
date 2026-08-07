import json
import sqlite3
from typing import Any

from app.models import (
    EyeDistanceType,
    EyeShapeType,
    LashmapTemplate,
    LashmapTemplateUpdate,
    LashmapZone,
    StylingType,
)


def list_lashmap_templates(
    connection: sqlite3.Connection,
    *,
    styling_type: StylingType | None = None,
    eye_shape_type: EyeShapeType | None = None,
    eye_distance_type: EyeDistanceType | None = None,
) -> list[LashmapTemplate]:
    clauses: list[str] = []
    parameters: list[str] = []
    if styling_type is not None:
        clauses.append("styling_type = ?")
        parameters.append(styling_type.value)
    if eye_shape_type is not None:
        clauses.append("eye_shape_type = ?")
        parameters.append(eye_shape_type.value)
    if eye_distance_type is not None:
        clauses.append("eye_distance_type = ?")
        parameters.append(eye_distance_type.value)

    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = connection.execute(
        f"""
        SELECT *
        FROM lashmap_templates
        {where_clause}
        ORDER BY
            styling_type COLLATE NOCASE,
            eye_shape_type COLLATE NOCASE,
            eye_distance_type COLLATE NOCASE,
            id
        """,
        parameters,
    ).fetchall()
    return [_lashmap_template_from_row(row) for row in rows]


def get_lashmap_template(
    connection: sqlite3.Connection,
    template_id: int,
) -> LashmapTemplate:
    row = connection.execute(
        """
        SELECT *
        FROM lashmap_templates
        WHERE id = ?
        """,
        (template_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"Lashmap template {template_id} does not exist.")
    return _lashmap_template_from_row(row)


def update_lashmap_template(
    connection: sqlite3.Connection,
    template_id: int,
    payload: LashmapTemplateUpdate,
) -> LashmapTemplate:
    current_template = get_lashmap_template(connection, template_id)
    changes = payload.model_dump(exclude_unset=True)
    assignments: list[str] = []
    parameters: list[str | int | None] = []

    if "name" in changes:
        assignments.append("name = ?")
        parameters.append(str(changes["name"]).strip())

    if "description" in changes:
        assignments.append("description = ?")
        parameters.append(str(changes["description"]).strip())

    if "rationale" in changes:
        assignments.append("rationale = ?")
        parameters.append(str(changes["rationale"]).strip())

    if "map_notes" in changes:
        assignments.append("map_notes = ?")
        parameters.append(_optional_text(payload.map_notes))

    if "zones" in changes and payload.zones is not None:
        assignments.append("zones_json = ?")
        parameters.append(_zones_to_json(payload.zones))

    if not assignments:
        return current_template

    metadata = {
        **current_template.metadata,
        "manual_template_edit": True,
        "manual_template_edit_source": "template_editor",
    }
    assignments.append("metadata_json = ?")
    parameters.append(json.dumps(metadata, ensure_ascii=False, sort_keys=True))

    set_clause = ",\n            ".join([*assignments, "updated_at = datetime('now')"])
    connection.execute(
        f"""
        UPDATE lashmap_templates
        SET {set_clause}
        WHERE id = ?
        """,
        (*parameters, template_id),
    )
    connection.commit()
    return get_lashmap_template(connection, template_id)


def _lashmap_template_from_row(row: sqlite3.Row) -> LashmapTemplate:
    return LashmapTemplate(
        id=int(row["id"]),
        name=str(row["name"]),
        styling_type=StylingType(str(row["styling_type"])),
        eye_shape_type=EyeShapeType(str(row["eye_shape_type"])),
        eye_distance_type=EyeDistanceType(str(row["eye_distance_type"])),
        description=str(row["description"]),
        rationale=str(row["rationale"]),
        map_notes=row["map_notes"],
        is_builtin=bool(row["is_builtin"]),
        metadata=_metadata_from_json(str(row["metadata_json"])),
        zones=_zones_from_json(str(row["zones_json"])),
        is_asymmetric=bool(row["is_asymmetric"]),
        left_zones=_optional_zones_from_json(row["left_zones_json"]),
        recommendation_tags=_list_from_json(str(row["recommendation_tags_json"])),
        caution_tags=_list_from_json(str(row["caution_tags_json"])),
        avoid_tags=_list_from_json(str(row["avoid_tags_json"])),
    )


def _metadata_from_json(value: str) -> dict[str, Any]:
    decoded = json.loads(value or "{}")
    if isinstance(decoded, dict):
        return decoded
    return {}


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


def _zones_to_json(zones: list[LashmapZone]) -> str:
    return json.dumps(
        [zone.model_dump(mode="json") for zone in zones],
        ensure_ascii=False,
        sort_keys=True,
    )


def _list_from_json(value: str) -> list[str]:
    decoded = json.loads(value or "[]")
    if not isinstance(decoded, list):
        return []
    return [str(item) for item in decoded if str(item).strip()]


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
