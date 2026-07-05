from argparse import ArgumentParser
from pathlib import Path
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.ai_eye import refresh_eye_photo_analysis_labels
from app.config import get_settings
from app.database import connect, initialize_schema


def main() -> None:
    parser = ArgumentParser(
        description=(
            "Refresh saved eye photo analysis labels to fixed EyeShapeGuide labels."
        )
    )
    parser.add_argument(
        "--database-url",
        default=get_settings().database_url,
        help="SQLite URL. Defaults to DATABASE_URL or the local prototype database.",
    )
    parser.add_argument(
        "--workspace-id",
        type=int,
        default=None,
        help="Optional workspace id. Defaults to all workspaces.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the result without updating rows.",
    )
    args = parser.parse_args()

    connection = connect(args.database_url)
    try:
        initialize_schema(connection)
        result = refresh_eye_photo_analysis_labels(
            connection,
            workspace_id=args.workspace_id,
            dry_run=args.dry_run,
        )
    finally:
        connection.close()

    mode = "dry run" if args.dry_run else "updated"
    print(f"Eye photo analysis label refresh {mode}.")
    print(f"Database URL: {args.database_url}")
    if args.workspace_id is not None:
        print(f"Workspace ID: {args.workspace_id}")
    print(f"- scanned analyses: {result.scanned_count}")
    print(f"- updated analyses: {result.updated_count}")
    print(f"- skipped analyses: {result.skipped_count}")
    if result.updated_analysis_ids:
        updated_ids = ", ".join(str(analysis_id) for analysis_id in result.updated_analysis_ids)
        print(f"- updated analysis ids: {updated_ids}")


if __name__ == "__main__":
    main()
