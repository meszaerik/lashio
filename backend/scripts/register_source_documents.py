from argparse import ArgumentParser
from pathlib import Path
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import get_settings
from app.database import PROJECT_ROOT, connect, initialize_schema
from app.knowledge import DEFAULT_SOURCE_DIR, register_source_documents


def main() -> None:
    parser = ArgumentParser(description="Register local Dreamlashes ONE training PDFs.")
    parser.add_argument(
        "--database-url",
        default=get_settings().database_url,
        help="SQLite URL. Defaults to DATABASE_URL or the local prototype database.",
    )
    parser.add_argument(
        "--source-dir",
        default=str(DEFAULT_SOURCE_DIR),
        help="Directory containing source PDF files.",
    )
    args = parser.parse_args()

    source_dir = Path(args.source_dir)
    if not source_dir.is_absolute():
        source_dir = PROJECT_ROOT / source_dir

    connection = connect(args.database_url)
    try:
        initialize_schema(connection)
        documents = register_source_documents(connection, source_dir)
    finally:
        connection.close()

    print(f"Registered source documents: {len(documents)}")
    for document in documents:
        size_mb = document.file_size_bytes / 1024 / 1024
        print(
            f"- {document.display_name}: "
            f"{document.page_count} pages, {size_mb:.1f} MB, {document.status.value}"
        )


if __name__ == "__main__":
    main()
