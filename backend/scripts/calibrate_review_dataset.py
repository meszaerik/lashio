"""Calibration report over reviewed analyses.

Reads all analyses that have a review (corrected or approved), re-runs
MediaPipe on the stored full_face photo, and emits:

- CSV with one row per analysis (AI predictions, MediaPipe raw features,
  human labels)
- Markdown report with per-category confusion matrix, LOOCV threshold search
  for the geometric categories (symmetry / eye_shape / eye_distance) and
  distribution summaries for the perceptual ones.

Approved analyses (no explicit human override) use the AI value as the
"ground truth" for the categories that were left untouched.
"""

from argparse import ArgumentParser
import csv
import json
from pathlib import Path
import re
import statistics
import sys
from typing import Any


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import get_settings
from app.database import PROJECT_ROOT, connect, initialize_schema
from app.eye_geometry import (
    ASYMMETRIC_LABEL,
    SYMMETRIC_LABEL,
    SYMMETRY_ASYMMETRY_THRESHOLD,
    create_face_landmarker,
    ensure_face_landmarker_model,
    extract_features_from_image_bytes,
    render_debug_overlay,
)


PERCEPTUAL_CATEGORIES = (
    ("eye_shape_category", "Szemforma"),
    ("eye_distance_category", "Szemtávolság"),
    ("eyelid_category", "Szemhéj"),
    ("eye_depth_category", "Szemmélység"),
)


def main() -> None:
    parser = ArgumentParser(description="Calibration report over reviewed analyses.")
    parser.add_argument("--database-url", default=get_settings().database_url)
    parser.add_argument(
        "--output-report",
        type=Path,
        default=BACKEND_ROOT / "data" / "eval_set" / "calibration_report.md",
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        default=BACKEND_ROOT / "data" / "eval_set" / "calibration_dataset.csv",
    )
    parser.add_argument(
        "--model-dir",
        type=Path,
        default=BACKEND_ROOT / "data" / "models",
    )
    parser.add_argument(
        "--photos-root",
        type=Path,
        default=None,
        help=(
            "If set, run MediaPipe on the ORIGINAL photos from this folder "
            "(same layout as reanalyze_reviewed_clients.py: subfolder per "
            "client, matched by leading number) instead of the stored 480px "
            "thumbnails. Yields higher-fidelity feature values."
        ),
    )
    parser.add_argument(
        "--debug-render",
        action="store_true",
        help=(
            "Save per-client PNG with MediaPipe landmarks and feature values "
            "overlaid to backend/data/eval_set/debug/. Useful for visual "
            "sanity-check of what MediaPipe sees vs the human label."
        ),
    )
    args = parser.parse_args()

    connection = connect(args.database_url)
    try:
        initialize_schema(connection)
        rows = _fetch_analyses_with_labels(connection)
    finally:
        connection.close()

    if not rows:
        print("No reviewed analyses found.", file=sys.stderr)
        sys.exit(0)

    print(f"Loaded {len(rows)} analyses from DB. Running MediaPipe...")
    model_path = ensure_face_landmarker_model(args.model_dir)
    landmarker = create_face_landmarker(model_path)

    original_photo_by_client: dict[str, Path] = {}
    if args.photos_root is not None:
        if not args.photos_root.is_dir():
            parser.error(f"--photos-root not found: {args.photos_root}")
        original_photo_by_client = _index_original_full_face_photos(
            args.photos_root, rows
        )
        print(
            f"Using original photos from {args.photos_root} "
            f"({len(original_photo_by_client)} matched)"
        )

    dataset: list[dict[str, Any]] = []
    for row in rows:
        override_path = original_photo_by_client.get(row["client_name"])
        entry = _build_dataset_entry(row, landmarker, override_photo=override_path)
        dataset.append(entry)
        status = "ok" if entry["mp_face_detected"] else entry["mp_error"] or "no_face"
        source = "orig" if override_path else "thumb"
        print(f"  #{entry['analysis_id']} ({entry['client_name']}): MediaPipe {status} [{source}]")

    if args.debug_render:
        debug_dir = BACKEND_ROOT / "data" / "eval_set" / "debug"
        print(f"\nRendering debug overlays to {debug_dir}...")
        # One render per unique client (latest analysis) to avoid duplicates.
        for entry in _dedupe_by_client(dataset):
            override_path = original_photo_by_client.get(entry["client_name"])
            photo_path = (
                override_path if override_path
                else PROJECT_ROOT / entry.get("full_face_path", "")
                if entry.get("full_face_path") else None
            )
            if photo_path is None or not photo_path.exists():
                continue
            header = _debug_header_for_entry(entry)
            slug = re.sub(r"\s+", "_", entry["client_name"]).replace("/", "_")
            out_path = debug_dir / f"{slug}.png"
            try:
                render_debug_overlay(
                    photo_path.read_bytes(), landmarker, out_path, header_text=header
                )
                print(f"  {out_path.name}")
            except Exception as exc:
                print(f"  {entry['client_name']}: render failed — {exc}")

    _apply_approved_fallback(dataset)

    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    _write_csv(dataset, args.output_csv)
    print(f"\nDataset CSV: {args.output_csv}")

    args.output_report.parent.mkdir(parents=True, exist_ok=True)
    _write_report(dataset, args.output_report)
    print(f"Report: {args.output_report}")


