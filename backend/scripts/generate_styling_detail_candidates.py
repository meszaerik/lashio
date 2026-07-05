from argparse import ArgumentParser
from pathlib import Path
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import get_settings
from app.database import connect, initialize_schema
from app.styling_detail_candidates import (
    generate_styling_detail_knowledge_candidates,
)


def main() -> None:
    parser = ArgumentParser(
        description=(
            "Generate pending-review styling-specific knowledge item candidates "
            "from approved EyeShapeGuides and their linked approved knowledge."
        )
    )
    parser.add_argument(
        "--database-url",
        default=get_settings().database_url,
        help="SQLite URL. Defaults to DATABASE_URL or the local prototype database.",
    )
    parser.add_argument(
        "--guide-slug",
        action="append",
        default=[],
        help="Approved EyeShapeGuide slug to process. Can be repeated. Defaults to all.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of guide/styling candidates to process.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be generated without inserting rows.",
    )
    parser.add_argument(
        "--refresh-existing",
        action="store_true",
        help="Refresh existing pending-review generated candidates instead of only skipping them.",
    )
    args = parser.parse_args()

    connection = connect(args.database_url)
    try:
        initialize_schema(connection)
        result = generate_styling_detail_knowledge_candidates(
            connection,
            guide_slugs=tuple(args.guide_slug),
            dry_run=args.dry_run,
            refresh_existing=args.refresh_existing,
            limit=args.limit,
        )
    finally:
        connection.close()

    mode = "dry run" if result.dry_run else "generated"
    print(f"Styling detail candidate generation {mode}.")
    print(f"Database URL: {args.database_url}")
    print(f"- scanned approved guides: {result.scanned_guide_count}")
    print(f"- processed candidates: {result.candidate_count}")
    print(f"- created candidates: {result.created_count}")
    print(f"- refreshed candidates: {result.refreshed_count}")
    print(f"- skipped candidates: {result.skipped_count}")
    for candidate in result.candidates:
        if candidate.created:
            state = "create"
        elif candidate.refreshed:
            state = "refresh"
        else:
            state = f"skip:{candidate.skipped_reason}"
        item_text = f" item_id={candidate.item_id}" if candidate.item_id else ""
        evidence_text = (
            ",".join(str(item_id) for item_id in candidate.evidence_item_ids)
            if candidate.evidence_item_ids
            else "none"
        )
        curl_text = ", ".join(candidate.suggested_curls) or "none"
        print(
            f"- {state}{item_text} | {candidate.guide_slug} | "
            f"{candidate.styling} | evidence={evidence_text} | curls={curl_text}"
        )


if __name__ == "__main__":
    main()
