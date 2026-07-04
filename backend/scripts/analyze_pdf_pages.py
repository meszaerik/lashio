from argparse import ArgumentParser
import json
from pathlib import Path
import sqlite3
import sys
from typing import Any

import httpx


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import get_settings
from app.database import connect, initialize_schema
from app.models import RenderedPageStatus


DEFAULT_BACKEND_URL = "http://127.0.0.1:8010"


def main() -> None:
    parser = ArgumentParser(
        description="Analyze rendered Dreamlashes ONE PDF pages with the running backend AI endpoint."
    )
    parser.add_argument(
        "--database-url",
        default=get_settings().database_url,
        help="SQLite URL. Defaults to DATABASE_URL or the local prototype database.",
    )
    parser.add_argument(
        "--backend-url",
        default=DEFAULT_BACKEND_URL,
        help="Running FastAPI backend URL. Defaults to http://127.0.0.1:8010.",
    )
    parser.add_argument(
        "--workspace-id",
        type=int,
        default=1,
        help="Workspace id used for AI usage logging.",
    )
    parser.add_argument(
        "--user-id",
        type=int,
        default=None,
        help="Optional user id used for AI usage logging.",
    )
    parser.add_argument(
        "--source-document-id",
        action="append",
        type=int,
        default=[],
        help="Source document id to analyze. Can be repeated. Defaults to all non-demo PDFs.",
    )
    parser.add_argument(
        "--start-page",
        type=int,
        default=None,
        help="Analyze only pages greater than or equal to this page number.",
    )
    parser.add_argument(
        "--end-page",
        type=int,
        default=None,
        help="Analyze only pages less than or equal to this page number.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of pages to analyze in this run.",
    )
    parser.add_argument(
        "--image-detail",
        choices=("low", "high", "auto", "original"),
        default="high",
        help="Image detail passed to the PDF page AI endpoint.",
    )
    parser.add_argument(
        "--include-demo",
        action="store_true",
        help="Include demo source documents. By default only real training PDFs are analyzed.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Analyze pages even if they already have AI-generated knowledge items.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print selected pages without calling the AI endpoint.",
    )
    parser.add_argument(
        "--stop-on-error",
        action="store_true",
        help="Stop at the first failed page instead of continuing.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=180.0,
        help="HTTP timeout per analyzed page in seconds.",
    )
    args = parser.parse_args()

    connection = connect(args.database_url)
    try:
        initialize_schema(connection)
        pages = _select_pages(
            connection,
            source_document_ids=args.source_document_id,
            include_demo=args.include_demo,
            start_page=args.start_page,
            end_page=args.end_page,
            force=args.force,
            limit=args.limit,
        )
    finally:
        connection.close()

    print(f"Selected pages: {len(pages)}")
    for page in pages:
        print(
            "- "
            f"rendered_page_id={page['rendered_page_id']} "
            f"source_document_id={page['source_document_id']} "
            f"{page['source_document_name']} page {page['page_number']}"
        )

    if args.dry_run or not pages:
        return

    analyzed_count = 0
    created_item_count = 0
    failed_count = 0
    payload: dict[str, Any] = {
        "workspace_id": args.workspace_id,
        "image_detail": args.image_detail,
    }
    if args.user_id is not None:
        payload["user_id"] = args.user_id

    with httpx.Client(base_url=args.backend_url.rstrip("/"), timeout=args.timeout) as client:
        for index, page in enumerate(pages, start=1):
            rendered_page_id = int(page["rendered_page_id"])
            label = (
                f"[{index}/{len(pages)}] "
                f"{page['source_document_name']} page {page['page_number']} "
                f"(rendered_page_id={rendered_page_id})"
            )
            try:
                response = client.post(
                    f"/ai/pdf-pages/{rendered_page_id}/analyze",
                    json=payload,
                )
                response.raise_for_status()
                result = response.json()
                item_count = len(result.get("extracted_items", []))
                analyzed_count += 1
                created_item_count += item_count
                print(f"{label}: ok, extracted_items={item_count}")
            except Exception as exc:
                failed_count += 1
                print(f"{label}: failed: {exc}", file=sys.stderr)
                if args.stop_on_error:
                    raise

    print("PDF page analysis complete.")
    print(f"- analyzed pages: {analyzed_count}")
    print(f"- created knowledge items: {created_item_count}")
    print(f"- failed pages: {failed_count}")


def _select_pages(
    connection: sqlite3.Connection,
    *,
    source_document_ids: list[int],
    include_demo: bool,
    start_page: int | None,
    end_page: int | None,
    force: bool,
    limit: int | None,
) -> list[sqlite3.Row]:
    clauses = ["rendered_pages.status = ?"]
    parameters: list[Any] = [RenderedPageStatus.RENDERED.value]

    if source_document_ids:
        placeholders = ", ".join("?" for _ in source_document_ids)
        clauses.append(f"source_documents.id IN ({placeholders})")
        parameters.extend(source_document_ids)

    if not include_demo:
        clauses.append("source_documents.version != ?")
        parameters.append("demo")

    if start_page is not None:
        clauses.append("rendered_pages.page_number >= ?")
        parameters.append(start_page)

    if end_page is not None:
        clauses.append("rendered_pages.page_number <= ?")
        parameters.append(end_page)

    rows = connection.execute(
        f"""
        SELECT
            rendered_pages.id AS rendered_page_id,
            rendered_pages.page_number,
            source_documents.id AS source_document_id,
            source_documents.display_name AS source_document_name
        FROM rendered_pages
        JOIN source_documents
            ON source_documents.id = rendered_pages.source_document_id
        WHERE {' AND '.join(clauses)}
        ORDER BY
            source_documents.id,
            rendered_pages.page_number
        """,
        parameters,
    ).fetchall()

    selected_rows: list[sqlite3.Row] = []
    for row in rows:
        if not force and _has_ai_items_for_rendered_page(
            connection,
            rendered_page_id=int(row["rendered_page_id"]),
        ):
            continue
        selected_rows.append(row)
        if limit is not None and len(selected_rows) >= limit:
            break
    return selected_rows


def _has_ai_items_for_rendered_page(
    connection: sqlite3.Connection,
    *,
    rendered_page_id: int,
) -> bool:
    if _has_successful_ai_event_for_rendered_page(
        connection,
        rendered_page_id=rendered_page_id,
    ):
        return True

    rows = connection.execute(
        """
        SELECT metadata_json
        FROM extracted_knowledge_items
        WHERE rendered_page_id = ?
        """,
        (rendered_page_id,),
    ).fetchall()
    for row in rows:
        metadata = _metadata_from_json(str(row["metadata_json"] or "{}"))
        if metadata.get("ai_generated") is True and metadata.get("feature") == "pdf_page_analysis":
            return True
    return False


def _has_successful_ai_event_for_rendered_page(
    connection: sqlite3.Connection,
    *,
    rendered_page_id: int,
) -> bool:
    rows = connection.execute(
        """
        SELECT metadata_json
        FROM ai_usage_events
        WHERE feature = 'pdf_page_analysis'
          AND status = 'succeeded'
        """,
    ).fetchall()
    for row in rows:
        metadata = _metadata_from_json(str(row["metadata_json"] or "{}"))
        if metadata.get("rendered_page_id") == rendered_page_id:
            return True
    return False


def _metadata_from_json(value: str) -> dict[str, Any]:
    try:
        decoded = json.loads(value or "{}")
    except json.JSONDecodeError:
        return {}
    return decoded if isinstance(decoded, dict) else {}


if __name__ == "__main__":
    main()
