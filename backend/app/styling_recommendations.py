import json
import re
import sqlite3
import unicodedata
from typing import Any

from app.ai_eye import get_eye_photo_analysis_styling_readiness
from app.eye_shape_guides import get_eye_shape_guide, list_eye_shape_guides
from app.models import (
    EyeShapeGuide,
    EyeShapeGuideStatus,
    StylingRecommendationOption,
    StylingRecommendationRequest,
    StylingRecommendationResponse,
    StylingRecommendationStatus,
)


EYE_SHAPE_ALIASES: dict[str, str] = {
    "almond": "almond",
    "mandula": "almond",
    "mandula_szem": "almond",
    "flat_almond": "almond",
    "laposabb_mandula": "almond",
    "laposabb_mandula_szem": "almond",
    "round_almond": "almond",
    "kerekebb_mandula": "almond",
    "kerekebb_mandula_szem": "almond",
    "round": "round",
    "kerek": "round",
    "kerek_szem": "round",
    "hooded": "hooded",
    "rejtett_szemheju": "hooded",
    "rejtett_szemhej": "hooded",
    "deep_set": "deep_set",
    "melyen_ulo": "deep_set",
    "melyen_ulo_szem": "deep_set",
    "downturned": "downturned",
    "lefele_ivelo": "downturned",
    "lefele_ivelo_szem": "downturned",
    "szomoru_szem": "downturned",
    "szomoru_lefele_ivelo_szem": "downturned",
    "wide_set": "wide_set",
    "tavol_ulo": "wide_set",
    "tavol_ulo_szem": "wide_set",
    "close_set": "close_set",
    "kozel_ulo": "close_set",
    "kozel_ulo_szem": "close_set",
    "protruding": "protruding",
    "kidulledo": "protruding",
    "kidulledo_szem": "protruding",
    "sagging_lid": "sagging_lid",
    "megereszkedett": "sagging_lid",
    "megereszkedett_szemhej": "sagging_lid",
    "megereszkedett_szemheju": "sagging_lid",
    "small_narrow": "small_narrow",
    "kicsi_keskeny": "small_narrow",
    "kicsi_keskeny_szem": "small_narrow",
    "asymmetric": "asymmetric",
    "aszimmetrikus": "asymmetric",
    "aszimmetrikus_szem": "asymmetric",
    "upturned": "upturned",
    "felfele_ivelo": "upturned",
    "felfele_ivelo_szem": "upturned",
    "low_brow": "low_brow",
    "alacsony_szemoldok": "low_brow",
}

EYE_SHAPE_KEYWORD_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "asymmetric",
        (
            "aszimmetrikus",
            "aszimmetria",
            "asymmetric",
        ),
    ),
    (
        "wide_set",
        (
            "tavol_ulo",
            "tavolabb_ulo",
            "wide_set",
        ),
    ),
    (
        "close_set",
        (
            "kozel_ulo",
            "kozelebb_ulo",
            "close_set",
        ),
    ),
    (
        "deep_set",
        (
            "melyen_ulo",
            "melyebben_ulo",
            "melyebb",
            "deep_set",
        ),
    ),
    (
        "protruding",
        (
            "kidulledo",
            "protruding",
        ),
    ),
    (
        "downturned",
        (
            "lefele_ivelo",
            "lefele",
            "szomoru",
            "downturned",
        ),
    ),
    (
        "upturned",
        (
            "felfele_ivelo",
            "felfele",
            "upturned",
        ),
    ),
    (
        "sagging_lid",
        (
            "megereszkedett",
            "ralogo",
            "logo_szemhej",
            "sagging_lid",
        ),
    ),
    (
        "hooded",
        (
            "rejtett_szemheju",
            "rejtett_szemhej",
            "fedett",
            "takart",
            "hooded",
        ),
    ),
    (
        "small_narrow",
        (
            "kicsi",
            "keskeny",
            "small_narrow",
        ),
    ),
    (
        "almond",
        (
            "mandula",
            "mandulas",
            "mandulavagas",
            "almond",
        ),
    ),
    (
        "round",
        (
            "kerek",
            "kerekebb",
            "round",
        ),
    ),
)


