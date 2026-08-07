import json
import re
import sqlite3
import unicodedata
from dataclasses import dataclass

from app.eye_shape_guides import get_eye_shape_guide, list_eye_shape_guides
from app.knowledge import create_extracted_knowledge_item
from app.models import (
    EyeShapeGuide,
    EyeShapeGuideLinkedKnowledgeItem,
    EyeShapeGuideSourcePage,
    EyeShapeGuideStatus,
    KnowledgeItemStatus,
    KnowledgeItemType,
)


GENERATOR_NAME = "styling_detail_candidates"
GENERATOR_VERSION = 1

STYLING_ALIASES: dict[str, tuple[str, ...]] = {
    "squirrel": ("squirrel", "mokus", "mokusos"),
    "mokus": ("mokus", "mokusos", "squirrel"),
    "doll": ("doll", "baba", "babaias"),
    "cat_eye": ("cat_eye", "cat", "cica", "cicas"),
    "fox": ("fox", "roka", "fox_eye"),
    "wet": ("wet", "wet_look", "kim", "kim_k", "tincses"),
    "lami": ("lami", "laminalt", "lifting"),
    "anime": ("anime", "tuskes"),
    "eyeliner": ("eyeliner", "tusvonal", "tusos"),
    "sugaras_spiky": ("sugaras", "spiky", "tuskes"),
    "natur": ("natur", "natural", "természetes"),
}

STOP_TERMS = {
    "a",
    "az",
    "es",
    "vagy",
    "styling",
    "style",
    "hatás",
    "hatásu",
    "elosztas",
    "szem",
    "szemforma",
}

EVIDENCE_TYPES = {
    KnowledgeItemType.STYLING_RULE,
    KnowledgeItemType.CURL_RECOMMENDATION,
    KnowledgeItemType.LASHMAP_PATTERN,
}


@dataclass(frozen=True)
class StylingDetailCandidate:
    guide_id: int
    guide_slug: str
    guide_name_hu: str
    styling: str
    title: str
    item_id: int | None
    source_document_id: int
    source_page: int
    evidence_item_ids: tuple[int, ...]
    suggested_curls: tuple[str, ...]
    created: bool
    refreshed: bool = False
    skipped_reason: str | None = None


@dataclass(frozen=True)
class StylingDetailGenerationResult:
    dry_run: bool
    scanned_guide_count: int
    candidate_count: int
    created_count: int
    refreshed_count: int
    skipped_count: int
    candidates: tuple[StylingDetailCandidate, ...]


def generate_styling_detail_knowledge_candidates(
    connection: sqlite3.Connection,
    *,
    guide_slugs: tuple[str, ...] = (),
    dry_run: bool = False,
    refresh_existing: bool = False,
    limit: int | None = None,
) -> StylingDetailGenerationResult:
    requested_slugs = {_normalize_text(slug) for slug in guide_slugs}
    summaries = list_eye_shape_guides(connection, status=EyeShapeGuideStatus.APPROVED)
    guides = [
        get_eye_shape_guide(connection, summary.id)
        for summary in summaries
        if not requested_slugs or _normalize_text(summary.slug) in requested_slugs
    ]

    candidates: list[StylingDetailCandidate] = []
    created_count = 0
    skipped_count = 0
    for guide in guides:
        for styling in guide.recommended_stylings:
            if limit is not None and len(candidates) >= limit:
                return _generation_result(dry_run, len(guides), candidates)

            candidate = _generate_candidate(
                connection,
                guide=guide,
                styling=styling,
                dry_run=dry_run,
                refresh_existing=refresh_existing,
            )
            candidates.append(candidate)
            if candidate.created:
                created_count += 1
            elif candidate.refreshed:
                pass
            else:
                skipped_count += 1

    return StylingDetailGenerationResult(
        dry_run=dry_run,
        scanned_guide_count=len(guides),
        candidate_count=len(candidates),
        created_count=created_count,
        refreshed_count=sum(candidate.refreshed for candidate in candidates),
        skipped_count=skipped_count,
        candidates=tuple(candidates),
    )


