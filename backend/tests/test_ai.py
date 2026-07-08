import json
from pathlib import Path
from typing import Any
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from app import ai
from app.ai import (
    AIClient,
    AIConfigurationError,
    AIRequestError,
    AISmokeTestResult,
    AITimeoutError,
    create_ai_client,
)
from app.ai_eye import (
    EyePhotoUpload,
    analyze_eye_photos,
    delete_eye_photo_analysis,
    get_eye_photo_analysis_detail,
    get_eye_photo_analysis_styling_readiness,
    get_eye_photo_validation_report,
    refresh_eye_photo_analysis_labels,
    update_eye_photo_analysis_review,
)
from app.ai_pdf import analyze_pdf_page
from app.ai_usage import create_ai_usage_event, current_billing_month
from app.config import get_settings
from app.database import connect, initialize_database
from app.eye_shape_guides import (
    add_eye_shape_guide_knowledge_link,
    list_eye_shape_guides,
    update_eye_shape_guide,
)
from app.knowledge import create_extracted_knowledge_item, list_approved_knowledge_items
from app.main import create_app
from app.models import (
    AIEyePhotoAnalysisOutput,
    AIEyePhotoAnalysisRequest,
    EyePhotoAnalysisReviewRequest,
    EyePhotoAnalysisReviewResponse,
    EyePhotoAnalysisStylingReadiness,
    AIEyePhotoAnalysisResponse,
    EyePhotoAnalysisDetailResponse,
    AIPDFPageAnalysisOutput,
    AIPDFPageAnalysisRequest,
    AIPDFPageAnalysisResponse,
    AIPDFPageFinding,
    AIUsageContext,
    AIUsageCreate,
    AIUsageFeature,
    AIUsageStatus,
    AnalysisStatus,
    EyeShapeGuideStatus,
    EyeShapeGuideUpdate,
    EyePhotoReviewStatus,
    EyePhotoFeatureSet,
    EyePhotoOuterCornerValidationOutput,
    KnowledgeItemStatus,
    KnowledgeItemType,
    LashmapDraftRequest,
    LashmapDraftStatus,
    LashmapTemplateRecommendationRequest,
    LashmapTemplateRecommendationStatus,
    StylingRecommendationRequest,
    StylingRecommendationStatus,
    StylingType,
)
from app.lashmap_drafts import create_lashmap_draft_for_analysis
from app.routes import ai as ai_routes
from app.styling_detail_candidates import generate_styling_detail_knowledge_candidates
from app.styling_recommendations import create_styling_recommendations_for_analysis
from app.template_recommendations import (
    create_lashmap_template_recommendations_for_analysis,
)


class FakeResponses:
    def __init__(
        self,
        parsed_response: Any | list[Any] | None = None,
        usage=None,
    ) -> None:
        if isinstance(parsed_response, list):
            self.parsed_responses = parsed_response
        elif parsed_response is None:
            self.parsed_responses = []
        else:
            self.parsed_responses = [parsed_response]
        self.usage = usage
        self.last_request = None
        self.requests = []

    def parse(self, **kwargs):
        self.last_request = kwargs
        self.requests.append(kwargs)
        if self.parsed_responses:
            parsed_response = self.parsed_responses.pop(0)
        else:
            parsed_response = self._default_response_for(kwargs["text_format"])
        return SimpleNamespace(output_parsed=parsed_response, usage=self.usage)

    def _default_response_for(self, response_model):
        if response_model is AISmokeTestResult:
            return AISmokeTestResult(
                answer="Az AI integracio mukodik.",
                checklist=["strukturalt valasz", "backend-only kulcs"],
                confidence=0.92,
            )
        if response_model is EyePhotoOuterCornerValidationOutput:
            return EyePhotoOuterCornerValidationOutput(
                validated_outer_corner_direction="egyezik az alap elemzessel",
                confidence=0.4,
                should_override_current=False,
                rationale="A fake validator alapertelmezett valasza.",
            )
        raise AssertionError(f"No fake response configured for {response_model!r}")


class FakeOpenAIClient:
    def __init__(self, responses: FakeResponses | None = None) -> None:
        self.responses = responses or FakeResponses()


