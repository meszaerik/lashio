from fastapi import APIRouter, HTTPException

from app.ai_usage import summarize_ai_usage
from app.ai import (
    AIConfigurationError,
    AIRequestError,
    AISmokeTestRequest,
    AISmokeTestResult,
    AITimeoutError,
    run_ai_smoke_test,
)
from app.ai_pdf import PDFPageAnalysisNotFoundError, run_pdf_page_analysis
from app.database import connect
from app.models import (
    AIPDFPageAnalysisRequest,
    AIPDFPageAnalysisResponse,
    AIUsageSummary,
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