def _fetch_analyses_with_labels(connection) -> list[dict[str, Any]]:
    """All completed analyses, with per-client human labels merged from the
    same client's reviewed sibling (so re-analyzed pending rows also carry
    the human ground truth for comparison)."""
    query = """
        SELECT a.id, a.client_id, c.name AS client_name,
               a.review_status,
               a.created_at,
               a.eye_features_json,
               a.human_corrected_features_json,
               p.file_path AS full_face_path,
               p.metadata_json AS full_face_meta_json
        FROM analyses a
        JOIN clients c ON c.id = a.client_id
        LEFT JOIN photos p ON p.id = a.full_face_photo_id
        WHERE a.status = 'completed'
        ORDER BY a.client_id, a.id
    """
    all_rows = [dict(row) for row in connection.execute(query).fetchall()]

    # Per-client: latest non-empty human_corrected_features_json (from any
    # reviewed sibling), used to backfill rows that don't have their own.
    labels_by_client: dict[int, str] = {}
    for row in all_rows:
        if row["review_status"] in ("corrected", "approved"):
            raw = row.get("human_corrected_features_json")
            if raw and raw != "{}":
                labels_by_client[row["client_id"]] = raw

    for row in all_rows:
        if row.get("human_corrected_features_json") in (None, "", "{}"):
            merged = labels_by_client.get(row["client_id"])
            if merged is not None:
                row["human_corrected_features_json"] = merged

    # Dedupe: keep the reviewed one AND only the LATEST fresh per client. This
    # avoids double-counting partial retry runs that used the same prompt version.
    kept: dict[tuple[int, str], dict[str, Any]] = {}
    for row in all_rows:
        generation = "reviewed" if row["review_status"] in ("corrected", "approved") else "fresh"
        key = (row["client_id"], generation)
        existing = kept.get(key)
        if existing is None or row["id"] > existing["id"]:
            kept[key] = row
    return sorted(kept.values(), key=lambda r: (r["client_id"], r["id"]))


