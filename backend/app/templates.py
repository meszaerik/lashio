import json
import sqlite3
from typing import Any

from app.models import EyeShapeType, LashmapTemplate, LashmapZone, StylingType


def list_lashmap_templates(
    connection: sqlite3.Connection,
    *,
    styling_type: StylingType | None = None,
    eye_shape_type: EyeShapeType | None = None,
) -> list[LashmapTemplate]:
    clauses: list[str] = []
    parameters: list[str] = []
    if styling_type is not None:
        clauses.append("styling_type = ?")
        parameters.append(styling_type.value)
    if eye_shape_type is not None:
        clauses.append("eye_shape_type = ?")
        parameters.append(eye_shape_type.value)

    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = connection.execute(
        f"""
        SELECT *
        FROM lashmap_templates
        {where_clause}
        ORDER BY
            styling_type COLLATE NOCASE,
            eye_shape_type COLLATE NOCASE,
            id
        """,
        parameters,
    ).fetchall()
    return [_lashmap_template_from_row(row) for row in rows]


def _lashmap_template_from_row(row: sqlite3.Row) -> LashmapTemplate:
    return LashmapTemplate(
        id=int(row["id"]),
        name=str(row["name"]),
        styling_type=StylingType(str(row["styling_type"])),
        eye_shape_type=EyeShapeType(str(row["eye_shape_type"])),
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


def _list_from_json(value: str) -> list[str]:
    decoded = json.loads(value or "[]")
    if not isinstance(decoded, list):
        return []
    return [str(item) for item in decoded if str(item).strip()]
