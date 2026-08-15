from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status

from app.ai_usage import summarize_ai_usage
from app.ai import (
    AIConfigurationError,
    AIRequestError,
    AISmokeTestRequest,
    AISmokeTestResult,
    AITimeoutError,
    run_ai_smoke_test,
)
from app.ai_eye import (
    EyePhotoAnalysisNotFoundError,
    EyePhotoAnalysisInputError,
    EyePhotoUpload,
    create_manual_eye_photo_analysis,
    delete_eye_photo_analysis,
    get_eye_photo_analysis_detail,
    get_eye_photo_analysis_styling_readiness,
    get_eye_photo_validation_report,
    review_eye_photo_analysis,
    run_eye_photo_analysis,
)
from app.ai_pdf import PDFPageAnalysisNotFoundError, run_pdf_page_analysis
from app.database import connect
from app.models import (
    AIEyePhotoAnalysisRequest,
    AIEyePhotoAnalysisResponse,
    AIPDFPageAnalysisRequest,
    AIPDFPageAnalysisResponse,
    AIUsageSummary,
    EyePhotoAnalysisReviewRequest,
    EyePhotoAnalysisReviewResponse,
    EyePhotoAnalysisStylingReadiness,
    EyePhotoAnalysisDetailResponse,
    EyePhotoValidationReport,
    LashmapDraftRequest,
    LashmapDraftResponse,
    LashmapTemplateRecommendationRequest,
    LashmapTemplateRecommendationResponse,
    ManualEyePhotoAnalysisRequest,
    StylingRecommendationRequest,
    StylingRecommendationResponse,
)
from app.lashmap_drafts import (
    LashmapDraftInputError,
    create_lashmap_draft_for_analysis,
)
from app.styling_recommendations import (
    create_styling_recommendations_for_analysis,
)
from app.template_recommendations import (
    create_lashmap_template_recommendations_for_analysis,
)


router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/smoke-test", response_model=AISmokeTestResult)
def create_ai_smoke_test(payload: AISmokeTestRequest) -> AISmokeTestResult:
    try:
        return run_ai_smoke_test(payload.prompt)
    except AIConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AITimeoutError as exc:
        raise HTTPException(status_code=504, detail=exc.public_message) from exc
    except AIRequestError as exc:
        raise HTTPException(status_code=502, detail=exc.public_message) from exc


@router.post(
    "/pdf-pages/{rendered_page_id}/analyze",
    response_model=AIPDFPageAnalysisResponse,
)
def create_pdf_page_analysis(
    rendered_page_id: int,
    payload: AIPDFPageAnalysisRequest,
) -> AIPDFPageAnalysisResponse:
    try:
        return run_pdf_page_analysis(rendered_page_id, payload)
    except PDFPageAnalysisNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AIConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AITimeoutError as exc:
        raise HTTPException(status_code=504, detail=exc.public_message) from exc
    except AIRequestError as exc:
        raise HTTPException(status_code=502, detail=exc.public_message) from exc


