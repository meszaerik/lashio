"""Full-domain matrix: how many combinations get no styling recommendation?

Enumerates the cartesian product of the four styling-relevant feature
categories (eye_shape × distance × eyelid × depth — symmetry is an
advisory flag; brow_height feeds length recommendations, not styling).
Every canonical human label is included, even those whose slug currently
maps to a draft / needs_revision guide, so the reader can see exactly
where the strict rule refuses to answer.

Verdicts per row:
    REJECTED_STRICT  — a szekunder kategória approved guide-ja hiányzik →
                       fallback response, nincs ranked ajánlás
    NO_GUIDE         — augmentáció lefutott, de valamelyik komponens
                       slugjához nincs approved guide
    NO_STYLING       — a resolver lefut, de 0 recommended styling jön ki
    FALLBACK_BOTH    — mind a styling, mind a curl listát kompatibilis
                       komponens-fallback szolgáltatja
    FALLBACK_CURL    — csak a curl listát pótolja fallback
    FALLBACK_STYLING — csak a styling listát pótolja fallback
    OK               — közös metszet mindkét ágon, kompromisszum nélkül

Run:
    .venv/bin/python -m scripts.styling_matrix <path/to/output.csv>
    .venv/bin/python -m scripts.styling_matrix <matrix.csv> --suggestions <sugg.csv>
"""

from __future__ import annotations

import argparse
import csv
import itertools
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.styling_recommendations import (  # noqa: E402
    _augment_eye_shape_input_with_categories,
    _eye_shape_label_parts,
    _find_approved_eye_shape_guide,
    _resolved_eye_shape_guide,
    _styling_key,
)


DB_PATH = REPO_ROOT / "data" / "dreamlashes.sqlite3"

EYE_SHAPE_CHOICES: tuple[tuple[str, str], ...] = (
    ("mandula szem", "almond"),
    ("kerek szem", "round"),
    ("kicsi/keskeny szem", "small_narrow"),
    ("szomorú/lefelé ívelő szem", "downturned"),
    ("felfelé ívelő szem", "upturned"),
)

DISTANCE_CHOICES: tuple[tuple[str, str], ...] = (
    ("közel ülő szem", "close_set"),
    ("normál szemköz", "normal"),
    ("távol ülő szem", "wide_set"),
)

EYELID_CHOICES: tuple[tuple[str, str], ...] = (
    ("rejtett szemhéjú", "hooded"),
    ("normál/látszó szemhéj", "normal_eyelid"),
    ("megereszkedett szemhéj", "sagging_lid"),
)

DEPTH_CHOICES: tuple[tuple[str, str], ...] = (
    ("mélyen ülő szem", "deep_set"),
    ("normál mélységű szem", "normal_depth"),
    ("kidülledő szem", "protruding"),
)


def _resolve_with_components(
    connection: sqlite3.Connection,
    compound_input: str,
):
    """Resolve a compound input and also return the raw component guides."""
    parts = _eye_shape_label_parts(compound_input)
    components = []
    seen_ids: set[int] = set()
    for part in parts:
        guide = _find_approved_eye_shape_guide(connection, part)
        if guide is None:
            return None, []
        if guide.id not in seen_ids:
            components.append(guide)
            seen_ids.add(guide.id)
    if not components:
        return None, []
    resolved = _resolved_eye_shape_guide(components)
    return resolved, components


def _verdict(guide, missing_categories: list[str]) -> str:
    if missing_categories:
        return "REJECTED_STRICT"
    if guide is None:
        return "NO_GUIDE"
    if not guide.recommended_stylings:
        return "NO_STYLING"
    if guide.uses_component_styling_fallback and guide.uses_component_curl_fallback:
        return "FALLBACK_BOTH"
    if guide.uses_component_styling_fallback:
        return "FALLBACK_STYLING"
    if guide.uses_component_curl_fallback:
        return "FALLBACK_CURL"
    return "OK"


