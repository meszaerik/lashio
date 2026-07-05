import sqlite3
import re
import unicodedata
from typing import Any

from app.ai_eye import EyePhotoAnalysisNotFoundError
from app.models import (
    LashmapDraftRequest,
    LashmapDraftResponse,
    LashmapDraftStatus,
    LashmapSource,
    LashmapZone,
    StylingRecommendationRequest,
    StylingRecommendationStatus,
    StylingType,
)
from app.styling_recommendations import create_styling_recommendations_for_analysis


class LashmapDraftInputError(ValueError):
    pass


ZONE_LAYOUT: tuple[tuple[str, int, int], ...] = (
    ("Belso sarok", 0, 15),
    ("Belso atmenet", 15, 32),
    ("Kozepso zona", 32, 50),
    ("Hangsuly zona", 50, 68),
    ("Kulso atmenet", 68, 86),
    ("Kulso zaras", 86, 100),
)

LENGTH_PROFILES: dict[str, list[int]] = {
    "doll": [7, 8, 10, 11, 10, 8],
    "cat_eye": [7, 8, 9, 10, 11, 10],
    "squirrel": [7, 8, 9, 10, 9, 8],
    "wet": [7, 8, 9, 10, 10, 9],
    "lami": [7, 8, 9, 10, 9, 8],
    "anime": [7, 8, 10, 11, 10, 9],
    "fox": [7, 8, 9, 10, 11, 10],
    "eyeliner": [6, 7, 8, 9, 10, 9],
}

STYLING_TYPE_ALIASES: dict[str, StylingType] = {
    "doll": StylingType.DOLL,
    "baba": StylingType.DOLL,
    "cat_eye": StylingType.CAT_EYE,
    "cica": StylingType.CAT_EYE,
    "squirrel": StylingType.SQUIRREL,
    "mokus": StylingType.SQUIRREL,
    "wet": StylingType.WET,
    "lami": StylingType.LAMI,
    "anime": StylingType.ANIME,
    "fox": StylingType.FOX,
    "eyeliner": StylingType.EYELINER,
}


def create_lashmap_draft_for_analysis(
    connection: sqlite3.Connection,
    *,
    analysis_id: int,
    payload: LashmapDraftRequest,
) -> LashmapDraftResponse:
    recommendation = create_styling_recommendations_for_analysis(
        connection,
        analysis_id=analysis_id,
        payload=StylingRecommendationRequest(
            workspace_id=payload.workspace_id,
            user_id=payload.user_id,
            eye_shape_type=payload.eye_shape_type,
        ),
    )

    if recommendation.status == StylingRecommendationStatus.BLOCKED:
        return _empty_response(
            recommendation,
            status=LashmapDraftStatus.BLOCKED,
            reason=recommendation.fallback_reason
            or "A lashmap draft csak hasznalhato styling ajanlasbol indithato.",
        )

    if not recommendation.recommendations:
        return _empty_response(
            recommendation,
            status=LashmapDraftStatus.FALLBACK,
            reason=_lashmap_fallback_reason(recommendation.fallback_reason),
        )

    selected_option = _select_recommendation(
        recommendation.recommendations,
        payload.selected_styling,
    )
    if selected_option is None and payload.selected_styling:
        raise LashmapDraftInputError(
            "A valasztott styling nincs a guide-alapu ajanlasok kozott."
        )
    if selected_option is None:
        selected_option = recommendation.recommendations[0]

    styling_type = _styling_type_for(selected_option.styling)
    curls, curl_warnings = _safe_curls(
        selected_option.recommended_curls or recommendation.recommended_curls,
        recommendation.avoid_curls,
    )
    zones = _build_zones(
        selected_option.styling,
        curls,
        recommendation.length_logic,
        recommendation.mapping_direction,
    )
    status = (
        LashmapDraftStatus.CAUTION
        if recommendation.requires_caution
        or recommendation.status == StylingRecommendationStatus.CAUTION
        else LashmapDraftStatus.READY
    )
    warnings = _merged_warnings(
        recommendation.warnings,
        selected_option.warnings,
        curl_warnings,
        [
            "Lashmap draft: szakmai ellenorzes es kezi finomhangolas javasolt mentes elott."
        ],
    )
    notes = _draft_notes(selected_option, recommendation, styling_type)

    return LashmapDraftResponse(
        analysis_id=recommendation.analysis_id,
        workspace_id=recommendation.workspace_id,
        client_id=recommendation.client_id,
        status=status,
        decision_basis=recommendation.decision_basis,
        effective_eye_shape=recommendation.effective_eye_shape,
        guide_id=recommendation.guide_id,
        guide_slug=recommendation.guide_slug,
        guide_name_hu=recommendation.guide_name_hu,
        selected_styling=selected_option.styling,
        styling_type=styling_type,
        name=f"{selected_option.styling} draft - elemzes #{recommendation.analysis_id}",
        source=LashmapSource.AI,
        notes=notes,
        zones=zones,
        warnings=warnings,
        source_pages=recommendation.source_pages,
        linked_knowledge_items=recommendation.linked_knowledge_items,
        requires_caution=recommendation.requires_caution,
    )