def _index_original_full_face_photos(
    photos_root: Path, rows: list[dict[str, Any]]
) -> dict[str, Path]:
    """Match each client's stored full_face original_size_bytes to a file in the
    corresponding numbered subfolder — same trick reanalyze uses."""
    folder_by_number: dict[str, Path] = {}
    for child in photos_root.iterdir():
        if not child.is_dir():
            continue
        m = re.match(r"\D*(\d+)", child.name)
        if m and m.group(1) not in folder_by_number:
            folder_by_number[m.group(1)] = child

    result: dict[str, Path] = {}
    for row in rows:
        m = re.match(r"\D*(\d+)", row["client_name"])
        if not m:
            continue
        folder = folder_by_number.get(m.group(1))
        if folder is None:
            continue
        meta = _safe_json(row.get("full_face_meta_json"))
        original_size = meta.get("original_size_bytes")
        if not isinstance(original_size, int):
            continue
        for path in folder.iterdir():
            if path.suffix.lower() not in {".heic", ".heif", ".jpg", ".jpeg", ".png", ".webp"}:
                continue
            if path.stat().st_size == original_size:
                result[row["client_name"]] = path
                break
    return result


def _build_dataset_entry(
    row: dict[str, Any],
    landmarker: Any,
    override_photo: Path | None = None,
) -> dict[str, Any]:
    ai_features = _safe_json(row["eye_features_json"]).get("features", {})
    human_features = _safe_json(row["human_corrected_features_json"])

    entry: dict[str, Any] = {
        "analysis_id": row["id"],
        "client_id": row["client_id"],
        "client_name": row["client_name"],
        "review_status": row["review_status"],
        "generation": (
            "reviewed" if row["review_status"] in ("corrected", "approved") else "fresh"
        ),
    }
    for key, _label in PERCEPTUAL_CATEGORIES:
        entry[f"ai_{key}"] = ai_features.get(key)
        entry[f"human_{key}"] = human_features.get(key)
    entry["ai_symmetry_category"] = ai_features.get("symmetry_category")
    entry["human_symmetry_category"] = human_features.get("symmetry_category")
    entry["ai_asymmetry_score"] = ai_features.get("asymmetry_score")
    entry["human_brow_height_category"] = human_features.get("brow_height_category")

    entry["mp_face_detected"] = False
    entry["mp_error"] = None
    entry["mp_asymmetry_score"] = None
    entry["mp_aspect_ratio_mean"] = None
    entry["mp_spacing_ratio"] = None
    entry["mp_canthal_tilt_mean_deg"] = None

    if override_photo is not None:
        photo_path = override_photo
    else:
        photo_path_str = row.get("full_face_path")
        if not photo_path_str:
            entry["mp_error"] = "no_photo_row"
            return entry
        photo_path = PROJECT_ROOT / photo_path_str
    if not photo_path.exists():
        entry["mp_error"] = f"missing_file: {photo_path}"
        return entry

    try:
        image_bytes = photo_path.read_bytes()
        features = extract_features_from_image_bytes(image_bytes, landmarker)
    except Exception as exc:
        entry["mp_error"] = f"exception: {exc}"
        return entry

    if features.error is not None or not features.face_detected:
        entry["mp_error"] = features.error or "no_face_detected"
        return entry

    entry["mp_face_detected"] = True
    for field_name, value in features.to_row().items():
        if field_name in {"face_detected", "pose_gate_ok", "pose_gate_reason", "error",
                          "image_width_px", "image_height_px"}:
            continue
        entry[f"mp_{field_name}"] = value
    return entry


def _apply_approved_fallback(dataset: list[dict[str, Any]]) -> None:
    """For approved analyses, treat AI value as the ground truth where the
    reviewer didn't override — that's what 'approved' means."""
    for entry in dataset:
        if entry["review_status"] != "approved":
            continue
        for key, _label in PERCEPTUAL_CATEGORIES:
            if entry[f"human_{key}"] is None:
                entry[f"human_{key}"] = entry[f"ai_{key}"]
        if entry["human_symmetry_category"] is None:
            entry["human_symmetry_category"] = entry["ai_symmetry_category"]


def _safe_json(value: Any) -> dict[str, Any]:
    if not value:
        return {}
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return {}