def _verdict_explanation(
    verdict: str,
    guide,
    components: list,
    missing_categories: list[str],
) -> str:
    if verdict == "REJECTED_STRICT":
        return f"Hiányzó approved guide a kategóriákhoz: {', '.join(missing_categories)}."
    if verdict == "NO_GUIDE":
        return "Az augmentált input egyik komponensére sincs approved EyeShapeGuide."
    if verdict == "NO_STYLING":
        avoid_summary = " | ".join(
            f"{g.slug}: {', '.join(g.avoid_stylings) or '—'}" for g in components
        )
        return (
            "A komponens guide-ok avoid uniója minden ajánlott stylinget lefed. "
            f"Avoid listák — {avoid_summary}"
        )
    parts: list[str] = []
    if verdict in ("FALLBACK_STYLING", "FALLBACK_BOTH"):
        parts.append(
            "Styling: nincs közös metszet; kompatibilis komponens-fallback: "
            f"{', '.join(guide.recommended_stylings) or '—'}."
        )
    else:
        parts.append(
            f"Styling: közös metszet ({', '.join(guide.recommended_stylings) or '—'})."
        )
    if verdict in ("FALLBACK_CURL", "FALLBACK_BOTH"):
        parts.append(
            "Curl: nincs közös metszet; feltételes ívek komponens-guide-okból: "
            f"{', '.join(guide.conditional_curls) or '—'}."
        )
    elif guide.conditional_curls:
        parts.append(
            f"Curl: közös metszet ({', '.join(guide.recommended_curls) or '—'}), "
            f"komponens-specifikus extrák: {', '.join(guide.conditional_curls)}."
        )
    else:
        parts.append(
            f"Curl: közös metszet ({', '.join(guide.recommended_curls) or '—'})."
        )
    return " ".join(parts)


CURL_ORDER = {c: i for i, c in enumerate(["J", "B", "C", "CC", "D", "M", "L", "L+"])}


def _ordered_avoid_curls_union(components: list) -> list[str]:
    """Raw union of every component's avoid_curls, sorted by conventional curl strength."""
    seen: dict[str, str] = {}
    for g in components:
        for c in g.avoid_curls:
            text = c.strip()
            if text and text not in seen:
                seen[text] = text
    return sorted(seen.values(), key=lambda c: CURL_ORDER.get(c, 99))


def _blocking_avoids(components: list) -> str:
    """Human-readable list of component→avoid-styling pairs for NO_STYLING rows."""
    return " | ".join(
        f"{g.slug}: {', '.join(g.avoid_stylings)}"
        for g in components
        if g.avoid_stylings
    )


def _no_styling_removal_suggestions(components: list) -> list[tuple[str, str, list[str]]]:
    """For each NO_STYLING row, propose single avoid-removals that unblock it.

    Returns a list of (component_slug, avoid_entry, surviving_stylings)
    tuples for every avoid entry whose removal would produce at least one
    recommended styling via the compatibility fallback.
    """
    rec_keys_by_guide = [
        {_styling_key(s) for s in g.recommended_stylings} for g in components
    ]
    all_recs = set().union(*rec_keys_by_guide) if rec_keys_by_guide else set()
    avoid_keys_by_guide = [
        {_styling_key(s) for s in g.avoid_stylings} for g in components
    ]

    text_by_key: dict[str, str] = {}
    for g in components:
        for styling in g.recommended_stylings:
            text_by_key.setdefault(_styling_key(styling), styling)
        for styling in g.avoid_stylings:
            text_by_key.setdefault(_styling_key(styling), styling)

    suggestions: list[tuple[str, str, list[str]]] = []
    for guide in components:
        for avoid_entry in guide.avoid_stylings:
            key = _styling_key(avoid_entry)
            new_global_avoid: set[str] = set()
            for other_guide, other_avoid_keys in zip(components, avoid_keys_by_guide):
                if other_guide is guide:
                    new_global_avoid |= other_avoid_keys - {key}
                else:
                    new_global_avoid |= other_avoid_keys
            surviving = all_recs - new_global_avoid
            if surviving:
                surviving_names = sorted(
                    (text_by_key[k] for k in surviving), key=str.casefold
                )
                suggestions.append((guide.slug, avoid_entry, surviving_names))
    suggestions.sort(key=lambda item: (-len(item[2]), item[0], item[1]))
    return suggestions


