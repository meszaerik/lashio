"""Re-run analyze_eye_photos on reviewed analyses using ORIGINAL photos.

Matches each reviewed analysis to a modell folder under --photos-root by
folder number ('1', '10.') vs client name prefix ('1-es modell'). Within a
folder, identifies exactly which files were originally uploaded by matching
against the original_size_bytes stored in each photo's metadata_json.

Creates NEW analysis rows (the old ones remain, holding the human labels).
"""

from argparse import ArgumentParser
import json
import os
from pathlib import Path
import re
import sys
import time


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.ai_eye import (
    EyePhotoUpload,
    analyze_eye_photos,
    create_eye_photo_analysis_ai_client,
)
from app.config import get_settings
from app.database import connect, initialize_schema
from app.models import AIEyePhotoAnalysisRequest


HEIC_EXTENSIONS = {".heic", ".heif", ".jpg", ".jpeg", ".png", ".webp"}
HEIC_CONTENT_TYPE = "image/heic"
CONTENT_TYPE_BY_EXT = {
    ".heic": "image/heic",
    ".heif": "image/heif",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def main() -> None:
    parser = ArgumentParser(
        description="Re-analyze reviewed analyses using original folder photos.",
    )
    parser.add_argument("--database-url", default=get_settings().database_url)
    parser.add_argument(
        "--photos-root",
        type=Path,
        required=True,
        help="Folder containing per-model subfolders named '1', '2', '10.', etc.",
    )
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--only",
        default=None,
        help="Comma-separated modell folder numbers to process (e.g. '17,18,19').",
    )
    parser.add_argument(
        "--client-id",
        type=int,
        default=None,
        help="Restrict to a single client id.",
    )
    parser.add_argument(
        "--client-name",
        default=None,
        help="Restrict to a client whose name matches EXACTLY (case-insensitive).",
    )
    parser.add_argument(
        "--sleep-seconds",
        type=int,
        default=15,
        help="Seconds to sleep between clients to avoid rate limits (default 15).",
    )
    parser.add_argument(
        "--rate-limit-retry-seconds",
        type=int,
        default=60,
        help="Seconds to wait before retrying a rate-limited request (default 60).",
    )
    parser.add_argument(
        "--rate-limit-retries",
        type=int,
        default=2,
        help="How many times to retry on rate-limit errors (default 2).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show matching plan without calling the LLM.",
    )
    args = parser.parse_args()

    if not args.photos_root.is_dir():
        parser.error(f"--photos-root not found: {args.photos_root}")

    if not args.dry_run:
        api_key = os.environ.get("OPENAI_API_KEY", "")
        if not (api_key.startswith("sk-") or api_key.startswith("sk-proj-")):
            print(
                "ERROR: OPENAI_API_KEY does not look like an OpenAI secret key. "
                "Refusing to send request bodies to unknown endpoints.",
                file=sys.stderr,
            )
            sys.exit(2)

    folder_by_number = _index_folders(args.photos_root)

    connection = connect(args.database_url)
    try:
        initialize_schema(connection)
        rows = _fetch_reviewed_analyses(connection)
    finally:
        connection.close()

    plan: list[dict] = []
    for row in rows:
        client_number = _client_leading_number(row["client_name"])
        folder = folder_by_number.get(client_number)
        entry = {
            "row": row,
            "client_number": client_number,
            "folder": folder,
            "matches": [],
            "unmatched_sizes": [],
        }
        if folder is not None:
            entry["matches"], entry["unmatched_sizes"] = _match_photos_by_size(
                folder, row
            )
        plan.append(entry)

    if args.only:
        wanted = {n.strip() for n in args.only.split(",") if n.strip()}
        plan = [e for e in plan if e["client_number"] in wanted]
    if args.client_id is not None:
        plan = [e for e in plan if int(e["row"]["client_id"]) == args.client_id]
    if args.client_name:
        wanted_name = args.client_name.lower()
        plan = [e for e in plan if e["row"]["client_name"].lower() == wanted_name]
    if args.limit is not None:
        plan = plan[: args.limit]

    print(f"Reviewed analyses: {len(plan)}")
    for entry in plan:
        row = entry["row"]
        if entry["folder"] is None:
            print(
                f"  {row['client_name']}: NO FOLDER for number '{entry['client_number']}'"
            )
            continue
        matches = entry["matches"]
        matched_slots = ", ".join(f"{slot}={path.name}" for slot, path in matches)
        note = ""
        if entry["unmatched_sizes"]:
            note = f"  ← MISSING sizes: {entry['unmatched_sizes']}"
        print(
            f"  {row['client_name']} (folder {entry['folder'].name}): {matched_slots}{note}"
        )

    if args.dry_run:
        print("\nDry run — no LLM calls made.")
        return

    print(
        f"\nRunning analyses (sleep {args.sleep_seconds}s between clients, "
        f"retry {args.rate_limit_retries}x with {args.rate_limit_retry_seconds}s wait on rate limit)..."
    )
    counts = {"ok": 0, "skipped": 0, "failed": 0}
    for entry_index, entry in enumerate(plan):
        if entry_index > 0:
            time.sleep(args.sleep_seconds)
        row = entry["row"]
        if entry["folder"] is None or not entry["matches"]:
            counts["skipped"] += 1
            continue
        by_slot: dict[str, Path] = {slot: path for slot, path in entry["matches"]}
        full_face_path = by_slot.get("full_face")
        eye_closeup_path = by_slot.get("eye_closeup")
        side_profile_path = by_slot.get("side_profile")
        if full_face_path is None or eye_closeup_path is None:
            print(
                f"  {row['client_name']}: SKIP — missing required slot "
                f"(full_face or eye_closeup)"
            )
            counts["skipped"] += 1
            continue

        attempt = 0
        while True:
            connection = connect(args.database_url)
            try:
                payload = AIEyePhotoAnalysisRequest(
                    workspace_id=int(row["workspace_id"]),
                    client_id=int(row["client_id"]),
                )
                result = analyze_eye_photos(
                    connection,
                    payload,
                    _upload_from_path(full_face_path),
                    _upload_from_path(eye_closeup_path),
                    _upload_from_path(side_profile_path) if side_profile_path else None,
                    client_factory=create_eye_photo_analysis_ai_client,
                )
                print(
                    f"  {row['client_name']} → new #{result.analysis_id}: "
                    f"{result.ai_suggested_eye_shape} (conf {result.confidence:.2f})"
                )
                counts["ok"] += 1
                break
            except Exception as exc:
                message = str(exc).lower()
                is_rate_limit = "rate limit" in message
                if is_rate_limit and attempt < args.rate_limit_retries:
                    attempt += 1
                    print(
                        f"  {row['client_name']}: rate limit, waiting "
                        f"{args.rate_limit_retry_seconds}s (retry {attempt}/{args.rate_limit_retries})..."
                    )
                    time.sleep(args.rate_limit_retry_seconds)
                    continue
                print(
                    f"  {row['client_name']}: FAILED — {type(exc).__name__}: {exc}"
                )
                counts["failed"] += 1
                break
            finally:
                connection.close()

    print(
        f"\nDone. ok={counts['ok']} skipped={counts['skipped']} failed={counts['failed']}"
    )


