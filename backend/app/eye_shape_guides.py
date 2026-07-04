import json
import sqlite3
from typing import Any

from app.models import (
    EyeShapeGuide,
    EyeShapeGuideCreate,
    EyeShapeGuideLinkedKnowledgeItem,
    EyeShapeGuideSourcePage,
    EyeShapeGuideStatus,
    EyeShapeGuideSummary,
    EyeShapeGuideUpdate,
    KnowledgeItemStatus,
    KnowledgeItemType,
)


LIST_JSON_COLUMNS: dict[str, str] = {
    "recommended_stylings": "recommended_stylings_json",
    "avoid_stylings": "avoid_stylings_json",
    "recommended_curls": "recommended_curls_json",
    "avoid_curls": "avoid_curls_json",
    "warnings": "warnings_json",
}


TEXT_COLUMNS: set[str] = {
    "recognition_notes",
    "styling_goal",
    "length_logic",
    "mapping_direction",
    "preferred_effect",
    "review_notes",
}


def list_eye_shape_guides(
    connection: sqlite3.Connection,
    *,
    status: EyeShapeGuideStatus | None = None,
    q: str | None = None,
) -> list[EyeShapeGuideSummary]:
    clauses: list[str] = []
    parameters: list[str] = []
    if status is not None:
        clauses.append("eye_shape_guides.status = ?")
        parameters.append(status.value)

    search_query = q.strip() if q is not None else ""
    if search_query:
        clauses.append(
            """
            (
                eye_shape_guides.name_hu LIKE ? COLLATE NOCASE
                OR eye_shape_guides.slug LIKE ? COLLATE NOCASE
                OR eye_shape_guides.eye_shape_type LIKE ? COLLATE NOCASE
                OR COALESCE(eye_shape_guides.styling_goal, '') LIKE ? COLLATE NOCASE
                OR COALESCE(eye_shape_guides.recognition_notes, '') LIKE ? COLLATE NOCASE
            )
            """
        )
        pattern = f"%{search_query}%"
        parameters.extend([pattern, pattern, pattern, pattern, pattern])

    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = connection.execute(
        f"""
        SELECT
            eye_shape_guides.*,
            COUNT(eye_shape_guide_knowledge_links.knowledge_item_id)
                AS linked_knowledge_item_count
        FROM eye_shape_guides
        LEFT JOIN eye_shape_guide_knowledge_links
            ON eye_shape_guide_knowledge_links.guide_id = eye_shape_guides.id
        {where_clause}
        GROUP BY eye_shape_guides.id
        ORDER BY
            CASE eye_shape_guides.status
                WHEN 'draft' THEN 1
                WHEN 'needs_revision' THEN 2
                WHEN 'approved' THEN 3
                ELSE 4
            END,
            eye_shape_guides.id
        """,
        parameters,
    ).fetchall()

    return [
        _eye_shape_guide_summary_from_row(
            row,
            source_pages=_list_source_pages_for_guide(connection, int(row["id"])),
        )
        for row in rows
    ]


def get_eye_shape_guide(
    connection: sqlite3.Connection,
    guide_id: int,
) -> EyeShapeGuide:
    return _get_eye_shape_guide(connection, guide_id)


