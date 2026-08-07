import re
import sqlite3
import unicodedata

from app.models import (
    EyeDistanceType,
    EyeShapeType,
    LashmapTemplate,
    LashmapTemplateRecommendationOption,
    LashmapTemplateRecommendationRequest,
    LashmapTemplateRecommendationResponse,
    LashmapTemplateRecommendationStatus,
    StylingRecommendationRequest,
    StylingRecommendationStatus,
    StylingType,
)
from app.styling_recommendations import create_styling_recommendations_for_analysis
from app.templates import list_lashmap_templates


STYLING_TYPE_ALIASES: dict[str, StylingType] = {
    "doll": StylingType.DOLL,
    "baba": StylingType.DOLL,
    "cat_eye": StylingType.CAT_EYE,
    "cat": StylingType.CAT_EYE,
    "cica": StylingType.CAT_EYE,
    "squirrel": StylingType.SQUIRREL,
    "mokus": StylingType.SQUIRREL,
    "wet": StylingType.WET,
    "wet_look": StylingType.WET,
    "lami": StylingType.LAMI,
    "lifting": StylingType.LAMI,
    "anime": StylingType.ANIME,
    "fox": StylingType.FOX,
    "fox_eye": StylingType.FOX,
    "eyeliner": StylingType.EYELINER,
    "tusvonal": StylingType.EYELINER,
}

EYE_SHAPE_SLUG_TO_TEMPLATE_TYPES: dict[str, tuple[EyeShapeType, ...]] = {
    "almond": (EyeShapeType.ALMOND,),
    "mandula": (EyeShapeType.ALMOND,),
    "mandula_szem": (EyeShapeType.ALMOND,),
    "flat_almond": (EyeShapeType.ALMOND,),
    "laposabb_mandula": (EyeShapeType.ALMOND,),
    "laposabb_mandula_szem": (EyeShapeType.ALMOND,),
    "normal_almond": (EyeShapeType.ALMOND,),
    "szabalyos_mandula": (EyeShapeType.ALMOND,),
    "szabalyos_mandula_szem": (EyeShapeType.ALMOND,),
    "normal_mandula": (EyeShapeType.ALMOND,),
    "normal_mandula_szem": (EyeShapeType.ALMOND,),
    "atlagos_mandula": (EyeShapeType.ALMOND,),
    "atlagos_mandula_szem": (EyeShapeType.ALMOND,),
    "klasszikus_mandula": (EyeShapeType.ALMOND,),
    "klasszikus_mandula_szem": (EyeShapeType.ALMOND,),
    "round_almond": (EyeShapeType.ALMOND,),
    "kerekebb_mandula": (EyeShapeType.ALMOND,),
    "kerekebb_mandula_szem": (EyeShapeType.ALMOND,),
    "round": (EyeShapeType.ROUND,),
    "hooded": (EyeShapeType.HOODED,),
    "normal_eyelid": (),
    "deep_set": (EyeShapeType.DEEP_SET,),
    "normal_depth": (),
    "downturned": (EyeShapeType.DOWNTURNED,),
    "wide_set": (),
    "close_set": (),
    "normal": (),
    "protruding": (EyeShapeType.PROTRUDING,),
    "sagging_lid": (EyeShapeType.SAGGING_LID,),
    "small_narrow": (EyeShapeType.SMALL_NARROW,),
    "asymmetric": (EyeShapeType.ASYMMETRIC,),
    "low_brow": (EyeShapeType.LOW_BROW,),
}

EYE_DISTANCE_SLUG_TO_TEMPLATE_TYPES: dict[str, tuple[EyeDistanceType, ...]] = {
    "wide_set": (EyeDistanceType.WIDE_SET,),
    "tavol_ulo": (EyeDistanceType.WIDE_SET,),
    "tavol_ulo_szem": (EyeDistanceType.WIDE_SET,),
    "close_set": (EyeDistanceType.CLOSE_SET,),
    "kozel_ulo": (EyeDistanceType.CLOSE_SET,),
    "kozel_ulo_szem": (EyeDistanceType.CLOSE_SET,),
    "normal": (EyeDistanceType.NORMAL,),
    "normal_szemkoz": (EyeDistanceType.NORMAL,),
    "normal_szemtavolsag": (EyeDistanceType.NORMAL,),
    "atlagos": (EyeDistanceType.NORMAL,),
    "atlagos_szemkoz": (EyeDistanceType.NORMAL,),
    "aranyos": (EyeDistanceType.NORMAL,),
    "aranyos_szemkoz": (EyeDistanceType.NORMAL,),
}


