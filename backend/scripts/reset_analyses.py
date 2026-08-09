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
        "--client-id",
        type=int,
        default=None,
        help="Delete analyses for a single client id only.",
    )
    parser.add_argument(
        "--client-name",
        default=None,
        help=(
            "Delete analyses for the client whose name matches EXACTLY "
            "(case-insensitive). Prevents '1-es modell' from also hitting "
            "'11-es modell'. Use --client-name-contains for substring."
        ),
    )
    parser.add_argument(
        "--client-name-contains",
        default=None,
        help="Substring match on client name (case-insensitive).",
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

        query = (
            "SELECT a.id, a.workspace_id, c.name AS client_name "
            "FROM analyses a JOIN clients c ON c.id = a.client_id"
        )
        conditions: list[str] = []
        params: list = []
        if args.workspace_id is not None:
            conditions.append("a.workspace_id = ?")
            params.append(args.workspace_id)
        if args.client_id is not None:
            conditions.append("a.client_id = ?")
            params.append(args.client_id)
        if args.client_name:
            conditions.append("LOWER(c.name) = ?")
            params.append(args.client_name.lower())
        if args.client_name_contains:
            conditions.append("LOWER(c.name) LIKE ?")
            params.append(f"%{args.client_name_contains.lower()}%")
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY a.id"
        rows = connection.execute(query, tuple(params)).fetchall()

        photo_count_before = connection.execute(
            "SELECT COUNT(*) AS n FROM photos"
        ).fetchone()["n"]

        print(f"Database URL: {args.database_url}")
        if args.workspace_id is not None:
            print(f"Workspace filter: {args.workspace_id}")
        if args.client_id is not None:
            print(f"Client id filter: {args.client_id}")
        if args.client_name:
            print(f"Client name filter (exact): {args.client_name!r}")
        if args.client_name_contains:
            print(f"Client name filter (substring): {args.client_name_contains!r}")
        print(f"Analyses to delete: {len(rows)}")
        if rows and (args.client_id or args.client_name or args.client_name_contains):
            for row in rows:
                print(f"  #{row['id']} — {row['client_name']}")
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