def _write_csv(dataset: list[dict[str, Any]], path: Path) -> None:
    # Union of keys across all entries: MediaPipe-failed rows have fewer
    # fields than successful ones, so the first row is not authoritative.
    fieldnames: list[str] = []
    seen: set[str] = set()
    for entry in dataset:
        for key in entry:
            if key not in seen:
                seen.add(key)
                fieldnames.append(key)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(dataset)


def _write_report(dataset: list[dict[str, Any]], path: Path) -> None:
    lines: list[str] = []
    lines.append(f"# Kalibráció riport — {len(dataset)} elemzés")
    lines.append("")

    corrected = sum(1 for e in dataset if e["review_status"] == "corrected")
    approved = sum(1 for e in dataset if e["review_status"] == "approved")
    reviewed = [e for e in dataset if e["generation"] == "reviewed"]
    fresh = [e for e in dataset if e["generation"] == "fresh"]
    mp_ok = sum(1 for e in dataset if e["mp_face_detected"])
    lines.extend(
        [
            "## Áttekintés",
            f"- Elemzések összesen: {len(dataset)}",
            f"- Reviewed (régi prompt, emberi címkével): {len(reviewed)} "
            f"(corrected={corrected}, approved={approved})",
            f"- Fresh (új prompt, ember címkék ugyanabból a kliensből): {len(fresh)}",
            f"- MediaPipe futtatás sikeres: {mp_ok} / {len(dataset)}",
            "",
        ]
    )

    for key, label in PERCEPTUAL_CATEGORIES:
        if fresh and reviewed:
            lines.append(f"## {label} — Régi vs Új prompt")
            lines.extend(_confusion_matrix_body(reviewed, f"ai_{key}", f"human_{key}", "Régi prompt"))
            lines.append("")
            lines.extend(_confusion_matrix_body(fresh, f"ai_{key}", f"human_{key}", "Új prompt"))
            lines.extend(_delta_line(reviewed, fresh, f"ai_{key}", f"human_{key}"))
        else:
            lines.extend(_confusion_matrix_section(dataset, f"ai_{key}", f"human_{key}", label))
        lines.append("")

    # MediaPipe features are per-photo, not per-analysis: dedupe by client so
    # the symmetry LOOCV / distribution doesn't count the same photo twice
    # (each client has both a reviewed and a fresh row with identical MP output).
    symmetry_dataset = _dedupe_by_client(dataset)
    lines.extend(_per_client_scan_section(symmetry_dataset))
    lines.append("")
    lines.extend(_symmetry_section(symmetry_dataset))
    lines.append("")
    lines.extend(_symmetry_signal_discrimination_section(symmetry_dataset))
    lines.append("")
    lines.extend(_geometry_summary_section(symmetry_dataset))
    lines.append("")
    lines.extend(_brow_height_section(dataset))
    lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")


def _confusion_matrix_section(
    dataset: list[dict[str, Any]],
    ai_key: str,
    human_key: str,
    label: str,
) -> list[str]:
    lines = [f"## {label} — LLM vs. Human"]
    lines.extend(_confusion_matrix_body(dataset, ai_key, human_key, ""))
    return lines