@router.post(
    "/eye-photos/analyze",
    response_model=AIEyePhotoAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_eye_photo_analysis(
    workspace_id: Annotated[int, Form(ge=1)],
    client_id: Annotated[int, Form(ge=1)],
    full_face_photo: Annotated[UploadFile, File()],
    eye_closeup_photo: Annotated[UploadFile, File()],
    side_profile_photo: Annotated[UploadFile | None, File()] = None,
    user_id: Annotated[int | None, Form(ge=1)] = None,
    image_detail: Annotated[
        Literal["low", "high", "auto", "original"],
        Form(),
    ] = "high",
) -> AIEyePhotoAnalysisResponse:
    payload = AIEyePhotoAnalysisRequest(
        workspace_id=workspace_id,
        client_id=client_id,
        user_id=user_id,
        image_detail=image_detail,
    )
    try:
        return run_eye_photo_analysis(
            payload,
            EyePhotoUpload(
                filename=full_face_photo.filename or "full-face",
                content_type=full_face_photo.content_type,
                content=await full_face_photo.read(),
            ),
            EyePhotoUpload(
                filename=eye_closeup_photo.filename or "eye-closeup",
                content_type=eye_closeup_photo.content_type,
                content=await eye_closeup_photo.read(),
            ),
            EyePhotoUpload(
                filename=side_profile_photo.filename or "side-profile",
                content_type=side_profile_photo.content_type,
                content=await side_profile_photo.read(),
            )
            if side_profile_photo is not None
            else None,
        )
    except EyePhotoAnalysisInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except AIConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AITimeoutError as exc:
        raise HTTPException(status_code=504, detail=exc.public_message) from exc
    except AIRequestError as exc:
        raise HTTPException(status_code=502, detail=exc.public_message) from exc


@router.post(
    "/eye-photos/analyses/manual",
    response_model=EyePhotoAnalysisDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_manual_eye_photo_analysis_endpoint(
    payload: ManualEyePhotoAnalysisRequest,
) -> EyePhotoAnalysisDetailResponse:
    try:
        return create_manual_eye_photo_analysis(payload)
    except EyePhotoAnalysisInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.patch(
    "/eye-photos/analyses/{analysis_id}/review",
    response_model=EyePhotoAnalysisReviewResponse,
)
def patch_eye_photo_analysis_review(
    analysis_id: int,
    payload: EyePhotoAnalysisReviewRequest,
) -> EyePhotoAnalysisReviewResponse:
    try:
        return review_eye_photo_analysis(analysis_id, payload)
    except EyePhotoAnalysisNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except EyePhotoAnalysisInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete(
    "/eye-photos/analyses/{analysis_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_eye_photo_analysis_endpoint(
    analysis_id: int,
    workspace_id: int = Query(ge=1),
) -> None:
    connection = connect()
    try:
        try:
            delete_eye_photo_analysis(
                connection,
                analysis_id=analysis_id,
                workspace_id=workspace_id,
            )
        except EyePhotoAnalysisNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        connection.close()


@router.get(
    "/eye-photos/analyses/validation-report",
    response_model=EyePhotoValidationReport,
)
def get_eye_photo_validation_report_endpoint(
    workspace_id: int = Query(ge=1),
    client_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
) -> EyePhotoValidationReport:
    connection = connect()
    try:
        return get_eye_photo_validation_report(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            limit=limit,
        )
    finally:
        connection.close()


@router.get(
    "/eye-photos/analyses/{analysis_id}",
    response_model=EyePhotoAnalysisDetailResponse,
)
def get_eye_photo_analysis_detail_endpoint(
    analysis_id: int,
    workspace_id: int = Query(ge=1),
) -> EyePhotoAnalysisDetailResponse:
    connection = connect()
    try:
        try:
            return get_eye_photo_analysis_detail(
                connection,
                analysis_id=analysis_id,
                workspace_id=workspace_id,
            )
        except EyePhotoAnalysisNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        connection.close()


@router.get(
    "/eye-photos/analyses/{analysis_id}/styling-readiness",
    response_model=EyePhotoAnalysisStylingReadiness,
)
def get_eye_photo_styling_readiness(
    analysis_id: int,
    workspace_id: int = Query(ge=1),
) -> EyePhotoAnalysisStylingReadiness:
    connection = connect()
    try:
        try:
            return get_eye_photo_analysis_styling_readiness(
                connection,
                analysis_id=analysis_id,
                workspace_id=workspace_id,
            )
        except EyePhotoAnalysisNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        connection.close()


@router.post(
    "/eye-photos/analyses/{analysis_id}/styling-recommendations",
    response_model=StylingRecommendationResponse,
)
def post_eye_photo_styling_recommendations(
    analysis_id: int,
    payload: StylingRecommendationRequest,
) -> StylingRecommendationResponse:
    connection = connect()
    try:
        try:
            return create_styling_recommendations_for_analysis(
                connection,
                analysis_id=analysis_id,
                payload=payload,
            )
        except EyePhotoAnalysisNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        connection.close()


@router.post(
    "/eye-photos/analyses/{analysis_id}/lashmap-draft",
    response_model=LashmapDraftResponse,
)
def post_eye_photo_lashmap_draft(
    analysis_id: int,
    payload: LashmapDraftRequest,
) -> LashmapDraftResponse:
    connection = connect()
    try:
        try:
            return create_lashmap_draft_for_analysis(
                connection,
                analysis_id=analysis_id,
                payload=payload,
            )
        except EyePhotoAnalysisNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except LashmapDraftInputError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        connection.close()


@router.post(
    "/eye-photos/analyses/{analysis_id}/lashmap-template-recommendations",
    response_model=LashmapTemplateRecommendationResponse,
)
def post_eye_photo_lashmap_template_recommendations(
    analysis_id: int,
    payload: LashmapTemplateRecommendationRequest,
) -> LashmapTemplateRecommendationResponse:
    connection = connect()
    try:
        try:
            return create_lashmap_template_recommendations_for_analysis(
                connection,
                analysis_id=analysis_id,
                payload=payload,
            )
        except EyePhotoAnalysisNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        connection.close()


@router.get(
    "/usage/workspaces/{workspace_id}/summary",
    response_model=AIUsageSummary,
)
def get_ai_usage_summary(
    workspace_id: int,
    billing_month: str | None = None,
) -> AIUsageSummary:
    connection = connect()
    try:
        return summarize_ai_usage(
            connection,
            workspace_id=workspace_id,
            billing_month=billing_month,
        )
    finally:
        connection.close()
