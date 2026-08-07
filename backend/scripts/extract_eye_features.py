"""Batch-extract eye geometry features from calibration photos.

Reads *_frontal.* images from an input directory, runs MediaPipe FaceLandmarker
on each, and writes one CSV row per model_id. Optionally renders annotated
debug PNGs so we can eye-verify the landmark indices.

Usage:
    python backend/scripts/extract_eye_features.py [--input-dir ...] [--debug-render]
"""

from argparse import ArgumentParser
import csv
from pathlib import Path
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.eye_geometry import (
    EyeGeometryFeatures,
    create_face_landmarker,
    ensure_face_landmarker_model,
    extract_features_from_image_bytes,
    render_debug_overlay,
)


DEFAULT_INPUT_DIR = BACKEND_ROOT / "data" / "eval_set"
DEFAULT_MODEL_DIR = BACKEND_ROOT / "data" / "models"
DEFAULT_OUTPUT = DEFAULT_INPUT_DIR / "features.csv"
DEFAULT_GLOB = "*_frontal.*"
DEFAULT_DEBUG_SUBDIR = "debug"


def _model_id_from_path(path: Path) -> str:
    stem = path.stem
    for marker in ("_frontal", "-frontal"):
        if stem.endswith(marker):
            return stem[: -len(marker)]
    return stem


def _csv_fieldnames() -> list[str]:
    return ["model_id", "source_file", *EyeGeometryFeatures.__dataclass_fields__.keys()]


def main() -> None:
    parser = ArgumentParser(description="Extract eye geometry features from frontal photos.")
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--glob-pattern", default=DEFAULT_GLOB)
    parser.add_argument(
        "--debug-render",
        action="store_true",
        help="Save annotated PNGs to <input-dir>/debug/ for landmark verification.",
    )
    args = parser.parse_args()

    input_dir: Path = args.input_dir
    if not input_dir.is_dir():
        parser.error(f"Input directory does not exist: {input_dir}")

    image_paths = sorted(input_dir.glob(args.glob_pattern))
    if not image_paths:
        print(f"No files matching {args.glob_pattern!r} under {input_dir}", file=sys.stderr)
        sys.exit(0)

    print(f"Ensuring FaceLandmarker model in {args.model_dir}...")
    model_path = ensure_face_landmarker_model(args.model_dir)
    print(f"Model ready: {model_path}")

    debug_dir = input_dir / DEFAULT_DEBUG_SUBDIR if args.debug_render else None
    landmarker = create_face_landmarker(model_path)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    counts = {"processed": 0, "no_face": 0, "pose_gated": 0, "error": 0}

    with args.output.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=_csv_fieldnames())
        writer.writeheader()
        for image_path in image_paths:
            model_id = _model_id_from_path(image_path)
            image_bytes = image_path.read_bytes()
            features = extract_features_from_image_bytes(image_bytes, landmarker)
            row = {"model_id": model_id, "source_file": image_path.name, **features.to_row()}
            writer.writerow(row)

            counts["processed"] += 1
            if features.error == "no_face_detected":
                counts["no_face"] += 1
            elif features.error is not None:
                counts["error"] += 1
            elif not features.pose_gate_ok:
                counts["pose_gated"] += 1

            if debug_dir is not None:
                debug_path = debug_dir / f"{model_id}_frontal_debug.png"
                render_debug_overlay(image_bytes, landmarker, debug_path)

            status = features.pose_gate_reason or features.error or "ok"
            print(f"  {model_id}: {status}")

    print(
        f"Done. {counts['processed']} images: "
        f"{counts['no_face']} no_face, "
        f"{counts['pose_gated']} pose_gated, "
        f"{counts['error']} errors."
    )
    print(f"CSV: {args.output}")
    if debug_dir is not None:
        print(f"Debug overlays: {debug_dir}")


if __name__ == "__main__":
    main()