def _confusion_matrix_body(
    dataset: list[dict[str, Any]],
    ai_key: str,
    human_key: str,
    subtitle: str,
) -> list[str]:
    pairs = [
        (e[ai_key], e[human_key])
        for e in dataset
        if e[ai_key] is not None and e[human_key] is not None
    ]
    if not pairs:
        return [f"### {subtitle}" if subtitle else "", "_Nincs értékelhető pár._"]

    ai_values = sorted({ai for ai, _ in pairs}, key=str)
    human_values = sorted({hu for _, hu in pairs}, key=str)
    counts: dict[tuple[str, str], int] = {}
    for ai, hu in pairs:
        counts[(hu, ai)] = counts.get((hu, ai), 0) + 1

    lines: list[str] = []
    if subtitle:
        lines.append(f"### {subtitle}")
    header = ["| Human \\ AI |", *(f" {ai} |" for ai in ai_values)]
    sep = ["| --- |", *(" --- |" for _ in ai_values)]
    lines.append("".join(header))
    lines.append("".join(sep))
    for hu in human_values:
        cells = [f"| **{hu}** |"]
        for ai in ai_values:
            n = counts.get((hu, ai), 0)
            cells.append(f" {n} |")
        lines.append("".join(cells))

    correct = sum(1 for ai, hu in pairs if ai == hu)
    lines.append("")
    lines.append(f"Egyezés: **{correct}/{len(pairs)} = {correct/len(pairs)*100:.0f}%**")

    mismatches = [
        (e["client_name"], e[ai_key], e[human_key])
        for e in dataset
        if e[ai_key] is not None
        and e[human_key] is not None
        and e[ai_key] != e[human_key]
    ]
    if mismatches:
        lines.append("")
        lines.append("Eltérések:")
        for name, ai, hu in mismatches:
            lines.append(f"- {name}: AI={ai!r} · Human={hu!r}")
    return lines


def _delta_line(
    old_dataset: list[dict[str, Any]],
    new_dataset: list[dict[str, Any]],
    ai_key: str,
    human_key: str,
) -> list[str]:
    def accuracy(ds: list[dict[str, Any]]) -> tuple[float, int]:
        pairs = [(e[ai_key], e[human_key]) for e in ds if e[ai_key] is not None and e[human_key] is not None]
        if not pairs:
            return (0.0, 0)
        return (sum(1 for ai, hu in pairs if ai == hu) / len(pairs), len(pairs))

    old_acc, old_n = accuracy(old_dataset)
    new_acc, new_n = accuracy(new_dataset)
    delta = (new_acc - old_acc) * 100
    sign = "+" if delta >= 0 else ""
    return [
        "",
        f"**Delta (Új − Régi): {sign}{delta:.1f} pp** "
        f"(régi {old_acc*100:.0f}% / n={old_n} → új {new_acc*100:.0f}% / n={new_n})",
    ]


def _symmetry_section(dataset: list[dict[str, Any]]) -> list[str]:
    pairs = [
        (e["mp_asymmetry_score"], e["human_symmetry_category"])
        for e in dataset
        if e["mp_asymmetry_score"] is not None
        and e["human_symmetry_category"] is not None
    ]
    if not pairs:
        return ["## Szimmetria", "_Nincs értékelhető pár._"]

    sym_scores = [s for s, lab in pairs if lab == SYMMETRIC_LABEL]
    asym_scores = [s for s, lab in pairs if lab == ASYMMETRIC_LABEL]

    lines = ["## Szimmetria — MediaPipe asymmetry_score → Human"]
    lines.append(
        f"Jelenlegi küszöb: **{SYMMETRY_ASYMMETRY_THRESHOLD}** "
        f"(score < küszöb → {SYMMETRIC_LABEL!r})"
    )
    lines.append("")
    lines.append("### Score eloszlás")
    lines.append(_distribution_row("Human szimmetrikus", sym_scores))
    lines.append(_distribution_row("Human aszimmetrikus", asym_scores))
    lines.append("")

    lines.append("### Küszöb-keresés (LOOCV)")
    lines.append("| Küszöb | Talált szimm. | Talált aszimm. | Egyezés | LOOCV |")
    lines.append("| --- | --- | --- | --- | --- |")
    best_threshold = None
    best_loocv = -1.0
    for threshold in [round(x * 0.01, 2) for x in range(5, 81, 5)]:
        correct = sum(1 for s, lab in pairs if _predict_symmetry(s, threshold) == lab)
        acc = correct / len(pairs)
        loocv_correct = sum(
            1
            for i, (s, lab) in enumerate(pairs)
            if _predict_symmetry(s, _leave_one_out_best_threshold(pairs, i)) == lab
        )
        loocv_acc = loocv_correct / len(pairs)
        n_sym_pred = sum(1 for s, _ in pairs if _predict_symmetry(s, threshold) == SYMMETRIC_LABEL)
        n_asym_pred = len(pairs) - n_sym_pred
        marker = ""
        if loocv_acc > best_loocv:
            best_loocv = loocv_acc
            best_threshold = threshold
        lines.append(
            f"| {threshold:.2f} | {n_sym_pred} | {n_asym_pred} | "
            f"{acc:.0%} | {loocv_acc:.0%} |"
        )
    if best_threshold is not None:
        lines.append("")
        lines.append(
            f"**Javasolt küszöb: {best_threshold:.2f}** "
            f"(LOOCV egyezés: {best_loocv:.0%})"
        )
    return lines