def create_lashmap_template_recommendations_for_analysis(
    connection: sqlite3.Connection,
    *,
    analysis_id: int,
    payload: LashmapTemplateRecommendationRequest,
) -> LashmapTemplateRecommendationResponse:
    styling_recommendation = create_styling_recommendations_for_analysis(
        connection,
        analysis_id=analysis_id,
        payload=StylingRecommendationRequest(
            workspace_id=payload.workspace_id,
            user_id=payload.user_id,
            eye_shape_type=payload.eye_shape_type,
        ),
    )

    if styling_recommendation.status == StylingRecommendationStatus.BLOCKED:
        return _empty_response(
            styling_recommendation,
            status=LashmapTemplateRecommendationStatus.BLOCKED,
            selected_styling=payload.selected_styling,
            reason=styling_recommendation.fallback_reason
            or "A sablonajánlás csak használható styling döntésbol indítható.",
        )

    desired_styling_types = _desired_styling_types(
        payload.selected_styling,
        [option.styling for option in styling_recommendation.recommendations],
        styling_recommendation.recommended_stylings,
    )
    if not desired_styling_types:
        return _empty_response(
            styling_recommendation,
            status=LashmapTemplateRecommendationStatus.FALLBACK,
            selected_styling=payload.selected_styling,
            reason=styling_recommendation.fallback_reason
            or "Nincs styling tipus, amelyhez sablon ajánlható.",
        )

    desired_eye_shape_types = _desired_eye_shape_types(
        styling_recommendation.guide_slug,
        styling_recommendation.effective_eye_shape,
    )
    desired_eye_distance_types = _desired_eye_distance_types(
        styling_recommendation.guide_slug,
        styling_recommendation.effective_eye_shape,
    )
    if EyeShapeType.ASYMMETRIC in desired_eye_shape_types:
        return _empty_response(
            styling_recommendation,
            status=LashmapTemplateRecommendationStatus.FALLBACK,
            selected_styling=payload.selected_styling,
            reason=(
                "Aszimmetrikus szemformahoz nincs automatikus sablon. "
                "Szerkessz vendégspecifikus lashmapet."
            ),
        )
    templates = list_lashmap_templates(connection)
    options = _rank_templates(
        templates,
        desired_styling_types=desired_styling_types,
        desired_eye_shape_types=desired_eye_shape_types,
        desired_eye_distance_types=desired_eye_distance_types,
        avoid_stylings=styling_recommendation.avoid_stylings,
        limit=payload.limit,
    )

    if not options:
        return _empty_response(
            styling_recommendation,
            status=LashmapTemplateRecommendationStatus.FALLBACK,
            selected_styling=payload.selected_styling,
            reason="Nincs zónákkal rendelkezo, biztonságosan ajánlható sablon ehhez az elemzeshez.",
        )

    status = (
        LashmapTemplateRecommendationStatus.CAUTION
        if styling_recommendation.requires_caution
        or styling_recommendation.status == StylingRecommendationStatus.CAUTION
        else LashmapTemplateRecommendationStatus.READY
    )
    selected_styling = payload.selected_styling or options[0].styling_type.value
    return LashmapTemplateRecommendationResponse(
        analysis_id=styling_recommendation.analysis_id,
        workspace_id=styling_recommendation.workspace_id,
        client_id=styling_recommendation.client_id,
        status=status,
        decision_basis=styling_recommendation.decision_basis,
        effective_eye_shape=styling_recommendation.effective_eye_shape,
        selected_styling=selected_styling,
        guide_id=styling_recommendation.guide_id,
        guide_slug=styling_recommendation.guide_slug,
        guide_name_hu=styling_recommendation.guide_name_hu,
        warnings=styling_recommendation.warnings,
        recommendations=options,
        source_pages=styling_recommendation.source_pages,
        linked_knowledge_items=styling_recommendation.linked_knowledge_items,
        requires_caution=styling_recommendation.requires_caution,
    )


def _empty_response(
    styling_recommendation,
    *,
    status: LashmapTemplateRecommendationStatus,
    selected_styling: str | None,
    reason: str,
) -> LashmapTemplateRecommendationResponse:
    return LashmapTemplateRecommendationResponse(
        analysis_id=styling_recommendation.analysis_id,
        workspace_id=styling_recommendation.workspace_id,
        client_id=styling_recommendation.client_id,
        status=status,
        decision_basis=styling_recommendation.decision_basis,
        effective_eye_shape=styling_recommendation.effective_eye_shape,
        selected_styling=selected_styling,
        guide_id=styling_recommendation.guide_id,
        guide_slug=styling_recommendation.guide_slug,
        guide_name_hu=styling_recommendation.guide_name_hu,
        warnings=styling_recommendation.warnings,
        recommendations=[],
        source_pages=styling_recommendation.source_pages,
        linked_knowledge_items=styling_recommendation.linked_knowledge_items,
        requires_caution=True,
        fallback_reason=reason,
    )


def _desired_styling_types(
    selected_styling: str | None,
    option_stylings: list[str],
    recommended_stylings: list[str],
) -> list[StylingType]:
    raw_values = (
        [selected_styling]
        if selected_styling and selected_styling.strip()
        else [*option_stylings, *recommended_stylings]
    )
    desired: list[StylingType] = []
    seen: set[StylingType] = set()
    for value in raw_values:
        if value is None:
            continue
        styling_type = STYLING_TYPE_ALIASES.get(_normalize_text(value))
        if styling_type is not None and styling_type not in seen:
            seen.add(styling_type)
            desired.append(styling_type)
    return desired