def create_eye_shape_guide(
    connection: sqlite3.Connection,
    payload: EyeShapeGuideCreate,
) -> EyeShapeGuide:
    try:
        connection.execute(
            """
            INSERT INTO eye_shape_guides (
                eye_shape_type,
                slug,
                name_hu,
                recognition_notes,
                styling_goal,
                recommended_stylings_json,
                avoid_stylings_json,
                recommended_curls_json,
                avoid_curls_json,
                length_logic,
                mapping_direction,
                preferred_effect,
                warnings_json,
                status,
                review_notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                _required_text(payload.eye_shape_type, "eye_shape_type"),
                _required_text(payload.slug, "slug"),
                _required_text(payload.name_hu, "name_hu"),
                _optional_text(payload.recognition_notes),
                _optional_text(payload.styling_goal),
                _list_json(payload.recommended_stylings),
                _list_json(payload.avoid_stylings),
                _list_json(payload.recommended_curls),
                _list_json(payload.avoid_curls),
                _optional_text(payload.length_logic),
                _optional_text(payload.mapping_direction),
                _optional_text(payload.preferred_effect),
                _list_json(payload.warnings),
                payload.status.value,
                _optional_text(payload.review_notes),
            ),
        )
        guide_id = int(connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"])
        connection.commit()
    except sqlite3.IntegrityError as exc:
        raise ValueError(f"Eye shape guide slug already exists: {payload.slug}") from exc
    return _get_eye_shape_guide(connection, guide_id)


def update_eye_shape_guide(
    connection: sqlite3.Connection,
    guide_id: int,
    payload: EyeShapeGuideUpdate,
) -> EyeShapeGuide:
    _get_eye_shape_guide_row(connection, guide_id)
    changes = payload.model_dump(exclude_unset=True)
    assignments: list[str] = []
    parameters: list[str | None] = []

    for field_name in ("eye_shape_type", "slug", "name_hu"):
        if field_name in changes:
            assignments.append(f"{field_name} = ?")
            parameters.append(_required_text(changes[field_name], field_name))

    for field_name in TEXT_COLUMNS:
        if field_name in changes:
            assignments.append(f"{field_name} = ?")
            parameters.append(_optional_text(changes[field_name]))

    for field_name, column_name in LIST_JSON_COLUMNS.items():
        if field_name in changes:
            assignments.append(f"{column_name} = ?")
            parameters.append(_list_json(changes[field_name] or []))

    if "status" in changes:
        raw_status = changes["status"]
        status = (
            raw_status
            if isinstance(raw_status, EyeShapeGuideStatus)
            else EyeShapeGuideStatus(str(raw_status))
        )
        assignments.append("status = ?")
        parameters.append(status.value)

    if not assignments:
        return _get_eye_shape_guide(connection, guide_id)

    set_clause = ",\n            ".join([*assignments, "updated_at = datetime('now')"])
    try:
        connection.execute(
            f"""
            UPDATE eye_shape_guides
            SET {set_clause}
            WHERE id = ?
            """,
            (*parameters, guide_id),
        )
        connection.commit()
    except sqlite3.IntegrityError as exc:
        raise ValueError("Eye shape guide slug already exists.") from exc
    return _get_eye_shape_guide(connection, guide_id)


def delete_eye_shape_guide(connection: sqlite3.Connection, guide_id: int) -> None:
    _get_eye_shape_guide_row(connection, guide_id)
    connection.execute("DELETE FROM eye_shape_guides WHERE id = ?", (guide_id,))
    connection.commit()


def add_eye_shape_guide_knowledge_link(
    connection: sqlite3.Connection,
    guide_id: int,
    knowledge_item_id: int,
) -> EyeShapeGuide:
    _get_eye_shape_guide_row(connection, guide_id)
    knowledge_row = _get_linkable_knowledge_item_row(connection, knowledge_item_id)
    if str(knowledge_row["status"]) != KnowledgeItemStatus.APPROVED.value:
        raise ValueError("Only approved knowledge items can be linked to an eye shape guide.")

    connection.execute(
        """
        INSERT OR IGNORE INTO eye_shape_guide_knowledge_links (
            guide_id,
            knowledge_item_id
        )
        VALUES (?, ?)
        """,
        (guide_id, knowledge_item_id),
    )
    connection.commit()
    return _get_eye_shape_guide(connection, guide_id)


def remove_eye_shape_guide_knowledge_link(
    connection: sqlite3.Connection,
    guide_id: int,
    knowledge_item_id: int,
) -> EyeShapeGuide:
    _get_eye_shape_guide_row(connection, guide_id)
    connection.execute(
        """
        DELETE FROM eye_shape_guide_knowledge_links
        WHERE guide_id = ? AND knowledge_item_id = ?
        """,
        (guide_id, knowledge_item_id),
    )
    connection.commit()
    return _get_eye_shape_guide(connection, guide_id)


def _get_eye_shape_guide(
    connection: sqlite3.Connection,
    guide_id: int,
) -> EyeShapeGuide:
    row = _get_eye_shape_guide_row(connection, guide_id)
    linked_items = _list_linked_knowledge_items(connection, guide_id)
    source_pages = _list_source_pages_for_guide(connection, guide_id)
    return _eye_shape_guide_from_row(
        row,
        linked_knowledge_items=linked_items,
        source_pages=source_pages,
    )


def _get_eye_shape_guide_row(
    connection: sqlite3.Connection,
    guide_id: int,
) -> sqlite3.Row:
    row = connection.execute(
        """
        SELECT *
        FROM eye_shape_guides
        WHERE id = ?
        """,
        (guide_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"Eye shape guide {guide_id} does not exist.")
    return row


def _get_linkable_knowledge_item_row(
    connection: sqlite3.Connection,
    knowledge_item_id: int,
) -> sqlite3.Row:
    row = connection.execute(
        """
        SELECT *
        FROM extracted_knowledge_items
        WHERE id = ?
        """,
        (knowledge_item_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"Knowledge item {knowledge_item_id} does not exist.")
    return row


def _list_linked_knowledge_items(
    connection: sqlite3.Connection,
    guide_id: int,
) -> list[EyeShapeGuideLinkedKnowledgeItem]:
    rows = connection.execute(
        """
        SELECT
            extracted_knowledge_items.*,
            source_documents.display_name AS source_document_name
        FROM eye_shape_guide_knowledge_links
        JOIN extracted_knowledge_items
            ON extracted_knowledge_items.id =
                eye_shape_guide_knowledge_links.knowledge_item_id
        JOIN source_documents
            ON source_documents.id = extracted_knowledge_items.source_document_id
        WHERE eye_shape_guide_knowledge_links.guide_id = ?
        ORDER BY
            source_documents.display_name COLLATE NOCASE,
            extracted_knowledge_items.source_page,
            extracted_knowledge_items.id
        """,
        (guide_id,),
    ).fetchall()
    return [
        EyeShapeGuideLinkedKnowledgeItem(
            id=int(row["id"]),
            item_type=KnowledgeItemType(str(row["item_type"])),
            title=str(row["title"]),
            body=str(row["body"]),
            source_quote=row["source_quote"],
            source_document_name=row["source_document_name"],
            source_page=int(row["source_page"]),
        )
        for row in rows
    ]


def _list_source_pages_for_guide(
    connection: sqlite3.Connection,
    guide_id: int,
) -> list[EyeShapeGuideSourcePage]:
    rows = connection.execute(
        """
        SELECT DISTINCT
            source_documents.id AS source_document_id,
            source_documents.display_name AS source_document_name,
            extracted_knowledge_items.source_page AS source_page
        FROM eye_shape_guide_knowledge_links
        JOIN extracted_knowledge_items
            ON extracted_knowledge_items.id =
                eye_shape_guide_knowledge_links.knowledge_item_id
        JOIN source_documents
            ON source_documents.id = extracted_knowledge_items.source_document_id
        WHERE eye_shape_guide_knowledge_links.guide_id = ?
        ORDER BY
            source_documents.display_name COLLATE NOCASE,
            extracted_knowledge_items.source_page
        """,
        (guide_id,),
    ).fetchall()
    return [
        EyeShapeGuideSourcePage(
            source_document_id=int(row["source_document_id"]),
            source_document_name=str(row["source_document_name"]),
            source_page=int(row["source_page"]),
        )
        for row in rows
    ]


def _eye_shape_guide_summary_from_row(
    row: sqlite3.Row,
    *,
    source_pages: list[EyeShapeGuideSourcePage],
) -> EyeShapeGuideSummary:
    return EyeShapeGuideSummary(
        id=int(row["id"]),
        eye_shape_type=str(row["eye_shape_type"]),
        slug=str(row["slug"]),
        name_hu=str(row["name_hu"]),
        status=EyeShapeGuideStatus(str(row["status"])),
        styling_goal=row["styling_goal"],
        linked_knowledge_item_count=int(row["linked_knowledge_item_count"]),
        source_pages=source_pages,
    )


def _eye_shape_guide_from_row(
    row: sqlite3.Row,
    *,
    linked_knowledge_items: list[EyeShapeGuideLinkedKnowledgeItem],
    source_pages: list[EyeShapeGuideSourcePage],
) -> EyeShapeGuide:
    return EyeShapeGuide(
        id=int(row["id"]),
        eye_shape_type=str(row["eye_shape_type"]),
        slug=str(row["slug"]),
        name_hu=str(row["name_hu"]),
        recognition_notes=row["recognition_notes"],
        styling_goal=row["styling_goal"],
        recommended_stylings=_string_list_from_json(str(row["recommended_stylings_json"])),
        avoid_stylings=_string_list_from_json(str(row["avoid_stylings_json"])),
        recommended_curls=_string_list_from_json(str(row["recommended_curls_json"])),
        avoid_curls=_string_list_from_json(str(row["avoid_curls_json"])),
        length_logic=row["length_logic"],
        mapping_direction=row["mapping_direction"],
        preferred_effect=row["preferred_effect"],
        warnings=_string_list_from_json(str(row["warnings_json"])),
        status=EyeShapeGuideStatus(str(row["status"])),
        review_notes=row["review_notes"],
        linked_knowledge_items=linked_knowledge_items,
        source_pages=source_pages,
    )


def _required_text(value: Any, field_name: str) -> str:
    text = str(value).strip()
    if not text:
        raise ValueError(f"{field_name} cannot be empty.")
    return text


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _list_json(values: list[str]) -> str:
    return json.dumps(_clean_string_list(values), ensure_ascii=False, sort_keys=True)


def _string_list_from_json(value: str) -> list[str]:
    decoded = json.loads(value or "[]")
    if not isinstance(decoded, list):
        return []
    return _clean_string_list(decoded)


def _clean_string_list(values: list[Any]) -> list[str]:
    cleaned: list[str] = []
    for value in values:
        text = str(value).strip()
        if text:
            cleaned.append(text)
    return cleaned