def _predict_symmetry(score: float, threshold: float) -> str:
    return SYMMETRIC_LABEL if score < threshold else ASYMMETRIC_LABEL


def _leave_one_out_best_threshold(
    pairs: list[tuple[float, str]], excluded_index: int
) -> float:
    remaining = [pair for i, pair in enumerate(pairs) if i != excluded_index]
    best_threshold = SYMMETRY_ASYMMETRY_THRESHOLD
    best_correct = -1
    for threshold in [round(x * 0.01, 2) for x in range(5, 81, 5)]:
        correct = sum(1 for s, lab in remaining if _predict_symmetry(s, threshold) == lab)
        if correct > best_correct:
            best_correct = correct
            best_threshold = threshold
    return best_threshold


def _per_client_scan_section(dataset: list[dict[str, Any]]) -> list[str]:
    """One row per client, all category AI/human values side-by-side. Makes it
    easy to spot patterns and inconsistencies in labels or predictions."""
    def cell(entry: dict[str, Any], key: str) -> str:
        value = entry.get(key)
        return str(value) if value else "—"

    def match_marker(ai: str | None, hu: str | None) -> str:
        if ai is None or hu is None:
            return ""
        return "" if ai == hu else " ⚠"

    lines = ["## Per-modell scan (dedupe kliensre)"]
    lines.append(
        "| Kliens | Szem shape | Szem távolság | Szemhéj | Szemmélység | "
        "Szimm. (score) | Szemöldök m. |"
    )
    lines.append(
        "| --- | --- | --- | --- | --- | --- | --- |"
    )
    for e in dataset:
        shape = (
            f"{cell(e, 'ai_eye_shape_category')} · "
            f"{cell(e, 'human_eye_shape_category')}"
            f"{match_marker(e.get('ai_eye_shape_category'), e.get('human_eye_shape_category'))}"
        )
        distance = (
            f"{cell(e, 'ai_eye_distance_category')} · "
            f"{cell(e, 'human_eye_distance_category')}"
            f"{match_marker(e.get('ai_eye_distance_category'), e.get('human_eye_distance_category'))}"
        )
        eyelid = (
            f"{cell(e, 'ai_eyelid_category')} · "
            f"{cell(e, 'human_eyelid_category')}"
            f"{match_marker(e.get('ai_eyelid_category'), e.get('human_eyelid_category'))}"
        )
        depth = (
            f"{cell(e, 'ai_eye_depth_category')} · "
            f"{cell(e, 'human_eye_depth_category')}"
            f"{match_marker(e.get('ai_eye_depth_category'), e.get('human_eye_depth_category'))}"
        )
        symm_score = e.get("mp_asymmetry_score")
        canthal_delta = e.get("mp_canthal_tilt_delta_deg")
        brow_delta = e.get("mp_brow_outer_up_delta")
        symm_ai = (
            "aszim" if symm_score is not None and symm_score >= 0.19
            else "szim" if symm_score is not None else "—"
        )
        symm_human = cell(e, "human_symmetry_category")
        symm_human_short = (
            "aszim" if symm_human == "aszimmetrikus"
            else "szim" if symm_human == "szimmetrikus"
            else symm_human
        )
        score_parts = []
        if symm_score is not None:
            score_parts.append(f"score {symm_score:.3f}")
        if canthal_delta is not None:
            score_parts.append(f"c={canthal_delta:.2f}°")
        if brow_delta is not None:
            score_parts.append(f"b={brow_delta:.3f}")
        score_str = f" ({', '.join(score_parts)})" if score_parts else ""
        symm = f"{symm_ai} · {symm_human_short}{score_str}"
        if symm_ai != "—" and symm_human_short in ("aszim", "szim") and symm_ai != symm_human_short:
            symm += " ⚠"
        brow = cell(e, "human_brow_height_category") or "—"
        lines.append(
            f"| **{e['client_name']}** | {shape} | {distance} | {eyelid} | {depth} | {symm} | {brow} |"
        )
    lines.append("")
    lines.append(
        "_Formátum: `AI · Human`. ⚠ = eltérés. Szimmetria AI oszlop küszöb 0.19 alapján._"
    )
    return lines


