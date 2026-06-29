from argparse import ArgumentParser
import logging
from pathlib import Path
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import get_settings
from app.database import connect, initialize_schema
from app.knowledge import extract_registered_source_page_texts
from app.models import ExtractedPageStatus


def main() -> None:
    parser = ArgumentParser(description="Extract Dreamlashes ONE PDF page text with pdfplumber.")
    parser.add_argument(
        "--database-url",
        default=get_settings().database_url,
        help="SQLite URL. Defaults to DATABASE_URL or the local prototype database.",
    )
    args = parser.parse_args()

    connection = connect(args.database_url)
    try:
        initialize_schema(connection)
        logging.getLogger("pdfminer").setLevel(logging.ERROR)
        extracted_pages = extract_registered_source_page_texts(connection)
    finally:
        connection.close()

    extracted_count = sum(
        1 for page in extracted_pages if page.status == ExtractedPageStatus.EXTRACTED
    )
    empty_count = sum(1 for page in extracted_pages if page.status == ExtractedPageStatus.EMPTY)
    failed_count = sum(1 for page in extracted_pages if page.status == ExtractedPageStatus.FAILED)

    print(f"Extracted page records: {len(extracted_pages)}")
    print(f"- extracted: {extracted_count}")
    print(f"- empty: {empty_count}")
    print(f"- failed: {failed_count}")


if __name__ == "__main__":
    main()