def _generate_candidate(
    connection: sqlite3.Connection,
    *,
    guide: EyeShapeGuide,
    styling: str,
    dry_run: bool,
    refresh_existing: bool,
) -> StylingDetailCandidate:
    title = _candidate_title(guide, styling)
    source_page = _source_page_for_guide(guide, styling)
    if source_page is None:
        return _candidate_result(
            guide=guide,
            styling=styling,
            title=title,
            item_id=None,
            source_document_id=0,
            source_page=0,
            evidence_items=[],
            suggested_curls=[],
            created=False,
            skipped_reason="missing_source_page",
        )

    existing_item_id = _existing_candidate_item_id(connection, title)
    evidence_items = _matching_linked_items(guide, styling)
    suggested_curls = _suggested_curls_from_evidence(guide, styling, evidence_items)
    if existing_item_id is not None:
        refreshed = False
        if refresh_existing and not dry_run:
            refreshed = _refresh_existing_candidate(
                connection,
                item_id=existing_item_id,
                guide=guide,
                styling=styling,
                evidence_items=evidence_items,
                suggested_curls=suggested_curls,
            )
        return _candidate_result(
            guide=guide,
            styling=styling,
            title=title,
            item_id=existing_item_id,
            source_document_id=source_page.source_document_id,
            source_page=source_page.source_page,
            evidence_items=evidence_items,
            suggested_curls=suggested_curls,
            created=False,
            refreshed=refreshed,
            skipped_reason="refreshed_existing" if refreshed else "already_exists",
        )

    if dry_run:
        return _candidate_result(
            guide=guide,
            styling=styling,
            title=title,
            item_id=None,
            source_document_id=source_page.source_document_id,
            source_page=source_page.source_page,
            evidence_items=evidence_items,
            suggested_curls=suggested_curls,
            created=True,
        )

    item = create_extracted_knowledge_item(
        connection,
        source_document_id=source_page.source_document_id,
        source_page=source_page.source_page,
        item_type=KnowledgeItemType.STYLING_RULE,
        title=title,
        body=_candidate_body(guide, styling, evidence_items, suggested_curls),
        status=KnowledgeItemStatus.PENDING_REVIEW,
        source_quote=_candidate_source_quote(styling, evidence_items),
        review_notes=(
            "Generalt styling-specifikus jelolt. Csak forrásoldal es szakmai "
            "tartalom ellenőrzése utan hagyd jova, majd linkeld az EyeShapeGuide-hoz."
        ),
        metadata=_candidate_metadata(guide, styling, evidence_items, suggested_curls),
    )
    return _candidate_result(
        guide=guide,
        styling=styling,
        title=title,
        item_id=item.id,
        source_document_id=source_page.source_document_id,
        source_page=source_page.source_page,
        evidence_items=evidence_items,
        suggested_curls=suggested_curls,
        created=True,
    )


def _generation_result(
    dry_run: bool,
    scanned_guide_count: int,
    candidates: list[StylingDetailCandidate],
) -> StylingDetailGenerationResult:
    return StylingDetailGenerationResult(
        dry_run=dry_run,
        scanned_guide_count=scanned_guide_count,
        candidate_count=len(candidates),
        created_count=sum(candidate.created for candidate in candidates),
        refreshed_count=sum(candidate.refreshed for candidate in candidates),
        skipped_count=sum(
            not candidate.created and not candidate.refreshed for candidate in candidates
        ),
        candidates=tuple(candidates),
    )


def _candidate_result(
    *,
    guide: EyeShapeGuide,
    styling: str,
    title: str,
    item_id: int | None,
    source_document_id: int,
    source_page: int,
    evidence_items: list[EyeShapeGuideLinkedKnowledgeItem],
    suggested_curls: list[str],
    created: bool,
    refreshed: bool = False,
    skipped_reason: str | None = None,
) -> StylingDetailCandidate:
    return StylingDetailCandidate(
        guide_id=guide.id,
        guide_slug=guide.slug,
        guide_name_hu=guide.name_hu,
        styling=styling,
        title=title,
        item_id=item_id,
        source_document_id=source_document_id,
        source_page=source_page,
        evidence_item_ids=tuple(item.id for item in evidence_items),
        suggested_curls=tuple(suggested_curls),
        created=created,
        refreshed=refreshed,
        skipped_reason=skipped_reason,
    )


def _candidate_title(guide: EyeShapeGuide, styling: str) -> str:
    return _truncate_text(
        f"Styling detail jelolt: {guide.name_hu} / {styling}",
        180,
    )