def _debug_header_for_entry(entry: dict[str, Any]) -> str:
    """Two-line summary suitable for overlaying on the debug render."""
    human = entry.get("human_symmetry_category") or "?"
    score = entry.get("mp_asymmetry_score")
    ai = "?"
    if score is not None:
        ai = ASYMMETRIC_LABEL if score >= SYMMETRY_ASYMMETRY_THRESHOLD else SYMMETRIC_LABEL
    canthal = entry.get("mp_canthal_tilt_delta_deg")
    brow = entry.get("mp_brow_outer_up_delta")
    lines = [
        f"{entry['client_name']}",
        f"AI: {ai}  Human: {human}  score={score:.3f}"
        if score is not None
        else f"AI: ?  Human: {human}  score=?",
    ]
    if canthal is not None and brow is not None:
        lines.append(f"canthal={canthal:.2f}°  brow={brow:.3f}")
    return "\n".join(lines)


def _dedupe_by_client(dataset: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep one entry per client (latest by analysis_id). Use for per-photo
    MediaPipe evaluation where fresh vs reviewed rows share the same features."""
    kept: dict[int, dict[str, Any]] = {}
    for entry in dataset:
        client_id = entry["client_id"]
        existing = kept.get(client_id)
        if existing is None or entry["analysis_id"] > existing["analysis_id"]:
            kept[client_id] = entry
    return sorted(kept.values(), key=lambda e: e["client_id"])


def _symmetry_signal_discrimination_section(dataset: list[dict[str, Any]]) -> list[str]:
    """Per-delta stats split by human symmetry label — reveals which raw signal
    discriminates best. Higher separation → better feature for the composite."""
    signals = [
        ("mp_aspect_ratio_delta", "AR delta"),
        ("mp_eye_width_delta", "eye width delta"),
        ("mp_canthal_tilt_delta_deg", "canthal tilt delta (deg)"),
        ("mp_iris_vertical_offset_delta_normalized", "iris vertical offset (iris units)"),
        ("mp_upper_lid_to_iris_top_delta_normalized", "upper lid to iris (eye openness)"),
        ("mp_iris_diameter_delta", "iris diameter delta"),
        ("mp_eye_squint_delta", "eye squint delta"),
        ("mp_brow_outer_up_delta", "brow outer up delta"),
    ]
    lines = ["## Szimmetria — per-jel diszkriminációs teljesítmény"]
    lines.append("| Jel | Szim med | Aszim med | Szim átlag | Aszim átlag | Szeparáció (asym-sym átlag) |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for key, label in signals:
        sym_values = [
            e[key] for e in dataset
            if e.get(key) is not None and e.get("human_symmetry_category") == "szimmetrikus"
        ]
        asym_values = [
            e[key] for e in dataset
            if e.get(key) is not None and e.get("human_symmetry_category") == "aszimmetrikus"
        ]
        if not sym_values or not asym_values:
            continue
        sym_med = statistics.median(sym_values)
        asym_med = statistics.median(asym_values)
        sym_mean = statistics.mean(sym_values)
        asym_mean = statistics.mean(asym_values)
        separation = asym_mean - sym_mean
        lines.append(
            f"| {label} | {sym_med:.4f} | {asym_med:.4f} | {sym_mean:.4f} | "
            f"{asym_mean:.4f} | {separation:+.4f} |"
        )
    lines.append("")
    lines.append("_A legpozitívabb 'Szeparáció' oszlopú jel a legjobb diszkriminátor. "
                 "Negatív érték azt jelenti, a jel nem korrelál (vagy fordítva korrelál)._")
    return lines


def _geometry_summary_section(dataset: list[dict[str, Any]]) -> list[str]:
    lines = ["## Geometriai jellemzők (MediaPipe raw)"]
    lines.append("| Csoport (human címke) | n | AR átlag | AR med | spacing_ratio átlag | spacing med | canthal tilt átlag |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    _geometry_group_row(lines, dataset, "human_eye_shape_category", ["mandula szem", "kerek szem", "kicsi/keskeny szem"])
    _geometry_group_row(lines, dataset, "human_eye_distance_category", ["közel ülő szem", "normál szemköz", "távol ülő szem"])
    return lines


def _geometry_group_row(
    lines: list[str],
    dataset: list[dict[str, Any]],
    human_key: str,
    label_order: list[str],
) -> None:
    labels_present = {e[human_key] for e in dataset if e[human_key] is not None}
    for label in [*label_order, *sorted(labels_present - set(label_order))]:
        subset = [
            e for e in dataset
            if e[human_key] == label and e["mp_face_detected"]
        ]
        if not subset:
            continue
        ar_values = [e["mp_aspect_ratio_mean"] for e in subset if e["mp_aspect_ratio_mean"] is not None]
        sp_values = [e["mp_spacing_ratio"] for e in subset if e["mp_spacing_ratio"] is not None]
        tilt_values = [e["mp_canthal_tilt_mean_deg"] for e in subset if e["mp_canthal_tilt_mean_deg"] is not None]
        lines.append(
            f"| {label} | {len(subset)} | "
            f"{_mean(ar_values)} | {_median(ar_values)} | "
            f"{_mean(sp_values)} | {_median(sp_values)} | "
            f"{_mean(tilt_values)} |"
        )


def _distribution_row(label: str, values: list[float]) -> str:
    if not values:
        return f"- {label} (n=0): —"
    return (
        f"- {label} (n={len(values)}): "
        f"min={min(values):.3f}, med={statistics.median(values):.3f}, "
        f"átlag={statistics.mean(values):.3f}, max={max(values):.3f}"
    )


def _brow_height_section(dataset: list[dict[str, Any]]) -> list[str]:
    values = [e["human_brow_height_category"] for e in dataset if e["human_brow_height_category"]]
    if not values:
        return ["## Szemöldök magasság", "_Nincs human címke._"]
    counts: dict[str, int] = {}
    for v in values:
        counts[v] = counts.get(v, 0) + 1
    lines = ["## Szemöldök magasság — emberi címke eloszlás"]
    lines.append("| Címke | n |")
    lines.append("| --- | --- |")
    for label, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        lines.append(f"| {label} | {n} |")
    lines.append("")
    lines.append("_AI még nem elemzi ezt a kategóriát; MediaPipe-alapú küszöb bekötése a következő iterációra vár._")
    return lines


def _mean(values: list[float]) -> str:
    return f"{statistics.mean(values):.3f}" if values else "—"


def _median(values: list[float]) -> str:
    return f"{statistics.median(values):.3f}" if values else "—"


if __name__ == "__main__":
    main()
