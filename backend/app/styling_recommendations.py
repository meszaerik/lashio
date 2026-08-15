import json
import re
import sqlite3
import unicodedata
from dataclasses import dataclass
from typing import Any, Callable

from app.ai_eye import (
    SECONDARY_FEATURE_CATEGORY_KEYS,
    get_effective_analysis_feature_categories,
    get_eye_photo_analysis_styling_readiness,
)
from app.eye_shape_guides import get_eye_shape_guide, list_eye_shape_guides
from app.models import (
    EyeShapeGuide,
    EyeShapeGuideLinkedKnowledgeItem,
    EyeShapeGuideSourcePage,
    EyeShapeGuideStatus,
    KnowledgeItemType,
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
    "normal_almond": "almond",
    "szabalyos_mandula": "almond",
    "szabalyos_mandula_szem": "almond",
    "normal_mandula": "almond",
    "normal_mandula_szem": "almond",
    "atlagos_mandula": "almond",
    "atlagos_mandula_szem": "almond",
    "klasszikus_mandula": "almond",
    "klasszikus_mandula_szem": "almond",
    "round_almond": "almond",
    "kerekebb_mandula": "almond",
    "kerekebb_mandula_szem": "almond",
    "round": "round",
    "kerek": "round",
    "kerek_szem": "round",
    "hooded": "hooded",
    "rejtett_szemheju": "hooded",
    "rejtett_szemhej": "hooded",
    "normal_eyelid": "normal_eyelid",
    "normal_szemhej": "normal_eyelid",
    "normal_szemheju": "normal_eyelid",
    "normal_szemhejallapot": "normal_eyelid",
    "normal_latszo_szemhej": "normal_eyelid",
    "normal_lathato_szemhej": "normal_eyelid",
    "latszo_szemhej": "normal_eyelid",
    "lathato_szemhej": "normal_eyelid",
    "deep_set": "deep_set",
    "melyen_ulo": "deep_set",
    "melyen_ulo_szem": "deep_set",
    "normal_depth": "normal_depth",
    "normal_melyseg": "normal_depth",
    "normal_melysegu": "normal_depth",
    "normal_melysegu_szem": "normal_depth",
    "semleges_melyseg": "normal_depth",
    "semleges_melysegu": "normal_depth",
    "atlagos_melyseg": "normal_depth",
    "atlagos_melysegu": "normal_depth",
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
    "normal": "normal",
    "normal_szemkoz": "normal",
    "normal_szemtavolsag": "normal",
    "atlagos_szemkoz": "normal",
    "aranyos_szemkoz": "normal",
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
    "normal_brow": "normal_brow",
    "normal_szemoldok": "normal_brow",
    "atlagos_szemoldok": "normal_brow",
    "high_brow": "high_brow",
    "magas_szemoldok": "high_brow",
    "symmetric": "symmetric",
    "szimmetrikus": "symmetric",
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
        "normal_depth",
        (
            "normal_melyseg",
            "normal_melysegu",
            "normal_depth",
            "semleges_melyseg",
            "semleges_melysegu",
            "atlagos_melyseg",
            "atlagos_melysegu",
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
        "normal_eyelid",
        (
            "normal_szemhej",
            "normal_szemheju",
            "normal_eyelid",
            "normal_latszo_szemhej",
            "normal_lathato_szemhej",
            "latszo_szemhej",
            "lathato_szemhej",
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
            "szabalyos_mandula",
            "normal_mandula",
            "atlagos_mandula",
            "klasszikus_mandula",
            "laposabb_mandula",
            "kerekebb_mandula",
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
    conditional_stylings: list[str]
    avoid_stylings: list[str]
    recommended_curls: list[str]
    conditional_curls: list[str]
    avoid_curls: list[str]
    length_logic: str | None
    mapping_direction: str | None
    preferred_effect: str | None
    warnings: list[str]
    source_pages: list[EyeShapeGuideSourcePage]
    linked_knowledge_items: list[EyeShapeGuideLinkedKnowledgeItem]
    component_count: int
    uses_component_styling_fallback: bool
    uses_component_curl_fallback: bool


@dataclass(frozen=True)
class StylingEvidence:
    items: list[EyeShapeGuideLinkedKnowledgeItem]
    excerpt: str | None
    curls: list[str]
    conditional_curls: list[str]


STYLING_ALIASES: dict[str, tuple[str, ...]] = {
    "squirrel": ("squirrel", "mokus", "mokusos"),
    "doll": ("doll", "baba", "babaias"),
    "cat_eye": ("cat_eye", "cat", "cica", "cicas"),
    "fox": ("fox", "roka", "fox_eye"),
    "wet": ("wet", "wet_look", "tincses"),
    "lami": ("lami", "laminalt", "lifting"),
    "anime": ("anime", "tuskes"),
    "eyeliner": ("eyeliner", "tusvonal", "tusos"),
}

STYLING_EVIDENCE_TYPES: set[KnowledgeItemType] = {
    KnowledgeItemType.STYLING_RULE,
    KnowledgeItemType.CURL_RECOMMENDATION,
    KnowledgeItemType.LASHMAP_PATTERN,
}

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
    base_eye_shape_input = _optional_text(payload.eye_shape_type) or readiness.effective_eye_shape
    missing_categories: list[str] = []
    if payload.eye_shape_type is not None:
        eye_shape_input = base_eye_shape_input
    elif base_eye_shape_input is None:
        eye_shape_input = None
    else:
        categories = get_effective_analysis_feature_categories(
            connection,
            analysis_id=analysis_id,
            workspace_id=payload.workspace_id,
        )
        eye_shape_input, missing_categories = _augment_eye_shape_input_with_categories(
            connection,
            base_eye_shape_input,
            categories,
        )

    if not readiness.can_start_styling:
        response = _blocked_response(
            analysis_id=analysis_id,
            workspace_id=payload.workspace_id,
            client_id=readiness.client_id,
            decision_basis=readiness.decision_basis,
            eye_shape_input=eye_shape_input,
            effective_eye_shape=readiness.effective_eye_shape,
            reason=readiness.block_reason
            or "A fotóelemzés meg nem ad használható styling döntési alapot.",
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
            reason="Nincs használható szemforma bemenet a styling ajánláshoz.",
            warnings=readiness.warnings,
        )
        _store_recommendations(connection, response)
        return response

    if missing_categories:
        response = _fallback_response(
            analysis_id=analysis_id,
            workspace_id=payload.workspace_id,
            client_id=readiness.client_id,
            decision_basis=readiness.decision_basis,
            eye_shape_input=eye_shape_input,
            effective_eye_shape=readiness.effective_eye_shape,
            reason=(
                "Nem minden szükséges kategória tölthető be approved "
                "EyeShapeGuide-dal, ezért nem adunk styling ajánlást: "
                + "; ".join(missing_categories)
                + "."
            ),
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
        if (
            readiness.requires_caution
            or guide.uses_component_styling_fallback
            or guide.uses_component_curl_fallback
        )
        else StylingRecommendationStatus.READY
    )
    warnings = _merged_warnings(guide.warnings, readiness.warnings)
    if readiness.requires_caution:
        warnings = _merged_warnings(
            warnings,
            [
                "A szemforma magas bizonyosságú, de még nem szakmailag review-zott elemzésből jön."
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
        conditional_stylings=guide.conditional_stylings,
        avoid_stylings=guide.avoid_stylings,
        recommended_curls=guide.recommended_curls,
        conditional_curls=guide.conditional_curls,
        avoid_curls=guide.avoid_curls,
        length_logic=guide.length_logic,
        mapping_direction=guide.mapping_direction,
        preferred_effect=guide.preferred_effect,
        warnings=warnings,
        source_pages=guide.source_pages,
        linked_knowledge_items=guide.linked_knowledge_items,
        recommendations=recommendations,
        requires_caution=(
            readiness.requires_caution
            or guide.uses_component_styling_fallback
            or guide.uses_component_curl_fallback
            or status == StylingRecommendationStatus.FALLBACK
        ),
        fallback_reason=fallback_reason,
    )
    _store_recommendations(connection, response)
    return response


SECONDARY_CATEGORY_LABELS_HU: dict[str, str] = {
    "eye_distance_category": "szemtávolság",
    "eyelid_category": "szemhéj",
    "eye_depth_category": "szemmélység",
}


def _augment_eye_shape_input_with_categories(
    connection: sqlite3.Connection,
    base_eye_shape: str,
    categories: dict[str, str | None],
) -> tuple[str, list[str]]:
    """Return (compound_input, missing_categories).

    Symmetry is intentionally excluded: it is an advisory attention flag in
    the analysis, not a styling driver. Every remaining secondary category
    is required — either because the reviewer left it empty / uncertain, or
    because the label maps to a slug without an approved EyeShapeGuide.
    Any such gap is returned as a human-readable entry in
    missing_categories; the caller MUST refuse to produce a ranked styling
    recommendation when the list is non-empty.
    """
    parts = _eye_shape_label_parts(base_eye_shape) or [base_eye_shape]
    existing_slugs: set[str] = {_canonical_eye_shape_key(part) for part in parts}
    missing: list[str] = []
    for category_key in SECONDARY_FEATURE_CATEGORY_KEYS:
        label = SECONDARY_CATEGORY_LABELS_HU[category_key]
        raw_value = categories.get(category_key)
        if raw_value is None:
            missing.append(f"{label} (hiányzik vagy bizonytalan)")
            continue
        slug = _canonical_eye_shape_key(raw_value)
        if slug not in existing_slugs:
            guide = _find_approved_eye_shape_guide(connection, raw_value)
            if guide is None:
                missing.append(
                    f"{label}: „{raw_value}” — nincs approved EyeShapeGuide"
                )
                continue
            parts.append(slug)
            existing_slugs.add(slug)
    return "+".join(parts), missing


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
            conditional_stylings=[],
            avoid_stylings=list(guide.avoid_stylings),
            recommended_curls=list(guide.recommended_curls),
            conditional_curls=[],
            avoid_curls=list(guide.avoid_curls),
            length_logic=guide.length_logic,
            mapping_direction=guide.mapping_direction,
            preferred_effect=guide.preferred_effect,
            warnings=list(guide.warnings),
            source_pages=list(guide.source_pages),
            linked_knowledge_items=list(guide.linked_knowledge_items),
            component_count=1,
            uses_component_styling_fallback=False,
            uses_component_curl_fallback=False,
        )

    avoid_stylings = _ordered_unique_values(
        value for guide in guides for value in guide.avoid_stylings
    )
    raw_avoid_curls = _ordered_unique_values(
        (value for guide in guides for value in guide.avoid_curls),
        key_func=_curl_key,
    )
    styling_lists = [guide.recommended_stylings for guide in guides]
    curl_lists = [guide.recommended_curls for guide in guides]

    recommended_stylings = _intersection_values(
        styling_lists,
        excluded_values=avoid_stylings,
    )
    _permissible_stylings = _compatible_component_values(
        styling_lists,
        excluded_values=avoid_stylings,
        minimum_support=1,
    )
    _rec_styling_keys = {_normalize_text(value) for value in recommended_stylings}
    conditional_stylings = [
        value
        for value in _permissible_stylings
        if _normalize_text(value) not in _rec_styling_keys
    ]
    uses_component_styling_fallback = not recommended_stylings and bool(conditional_stylings)

    raw_common_curls = _intersection_populated_values(
        curl_lists,
        key_func=_curl_key,
    )
    recommended_curls = _intersection_populated_values(
        curl_lists,
        excluded_values=raw_avoid_curls,
        key_func=_curl_key,
    )
    _permissible_curls = _compatible_component_values(
        curl_lists,
        excluded_values=raw_avoid_curls,
        minimum_support=1,
        key_func=_curl_key,
    )
    _rec_curl_keys = {_curl_key(value) for value in recommended_curls}
    conditional_curls = [
        value
        for value in _permissible_curls
        if _curl_key(value) not in _rec_curl_keys
    ]
    uses_component_curl_fallback = not raw_common_curls and bool(conditional_curls)
    active_curl_keys = {
        _curl_key(curl) for curl in [*recommended_curls, *conditional_curls]
    }
    avoid_curls = [
        curl for curl in raw_avoid_curls if _curl_key(curl) not in active_curl_keys
    ]

    combined_warnings = [
        "Kombinált szemforma: az ajánlás approved komponens guide-okból készül."
    ]
    if not uses_component_styling_fallback:
        combined_warnings.append(
            "A styling lista a komponens guide-ok közös ajánlott styling metszete."
        )
    else:
        combined_warnings.append(
            "Nincs teljes közös styling metszet; kompatibilis, több komponens által támogatott és egyik guide által sem tiltott styling kompromisszum jelenik meg."
        )
    if uses_component_curl_fallback:
        combined_warnings.append(
            "Az ajánlott ívek a komponens guide-ok közös metszetéből jönnek; a feltételes ívek azok, amelyek nem közösek, de legalább egy komponens guide ajánlja őket."
        )
    warnings = _merged_warnings(
        *[guide.warnings for guide in guides],
        combined_warnings,
    )

    return ResolvedEyeShapeGuide(
        id=guides[0].id,
        slug=_truncate_text("+".join(guide.slug for guide in guides), 80),
        name_hu=_truncate_text(" + ".join(guide.name_hu for guide in guides), 120),
        styling_goal=_combined_guide_text(guides, "styling_goal", 1600),
        recommended_stylings=recommended_stylings,
        conditional_stylings=conditional_stylings,
        avoid_stylings=avoid_stylings,
        recommended_curls=recommended_curls,
        conditional_curls=conditional_curls,
        avoid_curls=avoid_curls,
        length_logic=_combined_guide_text(guides, "length_logic", 2400),
        mapping_direction=_combined_guide_text(guides, "mapping_direction", 2000),
        preferred_effect=_combined_guide_text(guides, "preferred_effect", 1600),
        warnings=warnings,
        source_pages=_merged_source_pages(guides),
        linked_knowledge_items=_merged_linked_knowledge_items(guides),
        component_count=len(guides),
        uses_component_styling_fallback=uses_component_styling_fallback,
        uses_component_curl_fallback=uses_component_curl_fallback,
    )


def _build_ranked_recommendations(
    guide: ResolvedEyeShapeGuide,
    warnings: list[str],
) -> list[StylingRecommendationOption]:
    avoid_keys = {_normalize_text(value).casefold() for value in guide.avoid_stylings}
    recommendations: list[StylingRecommendationOption] = []
    seen: set[str] = set()
    for styling, is_conditional in [
        *((s, False) for s in guide.recommended_stylings),
        *((s, True) for s in guide.conditional_stylings),
    ]:
        styling_text = styling.strip()
        styling_key = _normalize_text(styling_text).casefold()
        if not styling_text or styling_key in seen or styling_key in avoid_keys:
            continue
        seen.add(styling_key)
        rank = len(recommendations) + 1
        evidence = _styling_evidence(styling_text, guide)
        recommendations.append(
            StylingRecommendationOption(
                rank=rank,
                styling=styling_text,
                rationale=_professional_rationale(
                    styling_text,
                    guide,
                    evidence,
                    is_conditional=is_conditional,
                ),
                guest_explanation=_guest_explanation(
                    styling_text,
                    guide,
                    evidence,
                ),
                recommended_curls=evidence.curls,
                conditional_curls=evidence.conditional_curls,
                avoid_curls=guide.avoid_curls,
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
    evidence: StylingEvidence,
    *,
    is_conditional: bool = False,
) -> str:
    if guide.component_count > 1:
        if is_conditional:
            parts = [
                f"{styling} az approved kombinált {guide.name_hu} EyeShapeGuide-ok feltételes ajánlása: legalább egy komponens ajánlja, egyik komponens guide sem tiltja, de nincs teljes közös metszet."
            ]
        else:
            parts = [
                f"{styling} az approved kombinált {guide.name_hu} EyeShapeGuide-ok közös ajánlott styling metszetéből jön."
            ]
    else:
        parts = [
            f"{styling} az approved {guide.name_hu} EyeShapeGuide ajánlott styling listájából jön."
        ]
    if evidence.excerpt:
        parts.append(f"Styling-specifikus approved tudáselem: {evidence.excerpt}")
    else:
        parts.append(
            "Ehhez a stylinghoz nincs külön linked approved tudáselem, ezért a részletes szakmai indoklást a tudástárban pótolni kell."
        )
    if evidence.curls:
        if guide.uses_component_curl_fallback:
            parts.append(
                "Az ajánlott ívlista a komponens-guide-ok közös metszetéből jön: "
                f"{', '.join(evidence.curls)}."
            )
        else:
            parts.append(
                "A stylinghoz kapcsolt approved tudáselemben szereplő ív: "
                f"{', '.join(evidence.curls)}."
            )
    if evidence.conditional_curls:
        parts.append(
            "Feltételesen használható ívek: "
            f"{', '.join(evidence.conditional_curls)}."
        )
    return _truncate_text(" ".join(parts), 1200)


def _guest_explanation(
    styling: str,
    guide: ResolvedEyeShapeGuide,
    evidence: StylingEvidence,
) -> str:
    return _styling_effect_summary(styling)


def _styling_effect_summary(styling: str) -> str:
    summaries = {
        "cat_eye": (
            "A külső szemzug felé nyújtja a tekintetet, cicásabb és hosszítottabb "
            "hatást ad."
        ),
        "doll": (
            "Középen nyitja a tekintetet, frissebb és kerekebb hatást ad."
        ),
        "squirrel": (
            "Finoman emeli a külső harmadot, miközben nem húzza túl hosszúra a szemvéget."
        ),
        "wet": (
            "Texturáltabb, látványosabb pillaképet ad, miközben a forma könnyed marad."
        ),
        "lami": (
            "Természetesebb, rendezett és emeltebb hatást ad erősen épített érzet nélkül."
        ),
        "anime": (
            "Nyitottabb, babásabb hatást ad kiemeltebb tüskékkel és játékos ritmussal."
        ),
        "fox": (
            "Erősen kifelé nyújtja a tekintetet, karakteresebb, keskenyítő hatással."
        ),
        "eyeliner": (
            "Tusvonal-szerű, sűrűbb felső kontúrt ad, határozottabb szemkerettel."
        ),
        "spiky": (
            "Sugaras, tüskésebb textúrát ad; karakteresebb, mégis könnyed hatást kelt."
        ),
    }
    return summaries.get(
        _styling_key(styling),
        f"{styling} formában rendezi a hosszokat, hogy a tekintet arányosabb és frissebb legyen.",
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


def _styling_evidence(
    styling: str,
    guide: ResolvedEyeShapeGuide,
) -> StylingEvidence:
    evidence_items = [
        item
        for item in guide.linked_knowledge_items
        if item.item_type in STYLING_EVIDENCE_TYPES
        and _knowledge_item_matches_styling(item, styling)
    ]
    excerpt = _styling_evidence_excerpt(styling, evidence_items)
    curls = _recommended_curls_for_styling(styling, guide, evidence_items)
    return StylingEvidence(
        items=evidence_items,
        excerpt=excerpt,
        curls=curls,
        conditional_curls=_ordered_unique_values(
            guide.conditional_curls,
            key_func=_curl_key,
        ),
    )


def _recommended_curls_for_styling(
    styling: str,
    guide: ResolvedEyeShapeGuide,
    evidence_items: list[EyeShapeGuideLinkedKnowledgeItem],
) -> list[str]:
    safe_curls = _safe_guide_curls(guide)
    if not safe_curls:
        return []

    if not evidence_items:
        return safe_curls

    return _extract_curls_from_evidence(styling, evidence_items, safe_curls) or safe_curls


def _safe_guide_curls(guide: ResolvedEyeShapeGuide) -> list[str]:
    if guide.uses_component_curl_fallback:
        return _ordered_unique_values(guide.recommended_curls, key_func=_curl_key)

    avoid_keys = {_curl_key(curl) for curl in guide.avoid_curls}
    safe_curls: list[str] = []
    seen: set[str] = set()
    for curl in guide.recommended_curls:
        text = str(curl).strip()
        key = _curl_key(text)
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
        "sugaras_spiky": "spiky",
        "sugaras": "spiky",
    }.get(key, key)


def _styling_terms(styling: str) -> tuple[str, ...]:
    key = _styling_key(styling)
    terms = [key, _normalize_text(styling)]
    terms.extend(STYLING_ALIASES.get(key, ()))
    unique_terms: list[str] = []
    for term in terms:
        normalized = _normalize_text(term)
        if normalized and normalized not in unique_terms:
            unique_terms.append(normalized)
    return tuple(unique_terms)


def _knowledge_item_matches_styling(
    item: EyeShapeGuideLinkedKnowledgeItem,
    styling: str,
) -> bool:
    text_key = _knowledge_item_text_key(item)
    return _text_key_contains_any(text_key, _styling_terms(styling))


def _knowledge_item_text_key(item: EyeShapeGuideLinkedKnowledgeItem) -> str:
    return _normalize_text(
        " ".join(
            value
            for value in (
                item.title,
                item.body,
                item.source_quote or "",
            )
            if value
        )
    )


def _text_key_contains_any(text_key: str, terms: tuple[str, ...]) -> bool:
    return any(
        re.search(rf"(^|_){re.escape(term)}($|_)", text_key) is not None
        for term in terms
    )


def _styling_evidence_excerpt(
    styling: str,
    evidence_items: list[EyeShapeGuideLinkedKnowledgeItem],
) -> str | None:
    terms = _styling_terms(styling)
    for item in evidence_items:
        for text in (item.body, item.source_quote, item.title):
            excerpt = _matching_knowledge_statement(text, terms)
            if excerpt is not None:
                return _truncate_text(excerpt, 360)
    return None


def _matching_knowledge_statement(
    text: str | None,
    terms: tuple[str, ...],
) -> str | None:
    if not text:
        return None
    for statement in _knowledge_statements(text):
        if _text_key_contains_any(_normalize_text(statement), terms):
            return statement
    return None


def _knowledge_statements(text: str) -> list[str]:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    parts = re.split(r"(?<=[.!?])\s+|[\n;•]+", normalized)
    return [part.strip() for part in parts if part.strip()]


def _extract_curls_from_evidence(
    styling: str,
    evidence_items: list[EyeShapeGuideLinkedKnowledgeItem],
    safe_curls: list[str],
) -> list[str]:
    if not safe_curls:
        return []

    selected: list[str] = []
    selected_keys: set[str] = set()
    terms = _styling_terms(styling)
    for item in evidence_items:
        texts = [
            statement
            for value in (item.body, item.source_quote, item.title)
            for statement in _knowledge_statements(value or "")
            if _text_key_contains_any(_normalize_text(statement), terms)
        ]
        if not texts:
            texts = [item.body, item.source_quote or "", item.title]

        for text in texts:
            text_tokens = set(_normalize_text(text).split("_"))
            for curl in safe_curls:
                key = _normalize_text(curl)
                if key in text_tokens and key not in selected_keys:
                    selected_keys.add(key)
                    selected.append(curl)
    return selected


def _ordered_unique_values(
    values,
    *,
    key_func: Callable[[str], str] | None = None,
) -> list[str]:
    value_key = key_func or _normalize_text
    unique_values: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value).strip()
        key = value_key(text)
        if text and key not in seen:
            seen.add(key)
            unique_values.append(text)
    return unique_values


def _intersection_values(
    value_lists: list[list[str]],
    *,
    excluded_values: list[str] | None = None,
    key_func: Callable[[str], str] | None = None,
) -> list[str]:
    value_key = key_func or _normalize_text
    if not value_lists:
        return []
    normalized_sets = [
        {value_key(str(value)) for value in values if str(value).strip()}
        for values in value_lists
    ]
    if any(not values for values in normalized_sets):
        return []

    common_values = set.intersection(*normalized_sets)
    excluded = {
        value_key(str(value))
        for value in (excluded_values or [])
        if str(value).strip()
    }
    result: list[str] = []
    seen: set[str] = set()
    for value in value_lists[0]:
        text = str(value).strip()
        key = value_key(text)
        if text and key in common_values and key not in excluded and key not in seen:
            seen.add(key)
            result.append(text)
    return result


def _intersection_populated_values(
    value_lists: list[list[str]],
    *,
    excluded_values: list[str] | None = None,
    key_func: Callable[[str], str] | None = None,
) -> list[str]:
    populated_lists = [
        values
        for values in value_lists
        if any(str(value).strip() for value in values)
    ]
    if not populated_lists:
        return []
    return _intersection_values(
        populated_lists,
        excluded_values=excluded_values,
        key_func=key_func,
    )


def _component_fallback_support(value_lists: list[list[str]]) -> int:
    populated_count = sum(
        1 for values in value_lists if any(str(value).strip() for value in values)
    )
    return max(1, populated_count - 1)


def _component_recommended_curls_outside_intersection(
    recommended_lists: list[list[str]],
    common_curls: list[str],
) -> list[str]:
    common_keys = {_curl_key(curl) for curl in common_curls}
    conditional_curls: list[str] = []
    seen: set[str] = set()
    for values in recommended_lists:
        for value in values:
            text = str(value).strip()
            key = _curl_key(text)
            if text and key not in common_keys and key not in seen:
                seen.add(key)
                conditional_curls.append(text)
    return conditional_curls


def _compatible_component_values(
    value_lists: list[list[str]],
    *,
    excluded_values: list[str] | None = None,
    minimum_support: int = 1,
    key_func: Callable[[str], str] | None = None,
) -> list[str]:
    value_key = key_func or _normalize_text
    excluded = {
        value_key(str(value))
        for value in (excluded_values or [])
        if str(value).strip()
    }
    entries: dict[str, tuple[str, int, int]] = {}
    first_seen = 0
    for values in value_lists:
        seen_in_list: set[str] = set()
        for value in values:
            text = str(value).strip()
            key = value_key(text)
            if not text or key in excluded or key in seen_in_list:
                continue
            seen_in_list.add(key)
            if key in entries:
                original_text, count, order = entries[key]
                entries[key] = (original_text, count + 1, order)
            else:
                entries[key] = (text, 1, first_seen)
                first_seen += 1

    if not entries:
        return []

    support = max(1, minimum_support)
    selected_entries = [
        entry for entry in entries.values() if entry[1] >= support
    ]
    if not selected_entries and support > 1:
        selected_entries = list(entries.values())

    selected_entries.sort(key=lambda entry: (-entry[1], entry[2]))
    return [text for text, _, _ in selected_entries]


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
            "A kombinált szemforma minden komponenséhez approved EyeShapeGuide kell. "
            "Éles styling ajánlást csak így adj."
        )
    return (
        "Ehhez a szemformához nincs approved EyeShapeGuide. "
        "Éles styling ajánlást csak szakmailag jóváhagyott guide alapján adj."
    )


def _empty_recommendation_reason(guide: ResolvedEyeShapeGuide) -> str:
    if guide.component_count > 1:
        return (
            "A kombinált szemforma approved guide-jai között nincs közös ajánlott styling."
        )
    return "Az approved EyeShapeGuide még nem tartalmaz ajánlott styling listát."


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


def _curl_key(value: str) -> str:
    ascii_text = (
        unicodedata.normalize("NFKD", value)
        .encode("ascii", "ignore")
        .decode("ascii")
        .casefold()
    )
    ascii_text = ascii_text.replace("+", "_plus")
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