def _write_matrix(writer, connection) -> dict[str, int]:
    writer.writerow(
        [
            "Szemforma",
            "Szemforma slug",
            "Szemtávolság",
            "Szemhéj",
            "Szemmélység",
            "Compound input",
            "Guide slug (resolved)",
            "Verdict",
            "Verdict indoklás",
            "Blokkoló avoid-ok (NO_STYLING)",
            "# recommended stylings",
            "Recommended stylings",
            "# conditional stylings",
            "Conditional stylings",
            "# avoid stylings",
            "Avoid stylings (unió)",
            "# recommended curls",
            "Recommended curls",
            "# conditional curls",
            "Conditional curls",
            "# avoid curls",
            "Avoid curls (unió)",
            "Hiányzó kategória (strict rule)",
        ]
    )
    verdict_counts: dict[str, int] = {}
    for (
        (shape_label, shape_slug),
        (distance_value, _distance_slug),
        (eyelid_value, _eyelid_slug),
        (depth_value, _depth_slug),
    ) in itertools.product(
        EYE_SHAPE_CHOICES,
        DISTANCE_CHOICES,
        EYELID_CHOICES,
        DEPTH_CHOICES,
    ):
        categories: dict[str, str | None] = {
            "eye_distance_category": distance_value,
            "eyelid_category": eyelid_value,
            "eye_depth_category": depth_value,
        }
        compound_input, missing = _augment_eye_shape_input_with_categories(
            connection, shape_label, categories,
        )
        if missing:
            guide, components = None, []
        else:
            guide, components = _resolve_with_components(connection, compound_input)
        verdict = _verdict(guide, missing)
        verdict_counts[verdict] = verdict_counts.get(verdict, 0) + 1
        explanation = _verdict_explanation(verdict, guide, components, missing)
        blocking = _blocking_avoids(components) if verdict == "NO_STYLING" else ""

        avoid_stylings_union = list(guide.avoid_stylings) if guide else []
        avoid_curls_union = _ordered_avoid_curls_union(components) if components else []

        writer.writerow(
            [
                shape_label,
                shape_slug,
                distance_value,
                eyelid_value,
                depth_value,
                compound_input,
                guide.slug if guide else "",
                verdict,
                explanation,
                blocking,
                len(guide.recommended_stylings) if guide else 0,
                ", ".join(guide.recommended_stylings) if guide else "",
                len(guide.conditional_stylings) if guide else 0,
                ", ".join(guide.conditional_stylings) if guide else "",
                len(avoid_stylings_union),
                ", ".join(avoid_stylings_union),
                len(guide.recommended_curls) if guide else 0,
                ", ".join(guide.recommended_curls) if guide else "",
                len(guide.conditional_curls) if guide else 0,
                ", ".join(guide.conditional_curls) if guide else "",
                len(avoid_curls_union),
                ", ".join(avoid_curls_union),
                " | ".join(missing),
            ]
        )
    return verdict_counts


def _write_suggestions(writer, connection) -> int:
    writer.writerow(
        [
            "Szemforma",
            "Szemtávolság",
            "Szemhéj",
            "Szemmélység",
            "Compound input",
            "Ha eltávolítjuk: guide",
            "Avoid entry",
            "# stylings ami maradna",
            "Maradó stylingok",
        ]
    )
    total = 0
    for (
        (shape_label, _shape_slug),
        (distance_value, _distance_slug),
        (eyelid_value, _eyelid_slug),
        (depth_value, _depth_slug),
    ) in itertools.product(
        EYE_SHAPE_CHOICES,
        DISTANCE_CHOICES,
        EYELID_CHOICES,
        DEPTH_CHOICES,
    ):
        categories: dict[str, str | None] = {
            "eye_distance_category": distance_value,
            "eyelid_category": eyelid_value,
            "eye_depth_category": depth_value,
        }
        compound_input, missing = _augment_eye_shape_input_with_categories(
            connection, shape_label, categories,
        )
        if missing:
            continue
        guide, components = _resolve_with_components(connection, compound_input)
        if _verdict(guide, missing) != "NO_STYLING":
            continue
        for component_slug, avoid_entry, surviving in _no_styling_removal_suggestions(components):
            writer.writerow(
                [
                    shape_label,
                    distance_value,
                    eyelid_value,
                    depth_value,
                    compound_input,
                    component_slug,
                    avoid_entry,
                    len(surviving),
                    ", ".join(surviving),
                ]
            )
            total += 1
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "output",
        nargs="?",
        default=None,
        help="Fő mátrix CSV kimeneti fájl (elhagyva: stdout).",
    )
    parser.add_argument(
        "--suggestions",
        default=None,
        help="Opcionális második CSV: NO_STYLING sorokra guide-avoid-eltávolítási javaslatok.",
    )
    args = parser.parse_args()

    connection = sqlite3.connect(str(DB_PATH))
    connection.row_factory = sqlite3.Row
    try:
        matrix_target = (
            open(args.output, "w", newline="", encoding="utf-8")
            if args.output
            else sys.stdout
        )
        try:
            writer = csv.writer(matrix_target)
            verdict_counts = _write_matrix(writer, connection)
        finally:
            if args.output:
                matrix_target.close()

        if args.output:
            summary = ", ".join(
                f"{v}: {n}"
                for v, n in sorted(verdict_counts.items(), key=lambda kv: -kv[1])
            )
            total = sum(verdict_counts.values())
            print(f"Wrote {total} rows to {args.output} — {summary}", file=sys.stderr)

        if args.suggestions:
            with open(args.suggestions, "w", newline="", encoding="utf-8") as fh:
                sugg_writer = csv.writer(fh)
                total_suggestions = _write_suggestions(sugg_writer, connection)
            print(
                f"Wrote {total_suggestions} suggestion rows to {args.suggestions}",
                file=sys.stderr,
            )
    finally:
        connection.close()


if __name__ == "__main__":
    main()
