import json
import re
import sqlite3
import unicodedata
from dataclasses import dataclass
from typing import Any

from app.ai_eye import get_eye_photo_analysis_styling_readiness
from app.eye_shape_guides import get_eye_shape_guide, list_eye_shape_guides
from app.models import (
    EyeShapeGuide,
    EyeShapeGuideLinkedKnowledgeItem,
    EyeShapeGuideSourcePage,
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


@dataclass(frozen=True)
class ResolvedEyeShapeGuide:
    id: int
    slug: str
    name_hu: str
    styling_goal: str | None
    recommended_stylings: list[str]
    avoid_stylings: list[str]
    recommended_curls: list[str]
    avoid_curls: list[str]
    length_logic: str | None
    mapping_direction: str | None
    preferred_effect: str | None
    warnings: list[str]
    source_pages: list[EyeShapeGuideSourcePage]
    linked_knowledge_items: list[EyeShapeGuideLinkedKnowledgeItem]
    component_count: int


@dataclass(frozen=True)
class StylingProfile:
    professional_focus: str
    guest_effect: str
    curl_priority: tuple[str, ...]
    max_curls: int = 1


STYLING_PROFILES: dict[str, StylingProfile] = {
    "squirrel": StylingProfile(
        professional_focus=(
            "a hosszcsucs a kozepso-kulso zonaba kerul, a kulso zaras rovidebb "
            "es kontrollaltabb marad"
        ),
        guest_effect=(
            "finoman nyitja a tekintetet ugy, hogy a kulso sarok nem kap nehez, "
            "lefele huzo veget"
        ),
        curl_priority=("C", "CC", "M", "D", "L"),
    ),
    "doll": StylingProfile(
        professional_focus=(
            "a legerosebb nyitas a kozepso zonara kerul, a ket szel puhabban "
            "zarodik"
        ),
        guest_effect=(
            "kerekebb, nyitottabb tekintetet ad, elsosorban kozepso hangsullyal"
        ),
        curl_priority=("CC", "D", "C", "M", "L"),
    ),
    "cat_eye": StylingProfile(
        professional_focus=(
            "a hangsuly a kulso harmad fele fut, ezert csak akkor biztonsagos, "
            "ha a guide nem tiltja a kulso huzast"
        ),
        guest_effect=(
            "nyujtottabb, cicasebb hatast ad, de erosebben dolgozik a kulso "
            "szemzuggal"
        ),
        curl_priority=("C", "CC", "M", "L", "D"),
        max_curls=2,
    ),
    "fox": StylingProfile(
        professional_focus=(
            "eros, laposabban nyujto kulso irany, fokozottan erzekeny a kulso "
            "szemzug es a termeszetes pilla teherbirasara"
        ),
        guest_effect=(
            "hosszabb, elnyujtottabb szemhatast ad, latvanyosabb kulso irannyal"
        ),
        curl_priority=("L", "M", "C", "CC", "D"),
        max_curls=2,
    ),
    "wet": StylingProfile(
        professional_focus=(
            "texturasabb, tincsesebb hatas, a zonalogika maradjon konnyu es "
            "ne terhelje tul a pillasort"
        ),
        guest_effect=(
            "konnyedebb, texturaltabb latvanyt ad, kevesbe tomor hatassal"
        ),
        curl_priority=("C", "CC", "M", "D", "L"),
    ),
    "lami": StylingProfile(
        professional_focus=(
            "termeszetesebb, emelt hatas, finom hosszlepcsozes mellett"
        ),
        guest_effect=(
            "visszafogottabb, rendezett es termeszetesebben emelt tekintetet ad"
        ),
        curl_priority=("C", "CC", "M", "D", "L"),
    ),
    "anime": StylingProfile(
        professional_focus=(
            "tudatosan ritmizalt, tuskesebb hangsulyokat hasznal; csak stabil "
            "pillaallomanynal biztonsagos"
        ),
        guest_effect=(
            "babaiasabb, latvanyosabb kiemeleseket ad, jatekosabb ritmussal"
        ),
        curl_priority=("CC", "D", "C", "M", "L"),
        max_curls=2,
    ),
    "eyeliner": StylingProfile(
        professional_focus=(
            "tusvonal-szeru, iranyitott kulso/also perem hatas, ezert ovatosan "
            "kell illeszteni a szemhejhoz es kulso szemzughoz"
        ),
        guest_effect=(
            "sminkelt, tusvonalasabb optikai hatast ad visszafogottabb nyitassal"
        ),
        curl_priority=("L", "M", "C", "CC", "D"),
        max_curls=2,
    ),
}

DEFAULT_STYLING_PROFILE = StylingProfile(
    professional_focus=(
        "a guide altal engedett styling, amelyet a szemforma es a pillaallomany "
        "alapjan kezzel kell finomhangolni"
    ),
    guest_effect=(
        "a jovahagyott szakmai guide alapjan illesztheto a szemformahoz"
    ),
    curl_priority=("C", "CC", "D", "M", "L"),
    max_curls=2,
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

    guide = _resolve_approved_eye_shape_guide(connection, eye_shape_input)
    if guide is None:
        response = _fallback_response(
            analysis_id=analysis_id,
            workspace_id=payload.workspace_id,
            client_id=readiness.client_id,
            decision_basis=readiness.decision_basis,
            eye_shape_input=eye_shape_input,
            effective_eye_shape=readiness.effective_eye_shape,
            reason=_missing_approved_guide_reason(eye_shape_input),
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
        fallback_reason = _empty_recommendation_reason(guide)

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


def _resolve_approved_eye_shape_guide(
    connection: sqlite3.Connection,
    eye_shape_input: str,
) -> ResolvedEyeShapeGuide | None:
    parts = _eye_shape_label_parts(eye_shape_input)
    if len(parts) <= 1:
        guide = _find_approved_eye_shape_guide(connection, eye_shape_input)
        return _resolved_eye_shape_guide([guide]) if guide is not None else None

    guides: list[EyeShapeGuide] = []
    for part in parts:
        guide = _find_approved_eye_shape_guide(connection, part)
        if guide is None:
            return None
        if all(existing.id != guide.id for existing in guides):
            guides.append(guide)
    return _resolved_eye_shape_guide(guides)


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


def _resolved_eye_shape_guide(
    guides: list[EyeShapeGuide],
) -> ResolvedEyeShapeGuide:
    if not guides:
        raise ValueError("At least one guide is required.")

    if len(guides) == 1:
        guide = guides[0]
        return ResolvedEyeShapeGuide(
            id=guide.id,
            slug=guide.slug,
            name_hu=guide.name_hu,
            styling_goal=guide.styling_goal,
            recommended_stylings=list(guide.recommended_stylings),
            avoid_stylings=list(guide.avoid_stylings),
            recommended_curls=list(guide.recommended_curls),
            avoid_curls=list(guide.avoid_curls),
            length_logic=guide.length_logic,
            mapping_direction=guide.mapping_direction,
            preferred_effect=guide.preferred_effect,
            warnings=list(guide.warnings),
            source_pages=list(guide.source_pages),
            linked_knowledge_items=list(guide.linked_knowledge_items),
            component_count=1,
        )

    avoid_stylings = _ordered_unique_values(
        value for guide in guides for value in guide.avoid_stylings
    )
    avoid_curls = _ordered_unique_values(
        value for guide in guides for value in guide.avoid_curls
    )
    recommended_stylings = _intersection_values(
        [guide.recommended_stylings for guide in guides],
        excluded_values=avoid_stylings,
    )
    recommended_curls = _intersection_populated_values(
        [guide.recommended_curls for guide in guides],
        excluded_values=avoid_curls,
    )
    warnings = _merged_warnings(
        *[guide.warnings for guide in guides],
        [
            "Kombinalt szemforma: az ajanlas csak az approved komponens guide-ok kozos metszetebol keszul."
        ],
    )

    return ResolvedEyeShapeGuide(
        id=guides[0].id,
        slug=_truncate_text("+".join(guide.slug for guide in guides), 80),
        name_hu=_truncate_text(" + ".join(guide.name_hu for guide in guides), 120),
        styling_goal=_combined_guide_text(guides, "styling_goal", 1600),
        recommended_stylings=recommended_stylings,
        avoid_stylings=avoid_stylings,
        recommended_curls=recommended_curls,
        avoid_curls=avoid_curls,
        length_logic=_combined_guide_text(guides, "length_logic", 2400),
        mapping_direction=_combined_guide_text(guides, "mapping_direction", 2000),
        preferred_effect=_combined_guide_text(guides, "preferred_effect", 1600),
        warnings=warnings,
        source_pages=_merged_source_pages(guides),
        linked_knowledge_items=_merged_linked_knowledge_items(guides),
        component_count=len(guides),
    )


def _build_ranked_recommendations(
    guide: ResolvedEyeShapeGuide,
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
        profile = _styling_profile(styling_text)
        recommended_curls = _recommended_curls_for_styling(styling_text, guide)
        recommendations.append(
            StylingRecommendationOption(
                rank=rank,
                styling=styling_text,
                rationale=_professional_rationale(
                    styling_text,
                    guide,
                    profile,
                    recommended_curls,
                ),
                guest_explanation=_guest_explanation(
                    styling_text,
                    guide,
                    profile,
                ),
                recommended_curls=recommended_curls,
                length_logic=guide.length_logic,
                mapping_direction=guide.mapping_direction,
                preferred_effect=guide.preferred_effect,
                warnings=warnings,
            )
        )
    return recommendations


def _professional_rationale(
    styling: str,
    guide: ResolvedEyeShapeGuide,
    profile: StylingProfile,
    recommended_curls: list[str],
) -> str:
    if guide.component_count > 1:
        parts = [
            f"{styling} az approved kombinalt {guide.name_hu} EyeShapeGuide-ok kozos ajanlott styling metszetebol jon."
        ]
    else:
        parts = [
            f"{styling} az approved {guide.name_hu} EyeShapeGuide ajanlott styling listajabol jon."
        ]
    parts.append(f"Styling fokusz: {profile.professional_focus}.")
    if recommended_curls:
        parts.append(
            "Stylinghoz szukitett iv: "
            f"{', '.join(recommended_curls)} az approved guide altal engedett ivekbol."
        )
    if guide.styling_goal:
        parts.append(f"Styling cel: {guide.styling_goal}")
    if guide.mapping_direction:
        parts.append(f"Mapping irany: {guide.mapping_direction}")
    if guide.length_logic:
        parts.append(f"Hosszlogika: {guide.length_logic}")
    return _truncate_text(" ".join(parts), 1200)


def _guest_explanation(
    styling: str,
    guide: ResolvedEyeShapeGuide,
    profile: StylingProfile,
) -> str:
    parts = [f"A {styling} irany {profile.guest_effect}."]
    if guide.preferred_effect:
        parts.append(f"A guide celzott hatasa: {guide.preferred_effect}")
    elif guide.styling_goal:
        parts.append(f"A guide celja: {guide.styling_goal}")
    if guide.component_count > 1:
        parts.append(
            "Csak azert jelenik meg, mert minden erintett szemforma-komponens approved guide-jaban ajanlott opcio."
        )
    else:
        parts.append("Az ehhez a szemformahoz jovahagyott szakmai guide engedi.")
    return _truncate_text(" ".join(parts), 1200)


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


def _styling_profile(styling: str) -> StylingProfile:
    return STYLING_PROFILES.get(_styling_key(styling), DEFAULT_STYLING_PROFILE)


def _recommended_curls_for_styling(
    styling: str,
    guide: ResolvedEyeShapeGuide,
) -> list[str]:
    safe_curls = _safe_guide_curls(guide)
    if not safe_curls:
        return []

    profile = _styling_profile(styling)
    curl_by_key = {_normalize_text(curl): curl for curl in safe_curls}
    selected: list[str] = []
    selected_keys: set[str] = set()
    for curl in profile.curl_priority:
        key = _normalize_text(curl)
        if key in curl_by_key and key not in selected_keys:
            selected.append(curl_by_key[key])
            selected_keys.add(key)

    for curl in safe_curls:
        key = _normalize_text(curl)
        if key not in selected_keys:
            selected.append(curl)
            selected_keys.add(key)

    return selected[: max(1, profile.max_curls)]


def _safe_guide_curls(guide: ResolvedEyeShapeGuide) -> list[str]:
    avoid_keys = {_normalize_text(curl) for curl in guide.avoid_curls}
    safe_curls: list[str] = []
    seen: set[str] = set()
    for curl in guide.recommended_curls:
        text = str(curl).strip()
        key = _normalize_text(text)
        if text and key not in avoid_keys and key not in seen:
            safe_curls.append(text)
            seen.add(key)
    return safe_curls


def _styling_key(styling: str) -> str:
    key = _normalize_text(styling)
    return {
        "cat": "cat_eye",
        "cat_eye_cica": "cat_eye",
        "cica": "cat_eye",
        "doll_baba": "doll",
        "baba": "doll",
        "squirrel_mokus": "squirrel",
        "mokus": "squirrel",
    }.get(key, key)


def _ordered_unique_values(values) -> list[str]:
    unique_values: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value).strip()
        key = _normalize_text(text)
        if text and key not in seen:
            seen.add(key)
            unique_values.append(text)
    return unique_values


def _intersection_values(
    value_lists: list[list[str]],
    *,
    excluded_values: list[str] | None = None,
) -> list[str]:
    if not value_lists:
        return []
    normalized_sets = [
        {_normalize_text(value) for value in values if str(value).strip()}
        for values in value_lists
    ]
    if any(not values for values in normalized_sets):
        return []

    common_values = set.intersection(*normalized_sets)
    excluded = {
        _normalize_text(value)
        for value in (excluded_values or [])
        if str(value).strip()
    }
    result: list[str] = []
    seen: set[str] = set()
    for value in value_lists[0]:
        text = str(value).strip()
        key = _normalize_text(text)
        if text and key in common_values and key not in excluded and key not in seen:
            seen.add(key)
            result.append(text)
    return result


def _intersection_populated_values(
    value_lists: list[list[str]],
    *,
    excluded_values: list[str] | None = None,
) -> list[str]:
    populated_lists = [
        values
        for values in value_lists
        if any(str(value).strip() for value in values)
    ]
    if not populated_lists:
        return []
    return _intersection_values(populated_lists, excluded_values=excluded_values)


def _combined_guide_text(
    guides: list[EyeShapeGuide],
    field_name: str,
    max_length: int,
) -> str | None:
    parts: list[str] = []
    for guide in guides:
        text = _optional_text(getattr(guide, field_name))
        if text is not None:
            parts.append(f"{guide.name_hu}: {text}")
    if not parts:
        return None
    return _truncate_text("; ".join(parts), max_length)


def _merged_source_pages(
    guides: list[EyeShapeGuide],
) -> list[EyeShapeGuideSourcePage]:
    pages: list[EyeShapeGuideSourcePage] = []
    seen: set[tuple[int, int]] = set()
    for guide in guides:
        for page in guide.source_pages:
            key = (page.source_document_id, page.source_page)
            if key not in seen:
                seen.add(key)
                pages.append(page)
    return pages


def _merged_linked_knowledge_items(
    guides: list[EyeShapeGuide],
) -> list[EyeShapeGuideLinkedKnowledgeItem]:
    items: list[EyeShapeGuideLinkedKnowledgeItem] = []
    seen: set[int] = set()
    for guide in guides:
        for item in guide.linked_knowledge_items:
            if item.id not in seen:
                seen.add(item.id)
                items.append(item)
    return items


def _missing_approved_guide_reason(eye_shape_input: str) -> str:
    if len(_eye_shape_label_parts(eye_shape_input)) > 1:
        return (
            "A kombinalt szemforma minden komponensehez approved EyeShapeGuide kell. "
            "Eles styling ajanlast csak igy adj."
        )
    return (
        "Ehhez a szemformahoz nincs approved EyeShapeGuide. "
        "Eles styling ajanlast csak szakmailag jovahagyott guide alapjan adj."
    )


def _empty_recommendation_reason(guide: ResolvedEyeShapeGuide) -> str:
    if guide.component_count > 1:
        return (
            "A kombinalt szemforma approved guide-jai kozott nincs kozos ajanlott styling."
        )
    return "Az approved EyeShapeGuide meg nem tartalmaz ajanlott styling listat."


def _truncate_text(value: str, max_length: int) -> str:
    if len(value) <= max_length:
        return value
    return value[: max_length - 3].rstrip() + "..."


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