def _candidate_body(
    guide: EyeShapeGuide,
    styling: str,
    evidence_items: list[EyeShapeGuideLinkedKnowledgeItem],
    suggested_curls: list[str],
) -> str:
    evidence_lines = _evidence_lines(styling, evidence_items)
    if not evidence_lines:
        evidence_lines = [
            "Nincs meg külön stylingnevre illeszkedo linked approved tudáselem; "
            "ezt a jeloltet szakmailag ki kell tolteni vagy el kell utasitani."
        ]

    curl_text = (
        ", ".join(suggested_curls)
        if suggested_curls
        else "nincs külön styling-specifikus iv; a guide-szintu íveket ellenőrizd"
    )
    safe_guide_curls = _safe_guide_curls(guide)
    guide_curl_text = ", ".join(safe_guide_curls) if safe_guide_curls else "nincs adat"
    guide_parts = [
        f"Szemforma guide: {guide.name_hu}.",
        f"Styling: {styling}.",
        "Statusz: generalt ellenőrzési jelolt, nem approved szakmai szabaly.",
        "Styling-specifikus bizonyíték jelolt:",
        *[f"- {line}" for line in evidence_lines[:4]],
        f"Styling-specifikus ív jelolt: {curl_text}.",
        f"Guide-szintu engedett ívek review-hoz: {guide_curl_text}.",
    ]
    if guide.styling_goal:
        guide_parts.append(f"Guide-szintu cel: {guide.styling_goal}")
    if guide.mapping_direction:
        guide_parts.append(f"Guide-szintu mapping irány: {guide.mapping_direction}")
    if guide.length_logic:
        guide_parts.append(f"Guide-szintu hosszlogika: {guide.length_logic}")
    guide_parts.append(
        "Review teendo: ellenőrizd a forrásoldalt, pontosítsd a source_quote mezot, "
        "es csak valódi styling-specifikus tartalomkent hagyd jova."
    )
    return _truncate_text("\n".join(guide_parts), 1200)


def _candidate_metadata(
    guide: EyeShapeGuide,
    styling: str,
    evidence_items: list[EyeShapeGuideLinkedKnowledgeItem],
    suggested_curls: list[str],
) -> dict[str, object]:
    return {
        "generated_by": GENERATOR_NAME,
        "generator_version": GENERATOR_VERSION,
        "guide_id": guide.id,
        "guide_slug": guide.slug,
        "guide_name_hu": guide.name_hu,
        "styling": styling,
        "styling_key": _styling_key(styling),
        "evidence_item_ids": [item.id for item in evidence_items],
        "suggested_curls": suggested_curls,
        "guide_safe_curls": _safe_guide_curls(guide),
        "needs_human_review": True,
    }


def _refresh_existing_candidate(
    connection: sqlite3.Connection,
    *,
    item_id: int,
    guide: EyeShapeGuide,
    styling: str,
    evidence_items: list[EyeShapeGuideLinkedKnowledgeItem],
    suggested_curls: list[str],
) -> bool:
    row = connection.execute(
        """
        SELECT status
        FROM extracted_knowledge_items
        WHERE id = ?
        """,
        (item_id,),
    ).fetchone()
    if row is None or str(row["status"]) != KnowledgeItemStatus.PENDING_REVIEW.value:
        return False

    connection.execute(
        """
        UPDATE extracted_knowledge_items
        SET
            body = ?,
            source_quote = ?,
            review_notes = ?,
            metadata_json = ?,
            updated_at = datetime('now')
        WHERE id = ?
        """,
        (
            _candidate_body(guide, styling, evidence_items, suggested_curls),
            _candidate_source_quote(styling, evidence_items),
            (
                "Generalt styling-specifikus jelolt. Csak forrásoldal es szakmai "
                "tartalom ellenőrzése utan hagyd jova, majd linkeld az EyeShapeGuide-hoz."
            ),
            json.dumps(
                _candidate_metadata(guide, styling, evidence_items, suggested_curls),
                ensure_ascii=False,
                sort_keys=True,
            ),
            item_id,
        ),
    )
    connection.commit()
    return True


def _evidence_lines(
    styling: str,
    evidence_items: list[EyeShapeGuideLinkedKnowledgeItem],
) -> list[str]:
    terms = _styling_terms(styling)
    lines: list[str] = []
    for item in evidence_items:
        for value in (item.body, item.source_quote, item.title):
            statement = _matching_statement(value, terms)
            if statement is not None:
                _append_unique(lines, statement)
                break
    return lines


def _candidate_source_quote(
    styling: str,
    evidence_items: list[EyeShapeGuideLinkedKnowledgeItem],
) -> str | None:
    terms = _styling_terms(styling)
    for item in evidence_items:
        quote = _matching_statement(item.source_quote, terms)
        if quote is not None:
            return _truncate_text(quote, 500)
    return None


def _source_page_for_guide(
    guide: EyeShapeGuide,
    styling: str,
) -> EyeShapeGuideSourcePage | None:
    evidence_items = _matching_linked_items(guide, styling)
    for item in evidence_items:
        for source_page in guide.source_pages:
            if (
                source_page.source_document_name == item.source_document_name
                and source_page.source_page == item.source_page
            ):
                return source_page
    if guide.source_pages:
        return guide.source_pages[0]
    return None


