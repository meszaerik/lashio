"""Delete all eye photo analyses (and orphan photos) to start fresh.

Uses the same delete_eye_photo_analysis flow the API endpoint uses, so photo
cascade + on-disk cleanup match production behavior. Idempotent.
"""

from argparse import ArgumentParser
from pathlib import Path
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.ai_eye import delete_eye_photo_analysis
from app.config import get_settings
from app.database import PROJECT_ROOT, connect, initialize_schema


def main() -> None:
    parser = ArgumentParser(
        description="Delete all eye photo analyses (and orphan photos)."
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
        help="Optional workspace filter. Defaults to all workspaces.",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Required confirmation to actually delete rows.",
    )
    args = parser.parse_args()

    connection = connect(args.database_url)
    try:
        initialize_schema(connection)

        query = "SELECT id, workspace_id FROM analyses"
        params: tuple = ()
        if args.workspace_id is not None:
            query += " WHERE workspace_id = ?"
            params = (args.workspace_id,)
        rows = connection.execute(query, params).fetchall()

        photo_count_before = connection.execute(
            "SELECT COUNT(*) AS n FROM photos"
        ).fetchone()["n"]

        print(f"Database URL: {args.database_url}")
        if args.workspace_id is not None:
            print(f"Workspace filter: {args.workspace_id}")
        print(f"Analyses to delete: {len(rows)}")
        print(f"Photos before delete: {photo_count_before}")

        if not args.yes:
            print("Dry run. Re-run with --yes to actually delete.")
            return

        for row in rows:
            delete_eye_photo_analysis(
                connection,
                analysis_id=int(row["id"]),
                workspace_id=int(row["workspace_id"]),
                project_root=PROJECT_ROOT,
            )

        analyses_after = connection.execute(
            "SELECT COUNT(*) AS n FROM analyses"
        ).fetchone()["n"]
        photos_after = connection.execute(
            "SELECT COUNT(*) AS n FROM photos"
        ).fetchone()["n"]
        print(f"Deleted {len(rows)} analyses.")
        print(f"Analyses remaining: {analyses_after}")
        print(f"Photos remaining: {photos_after}")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