def _index_folders(root: Path) -> dict[str, Path]:
    """Map folder leading-number (str) → folder path."""
    result: dict[str, Path] = {}
    for child in root.iterdir():
        if not child.is_dir():
            continue
        digits = _leading_digits(child.name)
        if digits and digits not in result:
            result[digits] = child
    return result


def _leading_digits(text: str) -> str | None:
    match = re.match(r"\D*(\d+)", text)
    return match.group(1) if match else None


def _client_leading_number(name: str) -> str | None:
    """'1-es modell' -> '1', '15-ös mödell' -> '15'."""
    return _leading_digits(name)


def _fetch_reviewed_analyses(connection) -> list[dict]:
    query = """
        SELECT a.id, a.workspace_id, a.client_id, c.name AS client_name,
               p1.metadata_json AS full_face_meta,
               p2.metadata_json AS eye_closeup_meta,
               p3.metadata_json AS side_profile_meta
        FROM analyses a
        JOIN clients c ON c.id = a.client_id
        LEFT JOIN photos p1 ON p1.id = a.full_face_photo_id
        LEFT JOIN photos p2 ON p2.id = a.eye_closeup_photo_id
        LEFT JOIN photos p3 ON p3.id = a.side_profile_photo_id
        WHERE a.review_status IN ('corrected', 'approved')
        ORDER BY a.client_id, a.id
    """
    return [dict(row) for row in connection.execute(query).fetchall()]


def _match_photos_by_size(
    folder: Path, row: dict
) -> tuple[list[tuple[str, Path]], list[int]]:
    """Return (matched slot→path pairs, list of DB sizes we could NOT find)."""
    files_by_size: dict[int, Path] = {}
    for path in folder.iterdir():
        if path.suffix.lower() not in HEIC_EXTENSIONS:
            continue
        size = path.stat().st_size
        files_by_size.setdefault(size, path)

    matched: list[tuple[str, Path]] = []
    missing: list[int] = []
    for slot, meta_key in (
        ("full_face", "full_face_meta"),
        ("eye_closeup", "eye_closeup_meta"),
        ("side_profile", "side_profile_meta"),
    ):
        original_size = _original_size_from_meta(row.get(meta_key))
        if original_size is None:
            continue
        path = files_by_size.get(original_size)
        if path is None:
            missing.append(original_size)
        else:
            matched.append((slot, path))
    return matched, missing


def _original_size_from_meta(meta_json: str | None) -> int | None:
    if not meta_json:
        return None
    try:
        meta = json.loads(meta_json)
    except (ValueError, TypeError):
        return None
    size = meta.get("original_size_bytes")
    return int(size) if isinstance(size, int) else None


def _upload_from_path(path: Path) -> EyePhotoUpload:
    content_type = CONTENT_TYPE_BY_EXT.get(path.suffix.lower(), HEIC_CONTENT_TYPE)
    return EyePhotoUpload(
        filename=path.name,
        content_type=content_type,
        content=path.read_bytes(),
    )


if __name__ == "__main__":
    main()
