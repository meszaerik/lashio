from argparse import ArgumentParser
from pathlib import Path
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database import connect, initialize_schema, seed_demo_data, table_counts
from app.config import get_settings


def main() -> None:
    parser = ArgumentParser(description="Initialize the local Dreamlashes ONE SQLite database.")
    parser.add_argument(
        "--database-url",
        default=get_settings().database_url,
        help="SQLite URL. Defaults to DATABASE_URL or the local prototype database.",
    )
    parser.add_argument(
        "--skip-demo-data",
        action="store_true",
        help="Create the schema without the demo user and demo client.",
    )
    args = parser.parse_args()

    connection = connect(args.database_url)
    try:
        initialize_schema(connection)
        seed_ids: dict[str, int] = {}
        if not args.skip_demo_data:
            seed_ids = seed_demo_data(connection)

        counts = table_counts(connection)
    finally:
        connection.close()

    print("Dreamlashes ONE database initialized.")
    print(f"Database URL: {args.database_url}")
    if seed_ids:
        print(f"Demo user id: {seed_ids['user_id']}")
        print(f"Demo client id: {seed_ids['client_id']}")
        print(f"Demo lashmap id: {seed_ids['lashmap_id']}")
        print(f"Demo extracted knowledge items: {seed_ids['extracted_knowledge_item_count']}")
        print(f"Built-in lashmap templates: {seed_ids['lashmap_template_count']}")
        print(f"Eye shape guides: {seed_ids['eye_shape_guide_count']}")
    print("Table counts:")
    for table, count in counts.items():
        print(f"- {table}: {count}")


if __name__ == "__main__":
    main()