def _existing_candidate_item_id(
    connection: sqlite3.Connection,
    title: str,
) -> int | None:
    row = connection.execute(
        """
        SELECT id
        FROM extracted_knowledge_items
        WHERE title = ?
        ORDER BY id
        LIMIT 1
        """,
        (title,),
    ).fetchone()
    return int(row["id"]) if row is not None else None


def _matching_linked_items(
    guide: EyeShapeGuide,
    styling: str,
) -> list[EyeShapeGuideLinkedKnowledgeItem]:
    terms = _styling_terms(styling)
    return [
        item
        for item in guide.linked_knowledge_items
        if item.item_type in EVIDENCE_TYPES
        and _text_key_contains_any(_knowledge_item_text_key(item), terms)
    ]


def _suggested_curls_from_evidence(
    guide: EyeShapeGuide,
    styling: str,
    evidence_items: list[EyeShapeGuideLinkedKnowledgeItem],
) -> list[str]:
    safe_curls = _safe_guide_curls(guide)
    if not safe_curls or not evidence_items:
        return []

    selected: list[str] = []
    terms = _styling_terms(styling)
    for item in evidence_items:
        texts = [
            statement
            for value in (item.body, item.source_quote, item.title)
            for statement in _statements(value or "")
            if _text_key_contains_any(_normalize_text(statement), terms)
        ]
        if not texts:
            texts = [item.body, item.source_quote or "", item.title]
        for text in texts:
            text_tokens = set(_normalize_text(text).split("_"))
            for curl in safe_curls:
                if _normalize_text(curl) in text_tokens:
                    _append_unique(selected, curl)
    return selected


def _safe_guide_curls(guide: EyeShapeGuide) -> list[str]:
    avoid_keys = {_normalize_text(curl) for curl in guide.avoid_curls}
    safe_curls: list[str] = []
    for curl in guide.recommended_curls:
        text = str(curl).strip()
        if text and _normalize_text(text) not in avoid_keys:
            _append_unique(safe_curls, text)
    return safe_curls


def _styling_terms(styling: str) -> tuple[str, ...]:
    key = _styling_key(styling)
    terms = [key, _normalize_text(styling)]
    terms.extend(STYLING_ALIASES.get(key, ()))
    terms.extend(_normalize_text(styling).split("_"))
    unique_terms: list[str] = []
    for term in terms:
        normalized = _normalize_text(term)
        if (
            normalized
            and normalized not in STOP_TERMS
            and len(normalized) > 2
            and normalized not in unique_terms
        ):
            unique_terms.append(normalized)
    return tuple(unique_terms)


def _styling_key(styling: str) -> str:
    key = _normalize_text(styling)
    return {
        "cat": "cat_eye",
        "cat_eye_cica": "cat_eye",
        "cica": "cat_eye",
        "doll_baba": "doll",
        "baba": "doll",
        "squirrel_mokus": "squirrel",
        "mokus": "mokus",
        "sugaras_spiky": "sugaras_spiky",
    }.get(key, key)


def _knowledge_item_text_key(item: EyeShapeGuideLinkedKnowledgeItem) -> str:
    return _normalize_text(
        " ".join(
            value
            for value in (item.title, item.body, item.source_quote or "")
            if value
        )
    )


def _text_key_contains_any(text_key: str, terms: tuple[str, ...]) -> bool:
    return any(
        re.search(rf"(^|_){re.escape(term)}($|_)", text_key) is not None
        for term in terms
    )


def _matching_statement(text: str | None, terms: tuple[str, ...]) -> str | None:
    if not text:
        return None
    for statement in _statements(text):
        if _text_key_contains_any(_normalize_text(statement), terms):
            return statement
    return None


def _statements(text: str) -> list[str]:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    parts = re.split(r"(?<=[.!?])\s+|[\n;•]+", normalized)
    return [part.strip() for part in parts if part.strip()]


def _normalize_text(value: str) -> str:
    ascii_text = (
        unicodedata.normalize("NFKD", value)
        .encode("ascii", "ignore")
        .decode("ascii")
        .casefold()
    )
    normalized = re.sub(r"[^a-z0-9+]+", "_", ascii_text).strip("_")
    return re.sub(r"_+", "_", normalized)


def _append_unique(values: list[str], value: str | None) -> None:
    if value is not None and value not in values:
        values.append(value)


def _truncate_text(value: str, max_length: int) -> str:
    if len(value) <= max_length:
        return value
    return value[: max_length - 3].rstrip() + "..."
