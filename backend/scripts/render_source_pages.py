from argparse import ArgumentParser
from pathlib import Path
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import get_settings
from app.database import PROJECT_ROOT, connect, initialize_schema
from app.knowledge import DEFAULT_RENDERED_PAGES_DIR, render_registered_source_documents
from app.models import RenderedPageStatus


def main() -> None:
    parser = ArgumentParser(description="Render registered Dreamlashes ONE PDF pages to PNG.")
    parser.add_argument(
        "--database-url",
        default=get_settings().database_url,
        help="SQLite URL. Defaults to DATABASE_URL or the local prototype database.",
    )
    parser.add_argument(
        "--output-dir",
        default=str(DEFAULT_RENDERED_PAGES_DIR),
        help="Directory for rendered PNG pages.",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=180,
        help="Render resolution in dots per inch.",
    )
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    if not output_dir.is_absolute():
        output_dir = PROJECT_ROOT / output_dir

    connection = connect(args.database_url)
    try:
        initialize_schema(connection)
        rendered_pages = render_registered_source_documents(
            connection,
            output_dir,
            dpi=args.dpi,
        )
    finally:
        connection.close()

    rendered_count = sum(1 for page in rendered_pages if page.status == RenderedPageStatus.RENDERED)
    failed_count = sum(1 for page in rendered_pages if page.status == RenderedPageStatus.FAILED)

    print(f"Rendered page records: {len(rendered_pages)}")
    print(f"- rendered: {rendered_count}")
    print(f"- failed: {failed_count}")


if __name__ == "__main__":
    main()