def _empty_response(
    recommendation,
    *,
    status: LashmapDraftStatus,
    reason: str,
) -> LashmapDraftResponse:
    return LashmapDraftResponse(
        analysis_id=recommendation.analysis_id,
        workspace_id=recommendation.workspace_id,
        client_id=recommendation.client_id,
        status=status,
        decision_basis=recommendation.decision_basis,
        effective_eye_shape=recommendation.effective_eye_shape,
        guide_id=recommendation.guide_id,
        guide_slug=recommendation.guide_slug,
        guide_name_hu=recommendation.guide_name_hu,
        selected_styling=None,
        styling_type=None,
        name=f"Lashmap draft - elemzes #{recommendation.analysis_id}",
        source=LashmapSource.AI,
        notes=None,
        zones=[],
        warnings=recommendation.warnings,
        source_pages=recommendation.source_pages,
        linked_knowledge_items=recommendation.linked_knowledge_items,
        requires_caution=True,
        fallback_reason=reason,
    )


def _lashmap_fallback_reason(reason: str | None) -> str:
    text = str(reason or "").strip()
    if text:
        return f"lashmap draft nem keszitheto: {text}"
    return "Nincs guide-alapu styling ajanlas, ezert lashmap draft sem keszul."


def _select_recommendation(recommendations, selected_styling: str | None):
    if selected_styling is None or not selected_styling.strip():
        return None
    selected_key = _normalize_text(selected_styling)
    for recommendation in recommendations:
        if _normalize_text(recommendation.styling) == selected_key:
            return recommendation
    return None


def _build_zones(
    styling: str,
    curls: list[str],
    length_logic: str | None,
    mapping_direction: str | None,
) -> list[LashmapZone]:
    profile = LENGTH_PROFILES.get(_styling_key(styling), LENGTH_PROFILES["squirrel"])
    longest_length = max(profile)
    zones: list[LashmapZone] = []
    for index, (name, start, end) in enumerate(ZONE_LAYOUT):
        length_mm = profile[index]
        zones.append(
            LashmapZone(
                zone_index=index + 1,
                name=name,
                start_percent=start,
                end_percent=end,
                length_mm=length_mm,
                curl=_curl_for_zone(curls, index),
                notes=_zone_note(
                    name,
                    length_mm,
                    longest_length,
                    length_logic,
                    mapping_direction,
                ),
            )
        )
    return zones


def _zone_note(
    name: str,
    length_mm: int,
    longest_length: int,
    length_logic: str | None,
    mapping_direction: str | None,
) -> str:
    if name == "Belso sarok":
        return "Ovatos belso rovidites, ne terhelje a belso szemzugot."
    if name == "Kulso zaras":
        return "Kulso zaras kontrollaltan; keruld a tul nehez, lefele huzott veget."
    if length_mm == longest_length:
        return mapping_direction or length_logic or "Fo hangsuly zona a guide alapjan."
    return "Atmeneti zona, a hosszok puhabb lepcsovel fussanak."


def _safe_curls(curls: list[str], avoid_curls: list[str]) -> tuple[list[str], list[str]]:
    avoid = {_normalize_text(curl) for curl in avoid_curls}
    safe = [curl.strip() for curl in curls if curl.strip() and _normalize_text(curl) not in avoid]
    if safe:
        return safe, []
    return [
        "C"
    ], [
        "Az approved guide nem adott biztonsagos ajanlott ivet; ovatos C iv fallback kerult a draftba."
    ]


def _curl_for_zone(curls: list[str], zone_index: int) -> str:
    if len(curls) == 1:
        return curls[0]
    curl_index = min(zone_index // 2, len(curls) - 1)
    return curls[curl_index]


def _styling_type_for(styling: str) -> StylingType | None:
    return STYLING_TYPE_ALIASES.get(_styling_key(styling))


def _styling_key(styling: str) -> str:
    key = _normalize_text(styling)
    return {
        "cat": "cat_eye",
        "cat_eye_cica": "cat_eye",
        "doll_baba": "doll",
        "squirrel_mokus": "squirrel",
    }.get(key, key)


def _draft_notes(selected_option, recommendation, styling_type: StylingType | None) -> str:
    parts = [
        f"Valasztott styling: {selected_option.styling}.",
        "Dontesi alap: approved EyeShapeGuide es a hozza kapcsolt approved tudaselemek.",
    ]
    if styling_type is None:
        parts.append(
            "A styling tipusa meg nincs lekepezve a mentheto lashmap enumra; mentes elott valassz megfelelo styling tipust."
        )
    if selected_option.rationale:
        parts.append(f"Szakmai indoklas: {selected_option.rationale}")
    if recommendation.length_logic:
        parts.append(f"Hosszlogika: {recommendation.length_logic}")
    if recommendation.mapping_direction:
        parts.append(f"Mapping irany: {recommendation.mapping_direction}")
    if recommendation.preferred_effect:
        parts.append(f"Preferalt hatas: {recommendation.preferred_effect}")
    return " ".join(parts)


def _normalize_text(value: str) -> str:
    ascii_text = (
        unicodedata.normalize("NFKD", value)
        .encode("ascii", "ignore")
        .decode("ascii")
        .casefold()
    )
    normalized = re.sub(r"[^a-z0-9]+", "_", ascii_text).strip("_")
    return re.sub(r"_+", "_", normalized)


def _merged_warnings(*warning_lists: list[str]) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for warnings in warning_lists:
        for warning in warnings:
            text = str(warning).strip()
            key = text.casefold()
            if text and key not in seen:
                seen.add(key)
                merged.append(text)
    return merged