def _desired_eye_shape_types(
    guide_slug: str | None,
    effective_eye_shape: str | None,
) -> set[EyeShapeType]:
    desired: set[EyeShapeType] = set()
    for source in (guide_slug, effective_eye_shape):
        if not source:
            continue
        for component in re.split(r"\+|,|/", source):
            normalized = _normalize_text(component)
            desired.update(EYE_SHAPE_SLUG_TO_TEMPLATE_TYPES.get(normalized, ()))
    return desired


def _desired_eye_distance_types(
    guide_slug: str | None,
    effective_eye_shape: str | None,
) -> set[EyeDistanceType]:
    desired: set[EyeDistanceType] = set()
    for source in (guide_slug, effective_eye_shape):
        if not source:
            continue
        for component in re.split(r"\+|,|/", source):
            normalized = _normalize_text(component)
            desired.update(EYE_DISTANCE_SLUG_TO_TEMPLATE_TYPES.get(normalized, ()))
    return desired


def _rank_templates(
    templates: list[LashmapTemplate],
    *,
    desired_styling_types: list[StylingType],
    desired_eye_shape_types: set[EyeShapeType],
    desired_eye_distance_types: set[EyeDistanceType],
    avoid_stylings: list[str],
    limit: int,
) -> list[LashmapTemplateRecommendationOption]:
    avoid_types: set[StylingType] = set()
    for styling in avoid_stylings:
        styling_type = STYLING_TYPE_ALIASES.get(_normalize_text(styling))
        if styling_type is not None:
            avoid_types.add(styling_type)
    scored: list[tuple[int, LashmapTemplate, list[str]]] = []
    for template in templates:
        if not template.zones:
            continue
        if template.styling_type in avoid_types:
            continue

        score = 0
        warnings: list[str] = []
        if template.styling_type in desired_styling_types:
            score += 80
            score += max(0, 20 - desired_styling_types.index(template.styling_type) * 5)
        if template.eye_shape_type in desired_eye_shape_types:
            score += 55
        elif not desired_eye_shape_types:
            score += 10
        if template.eye_distance_type in desired_eye_distance_types:
            score += 35
        elif not desired_eye_distance_types:
            score += 5

        if template.metadata.get("manual_review_required") is True:
            warnings.append(
                "Beépített szimmetrikus kiinduló sablon: vendéghez kell finomítani."
            )
        if template.caution_tags:
            warnings.append("Óvatosan használandó sablon: szakmai ellenőrzés javasolt.")
            score = max(0, score - min(10, len(template.caution_tags) * 2))
        if template.avoid_tags:
            warnings.append("Van kerülendő helyzet ehhez a sablonhoz; ellenőrizd mentés előtt.")
            score = max(0, score - 15)

        if score > 0:
            scored.append((score, template, warnings))

    scored.sort(
        key=lambda item: (
            -item[0],
            desired_styling_types.index(item[1].styling_type)
            if item[1].styling_type in desired_styling_types
            else 999,
            item[1].name.casefold(),
            item[1].eye_distance_type.value,
            item[1].id,
        )
    )
    return [
        _option_from_template(rank=index + 1, score=score, template=template, warnings=warnings)
        for index, (score, template, warnings) in enumerate(scored[:limit])
    ]


def _option_from_template(
    *,
    rank: int,
    score: int,
    template: LashmapTemplate,
    warnings: list[str],
) -> LashmapTemplateRecommendationOption:
    rationale = (
        f"A sablon styling típusa ({template.styling_type.value}) és szemforma "
        f"címkéje ({template.eye_shape_type.value}), valamint szemtávolság "
        f"címkéje ({template.eye_distance_type.value}) illeszkedik az elemzésből "
        "és guide-ból kapott döntési alaphoz."
    )
    guest_explanation = (
        "Ez a lashmap sablon jó kiindulópont lehet, de a végső hosszakat és íveket "
        "a szakember a vendég saját pilláihoz igazítsa."
    )
    return LashmapTemplateRecommendationOption(
        rank=rank,
        score=score,
        template_id=template.id,
        template_name=template.name,
        styling_type=template.styling_type,
        eye_shape_type=template.eye_shape_type,
        eye_distance_type=template.eye_distance_type,
        rationale=rationale,
        guest_explanation=guest_explanation,
        warnings=warnings,
        zones=template.zones,
        is_asymmetric=False,
        left_zones=None,
        recommendation_tags=template.recommendation_tags,
        caution_tags=template.caution_tags,
        avoid_tags=template.avoid_tags,
    )


def _normalize_text(value: str) -> str:
    ascii_text = (
        unicodedata.normalize("NFKD", value)
        .encode("ascii", "ignore")
        .decode("ascii")
        .casefold()
    )
    normalized = re.sub(r"[^a-z0-9]+", "_", ascii_text).strip("_")
    return re.sub(r"_+", "_", normalized)
