from collections.abc import Callable
import re
from typing import Any, TypeVar

from pydantic import BaseModel, Field

from app.ai_usage import (
    create_ai_usage_event,
    credit_cost_for_feature,
    estimate_ai_cost_usd,
)
from app.config import get_settings
from app.database import connect
from app.models import AIUsageContext, AIUsageCreate, AIUsageStatus


try:
    from openai import APIConnectionError, APIError, APITimeoutError, OpenAI
except ImportError:  # pragma: no cover - exercised through configuration checks
    APIConnectionError = None  # type: ignore[assignment]
    APIError = None  # type: ignore[assignment]
    APITimeoutError = None  # type: ignore[assignment]
    OpenAI = None  # type: ignore[assignment]


StructuredResponseT = TypeVar("StructuredResponseT", bound=BaseModel)
AIUserContent = str | list[dict[str, Any]]


class AIConfigurationError(RuntimeError):
    pass


class AIRequestError(RuntimeError):
    def __init__(self, public_message: str) -> None:
        super().__init__(public_message)
        self.public_message = public_message


class AITimeoutError(AIRequestError):
    pass


class AIResponseValidationError(AIRequestError):
    pass


class AISmokeTestRequest(BaseModel):
    prompt: str = Field(
        default="Adj vissza rovid strukturalt valaszt a Dreamlashes AI integracio tesztjere.",
        min_length=1,
        max_length=500,
    )


class AISmokeTestResult(BaseModel):
    answer: str = Field(min_length=1)
    checklist: list[str] = Field(min_length=1, max_length=5)
    confidence: float = Field(ge=0, le=1)


class AIClient:
    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        openai_client: Any | None = None,
    ) -> None:
        settings = get_settings()
        self.model = model or settings.openai_model
        self.timeout_seconds = timeout_seconds or settings.openai_timeout_seconds
        if openai_client is not None:
            self._client = openai_client
            return

        resolved_api_key = api_key or settings.openai_api_key
        if not resolved_api_key:
            raise AIConfigurationError("OpenAI API key is not configured on the backend.")
        if OpenAI is None:
            raise AIConfigurationError(
                "OpenAI Python SDK is not installed. Run backend dependency installation first."
            )

        self._client = OpenAI(api_key=resolved_api_key, timeout=self.timeout_seconds)

    def parse_structured_response(
        self,
        *,
        response_model: type[StructuredResponseT],
        system_prompt: str,
        user_prompt: AIUserContent,
        usage_context: AIUsageContext | None = None,
    ) -> StructuredResponseT:
        response: Any | None = None
        try:
            response = self._client.responses.parse(
                model=self.model,
                input=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                text_format=response_model,
            )
        except Exception as exc:
            mapped_error = self._map_public_error(exc)
            self._record_usage(
                usage_context,
                response=None,
                status=AIUsageStatus.FAILED,
                error_message=_error_message(mapped_error),
            )
            raise mapped_error from exc

        parsed_response = getattr(response, "output_parsed", None)
        if not isinstance(parsed_response, response_model):
            error = AIResponseValidationError(
                "OpenAI returned an invalid structured response."
            )
            self._record_usage(
                usage_context,
                response=response,
                status=AIUsageStatus.FAILED,
                error_message=error.public_message,
            )
            raise error
        self._record_usage(
            usage_context,
            response=response,
            status=AIUsageStatus.SUCCEEDED,
            error_message=None,
        )
        return parsed_response

    def _map_public_error(self, exc: Exception) -> Exception:
        if _is_openai_exception(exc, APITimeoutError):
            return AITimeoutError("OpenAI request timed out.")
        if _is_openai_exception(exc, APIConnectionError):
            return AIRequestError("Could not connect to OpenAI.")
        if _is_openai_exception(exc, APIError):
            return AIRequestError(_public_openai_api_error_message(exc))
        return exc

    def _record_usage(
        self,
        usage_context: AIUsageContext | None,
        *,
        response: Any | None,
        status: AIUsageStatus,
        error_message: str | None,
    ) -> None:
        if usage_context is None:
            return

        token_usage = _extract_token_usage(response)
        payload = AIUsageCreate(
            workspace_id=usage_context.workspace_id,
            user_id=usage_context.user_id,
            feature=usage_context.feature,
            model=self.model,
            input_tokens=token_usage["input_tokens"],
            cached_input_tokens=token_usage["cached_input_tokens"],
            output_tokens=token_usage["output_tokens"],
            total_tokens=token_usage["total_tokens"],
            estimated_cost_usd=estimate_ai_cost_usd(
                model=self.model,
                input_tokens=token_usage["input_tokens"],
                cached_input_tokens=token_usage["cached_input_tokens"],
                output_tokens=token_usage["output_tokens"],
            ),
            credits_charged=credit_cost_for_feature(usage_context.feature, status),
            status=status,
            error_message=error_message,
            metadata=usage_context.metadata,
        )
        connection = connect()
        try:
            create_ai_usage_event(connection, payload)
        finally:
            connection.close()

    def _raise_public_error(self, exc: Exception) -> None:
        mapped_error = self._map_public_error(exc)
        if mapped_error is exc:
            raise exc
        raise mapped_error from exc