def create_styling_recommendations_for_analysis(
    connection: sqlite3.Connection,
    *,
    analysis_id: int,
    payload: StylingRecommendationRequest,
) -> StylingRecommendationResponse:
    readiness = get_eye_photo_analysis_styling_readiness(
        connection,
        analysis_id=analysis_id,
        workspace_id=payload.workspace_id,
    )
    eye_shape_input = _optional_text(payload.eye_shape_type) or readiness.effective_eye_shape

    if not readiness.can_start_styling:
        response = _blocked_response(
            analysis_id=analysis_id,
            workspace_id=payload.workspace_id,
            client_id=readiness.client_id,
            decision_basis=readiness.decision_basis,
            eye_shape_input=eye_shape_input,
            effective_eye_shape=readiness.effective_eye_shape,
            reason=readiness.block_reason
            or "A fotoelemzes meg nem ad hasznalhato styling dontesi alapot.",
            warnings=readiness.warnings,
        )
        _store_recommendations(connection, response)
        return response

    if eye_shape_input is None:
        response = _fallback_response(
            analysis_id=analysis_id,
            workspace_id=payload.workspace_id,
            client_id=readiness.client_id,
            decision_basis=readiness.decision_basis,
            eye_shape_input=None,
            effective_eye_shape=readiness.effective_eye_shape,
            reason="Nincs hasznalhato szemforma bemenet a styling ajanlashoz.",
            warnings=readiness.warnings,
        )
        _store_recommendations(connection, response)
        return response

    guide = _find_approved_eye_shape_guide(connection, eye_shape_input)
    if guide is None:
        response = _fallback_response(
            analysis_id=analysis_id,
            workspace_id=payload.workspace_id,
            client_id=readiness.client_id,
            decision_basis=readiness.decision_basis,
            eye_shape_input=eye_shape_input,
            effective_eye_shape=readiness.effective_eye_shape,
            reason=(
                "Ehhez a szemformahoz nincs approved EyeShapeGuide. "
                "Eles styling ajanlast csak szakmailag jovahagyott guide alapjan adj."
            ),
            warnings=readiness.warnings,
        )
        _store_recommendations(connection, response)
        return response

    status = (
        StylingRecommendationStatus.CAUTION
        if readiness.requires_caution
        else StylingRecommendationStatus.READY
    )
    warnings = _merged_warnings(guide.warnings, readiness.warnings)
    if readiness.requires_caution:
        warnings = _merged_warnings(
            warnings,
            [
                "A szemforma magas bizonyossagu, de meg nem szakmailag review-zott elemzesbol jon."
            ],
        )

    recommendations = _build_ranked_recommendations(guide, warnings)
    fallback_reason = None
    if not recommendations:
        status = StylingRecommendationStatus.FALLBACK
        fallback_reason = (
            "Az approved EyeShapeGuide meg nem tartalmaz ajanlott styling listat."
        )

    response = StylingRecommendationResponse(
        analysis_id=analysis_id,
        workspace_id=payload.workspace_id,
        client_id=readiness.client_id,
        status=status,
        decision_basis=readiness.decision_basis,
        eye_shape_input=eye_shape_input,
        effective_eye_shape=readiness.effective_eye_shape,
        guide_id=guide.id,
        guide_slug=guide.slug,
        guide_name_hu=guide.name_hu,
        styling_goal=guide.styling_goal,
        recommended_stylings=guide.recommended_stylings,
        avoid_stylings=guide.avoid_stylings,
        recommended_curls=guide.recommended_curls,
        avoid_curls=guide.avoid_curls,
        length_logic=guide.length_logic,
        mapping_direction=guide.mapping_direction,
        preferred_effect=guide.preferred_effect,
        warnings=warnings,
        source_pages=guide.source_pages,
        linked_knowledge_items=guide.linked_knowledge_items,
        recommendations=recommendations,
        requires_caution=readiness.requires_caution or status == StylingRecommendationStatus.FALLBACK,
        fallback_reason=fallback_reason,
    )
    _store_recommendations(connection, response)
    return response


def _find_approved_eye_shape_guide(
    connection: sqlite3.Connection,
    eye_shape_input: str,
) -> EyeShapeGuide | None:
    input_keys = _candidate_eye_shape_keys(eye_shape_input)
    summaries = list_eye_shape_guides(connection, status=EyeShapeGuideStatus.APPROVED)
    for input_key in input_keys:
        for summary in summaries:
            guide_keys = {
                _canonical_eye_shape_key(summary.eye_shape_type),
                _canonical_eye_shape_key(summary.slug),
                _canonical_eye_shape_key(summary.name_hu),
            }
            if input_key in guide_keys:
                return get_eye_shape_guide(connection, summary.id)
    return None


def _build_ranked_recommendations(
    guide: EyeShapeGuide,
    warnings: list[str],
) -> list[StylingRecommendationOption]:
    avoid_keys = {_normalize_text(value).casefold() for value in guide.avoid_stylings}
    recommendations: list[StylingRecommendationOption] = []
    seen: set[str] = set()
    for styling in guide.recommended_stylings:
        styling_text = styling.strip()
        styling_key = _normalize_text(styling_text).casefold()
        if not styling_text or styling_key in seen or styling_key in avoid_keys:
            continue
        seen.add(styling_key)
        rank = len(recommendations) + 1
        recommendations.append(
            StylingRecommendationOption(
                rank=rank,
                styling=styling_text,
                rationale=_professional_rationale(styling_text, guide),
                guest_explanation=_guest_explanation(styling_text, guide),
                recommended_curls=guide.recommended_curls,
                length_logic=guide.length_logic,
                mapping_direction=guide.mapping_direction,
                preferred_effect=guide.preferred_effect,
                warnings=warnings,
            )
        )
    return recommendations


