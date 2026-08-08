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

    dataset: list[dict[str, Any]] = []
    for row in rows:
        entry = _build_dataset_entry(row, landmarker)
        dataset.append(entry)
        status = "ok" if entry["mp_face_detected"] else entry["mp_error"] or "no_face"
        print(f"  #{entry['analysis_id']} ({entry['client_name']}): MediaPipe {status}")

    _apply_approved_fallback(dataset)

    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    _write_csv(dataset, args.output_csv)
    print(f"\nDataset CSV: {args.output_csv}")

    args.output_report.parent.mkdir(parents=True, exist_ok=True)
    _write_report(dataset, args.output_report)
    print(f"Report: {args.output_report}")


def _fetch_analyses_with_labels(connection) -> list[dict[str, Any]]:
    query = """
        SELECT a.id, a.client_id, c.name AS client_name,
               a.review_status,
               a.eye_features_json,
               a.human_corrected_features_json,
               p.file_path AS full_face_path
        FROM analyses a
        JOIN clients c ON c.id = a.client_id
        LEFT JOIN photos p ON p.id = a.full_face_photo_id
        WHERE a.review_status IN ('corrected', 'approved')
        ORDER BY a.client_id
    """
    return [dict(row) for row in connection.execute(query).fetchall()]


def _build_dataset_entry(row: dict[str, Any], landmarker: Any) -> dict[str, Any]:
    ai_features = _safe_json(row["eye_features_json"]).get("features", {})
    human_features = _safe_json(row["human_corrected_features_json"])

    entry: dict[str, Any] = {
        "analysis_id": row["id"],
        "client_id": row["client_id"],
        "client_name": row["client_name"],
        "review_status": row["review_status"],
    }
    for key, _label in PERCEPTUAL_CATEGORIES:
        entry[f"ai_{key}"] = ai_features.get(key)
        entry[f"human_{key}"] = human_features.get(key)
    entry["ai_symmetry_category"] = ai_features.get("symmetry_category")
    entry["human_symmetry_category"] = human_features.get("symmetry_category")
    entry["ai_asymmetry_score"] = ai_features.get("asymmetry_score")
    entry["human_brow_height_category"] = human_features.get("brow_height_category")

    photo_path_str = row.get("full_face_path")
    entry["mp_face_detected"] = False
    entry["mp_error"] = None
    entry["mp_asymmetry_score"] = None
    entry["mp_aspect_ratio_mean"] = None
    entry["mp_spacing_ratio"] = None
    entry["mp_canthal_tilt_mean_deg"] = None

    if not photo_path_str:
        entry["mp_error"] = "no_photo_row"
        return entry
    photo_path = PROJECT_ROOT / photo_path_str
    if not photo_path.exists():
        entry["mp_error"] = f"missing_file: {photo_path_str}"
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
    entry["mp_asymmetry_score"] = features.asymmetry_score
    entry["mp_aspect_ratio_mean"] = features.aspect_ratio_mean
    entry["mp_spacing_ratio"] = features.spacing_ratio
    entry["mp_canthal_tilt_mean_deg"] = features.canthal_tilt_mean_deg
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
    fieldnames = list(dataset[0].keys())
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
    mp_ok = sum(1 for e in dataset if e["mp_face_detected"])
    lines.extend(
        [
            "## Áttekintés",
            f"- Elemzések összesen: {len(dataset)}",
            f"- Corrected (emberi felülírás): {corrected}",
            f"- Approved (AI érték = ground truth): {approved}",
            f"- MediaPipe futtatás sikeres: {mp_ok} / {len(dataset)}",
            "",
        ]
    )

    for key, label in PERCEPTUAL_CATEGORIES:
        lines.extend(_confusion_matrix_section(dataset, f"ai_{key}", f"human_{key}", label))
        lines.append("")

    lines.extend(_symmetry_section(dataset))
    lines.append("")
    lines.extend(_geometry_summary_section(dataset))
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
    pairs = [
        (e[ai_key], e[human_key])
        for e in dataset
        if e[ai_key] is not None and e[human_key] is not None
    ]
    if not pairs:
        return [f"## {label}", "_Nincs értékelhető pár._"]

    ai_values = sorted({ai for ai, _ in pairs}, key=str)
    human_values = sorted({hu for _, hu in pairs}, key=str)
    counts: dict[tuple[str, str], int] = {}
    for ai, hu in pairs:
        counts[(hu, ai)] = counts.get((hu, ai), 0) + 1

    lines = [f"## {label} — LLM vs. Human"]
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