def _extract_token_usage(response: Any | None) -> dict[str, int]:
    usage = getattr(response, "usage", None) if response is not None else None
    input_tokens = _get_usage_int(usage, "input_tokens")
    output_tokens = _get_usage_int(usage, "output_tokens")
    total_tokens = _get_usage_int(usage, "total_tokens")
    cached_input_tokens = _get_nested_usage_int(
        usage,
        parent_names=("input_tokens_details", "prompt_tokens_details"),
        child_name="cached_tokens",
    )
    if total_tokens == 0:
        total_tokens = input_tokens + output_tokens
    return {
        "input_tokens": input_tokens,
        "cached_input_tokens": cached_input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
    }


def _get_usage_int(usage: Any, name: str) -> int:
    if usage is None:
        return 0
    if isinstance(usage, dict):
        value = usage.get(name, 0)
    else:
        value = getattr(usage, name, 0)
    return int(value or 0)


def _get_nested_usage_int(
    usage: Any,
    *,
    parent_names: tuple[str, ...],
    child_name: str,
) -> int:
    if usage is None:
        return 0
    for parent_name in parent_names:
        if isinstance(usage, dict):
            parent = usage.get(parent_name)
        else:
            parent = getattr(usage, parent_name, None)
        if parent is None:
            continue
        if isinstance(parent, dict):
            value = parent.get(child_name, 0)
        else:
            value = getattr(parent, child_name, 0)
        if value:
            return int(value)
    return 0


def _error_message(exc: Exception) -> str:
    if isinstance(exc, AIRequestError):
        return exc.public_message
    return str(exc) or "Unexpected AI request error."


def _is_openai_exception(exc: Exception, exception_class: type[Exception] | None) -> bool:
    return exception_class is not None and isinstance(exc, exception_class)


def _public_openai_api_error_message(exc: Exception) -> str:
    status_code = _openai_error_status_code(exc)
    error_code = _openai_error_field(exc, "code")
    error_type = _openai_error_field(exc, "type")
    error_message = _sanitize_openai_error_message(_openai_error_message(exc))

    if status_code == 401:
        return "OpenAI rejected the backend API key. Create or configure a valid API key."
    if status_code == 403:
        return (
            "OpenAI denied access to the selected model or project. "
            "Check the API key project and model access."
        )
    if status_code == 404:
        return (
            "OpenAI could not find the selected model or endpoint. "
            "Check OPENAI_EYE_PHOTO_ANALYSIS_MODEL."
        )
    if status_code == 429 and error_code == "insufficient_quota":
        return "OpenAI quota or credits are not available for this project."
    if status_code == 429:
        return "OpenAI rate limit reached. Try again shortly."
    if status_code is not None and status_code >= 500:
        return "OpenAI returned an upstream service error. Try again shortly."
    if status_code == 400:
        return _append_openai_detail("OpenAI rejected the analysis request.", error_message)

    label_parts = [
        part
        for part in (
            f"status {status_code}" if status_code is not None else None,
            f"code {error_code}" if error_code else None,
            f"type {error_type}" if error_type else None,
        )
        if part is not None
    ]
    base_message = "OpenAI request failed."
    if label_parts:
        base_message = f"{base_message} ({', '.join(label_parts)})"
    return _append_openai_detail(base_message, error_message)


def _append_openai_detail(base_message: str, detail: str | None) -> str:
    if not detail:
        return base_message
    return f"{base_message} {detail}"


def _openai_error_status_code(exc: Exception) -> int | None:
    status_code = getattr(exc, "status_code", None)
    if isinstance(status_code, int):
        return status_code
    response = getattr(exc, "response", None)
    response_status = getattr(response, "status_code", None)
    if isinstance(response_status, int):
        return response_status
    return None


def _openai_error_field(exc: Exception, field_name: str) -> str | None:
    direct_value = getattr(exc, field_name, None)
    if isinstance(direct_value, str) and direct_value:
        return direct_value

    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        error_body = body.get("error")
        if isinstance(error_body, dict):
            value = error_body.get(field_name)
            if isinstance(value, str) and value:
                return value
        value = body.get(field_name)
        if isinstance(value, str) and value:
            return value
    return None


def _openai_error_message(exc: Exception) -> str | None:
    direct_message = getattr(exc, "message", None)
    if isinstance(direct_message, str) and direct_message:
        return direct_message

    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        error_body = body.get("error")
        if isinstance(error_body, dict):
            message = error_body.get("message")
            if isinstance(message, str) and message:
                return message
        message = body.get("message")
        if isinstance(message, str) and message:
            return message

    message = str(exc)
    return message or None


def _sanitize_openai_error_message(message: str | None) -> str | None:
    if not message:
        return None
    sanitized = re.sub(r"sk-[A-Za-z0-9_-]+", "sk-***", message)
    sanitized = " ".join(sanitized.split())
    if len(sanitized) > 240:
        sanitized = sanitized[:237].rstrip() + "..."
    return sanitized


def create_ai_client() -> AIClient:
    return AIClient()


def run_ai_smoke_test(
    prompt: str,
    *,
    client_factory: Callable[[], AIClient] = create_ai_client,
) -> AISmokeTestResult:
    client = client_factory()
    return client.parse_structured_response(
        response_model=AISmokeTestResult,
        system_prompt=(
            "Te a Dreamlashes ONE backend AI integracios smoke tesztje vagy. "
            "Adj rovid, magyar, strukturalt valaszt."
        ),
        user_prompt=prompt,
    )