def _insert_analysis_row(
    connection,
    *,
    workspace_id: int,
    client_id: int,
    ai_suggested_eye_shape: str,
    review_status: str,
    confidence: float,
    human_corrected_eye_shape: str | None = None,
    warnings_json: str = "[]",
    needs_new_photo: int = 0,
    eye_features_json: str | None = None,
) -> int:
    stored_eye_features_json = eye_features_json or json.dumps(
        {"features": {"ai_suggested_eye_shape": ai_suggested_eye_shape}},
        ensure_ascii=False,
    )
    connection.execute(
        """
        INSERT INTO analyses (
            workspace_id,
            client_id,
            status,
            confidence,
            ai_suggested_eye_shape,
            human_corrected_eye_shape,
            review_status,
            eye_features_json,
            warnings_json,
            needs_new_photo,
            retake_reasons_json
        )
        VALUES (?, ?, 'completed', ?, ?, ?, ?, ?, ?, ?, '[]')
        """,
        (
            workspace_id,
            client_id,
            confidence,
            ai_suggested_eye_shape,
            human_corrected_eye_shape,
            review_status,
            stored_eye_features_json,
            warnings_json,
            needs_new_photo,
        ),
    )
    connection.commit()
    return int(connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"])


def _approve_guide_for_styling_recommendation(
    connection,
    slug: str,
    *,
    recommended_stylings: list[str] | None = None,
    avoid_stylings: list[str] | None = None,
    recommended_curls: list[str] | None = None,
    avoid_curls: list[str] | None = None,
    warnings: list[str] | None = None,
    linked_knowledge_items=None,
):
    guide_summary = next(
        guide for guide in list_eye_shape_guides(connection) if guide.slug == slug
    )
    update_eye_shape_guide(
        connection,
        guide_summary.id,
        EyeShapeGuideUpdate(
            styling_goal="A tekintet aranyos, kontrollalt harmonizalasa.",
            recommended_stylings=(
                ["Squirrel", "Doll"]
                if recommended_stylings is None
                else recommended_stylings
            ),
            avoid_stylings=["Cat Eye"] if avoid_stylings is None else avoid_stylings,
            recommended_curls=(
                ["C", "CC"] if recommended_curls is None else recommended_curls
            ),
            avoid_curls=["D"] if avoid_curls is None else avoid_curls,
            length_logic="A leghosszabb pont ne fusson ki tul erosen a kulso sarokra.",
            mapping_direction="A kozepso zona kapjon stabil hangsulyt.",
            preferred_effect="nyitottabb, de nem tulsagosan szelesito hatas",
            warnings=(
                ["Keruld a tul eros kulso huzast."] if warnings is None else warnings
            ),
            status=EyeShapeGuideStatus.APPROVED,
        ),
    )
    approved_items = linked_knowledge_items or [list_approved_knowledge_items(connection)[0]]
    linked_guide = None
    for approved_item in approved_items:
        linked_guide = add_eye_shape_guide_knowledge_link(
            connection,
            guide_summary.id,
            approved_item.id,
        )
    assert linked_guide is not None
    return linked_guide


def _create_approved_styling_knowledge_item(
    connection,
    *,
    title: str,
    body: str,
    source_quote: str | None = None,
    item_type: KnowledgeItemType = KnowledgeItemType.STYLING_RULE,
):
    document_id = int(
        connection.execute("SELECT id FROM source_documents ORDER BY id LIMIT 1").fetchone()[
            "id"
        ]
    )
    return create_extracted_knowledge_item(
        connection,
        source_document_id=document_id,
        source_page=1,
        item_type=item_type,
        title=title,
        body=body,
        status=KnowledgeItemStatus.APPROVED,
        source_quote=source_quote or body,
    )


def test_ai_client_parses_structured_response() -> None:
    fake_client = FakeOpenAIClient()
    client = AIClient(
        model="gpt-test",
        timeout_seconds=3,
        openai_client=fake_client,
    )

    result = client.parse_structured_response(
        response_model=AISmokeTestResult,
        system_prompt="System prompt",
        user_prompt="User prompt",
    )

    assert result.answer == "Az AI integracio mukodik."
    assert result.confidence == 0.92
    assert fake_client.responses.last_request == {
        "model": "gpt-test",
        "input": [
            {"role": "system", "content": "System prompt"},
            {"role": "user", "content": "User prompt"},
        ],
        "text_format": AISmokeTestResult,
    }


def test_ai_client_accepts_multimodal_user_content() -> None:
    fake_client = FakeOpenAIClient()
    client = AIClient(
        model="gpt-test",
        timeout_seconds=3,
        openai_client=fake_client,
    )
    user_content = [
        {"type": "input_text", "text": "PDF oldal szovege"},
        {
            "type": "input_image",
            "image_url": "data:image/png;base64,ZmFrZQ==",
            "detail": "high",
        },
    ]

    result = client.parse_structured_response(
        response_model=AISmokeTestResult,
        system_prompt="System prompt",
        user_prompt=user_content,
    )

    assert result.answer == "Az AI integracio mukodik."
    assert fake_client.responses.last_request["input"][1]["content"] == user_content


def test_ai_client_logs_usage_event_when_context_is_provided(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
    finally:
        connection.close()

    usage = SimpleNamespace(
        input_tokens=2_000,
        input_tokens_details=SimpleNamespace(cached_tokens=1_000),
        output_tokens=500,
        total_tokens=2_500,
    )
    fake_client = FakeOpenAIClient(FakeResponses(usage=usage))
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = AIClient(model="gpt-5.4-mini", openai_client=fake_client)
        client.parse_structured_response(
            response_model=AISmokeTestResult,
            system_prompt="System prompt",
            user_prompt="User prompt",
            usage_context=AIUsageContext(
                workspace_id=workspace_id,
                feature=AIUsageFeature.STYLING_RECOMMENDATION,
                metadata={"test": "usage"},
            ),
        )
    finally:
        get_settings.cache_clear()

    connection = connect(database_url)
    try:
        event = connection.execute("SELECT * FROM ai_usage_events").fetchone()
    finally:
        connection.close()

    assert event["workspace_id"] == workspace_id
    assert event["feature"] == "styling_recommendation"
    assert event["status"] == "succeeded"
    assert event["model"] == "gpt-5.4-mini"
    assert event["input_tokens"] == 2_000
    assert event["cached_input_tokens"] == 1_000
    assert event["output_tokens"] == 500
    assert event["total_tokens"] == 2_500
    assert event["credits_charged"] == 1
    assert event["estimated_cost_usd"] == 0.003075
    assert event["metadata_json"] == '{"test": "usage"}'


def test_pdf_page_analysis_creates_review_items_and_logs_usage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    analysis_output = AIPDFPageAnalysisOutput(
        summary="Az oldal Cat Eye stylinghez ad szakmai szabalyokat.",
        has_lashmap_diagram=True,
        diagram_notes="A renderelt kepen zonas lashmap abra latszik.",
        findings=[
            AIPDFPageFinding(
                item_type=KnowledgeItemType.STYLING_RULE,
                title="Cat Eye kerek szemnel ovatosan hasznalando",
                body=(
                    "Kerek szemnel a Cat Eye kulso hangsulya csak akkor jo, "
                    "ha nem huzza le optikailag a tekintetet."
                ),
                source_quote="Cat Eye es kerek szem",
                confidence=0.84,
            )
        ],
        warnings=["Az oldalt szakembernek kell jovahagynia."],
    )
    usage = SimpleNamespace(
        input_tokens=4_000,
        input_tokens_details=SimpleNamespace(cached_tokens=500),
        output_tokens=800,
        total_tokens=4_800,
    )
    fake_client = FakeOpenAIClient(
        FakeResponses(parsed_response=analysis_output, usage=usage)
    )

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        rendered_page_id = int(
            connection.execute("SELECT id FROM rendered_pages LIMIT 1").fetchone()["id"]
        )
        result = analyze_pdf_page(
            connection,
            rendered_page_id,
            AIPDFPageAnalysisRequest(workspace_id=workspace_id, user_id=1),
            client_factory=lambda: AIClient(
                model="gpt-5.4-mini",
                openai_client=fake_client,
            ),
            project_roots=(tmp_path,),
        )
        usage_event = connection.execute("SELECT * FROM ai_usage_events").fetchone()
    finally:
        connection.close()
        get_settings.cache_clear()

    assert result.rendered_page_id == rendered_page_id
    assert result.source_page == 1
    assert result.has_lashmap_diagram is True
    assert result.image_detail == "high"
    assert len(result.extracted_items) == 1
    assert result.extracted_items[0].status == KnowledgeItemStatus.PENDING_REVIEW
    assert result.extracted_items[0].item_type == KnowledgeItemType.STYLING_RULE
    assert result.extracted_items[0].source_page == 1
    assert result.extracted_items[0].rendered_page_id == rendered_page_id
    assert result.extracted_items[0].metadata["ai_generated"] is True
    assert result.extracted_items[0].metadata["confidence"] == 0.84

    user_content = fake_client.responses.last_request["input"][1]["content"]
    assert user_content[0]["type"] == "input_text"
    assert "Forras oldalszam: 1" in user_content[0]["text"]
    assert user_content[1]["type"] == "input_image"
    assert user_content[1]["detail"] == "high"
    assert user_content[1]["image_url"].startswith("data:image/png;base64,")

    assert usage_event["workspace_id"] == workspace_id
    assert usage_event["user_id"] == 1
    assert usage_event["feature"] == "pdf_page_analysis"
    assert usage_event["status"] == "succeeded"
    assert usage_event["model"] == "gpt-5.4-mini"
    assert usage_event["input_tokens"] == 4_000
    assert usage_event["cached_input_tokens"] == 500
    assert usage_event["output_tokens"] == 800
    assert usage_event["credits_charged"] == 2


def test_eye_photo_analysis_stores_photos_analysis_and_logs_usage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    analysis_output = AIEyePhotoAnalysisOutput(
        photo_quality="A szemkozeli foto enyhen eletlen, de a fo iranyok latszanak.",
        is_photo_suitable=False,
        needs_new_photo=True,
        retake_reasons=["Keszits elesebb szemkozeli fotot nyitott szemmel."],
        confidence=0.46,
        features=EyePhotoFeatureSet(
            ai_suggested_eye_shape="kerekebb mandula",
            eye_spacing="atlagos tavolsag",
            outer_corner_direction="enyhen lefele ivelo",
            eyelid_state="reszben rejtett szemhej",
            orbital_depth="oldalnezeti foto alapjan enyhen melyebben ulo",
            profile_depth_notes="A szemoldokcsont enyhen elorebb van, de nem extrem melyen ulo.",
            brow_position="kozepes magassagu szemoldok",
            natural_lash_density="kozepes suruseg",
            natural_lash_direction="vegyes pillairany",
            natural_lash_load_capacity="kozepes becsult teherbiras",
            asymmetry_notes="Bal es jobb oldal kozott enyhe kulso szemzug kulonbseg latszik.",
            visible_constraints=["A szemkozeli foto eletlensege csokkenti a bizonyossagot."],
        ),
        warnings=["Alacsony bizonyossag miatt szakmai ellenorzes szukseges."],
    )
    usage = SimpleNamespace(
        input_tokens=3_200,
        input_tokens_details=SimpleNamespace(cached_tokens=200),
        output_tokens=700,
        total_tokens=3_900,
    )
    fake_client = FakeOpenAIClient(
        FakeResponses(parsed_response=analysis_output, usage=usage)
    )

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        result = analyze_eye_photos(
            connection,
            AIEyePhotoAnalysisRequest(
                workspace_id=workspace_id,
                client_id=client_id,
                user_id=1,
            ),
            EyePhotoUpload(
                filename="teljes-arc.png",
                content_type="image/png",
                content=b"full-face-image",
            ),
            EyePhotoUpload(
                filename="szemkozeli.jpg",
                content_type="image/jpeg",
                content=b"eye-closeup-image",
            ),
            EyePhotoUpload(
                filename="profil.webp",
                content_type="image/webp",
                content=b"side-profile-image",
            ),
            client_factory=lambda: AIClient(
                model="gpt-5.4-mini",
                openai_client=fake_client,
            ),
            project_root=tmp_path,
            uploads_dir=tmp_path / "data" / "uploads",
        )
        photo_rows = connection.execute(
            "SELECT * FROM photos ORDER BY id"
        ).fetchall()
        analysis_row = connection.execute(
            "SELECT * FROM analyses WHERE id = ?",
            (result.analysis_id,),
        ).fetchone()
        usage_event = connection.execute("SELECT * FROM ai_usage_events").fetchone()
        readiness = get_eye_photo_analysis_styling_readiness(
            connection,
            analysis_id=result.analysis_id,
            workspace_id=workspace_id,
        )
    finally:
        connection.close()
        get_settings.cache_clear()

    assert result.status == AnalysisStatus.COMPLETED
    assert result.full_face_photo_id != result.eye_closeup_photo_id
    assert result.side_profile_photo_id is not None
    assert result.side_profile_photo_id not in {
        result.full_face_photo_id,
        result.eye_closeup_photo_id,
    }
    assert result.needs_new_photo is True
    assert result.retake_reasons == ["Keszits elesebb szemkozeli fotot nyitott szemmel."]
    assert result.ai_suggested_eye_shape == "mandula szem"
    assert result.human_corrected_eye_shape is None
    assert result.review_status == EyePhotoReviewStatus.PENDING_REVIEW
    assert result.features.ai_suggested_eye_shape == "mandula szem"
    assert result.features.orbital_depth == "oldalnezeti foto alapjan enyhen melyebben ulo"

    assert len(photo_rows) == 3
    assert photo_rows[0]["photo_type"] == "full_face"
    assert photo_rows[1]["photo_type"] == "eye_closeup"
    assert photo_rows[2]["photo_type"] == "side_profile"
    assert (tmp_path / photo_rows[0]["file_path"]).read_bytes() == b"full-face-image"
    assert (tmp_path / photo_rows[1]["file_path"]).read_bytes() == b"eye-closeup-image"
    assert (tmp_path / photo_rows[2]["file_path"]).read_bytes() == b"side-profile-image"
    assert json.loads(photo_rows[0]["metadata_json"])["original_filename"] == "teljes-arc.png"

    assert analysis_row["full_face_photo_id"] == result.full_face_photo_id
    assert analysis_row["eye_closeup_photo_id"] == result.eye_closeup_photo_id
    assert analysis_row["side_profile_photo_id"] == result.side_profile_photo_id
    assert analysis_row["status"] == "completed"
    assert analysis_row["confidence"] == 0.46
    assert analysis_row["ai_suggested_eye_shape"] == "mandula szem"
    assert analysis_row["human_corrected_eye_shape"] is None
    assert analysis_row["review_status"] == "pending_review"
    assert analysis_row["reviewer_notes"] is None
    assert analysis_row["needs_new_photo"] == 1
    assert json.loads(analysis_row["retake_reasons_json"]) == result.retake_reasons
    stored_features = json.loads(analysis_row["eye_features_json"])
    assert stored_features["feature"] == "eye_photo_analysis"
    assert stored_features["ai_suggested_eye_shape"] == "mandula szem"
    assert stored_features["features"]["ai_suggested_eye_shape"] == "mandula szem"
    assert stored_features["features"]["outer_corner_direction"] == "enyhen lefele ivelo"
    assert (
        stored_features["features"]["profile_depth_notes"]
        == "A szemoldokcsont enyhen elorebb van, de nem extrem melyen ulo."
    )
    assert json.loads(analysis_row["warnings_json"]) == [
        "Alacsony bizonyossag miatt szakmai ellenorzes szukseges.",
        "Szemforma cimke fix EyeShapeGuide opciohoz igazitva.",
    ]

    assert readiness.can_start_styling is False
    assert readiness.decision_basis == "needs_new_photo"
    assert readiness.block_reason == "Photo analysis requested a new photo."

    assert len(fake_client.responses.requests) == 2
    user_content = fake_client.responses.requests[0]["input"][1]["content"]
    assert user_content[0]["type"] == "input_text"
    assert "Teljes arc foto ID" in user_content[0]["text"]
    assert "fix EyeShapeGuide" in user_content[0]["text"]
    assert "mandula szem" in user_content[0]["text"]
    assert "szomoru/lefele ivelo szem" in user_content[0]["text"]
    assert "ovatos kategorias dontest" in user_content[0]["text"]
    assert "belso es kulso szemzug" in user_content[0]["text"]
    assert user_content[1]["type"] == "input_text"
    assert "KEP 1 - teljes arc foto" in user_content[1]["text"]
    assert user_content[2]["type"] == "input_image"
    assert user_content[2]["image_url"].startswith("data:image/png;base64,")
    assert user_content[3]["type"] == "input_text"
    assert "KEP 2 - szemkozeli foto" in user_content[3]["text"]
    assert "lateralis szemzug" in user_content[3]["text"]
    assert user_content[4]["type"] == "input_image"
    assert user_content[4]["image_url"].startswith("data:image/jpeg;base64,")
    assert user_content[5]["type"] == "input_text"
    assert "KEP 3 - oldal/profil foto" in user_content[5]["text"]
    assert "orbital_depth" in user_content[5]["text"]
    assert "profile_depth_notes" in user_content[5]["text"]
    assert user_content[6]["type"] == "input_image"
    assert user_content[6]["image_url"].startswith("data:image/webp;base64,")
    validator_content = fake_client.responses.requests[1]["input"][1]["content"]
    assert validator_content[0]["type"] == "input_text"
    assert "kulso szemzug iranyat" in validator_content[0]["text"]
    assert validator_content[3]["type"] == "input_text"
    assert "szemkozeli fo validacios kep" in validator_content[3]["text"]

    assert usage_event["workspace_id"] == workspace_id
    assert usage_event["user_id"] == 1
    assert usage_event["feature"] == "eye_photo_analysis"
    assert usage_event["status"] == "succeeded"
    assert usage_event["model"] == "gpt-5.4-mini"
    assert usage_event["input_tokens"] == 3_200
    assert usage_event["cached_input_tokens"] == 200
    assert usage_event["output_tokens"] == 700
    assert usage_event["credits_charged"] == 2


def test_eye_photo_analysis_calibrates_neutral_depth_from_profile_notes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    analysis_output = AIEyePhotoAnalysisOutput(
        photo_quality="A profilfoto ertelmezheto, a szem latszik.",
        is_photo_suitable=True,
        needs_new_photo=False,
        retake_reasons=[],
        confidence=0.82,
        features=EyePhotoFeatureSet(
            ai_suggested_eye_shape="enyhen kapucnis, mandula hatasu",
            eye_spacing="nagyjabol atlagos",
            outer_corner_direction="enyhen egyeneshez kozeli",
            eyelid_state="felso szemhej reszben takart",
            orbital_depth="semleges/nem feltuno",
            profile_depth_notes=(
                "Oldalnezeten a szemgolyo es az orbitalis perem viszonya "
                "kiegyensulyozott; a kontur mersekelten elore allo, de nem dominans."
            ),
            brow_position="kozepes",
            natural_lash_density="kozepes",
            natural_lash_direction="vegyes",
            natural_lash_load_capacity="kozepes",
            asymmetry_notes=None,
            visible_constraints=[],
        ),
        warnings=["A szemforma es melyseg megitelese becsult."],
    )
    fake_client = FakeOpenAIClient(FakeResponses(parsed_response=analysis_output))

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        result = analyze_eye_photos(
            connection,
            AIEyePhotoAnalysisRequest(
                workspace_id=workspace_id,
                client_id=client_id,
            ),
            EyePhotoUpload(
                filename="teljes-arc.png",
                content_type="image/png",
                content=b"full-face-image",
            ),
            EyePhotoUpload(
                filename="szemkozeli.jpg",
                content_type="image/jpeg",
                content=b"eye-closeup-image",
            ),
            EyePhotoUpload(
                filename="profil.webp",
                content_type="image/webp",
                content=b"side-profile-image",
            ),
            client_factory=lambda: AIClient(
                model="gpt-5.4-mini",
                openai_client=fake_client,
            ),
            project_root=tmp_path,
            uploads_dir=tmp_path / "data" / "uploads",
        )
        analysis_row = connection.execute(
            "SELECT * FROM analyses WHERE id = ?",
            (result.analysis_id,),
        ).fetchone()
    finally:
        connection.close()
        get_settings.cache_clear()

    assert (
        result.features.orbital_depth
        == "enyhen melyebben ulo / melyen ulo irany (profilfoto alapjan)"
    )
    assert result.features.profile_depth_notes is not None
    assert "Profilkalibracio" in result.features.profile_depth_notes
    assert any(
        "Profil melyseg kalibralva" in warning for warning in result.warnings
    )
    stored_features = json.loads(analysis_row["eye_features_json"])
    assert (
        stored_features["features"]["orbital_depth"]
        == "enyhen melyebben ulo / melyen ulo irany (profilfoto alapjan)"
    )


def test_eye_photo_analysis_validates_outer_corner_direction(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    analysis_output = AIEyePhotoAnalysisOutput(
        photo_quality="A fotok elemzesre alkalmasak.",
        is_photo_suitable=True,
        needs_new_photo=False,
        retake_reasons=[],
        confidence=0.82,
        features=EyePhotoFeatureSet(
            ai_suggested_eye_shape="mandulavagasu",
            eye_spacing="nagyjabol atlagos",
            outer_corner_direction="enyhen felfele tarto",
            eyelid_state="enyhen takart felso szemhej",
            orbital_depth="melyebben ulo",
            profile_depth_notes="A profilfoto ertelmezheto.",
            brow_position="kozepes",
            natural_lash_density="kozepes",
            natural_lash_direction="vegyes",
            natural_lash_load_capacity="kozepes",
            asymmetry_notes=None,
            visible_constraints=[],
        ),
        warnings=[],
    )
    outer_corner_validation = EyePhotoOuterCornerValidationOutput(
        validated_outer_corner_direction="enyhen lefele tarto",
        confidence=0.88,
        should_override_current=True,
        rationale=(
            "A kulso szemzug a belso szemzughoz kepest lejjebb latszik, "
            "a szemoldok ivet nem szamitottam szemzugnak."
        ),
    )
    fake_client = FakeOpenAIClient(
        FakeResponses(parsed_response=[analysis_output, outer_corner_validation])
    )

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        result = analyze_eye_photos(
            connection,
            AIEyePhotoAnalysisRequest(
                workspace_id=workspace_id,
                client_id=client_id,
            ),
            EyePhotoUpload(
                filename="teljes-arc.png",
                content_type="image/png",
                content=b"full-face-image",
            ),
            EyePhotoUpload(
                filename="szemkozeli.jpg",
                content_type="image/jpeg",
                content=b"eye-closeup-image",
            ),
            EyePhotoUpload(
                filename="profil.webp",
                content_type="image/webp",
                content=b"side-profile-image",
            ),
            client_factory=lambda: AIClient(
                model="gpt-5.5",
                openai_client=fake_client,
            ),
            project_root=tmp_path,
            uploads_dir=tmp_path / "data" / "uploads",
        )
        analysis_row = connection.execute(
            "SELECT * FROM analyses WHERE id = ?",
            (result.analysis_id,),
        ).fetchone()
        usage_events = connection.execute(
            "SELECT * FROM ai_usage_events ORDER BY id"
        ).fetchall()
    finally:
        connection.close()
        get_settings.cache_clear()

    expected_eye_shape = "szomoru/lefele ivelo szem + mandula szem"
    assert result.features.outer_corner_direction == "enyhen lefele tarto"
    assert result.ai_suggested_eye_shape == expected_eye_shape
    assert result.features.ai_suggested_eye_shape == expected_eye_shape
    assert any("Kulso szemzug validalva" in warning for warning in result.warnings)
    assert any("Szemforma cimke kalibralva" in warning for warning in result.warnings)
    stored_features = json.loads(analysis_row["eye_features_json"])
    assert analysis_row["ai_suggested_eye_shape"] == expected_eye_shape
    assert stored_features["ai_suggested_eye_shape"] == expected_eye_shape
    assert stored_features["features"]["ai_suggested_eye_shape"] == expected_eye_shape
    assert stored_features["features"]["outer_corner_direction"] == "enyhen lefele tarto"
    assert len(fake_client.responses.requests) == 2
    assert (
        fake_client.responses.requests[1]["text_format"]
        is EyePhotoOuterCornerValidationOutput
    )
    assert len(usage_events) == 2
    assert usage_events[0]["model"] == "gpt-5.5"
    assert usage_events[1]["model"] == "gpt-5.5"
    assert json.loads(usage_events[1]["metadata_json"])["validator"] == (
        "outer_corner_direction"
    )


def test_eye_photo_analysis_blocks_sad_eye_upturn_override(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    analysis_output = AIEyePhotoAnalysisOutput(
        photo_quality="A fotok elemzesre alkalmasak.",
        is_photo_suitable=True,
        needs_new_photo=False,
        retake_reasons=[],
        confidence=0.78,
        features=EyePhotoFeatureSet(
            ai_suggested_eye_shape="mandulas-kerekitett",
            eye_spacing="atlagos",
            outer_corner_direction="lefele zaro / szomoru hatasu",
            eyelid_state="enyhen fedett lateralis szemhej",
            orbital_depth="enyhen melyen ulo",
            profile_depth_notes="A profilfoto ertelmezheto.",
            brow_position="kozepes",
            natural_lash_density="kozepes",
            natural_lash_direction="vegyes",
            natural_lash_load_capacity="kozepes",
            asymmetry_notes=None,
            visible_constraints=[],
        ),
        warnings=[],
    )
    outer_corner_validation = EyePhotoOuterCornerValidationOutput(
        validated_outer_corner_direction="enyhen felfele tarto",
        confidence=0.88,
        should_override_current=True,
        rationale=(
            "A kulso szemzugpont kisse magasabban latszik, de a kulso harmad "
            "szomoru/lefele zaro benyomasa a kozeli vaku miatt bizonytalan."
        ),
    )
    fake_client = FakeOpenAIClient(
        FakeResponses(parsed_response=[analysis_output, outer_corner_validation])
    )

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        result = analyze_eye_photos(
            connection,
            AIEyePhotoAnalysisRequest(
                workspace_id=workspace_id,
                client_id=client_id,
            ),
            EyePhotoUpload(
                filename="teljes-arc.png",
                content_type="image/png",
                content=b"full-face-image",
            ),
            EyePhotoUpload(
                filename="szemkozeli.jpg",
                content_type="image/jpeg",
                content=b"eye-closeup-image",
            ),
            EyePhotoUpload(
                filename="profil.webp",
                content_type="image/webp",
                content=b"side-profile-image",
            ),
            client_factory=lambda: AIClient(
                model="gpt-5.5",
                openai_client=fake_client,
            ),
            project_root=tmp_path,
            uploads_dir=tmp_path / "data" / "uploads",
        )
        analysis_row = connection.execute(
            "SELECT * FROM analyses WHERE id = ?",
            (result.analysis_id,),
        ).fetchone()
    finally:
        connection.close()
        get_settings.cache_clear()

    expected_eye_shape = "szomoru/lefele ivelo szem + mandula szem + kerek szem"
    assert result.features.outer_corner_direction == "lefele zaro / szomoru hatasu"
    assert result.ai_suggested_eye_shape == expected_eye_shape
    assert result.features.ai_suggested_eye_shape == expected_eye_shape
    assert any("validalas elutasitva" in warning for warning in result.warnings)
    assert any("Szemforma cimke kalibralva" in warning for warning in result.warnings)
    stored_features = json.loads(analysis_row["eye_features_json"])
    assert stored_features["ai_suggested_eye_shape"] == expected_eye_shape
    assert stored_features["features"]["ai_suggested_eye_shape"] == expected_eye_shape


def test_eye_photo_analysis_review_correction_overrides_styling_eye_shape(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    analysis_output = AIEyePhotoAnalysisOutput(
        photo_quality="A fotok elesek es megfelelo szogbol keszultek.",
        is_photo_suitable=True,
        needs_new_photo=False,
        retake_reasons=[],
        confidence=0.78,
        features=EyePhotoFeatureSet(
            ai_suggested_eye_shape="mandula",
            eye_spacing="atlagos tavolsag",
            outer_corner_direction="egyenes",
            eyelid_state="reszben takart szemhej",
            brow_position="alacsonyabb szemoldok",
            natural_lash_density="kozepes suruseg",
            natural_lash_direction="felfele tarto pillairany",
            natural_lash_load_capacity="kozepes becsult teherbiras",
            asymmetry_notes=None,
            visible_constraints=[],
        ),
        warnings=[],
    )
    fake_client = FakeOpenAIClient(FakeResponses(parsed_response=analysis_output))

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        result = analyze_eye_photos(
            connection,
            AIEyePhotoAnalysisRequest(
                workspace_id=workspace_id,
                client_id=client_id,
            ),
            EyePhotoUpload(
                filename="teljes-arc.png",
                content_type="image/png",
                content=b"full-face-image",
            ),
            EyePhotoUpload(
                filename="szemkozeli.png",
                content_type="image/png",
                content=b"eye-closeup-image",
            ),
            client_factory=lambda: AIClient(
                model="gpt-5.4-mini",
                openai_client=fake_client,
            ),
            project_root=tmp_path,
            uploads_dir=tmp_path / "data" / "uploads",
        )
        review = update_eye_photo_analysis_review(
            connection,
            result.analysis_id,
            EyePhotoAnalysisReviewRequest(
                workspace_id=workspace_id,
                review_status=EyePhotoReviewStatus.CORRECTED,
                human_corrected_eye_shape="rejtett szemheju",
                reviewer_notes="A szemhej takarasa miatt nem sima mandula.",
            ),
        )
        readiness = get_eye_photo_analysis_styling_readiness(
            connection,
            analysis_id=result.analysis_id,
            workspace_id=workspace_id,
        )
        analysis_row = connection.execute(
            "SELECT * FROM analyses WHERE id = ?",
            (result.analysis_id,),
        ).fetchone()
    finally:
        connection.close()
        get_settings.cache_clear()

    assert result.review_status == EyePhotoReviewStatus.PENDING_REVIEW
    assert result.ai_suggested_eye_shape == "mandula szem"
    assert review.review_status == EyePhotoReviewStatus.CORRECTED
    assert review.ai_suggested_eye_shape == "mandula szem"
    assert review.human_corrected_eye_shape == "rejtett szemheju"
    assert review.reviewer_notes == "A szemhej takarasa miatt nem sima mandula."
    assert review.styling_readiness.can_start_styling is True
    assert review.styling_readiness.decision_basis == "human_corrected"
    assert review.styling_readiness.effective_eye_shape == "rejtett szemheju"
    assert readiness.effective_eye_shape == "rejtett szemheju"
    assert analysis_row["review_status"] == "corrected"
    assert analysis_row["human_corrected_eye_shape"] == "rejtett szemheju"

    user_content = fake_client.responses.requests[0]["input"][1]["content"]
    assert "Oldal/profil foto: nincs feltoltve" in user_content[0]["text"]
    assert len(user_content) == 5
    assert user_content[1]["type"] == "input_text"
    assert "KEP 1 - teljes arc foto" in user_content[1]["text"]
    assert user_content[2]["type"] == "input_image"
    assert user_content[3]["type"] == "input_text"
    assert "KEP 2 - szemkozeli foto" in user_content[3]["text"]
    assert user_content[4]["type"] == "input_image"


def test_eye_photo_validation_report_summarizes_review_outcomes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        connection.executemany(
            """
            INSERT INTO analyses (
                workspace_id,
                client_id,
                status,
                confidence,
                ai_suggested_eye_shape,
                human_corrected_eye_shape,
                review_status,
                reviewer_notes,
                eye_features_json,
                warnings_json,
                needs_new_photo,
                retake_reasons_json,
                created_at
            )
            VALUES (?, ?, 'completed', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    workspace_id,
                    client_id,
                    0.97,
                    "mandula",
                    None,
                    "pending_review",
                    None,
                    '{"features": {"ai_suggested_eye_shape": "mandula"}}',
                    "[]",
                    0,
                    "[]",
                    "2026-07-01 21:00:00",
                ),
                (
                    workspace_id,
                    client_id,
                    0.78,
                    "mandula",
                    "rejtett szemheju",
                    "corrected",
                    "A szemhej takarasa miatt javitva.",
                    '{"features": {"ai_suggested_eye_shape": "mandula"}}',
                    "[]",
                    0,
                    "[]",
                    "2026-07-01 22:00:00",
                ),
                (
                    workspace_id,
                    client_id,
                    0.46,
                    "kerekebb mandula",
                    None,
                    "rejected",
                    "Nem hasznalhato foto.",
                    '{"features": {"ai_suggested_eye_shape": "kerekebb mandula"}}',
                    '["Alacsony bizonyossag"]',
                    1,
                    '["Uj szemkozeli foto kell"]',
                    "2026-07-01 23:00:00",
                ),
            ],
        )
        connection.commit()

        report = get_eye_photo_validation_report(
            connection,
            workspace_id=workspace_id,
        )
    finally:
        connection.close()
        get_settings.cache_clear()

    assert report.workspace_id == workspace_id
    assert report.summary.total_analyses == 3
    assert report.summary.pending_review_count == 1
    assert report.summary.corrected_count == 1
    assert report.summary.rejected_count == 1
    assert report.summary.needs_new_photo_count == 1
    assert report.summary.warning_analysis_count == 1
    assert report.summary.can_start_styling_count == 2
    assert report.summary.blocked_count == 1
    assert report.summary.high_confidence_unreviewed_count == 1
    assert report.summary.ai_human_mismatch_count == 1
    assert report.summary.average_confidence == 0.7367
    assert [item.review_status for item in report.items] == [
        EyePhotoReviewStatus.REJECTED,
        EyePhotoReviewStatus.CORRECTED,
        EyePhotoReviewStatus.PENDING_REVIEW,
    ]
    corrected = report.items[1]
    assert corrected.ai_suggested_eye_shape == "mandula szem"
    assert corrected.human_corrected_eye_shape == "rejtett szemheju"
    assert corrected.effective_eye_shape == "rejtett szemheju"
    assert corrected.ai_human_mismatch is True


def test_eye_photo_validation_report_can_filter_by_client(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        first_client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        connection.execute(
            """
            INSERT INTO clients (workspace_id, name, email, phone, notes)
            VALUES (?, 'Masik Vendeg', 'masik@example.com', '+36201111111', NULL)
            """,
            (workspace_id,),
        )
        second_client_id = int(
            connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        )
        first_analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=first_client_id,
            ai_suggested_eye_shape="mandula",
            review_status="approved",
            confidence=0.82,
        )
        second_analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=second_client_id,
            ai_suggested_eye_shape="kerek",
            review_status="pending_review",
            confidence=0.62,
        )

        report = get_eye_photo_validation_report(
            connection,
            workspace_id=workspace_id,
            client_id=first_client_id,
        )
    finally:
        connection.close()

    assert [item.analysis_id for item in report.items] == [first_analysis_id]
    assert report.items[0].client_id == first_client_id
    assert report.summary.total_analyses == 1
    assert report.summary.approved_count == 1
    assert second_analysis_id not in [item.analysis_id for item in report.items]


def test_eye_photo_analysis_detail_loads_saved_analysis(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="mandulas-kerekhez kozelito",
            review_status="approved",
            confidence=0.78,
        )

        detail = get_eye_photo_analysis_detail(
            connection,
            analysis_id=analysis_id,
            workspace_id=workspace_id,
        )
    finally:
        connection.close()

    assert detail.analysis_id == analysis_id
    assert detail.workspace_id == workspace_id
    assert detail.client_id == client_id
    assert detail.ai_suggested_eye_shape == "mandula szem + kerek szem"
    assert detail.review_status == EyePhotoReviewStatus.APPROVED
    assert detail.features.ai_suggested_eye_shape == "mandula szem + kerek szem"
    assert detail.features.eye_spacing == "nincs adat"
    assert detail.photo_quality.startswith("Nincs mentett")


def test_eye_photo_analysis_detail_calibrates_saved_downturned_analysis(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="mandulas-kerekhez kozelito",
            review_status="approved",
            confidence=0.78,
            eye_features_json=json.dumps(
                {
                    "features": {
                        "ai_suggested_eye_shape": "mandulas-kerekhez kozelito",
                        "outer_corner_direction": (
                            "enyhen lefele ivelo, szomoru hatasu kulso harmad"
                        ),
                    }
                },
                ensure_ascii=False,
            ),
        )

        detail = get_eye_photo_analysis_detail(
            connection,
            analysis_id=analysis_id,
            workspace_id=workspace_id,
        )
        readiness = get_eye_photo_analysis_styling_readiness(
            connection,
            analysis_id=analysis_id,
            workspace_id=workspace_id,
        )
    finally:
        connection.close()

    assert (
        detail.ai_suggested_eye_shape
        == "szomoru/lefele ivelo szem + mandula szem + kerek szem"
    )
    assert (
        detail.features.ai_suggested_eye_shape
        == "szomoru/lefele ivelo szem + mandula szem + kerek szem"
    )
    assert (
        detail.features.outer_corner_direction
        == "enyhen lefele ivelo, szomoru hatasu kulso harmad"
    )
    assert (
        readiness.effective_eye_shape
        == "szomoru/lefele ivelo szem + mandula szem + kerek szem"
    )


def test_eye_photo_analysis_detail_normalizes_natural_combined_eye_shape(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="szomoru mandula szem",
            review_status="approved",
            confidence=0.78,
        )

        detail = get_eye_photo_analysis_detail(
            connection,
            analysis_id=analysis_id,
            workspace_id=workspace_id,
        )
    finally:
        connection.close()

    assert detail.ai_suggested_eye_shape == (
        "szomoru/lefele ivelo szem + mandula szem"
    )
    assert detail.features.ai_suggested_eye_shape == (
        "szomoru/lefele ivelo szem + mandula szem"
    )


def test_refresh_eye_photo_analysis_labels_persists_fixed_guide_labels(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="mandulas-kerekhez kozelito",
            review_status="approved",
            confidence=0.78,
            eye_features_json=json.dumps(
                {
                    "features": {
                        "ai_suggested_eye_shape": "mandulas-kerekhez kozelito",
                        "outer_corner_direction": "lefele zaro / szomoru hatasu",
                    }
                },
                ensure_ascii=False,
            ),
        )

        result = refresh_eye_photo_analysis_labels(
            connection,
            workspace_id=workspace_id,
        )
        row = connection.execute(
            "SELECT * FROM analyses WHERE id = ?",
            (analysis_id,),
        ).fetchone()
    finally:
        connection.close()

    expected_eye_shape = "szomoru/lefele ivelo szem + mandula szem + kerek szem"
    stored_features = json.loads(row["eye_features_json"])
    assert result.scanned_count == 1
    assert result.updated_count == 1
    assert result.skipped_count == 0
    assert result.updated_analysis_ids == (analysis_id,)
    assert row["ai_suggested_eye_shape"] == expected_eye_shape
    assert stored_features["ai_suggested_eye_shape"] == expected_eye_shape
    assert stored_features["features"]["ai_suggested_eye_shape"] == expected_eye_shape
    assert stored_features["features"]["outer_corner_direction"] == (
        "lefele zaro / szomoru hatasu"
    )


def test_styling_recommendation_uses_approved_eye_shape_guide(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        squirrel_item = _create_approved_styling_knowledge_item(
            connection,
            title="Squirrel styling kontrollalt kulso zarassal",
            body=(
                "Squirrel stylingnal a hosszcsucs a kozepso-kulso zonaba kerul; "
                "C iv ajanlott, hogy a kulso zaras ne huzza le a tekintetet."
            ),
            source_quote="Squirrel styling: C iv es kontrollalt kulso zaras.",
        )
        doll_item = _create_approved_styling_knowledge_item(
            connection,
            title="Doll styling kozepso nyitassal",
            body=(
                "Doll stylingnal a kozepso zona kapja a nyitast; "
                "CC iv ajanlott a kerekebb, nyitottabb hatashoz."
            ),
            source_quote="Doll styling: CC iv es kozepso nyitas.",
        )
        guide = _approve_guide_for_styling_recommendation(
            connection,
            "wide_set",
            linked_knowledge_items=[squirrel_item, doll_item],
        )
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="mandula",
            human_corrected_eye_shape="tavol ulo szem",
            review_status="corrected",
            confidence=0.52,
        )

        result = create_styling_recommendations_for_analysis(
            connection,
            analysis_id=analysis_id,
            payload=StylingRecommendationRequest(workspace_id=workspace_id),
        )
        stored_recommendations = connection.execute(
            "SELECT recommendations_json FROM analyses WHERE id = ?",
            (analysis_id,),
        ).fetchone()["recommendations_json"]
    finally:
        connection.close()

    stored_payload = json.loads(stored_recommendations)
    assert result.status == StylingRecommendationStatus.READY
    assert result.decision_basis == "human_corrected"
    assert result.effective_eye_shape == "tavol ulo szem"
    assert result.guide_id == guide.id
    assert result.recommended_stylings == ["Squirrel", "Doll"]
    assert result.avoid_stylings == ["Cat Eye"]
    assert result.recommended_curls == ["C", "CC"]
    assert [recommendation.styling for recommendation in result.recommendations] == [
        "Squirrel",
        "Doll",
    ]
    assert result.recommendations[0].rank == 1
    assert "EyeShapeGuide" in result.recommendations[0].rationale
    assert result.recommendations[0].recommended_curls == ["C"]
    assert result.recommendations[1].recommended_curls == ["CC"]
    assert "Squirrel stylingnal" in result.recommendations[0].rationale
    assert "Doll stylingnal" in result.recommendations[1].rationale
    assert result.recommendations[0].rationale != result.recommendations[1].rationale
    assert result.recommendations[0].guest_explanation != (
        result.recommendations[1].guest_explanation
    )
    assert result.source_pages[0].source_page == guide.source_pages[0].source_page
    assert result.linked_knowledge_items[0].id == guide.linked_knowledge_items[0].id
    assert stored_payload["status"] == "ready"
    assert stored_payload["recommendations"][0]["styling"] == "Squirrel"
    assert stored_payload["recommendations"][0]["recommended_curls"] == ["C"]


def test_generate_styling_detail_candidates_creates_review_items(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        squirrel_item = _create_approved_styling_knowledge_item(
            connection,
            title="Squirrel styling kontrollalt kulso zarassal",
            body=(
                "Squirrel stylingnal a hosszcsucs a kozepso-kulso zonaba kerul; "
                "C iv ajanlott, hogy a kulso zaras ne huzza le a tekintetet."
            ),
            source_quote="Squirrel styling: C iv es kontrollalt kulso zaras.",
        )
        doll_item = _create_approved_styling_knowledge_item(
            connection,
            title="Doll styling kozepso nyitassal",
            body=(
                "Doll stylingnal a kozepso zona kapja a nyitast; "
                "CC iv ajanlott a kerekebb, nyitottabb hatashoz."
            ),
            source_quote="Doll styling: CC iv es kozepso nyitas.",
        )
        _approve_guide_for_styling_recommendation(
            connection,
            "wide_set",
            linked_knowledge_items=[squirrel_item, doll_item],
        )

        result = generate_styling_detail_knowledge_candidates(
            connection,
            guide_slugs=("wide_set",),
        )
        repeated_result = generate_styling_detail_knowledge_candidates(
            connection,
            guide_slugs=("wide_set",),
        )
        generated_rows = connection.execute(
            """
            SELECT title, body, source_quote, metadata_json
            FROM extracted_knowledge_items
            WHERE title LIKE 'Styling detail jelolt:%'
            ORDER BY title
            """
        ).fetchall()
    finally:
        connection.close()

    assert result.created_count == 2
    assert result.skipped_count == 0
    assert repeated_result.created_count == 0
    assert repeated_result.skipped_count == 2
    assert len(generated_rows) == 2
    bodies = {str(row["title"]): str(row["body"]) for row in generated_rows}
    assert "Squirrel stylingnal" in bodies[
        "Styling detail jelolt: tavol ulo szem / Squirrel"
    ]
    assert "Doll stylingnal" in bodies[
        "Styling detail jelolt: tavol ulo szem / Doll"
    ]
    metadata_by_title = {
        str(row["title"]): json.loads(str(row["metadata_json"]))
        for row in generated_rows
    }
    assert metadata_by_title[
        "Styling detail jelolt: tavol ulo szem / Squirrel"
    ]["suggested_curls"] == ["C"]
    assert metadata_by_title[
        "Styling detail jelolt: tavol ulo szem / Doll"
    ]["suggested_curls"] == ["CC"]
    assert metadata_by_title[
        "Styling detail jelolt: tavol ulo szem / Squirrel"
    ]["evidence_item_ids"] == [squirrel_item.id]
    assert metadata_by_title[
        "Styling detail jelolt: tavol ulo szem / Doll"
    ]["evidence_item_ids"] == [doll_item.id]


def test_styling_recommendation_maps_natural_language_eye_shape_to_approved_guide(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        guide = _approve_guide_for_styling_recommendation(connection, "almond")
        _approve_guide_for_styling_recommendation(connection, "round")
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape=(
                "feltetelezhetoen mandulas-kerekhez kozelito, nyitottabb szemres"
            ),
            review_status="approved",
            confidence=0.78,
        )

        result = create_styling_recommendations_for_analysis(
            connection,
            analysis_id=analysis_id,
            payload=StylingRecommendationRequest(workspace_id=workspace_id),
        )
    finally:
        connection.close()

    assert result.status == StylingRecommendationStatus.READY
    assert result.guide_id == guide.id
    assert result.guide_slug == "almond+round"
    assert result.guide_name_hu == "mandula szem + kerek szem"
    assert result.recommendations[0].styling == "Squirrel"


def test_styling_recommendation_maps_saved_downturned_analysis_to_approved_guide(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        guide = _approve_guide_for_styling_recommendation(connection, "downturned")
        _approve_guide_for_styling_recommendation(connection, "almond")
        _approve_guide_for_styling_recommendation(connection, "round")
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="mandulas-kerekhez kozelito",
            review_status="approved",
            confidence=0.78,
            eye_features_json=json.dumps(
                {
                    "features": {
                        "ai_suggested_eye_shape": "mandulas-kerekhez kozelito",
                        "outer_corner_direction": "lefele zaro / szomoru hatasu",
                    }
                },
                ensure_ascii=False,
            ),
        )

        result = create_styling_recommendations_for_analysis(
            connection,
            analysis_id=analysis_id,
            payload=StylingRecommendationRequest(workspace_id=workspace_id),
        )
    finally:
        connection.close()

    assert result.status == StylingRecommendationStatus.READY
    assert (
        result.effective_eye_shape
        == "szomoru/lefele ivelo szem + mandula szem + kerek szem"
    )
    assert result.guide_id == guide.id
    assert result.guide_slug == "downturned+almond+round"


def test_styling_recommendation_intersects_fixed_guides_in_combination(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        round_guide = _approve_guide_for_styling_recommendation(
            connection,
            "round",
            recommended_stylings=["Doll", "Squirrel", "Cat Eye"],
            avoid_stylings=["Fox"],
            recommended_curls=["C", "CC", "D"],
            avoid_curls=["L"],
            warnings=["Kerek szem guide figyelmeztetes."],
        )
        _approve_guide_for_styling_recommendation(
            connection,
            "almond",
            recommended_stylings=["Squirrel", "Doll"],
            avoid_stylings=["Cat Eye"],
            recommended_curls=["CC", "D"],
            avoid_curls=["D"],
            warnings=["Mandula szem guide figyelmeztetes."],
        )
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="kerek szem + mandula szem",
            review_status="approved",
            confidence=0.82,
        )

        result = create_styling_recommendations_for_analysis(
            connection,
            analysis_id=analysis_id,
            payload=StylingRecommendationRequest(workspace_id=workspace_id),
        )
    finally:
        connection.close()

    assert result.status == StylingRecommendationStatus.READY
    assert result.effective_eye_shape == "kerek szem + mandula szem"
    assert result.guide_id == round_guide.id
    assert result.guide_slug == "round+almond"
    assert result.guide_name_hu == "kerek szem + mandula szem"
    assert result.recommended_stylings == ["Doll", "Squirrel"]
    assert [recommendation.styling for recommendation in result.recommendations] == [
        "Doll",
        "Squirrel",
    ]
    assert result.avoid_stylings == ["Fox", "Cat Eye"]
    assert result.recommended_curls == ["CC"]
    assert result.avoid_curls == ["L", "D"]
    assert any("Kombinalt szemforma" in warning for warning in result.warnings)
    assert "kozos ajanlott styling metszetebol" in result.recommendations[0].rationale


def test_styling_recommendation_falls_back_when_combination_component_lacks_guide(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        _approve_guide_for_styling_recommendation(connection, "round")
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="kerek szem + mandula szem",
            review_status="approved",
            confidence=0.82,
        )

        result = create_styling_recommendations_for_analysis(
            connection,
            analysis_id=analysis_id,
            payload=StylingRecommendationRequest(workspace_id=workspace_id),
        )
    finally:
        connection.close()

    assert result.status == StylingRecommendationStatus.FALLBACK
    assert result.requires_caution is True
    assert result.guide_id is None
    assert result.recommendations == []
    assert result.fallback_reason is not None
    assert "minden komponensehez approved EyeShapeGuide" in result.fallback_reason


def test_styling_recommendation_falls_back_without_common_combined_styling(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        round_guide = _approve_guide_for_styling_recommendation(
            connection,
            "round",
            recommended_stylings=["Doll"],
            avoid_stylings=[],
        )
        _approve_guide_for_styling_recommendation(
            connection,
            "almond",
            recommended_stylings=["Squirrel"],
            avoid_stylings=[],
        )
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="kerek szem + mandula szem",
            review_status="approved",
            confidence=0.82,
        )

        result = create_styling_recommendations_for_analysis(
            connection,
            analysis_id=analysis_id,
            payload=StylingRecommendationRequest(workspace_id=workspace_id),
        )
    finally:
        connection.close()

    assert result.status == StylingRecommendationStatus.FALLBACK
    assert result.requires_caution is True
    assert result.guide_id == round_guide.id
    assert result.guide_slug == "round+almond"
    assert result.recommended_stylings == []
    assert result.recommendations == []
    assert result.fallback_reason is not None
    assert "nincs kozos ajanlott styling" in result.fallback_reason


def test_styling_recommendation_falls_back_without_approved_guide(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="rejtett szemheju",
            review_status="approved",
            confidence=0.88,
        )

        result = create_styling_recommendations_for_analysis(
            connection,
            analysis_id=analysis_id,
            payload=StylingRecommendationRequest(workspace_id=workspace_id),
        )
    finally:
        connection.close()

    assert result.status == StylingRecommendationStatus.FALLBACK
    assert result.requires_caution is True
    assert result.recommendations == []
    assert result.guide_id is None
    assert result.fallback_reason is not None
    assert "nincs approved EyeShapeGuide" in result.fallback_reason


def test_styling_recommendation_blocks_low_confidence_pending_review(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        _approve_guide_for_styling_recommendation(connection, "almond")
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="mandula",
            review_status="pending_review",
            confidence=0.62,
        )

        result = create_styling_recommendations_for_analysis(
            connection,
            analysis_id=analysis_id,
            payload=StylingRecommendationRequest(workspace_id=workspace_id),
        )
    finally:
        connection.close()

    assert result.status == StylingRecommendationStatus.BLOCKED
    assert result.decision_basis == "pending_review"
    assert result.requires_caution is True
    assert result.recommendations == []
    assert result.fallback_reason == "Analysis is waiting for professional review."


def test_lashmap_draft_uses_selected_guide_recommendation(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        guide = _approve_guide_for_styling_recommendation(connection, "wide_set")
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="mandula",
            human_corrected_eye_shape="tavol ulo szem",
            review_status="corrected",
            confidence=0.72,
        )

        result = create_lashmap_draft_for_analysis(
            connection,
            analysis_id=analysis_id,
            payload=LashmapDraftRequest(
                workspace_id=workspace_id,
                selected_styling="Squirrel",
            ),
        )
    finally:
        connection.close()

    assert result.status == LashmapDraftStatus.READY
    assert result.selected_styling == "Squirrel"
    assert result.styling_type == StylingType.SQUIRREL
    assert result.guide_id == guide.id
    assert len(result.zones) == 6
    assert result.zones[0].start_percent == 0
    assert result.zones[-1].end_percent == 100
    assert result.zones[3].length_mm == 10
    assert {zone.curl for zone in result.zones}.issubset({"C", "CC"})
    assert "approved EyeShapeGuide" in (result.notes or "")
    assert result.source_pages[0].source_page == guide.source_pages[0].source_page
    assert result.linked_knowledge_items[0].id == guide.linked_knowledge_items[0].id


def test_lashmap_draft_returns_fallback_without_approved_guide(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="rejtett szemheju",
            review_status="approved",
            confidence=0.91,
        )

        result = create_lashmap_draft_for_analysis(
            connection,
            analysis_id=analysis_id,
            payload=LashmapDraftRequest(workspace_id=workspace_id),
        )
    finally:
        connection.close()

    assert result.status == LashmapDraftStatus.FALLBACK
    assert result.requires_caution is True
    assert result.zones == []
    assert result.fallback_reason is not None
    assert "lashmap draft" in result.fallback_reason


def test_lashmap_draft_endpoint_returns_structured_zones(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        _approve_guide_for_styling_recommendation(connection, "wide_set")
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="mandula",
            human_corrected_eye_shape="tavol ulo szem",
            review_status="corrected",
            confidence=0.74,
        )
    finally:
        connection.close()

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        response = client.post(
            f"/ai/eye-photos/analyses/{analysis_id}/lashmap-draft",
            json={"workspace_id": workspace_id, "selected_styling": "Doll"},
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["selected_styling"] == "Doll"
    assert len(payload["zones"]) == 6
    assert payload["zones"][0]["start_percent"] == 0
    assert payload["zones"][-1]["end_percent"] == 100
    assert payload["source_pages"][0]["source_page"] >= 1


def test_create_ai_client_requires_backend_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    get_settings.cache_clear()
    try:
        with pytest.raises(AIConfigurationError, match="backend"):
            create_ai_client()
    finally:
        get_settings.cache_clear()


def test_ai_client_maps_openai_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeTimeoutError(Exception):
        pass

    class TimeoutResponses:
        def parse(self, **kwargs):
            raise FakeTimeoutError("request timed out")

    monkeypatch.setattr(ai, "APITimeoutError", FakeTimeoutError)
    client = AIClient(openai_client=SimpleNamespace(responses=TimeoutResponses()))

    with pytest.raises(AITimeoutError, match="timed out"):
        client.parse_structured_response(
            response_model=AISmokeTestResult,
            system_prompt="System prompt",
            user_prompt="User prompt",
        )


def test_ai_client_maps_openai_api_error(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeAPIError(Exception):
        pass

    class ErrorResponses:
        def parse(self, **kwargs):
            raise FakeAPIError("bad gateway")

    monkeypatch.setattr(ai, "APIError", FakeAPIError)
    client = AIClient(openai_client=SimpleNamespace(responses=ErrorResponses()))

    with pytest.raises(AIRequestError, match="failed"):
        client.parse_structured_response(
            response_model=AISmokeTestResult,
            system_prompt="System prompt",
            user_prompt="User prompt",
        )


def test_ai_client_maps_openai_insufficient_quota(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeAPIError(Exception):
        status_code = 429
        body = {"error": {"code": "insufficient_quota"}}

    class ErrorResponses:
        def parse(self, **kwargs):
            raise FakeAPIError("quota exceeded")

    monkeypatch.setattr(ai, "APIError", FakeAPIError)
    client = AIClient(openai_client=SimpleNamespace(responses=ErrorResponses()))

    with pytest.raises(AIRequestError, match="quota or credits"):
        client.parse_structured_response(
            response_model=AISmokeTestResult,
            system_prompt="System prompt",
            user_prompt="User prompt",
        )


def test_ai_client_maps_openai_bad_request_detail(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeAPIError(Exception):
        status_code = 400
        body = {
            "error": {
                "message": "Invalid value for model sk-should-not-leak",
                "type": "invalid_request_error",
            }
        }

    class ErrorResponses:
        def parse(self, **kwargs):
            raise FakeAPIError("bad request")

    monkeypatch.setattr(ai, "APIError", FakeAPIError)
    client = AIClient(openai_client=SimpleNamespace(responses=ErrorResponses()))

    with pytest.raises(AIRequestError) as error:
        client.parse_structured_response(
            response_model=AISmokeTestResult,
            system_prompt="System prompt",
            user_prompt="User prompt",
        )

    assert "OpenAI rejected the analysis request" in error.value.public_message
    assert "sk-should-not-leak" not in error.value.public_message
    assert "sk-***" in error.value.public_message


def test_ai_smoke_test_endpoint_returns_structured_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_run_ai_smoke_test(prompt: str) -> AISmokeTestResult:
        assert prompt == "Teszt"
        return AISmokeTestResult(
            answer="Rendben",
            checklist=["Pydantic valasz"],
            confidence=0.88,
        )

    monkeypatch.setattr(ai_routes, "run_ai_smoke_test", fake_run_ai_smoke_test)
    client = TestClient(create_app())

    response = client.post("/ai/smoke-test", json={"prompt": "Teszt"})

    assert response.status_code == 200
    assert response.json() == {
        "answer": "Rendben",
        "checklist": ["Pydantic valasz"],
        "confidence": 0.88,
    }


def test_pdf_page_analysis_endpoint_returns_structured_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_run_pdf_page_analysis(
        rendered_page_id: int,
        payload: AIPDFPageAnalysisRequest,
    ) -> AIPDFPageAnalysisResponse:
        assert rendered_page_id == 7
        assert payload.workspace_id == 3
        assert payload.image_detail == "high"
        return AIPDFPageAnalysisResponse(
            source_document_id=2,
            source_document_name="Demo PDF",
            rendered_page_id=rendered_page_id,
            extracted_page_id=11,
            source_page=4,
            image_detail=payload.image_detail,
            summary="Strukturalt PDF oldal elemzes.",
            has_lashmap_diagram=True,
            diagram_notes="Zonas abra latszik.",
            extracted_items=[],
            warnings=[],
        )

    monkeypatch.setattr(ai_routes, "run_pdf_page_analysis", fake_run_pdf_page_analysis)
    client = TestClient(create_app())

    response = client.post(
        "/ai/pdf-pages/7/analyze",
        json={"workspace_id": 3},
    )

    assert response.status_code == 200
    assert response.json()["rendered_page_id"] == 7
    assert response.json()["source_page"] == 4
    assert response.json()["has_lashmap_diagram"] is True


def test_eye_photo_analysis_endpoint_accepts_multipart_uploads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_run_eye_photo_analysis(
        payload: AIEyePhotoAnalysisRequest,
        full_face_photo: EyePhotoUpload,
        eye_closeup_photo: EyePhotoUpload,
        side_profile_photo: EyePhotoUpload | None = None,
    ) -> AIEyePhotoAnalysisResponse:
        assert payload.workspace_id == 3
        assert payload.client_id == 5
        assert payload.user_id == 2
        assert payload.image_detail == "high"
        assert full_face_photo.filename == "face.png"
        assert full_face_photo.content_type == "image/png"
        assert full_face_photo.content == b"face-bytes"
        assert eye_closeup_photo.filename == "eye.jpg"
        assert eye_closeup_photo.content_type == "image/jpeg"
        assert eye_closeup_photo.content == b"eye-bytes"
        assert side_profile_photo is not None
        assert side_profile_photo.filename == "profile.webp"
        assert side_profile_photo.content_type == "image/webp"
        assert side_profile_photo.content == b"profile-bytes"
        return AIEyePhotoAnalysisResponse(
            analysis_id=12,
            workspace_id=payload.workspace_id,
            client_id=payload.client_id,
            full_face_photo_id=20,
            eye_closeup_photo_id=21,
            side_profile_photo_id=22,
            status=AnalysisStatus.COMPLETED,
            image_detail=payload.image_detail,
            photo_quality="A fotok elemzesre alkalmasak.",
            is_photo_suitable=True,
            needs_new_photo=False,
            retake_reasons=[],
            confidence=0.82,
            ai_suggested_eye_shape="mandula",
            human_corrected_eye_shape=None,
            review_status=EyePhotoReviewStatus.PENDING_REVIEW,
            reviewer_notes=None,
            features=EyePhotoFeatureSet(
                ai_suggested_eye_shape="mandula",
                eye_spacing="atlagos",
                outer_corner_direction="egyenes",
                eyelid_state="nyitott szemhej",
                orbital_depth="profil alapjan nem melyen ulo",
                profile_depth_notes="Az oldalnezeti foto ertelmezheto.",
            ),
            warnings=[],
        )

    monkeypatch.setattr(ai_routes, "run_eye_photo_analysis", fake_run_eye_photo_analysis)
    client = TestClient(create_app())

    response = client.post(
        "/ai/eye-photos/analyze",
        data={
            "workspace_id": "3",
            "client_id": "5",
            "user_id": "2",
        },
        files={
            "full_face_photo": ("face.png", b"face-bytes", "image/png"),
            "eye_closeup_photo": ("eye.jpg", b"eye-bytes", "image/jpeg"),
            "side_profile_photo": ("profile.webp", b"profile-bytes", "image/webp"),
        },
    )

    assert response.status_code == 201
    assert response.json()["analysis_id"] == 12
    assert response.json()["full_face_photo_id"] == 20
    assert response.json()["side_profile_photo_id"] == 22
    assert response.json()["ai_suggested_eye_shape"] == "mandula"
    assert response.json()["review_status"] == "pending_review"
    assert response.json()["features"]["ai_suggested_eye_shape"] == "mandula"
    assert response.json()["needs_new_photo"] is False


def test_eye_photo_analysis_detail_endpoint_returns_saved_analysis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_get_eye_photo_analysis_detail(
        connection,
        *,
        analysis_id: int,
        workspace_id: int,
    ) -> EyePhotoAnalysisDetailResponse:
        assert analysis_id == 12
        assert workspace_id == 3
        return EyePhotoAnalysisDetailResponse(
            analysis_id=analysis_id,
            workspace_id=workspace_id,
            client_id=5,
            full_face_photo_id=20,
            eye_closeup_photo_id=21,
            side_profile_photo_id=22,
            status=AnalysisStatus.COMPLETED,
            image_detail="high",
            photo_quality="A mentett elemzes visszatoltheto.",
            is_photo_suitable=True,
            needs_new_photo=False,
            retake_reasons=[],
            confidence=0.82,
            ai_suggested_eye_shape="mandula",
            human_corrected_eye_shape=None,
            review_status=EyePhotoReviewStatus.APPROVED,
            reviewer_notes=None,
            features=EyePhotoFeatureSet(
                ai_suggested_eye_shape="mandula",
                eye_spacing="atlagos",
                outer_corner_direction="egyenes",
                eyelid_state="nyitott szemhej",
            ),
            warnings=[],
        )

    monkeypatch.setattr(
        ai_routes,
        "get_eye_photo_analysis_detail",
        fake_get_eye_photo_analysis_detail,
    )
    client = TestClient(create_app())

    response = client.get("/ai/eye-photos/analyses/12?workspace_id=3")

    assert response.status_code == 200
    assert response.json()["analysis_id"] == 12
    assert response.json()["workspace_id"] == 3
    assert response.json()["client_id"] == 5
    assert response.json()["features"]["ai_suggested_eye_shape"] == "mandula"


def test_delete_eye_photo_analysis_removes_analysis_and_unshared_photos(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        upload_dir = tmp_path / "data" / "uploads" / "delete-test"
        upload_dir.mkdir(parents=True)
        photo_paths = [
            Path("data/uploads/delete-test/full-face.png"),
            Path("data/uploads/delete-test/eye-closeup.png"),
            Path("data/uploads/delete-test/profile.png"),
        ]
        for path in photo_paths:
            (tmp_path / path).write_bytes(path.name.encode("utf-8"))

        photo_ids: list[int] = []
        for path, photo_type in zip(
            photo_paths,
            ("full_face", "eye_closeup", "side_profile"),
            strict=True,
        ):
            connection.execute(
                """
                INSERT INTO photos (
                    workspace_id,
                    client_id,
                    file_path,
                    photo_type,
                    metadata_json
                )
                VALUES (?, ?, ?, ?, '{}')
                """,
                (workspace_id, client_id, path.as_posix(), photo_type),
            )
            photo_ids.append(
                int(connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"])
            )

        connection.execute(
            """
            INSERT INTO analyses (
                workspace_id,
                client_id,
                full_face_photo_id,
                eye_closeup_photo_id,
                side_profile_photo_id,
                status,
                confidence,
                ai_suggested_eye_shape,
                review_status,
                eye_features_json,
                warnings_json,
                needs_new_photo,
                retake_reasons_json
            )
            VALUES (?, ?, ?, ?, ?, 'completed', 0.7, 'mandula szem', 'pending_review', '{}', '[]', 0, '[]')
            """,
            (workspace_id, client_id, photo_ids[0], photo_ids[1], photo_ids[2]),
        )
        analysis_id = int(
            connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        )
        connection.execute(
            """
            INSERT INTO analyses (
                workspace_id,
                client_id,
                eye_closeup_photo_id,
                status,
                confidence,
                ai_suggested_eye_shape,
                review_status,
                eye_features_json,
                warnings_json,
                needs_new_photo,
                retake_reasons_json
            )
            VALUES (?, ?, ?, 'completed', 0.8, 'mandula szem', 'approved', '{}', '[]', 0, '[]')
            """,
            (workspace_id, client_id, photo_ids[1]),
        )
        connection.commit()

        delete_eye_photo_analysis(
            connection,
            analysis_id=analysis_id,
            workspace_id=workspace_id,
            project_root=tmp_path,
        )

        remaining_analysis = connection.execute(
            "SELECT id FROM analyses WHERE id = ?",
            (analysis_id,),
        ).fetchone()
        remaining_photos = connection.execute(
            "SELECT id FROM photos ORDER BY id",
        ).fetchall()
    finally:
        connection.close()

    assert remaining_analysis is None
    assert [int(row["id"]) for row in remaining_photos] == [photo_ids[1]]
    assert not (tmp_path / photo_paths[0]).exists()
    assert (tmp_path / photo_paths[1]).exists()
    assert not (tmp_path / photo_paths[2]).exists()


def test_eye_photo_analysis_delete_endpoint_removes_saved_analysis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called: dict[str, int] = {}

    def fake_delete_eye_photo_analysis(
        connection,
        *,
        analysis_id: int,
        workspace_id: int,
    ) -> None:
        called["analysis_id"] = analysis_id
        called["workspace_id"] = workspace_id

    monkeypatch.setattr(
        ai_routes,
        "delete_eye_photo_analysis",
        fake_delete_eye_photo_analysis,
    )
    client = TestClient(create_app())

    response = client.delete("/ai/eye-photos/analyses/12?workspace_id=3")

    assert response.status_code == 204
    assert response.content == b""
    assert called == {"analysis_id": 12, "workspace_id": 3}


def test_eye_photo_analysis_review_endpoint_accepts_professional_correction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_review_eye_photo_analysis(
        analysis_id: int,
        payload: EyePhotoAnalysisReviewRequest,
    ) -> EyePhotoAnalysisReviewResponse:
        assert analysis_id == 12
        assert payload.workspace_id == 3
        assert payload.review_status == EyePhotoReviewStatus.CORRECTED
        assert payload.human_corrected_eye_shape == "rejtett szemheju"
        assert payload.reviewer_notes == "Szakmai javitas."
        readiness = EyePhotoAnalysisStylingReadiness(
            analysis_id=analysis_id,
            workspace_id=payload.workspace_id,
            client_id=5,
            can_start_styling=True,
            decision_basis="human_corrected",
            effective_eye_shape=payload.human_corrected_eye_shape,
            review_status=payload.review_status,
            confidence=0.82,
            needs_new_photo=False,
            warnings=[],
            requires_caution=False,
            block_reason=None,
        )
        return EyePhotoAnalysisReviewResponse(
            analysis_id=analysis_id,
            workspace_id=payload.workspace_id,
            client_id=5,
            ai_suggested_eye_shape="mandula",
            human_corrected_eye_shape=payload.human_corrected_eye_shape,
            review_status=payload.review_status,
            reviewer_notes=payload.reviewer_notes,
            styling_readiness=readiness,
        )

    monkeypatch.setattr(ai_routes, "review_eye_photo_analysis", fake_review_eye_photo_analysis)
    client = TestClient(create_app())

    response = client.patch(
        "/ai/eye-photos/analyses/12/review",
        json={
            "workspace_id": 3,
            "review_status": "corrected",
            "human_corrected_eye_shape": "rejtett szemheju",
            "reviewer_notes": "Szakmai javitas.",
        },
    )

    assert response.status_code == 200
    assert response.json()["review_status"] == "corrected"
    assert response.json()["human_corrected_eye_shape"] == "rejtett szemheju"
    assert response.json()["styling_readiness"]["can_start_styling"] is True
    assert response.json()["styling_readiness"]["decision_basis"] == "human_corrected"
    assert response.json()["styling_readiness"]["effective_eye_shape"] == "rejtett szemheju"


def test_styling_recommendation_endpoint_returns_guide_based_response(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        _approve_guide_for_styling_recommendation(connection, "wide_set")
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="mandula",
            human_corrected_eye_shape="tavol ulo szem",
            review_status="corrected",
            confidence=0.7,
        )
    finally:
        connection.close()

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        response = client.post(
            f"/ai/eye-photos/analyses/{analysis_id}/styling-recommendations",
            json={"workspace_id": workspace_id},
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["decision_basis"] == "human_corrected"
    assert payload["effective_eye_shape"] == "tavol ulo szem"
    assert [item["styling"] for item in payload["recommendations"]] == [
        "Squirrel",
        "Doll",
    ]
    assert payload["source_pages"][0]["source_page"] >= 1
    assert payload["linked_knowledge_items"][0]["item_type"] == "curl_recommendation"


def test_lashmap_template_recommendation_ranks_matching_template_first(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)

    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        _approve_guide_for_styling_recommendation(connection, "wide_set")
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="mandula",
            human_corrected_eye_shape="tavol ulo szem",
            review_status="corrected",
            confidence=0.72,
        )

        result = create_lashmap_template_recommendations_for_analysis(
            connection,
            analysis_id=analysis_id,
            payload=LashmapTemplateRecommendationRequest(
                workspace_id=workspace_id,
                selected_styling="Squirrel",
            ),
        )
    finally:
        connection.close()

    assert result.status == LashmapTemplateRecommendationStatus.READY
    assert result.decision_basis == "human_corrected"
    assert result.recommendations
    first = result.recommendations[0]
    assert first.styling_type == StylingType.SQUIRREL
    assert first.eye_shape_type == "wide_set"
    assert first.score >= 100
    assert len(first.zones) == 4
    assert first.zones[0].start_percent == 0
    assert first.zones[-1].end_percent == 100
    assert first.warnings == [
        "Beepitett technikai sablon: kezi szakmai finomitas szukseges."
    ]


def test_lashmap_template_recommendation_endpoint_blocks_unready_analysis(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        _approve_guide_for_styling_recommendation(connection, "wide_set")
        analysis_id = _insert_analysis_row(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            ai_suggested_eye_shape="mandula",
            review_status="pending_review",
            confidence=0.4,
        )
    finally:
        connection.close()

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        response = client.post(
            f"/ai/eye-photos/analyses/{analysis_id}/lashmap-template-recommendations",
            json={"workspace_id": workspace_id, "selected_styling": "Squirrel"},
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "blocked"
    assert payload["recommendations"] == []
    assert payload["fallback_reason"] == "Analysis is waiting for professional review."


def test_eye_photo_validation_report_endpoint_returns_summary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        client_id = int(
            connection.execute("SELECT id FROM clients LIMIT 1").fetchone()["id"]
        )
        connection.execute(
            """
            INSERT INTO clients (workspace_id, name, email, phone, notes)
            VALUES (?, 'Endpoint Masik Vendeg', NULL, NULL, NULL)
            """,
            (workspace_id,),
        )
        other_client_id = int(
            connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        )
        connection.execute(
            """
            INSERT INTO analyses (
                workspace_id,
                client_id,
                status,
                confidence,
                ai_suggested_eye_shape,
                review_status,
                eye_features_json,
                warnings_json,
                needs_new_photo,
                retake_reasons_json
            )
            VALUES (?, ?, 'completed', 0.82, 'mandula', 'approved', '{}', '[]', 0, '[]')
            """,
            (workspace_id, client_id),
        )
        connection.execute(
            """
            INSERT INTO analyses (
                workspace_id,
                client_id,
                status,
                confidence,
                ai_suggested_eye_shape,
                review_status,
                eye_features_json,
                warnings_json,
                needs_new_photo,
                retake_reasons_json
            )
            VALUES (?, ?, 'completed', 0.52, 'kerek', 'pending_review', '{}', '[]', 0, '[]')
            """,
            (workspace_id, other_client_id),
        )
        connection.commit()
    finally:
        connection.close()

    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        response = client.get(
            "/ai/eye-photos/analyses/validation-report",
            params={"workspace_id": workspace_id, "client_id": client_id},
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["workspace_id"] == workspace_id
    assert payload["summary"]["total_analyses"] == 1
    assert payload["summary"]["approved_count"] == 1
    assert payload["summary"]["can_start_styling_count"] == 1
    assert payload["items"][0]["ai_suggested_eye_shape"] == "mandula szem"
    assert payload["items"][0]["decision_basis"] == "human_approved"


def test_ai_usage_summary_endpoint_returns_workspace_quota(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = f"sqlite:///{tmp_path / 'dreamlashes.sqlite3'}"
    initialize_database(database_url, seed_demo=True, project_root=tmp_path)
    connection = connect(database_url)
    try:
        workspace_id = int(
            connection.execute("SELECT id FROM workspaces LIMIT 1").fetchone()["id"]
        )
        create_ai_usage_event(
            connection,
            AIUsageCreate(
                workspace_id=workspace_id,
                feature=AIUsageFeature.EYE_PHOTO_ANALYSIS,
                status=AIUsageStatus.SUCCEEDED,
                model="gpt-5.4-mini",
                input_tokens=3_000,
                output_tokens=700,
                total_tokens=3_700,
                estimated_cost_usd=0.0054,
                credits_charged=2,
            ),
        )
    finally:
        connection.close()

    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("AI_MONTHLY_CREDIT_LIMIT", "5")
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        response = client.get(
            f"/ai/usage/workspaces/{workspace_id}/summary",
            params={"billing_month": current_billing_month()},
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    assert response.json() == {
        "workspace_id": workspace_id,
        "billing_month": current_billing_month(),
        "monthly_credit_limit": 5,
        "credits_used": 2,
        "credits_remaining": 3,
        "event_count": 1,
        "failed_event_count": 0,
        "estimated_cost_usd": 0.0054,
    }


def test_ai_smoke_test_endpoint_returns_503_without_backend_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        response = client.post("/ai/smoke-test", json={"prompt": "Teszt"})
    finally:
        get_settings.cache_clear()

    assert response.status_code == 503
    assert "OpenAI API key" in response.json()["detail"]