def _professional_rationale(styling: str, guide: EyeShapeGuide) -> str:
    parts = [
        f"{styling} az approved {guide.name_hu} EyeShapeGuide ajanlott styling listajabol jon."
    ]
    if guide.styling_goal:
        parts.append(f"Styling cel: {guide.styling_goal}")
    if guide.mapping_direction:
        parts.append(f"Mapping irany: {guide.mapping_direction}")
    if guide.length_logic:
        parts.append(f"Hosszlogika: {guide.length_logic}")
    return " ".join(parts)


def _guest_explanation(styling: str, guide: EyeShapeGuide) -> str:
    if guide.preferred_effect:
        return f"A {styling} irany celja a kovetkezo hatas: {guide.preferred_effect}"
    if guide.styling_goal:
        return f"A {styling} irany ezt a latvanyt tamogatja: {guide.styling_goal}"
    return (
        f"A {styling} irany az ehhez a szemformahoz jovahagyott szakmai guide-ban "
        "szerepel ajanlott opciokent."
    )


def _blocked_response(
    *,
    analysis_id: int,
    workspace_id: int,
    client_id: int,
    decision_basis: str,
    eye_shape_input: str | None,
    effective_eye_shape: str | None,
    reason: str,
    warnings: list[str],
) -> StylingRecommendationResponse:
    return StylingRecommendationResponse(
        analysis_id=analysis_id,
        workspace_id=workspace_id,
        client_id=client_id,
        status=StylingRecommendationStatus.BLOCKED,
        decision_basis=decision_basis,
        eye_shape_input=eye_shape_input,
        effective_eye_shape=effective_eye_shape,
        warnings=warnings,
        requires_caution=True,
        fallback_reason=reason,
    )


def _fallback_response(
    *,
    analysis_id: int,
    workspace_id: int,
    client_id: int,
    decision_basis: str,
    eye_shape_input: str | None,
    effective_eye_shape: str | None,
    reason: str,
    warnings: list[str],
) -> StylingRecommendationResponse:
    return StylingRecommendationResponse(
        analysis_id=analysis_id,
        workspace_id=workspace_id,
        client_id=client_id,
        status=StylingRecommendationStatus.FALLBACK,
        decision_basis=decision_basis,
        eye_shape_input=eye_shape_input,
        effective_eye_shape=effective_eye_shape,
        warnings=warnings,
        requires_caution=True,
        fallback_reason=reason,
    )


def _store_recommendations(
    connection: sqlite3.Connection,
    response: StylingRecommendationResponse,
) -> None:
    connection.execute(
        """
        UPDATE analyses
        SET recommendations_json = ?, updated_at = datetime('now')
        WHERE id = ? AND workspace_id = ?
        """,
        (
            json.dumps(
                response.model_dump(mode="json"),
                ensure_ascii=False,
                sort_keys=True,
            ),
            response.analysis_id,
            response.workspace_id,
        ),
    )
    connection.commit()


def _canonical_eye_shape_key(value: str) -> str:
    normalized = _normalize_text(value)
    return EYE_SHAPE_ALIASES.get(normalized, normalized)


def _candidate_eye_shape_keys(value: str) -> list[str]:
    parts = _eye_shape_label_parts(value)
    if len(parts) > 1:
        candidates: list[str] = []
        for part in parts:
            for candidate in _candidate_eye_shape_keys(part):
                _append_unique(candidates, candidate)
        _append_unique(candidates, _normalize_text(value))
        return candidates

    normalized = _normalize_text(value)
    candidates: list[str] = []
    _append_unique(candidates, EYE_SHAPE_ALIASES.get(normalized))
    for canonical_key, patterns in EYE_SHAPE_KEYWORD_GROUPS:
        if any(pattern in normalized for pattern in patterns):
            _append_unique(candidates, canonical_key)
    _append_unique(candidates, normalized)
    return candidates


def _eye_shape_label_parts(value: str) -> list[str]:
    return [part.strip() for part in value.split("+") if part.strip()]


def _append_unique(values: list[str], value: str | None) -> None:
    if value is not None and value not in values:
        values.append(value)


def _normalize_text(value: str) -> str:
    ascii_text = (
        unicodedata.normalize("NFKD", value)
        .encode("ascii", "ignore")
        .decode("ascii")
        .casefold()
    )
    normalized = re.sub(r"[^a-z0-9]+", "_", ascii_text).strip("_")
    return re.sub(r"_+", "_", normalized)


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _merged_warnings(*warning_lists: list[str]) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for warnings in warning_lists:
        for warning in warnings:
            text = warning.strip()
            key = text.casefold()
            if text and key not in seen:
                seen.add(key)
                merged.append(text)
    return merged
