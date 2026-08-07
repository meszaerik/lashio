from datetime import datetime, timezone
import json
from sqlite3 import Connection
from typing import Any, NamedTuple

from app.config import get_settings
from app.models import (
    AIUsageCreate,
    AIUsageEvent,
    AIUsageFeature,
    AIUsageStatus,
    AIUsageSummary,
)


class ModelTokenPrice(NamedTuple):
    input_per_1m: float
    cached_input_per_1m: float
    output_per_1m: float


MODEL_TOKEN_PRICES_USD_PER_1M: dict[str, ModelTokenPrice] = {
    "gpt-5.5": ModelTokenPrice(input_per_1m=5.00, cached_input_per_1m=0.50, output_per_1m=30.00),
    "gpt-5.4": ModelTokenPrice(input_per_1m=2.50, cached_input_per_1m=0.25, output_per_1m=15.00),
    "gpt-5.4-mini": ModelTokenPrice(input_per_1m=0.75, cached_input_per_1m=0.075, output_per_1m=4.50),
    "gpt-5.4-nano": ModelTokenPrice(input_per_1m=0.20, cached_input_per_1m=0.02, output_per_1m=1.25),
}

AI_FEATURE_CREDIT_COSTS: dict[AIUsageFeature, int] = {
    AIUsageFeature.SMOKE_TEST: 0,
    AIUsageFeature.PDF_PAGE_ANALYSIS: 2,
    AIUsageFeature.EYE_PHOTO_ROLE_VALIDATION: 0,
    AIUsageFeature.EYE_PHOTO_ANALYSIS: 2,
    AIUsageFeature.STYLING_RECOMMENDATION: 1,
    AIUsageFeature.LASHMAP_GENERATION: 1,
}


def current_billing_month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def estimate_ai_cost_usd(
    *,
    model: str,
    input_tokens: int = 0,
    cached_input_tokens: int = 0,
    output_tokens: int = 0,
) -> float:
    prices = MODEL_TOKEN_PRICES_USD_PER_1M.get(model)
    if prices is None:
        return 0

    cached_tokens = min(cached_input_tokens, input_tokens)
    uncached_input_tokens = max(input_tokens - cached_tokens, 0)
    cost = (
        (uncached_input_tokens * prices.input_per_1m)
        + (cached_tokens * prices.cached_input_per_1m)
        + (output_tokens * prices.output_per_1m)
    ) / 1_000_000
    return round(cost, 6)


def credit_cost_for_feature(feature: AIUsageFeature, status: AIUsageStatus) -> int:
    if status != AIUsageStatus.SUCCEEDED:
        return 0
    return AI_FEATURE_CREDIT_COSTS[feature]


def create_ai_usage_event(
    connection: Connection,
    payload: AIUsageCreate,
) -> AIUsageEvent:
    metadata_json = json.dumps(payload.metadata, ensure_ascii=True, sort_keys=True)
    connection.execute(
        """
        INSERT INTO ai_usage_events (
            workspace_id,
            user_id,
            feature,
            model,
            input_tokens,
            cached_input_tokens,
            output_tokens,
            total_tokens,
            estimated_cost_usd,
            credits_charged,
            status,
            error_message,
            metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payload.workspace_id,
            payload.user_id,
            payload.feature.value,
            payload.model,
            payload.input_tokens,
            payload.cached_input_tokens,
            payload.output_tokens,
            payload.total_tokens,
            payload.estimated_cost_usd,
            payload.credits_charged,
            payload.status.value,
            payload.error_message,
            metadata_json,
        ),
    )
    connection.commit()
    row = connection.execute(
        """
        SELECT *
        FROM ai_usage_events
        WHERE id = last_insert_rowid()
        """
    ).fetchone()
    if row is None:
        raise ValueError("AI usage event was not created.")
    return _row_to_ai_usage_event(row)


def summarize_ai_usage(
    connection: Connection,
    *,
    workspace_id: int,
    billing_month: str | None = None,
    monthly_credit_limit: int | None = None,
) -> AIUsageSummary:
    resolved_month = billing_month or current_billing_month()
    resolved_limit = (
        monthly_credit_limit
        if monthly_credit_limit is not None
        else get_settings().ai_monthly_credit_limit
    )
    row = connection.execute(
        """
        SELECT
            COALESCE(SUM(credits_charged), 0) AS credits_used,
            COUNT(*) AS event_count,
            COALESCE(SUM(CASE WHEN status = ? THEN 1 ELSE 0 END), 0) AS failed_event_count,
            COALESCE(SUM(estimated_cost_usd), 0) AS estimated_cost_usd
        FROM ai_usage_events
        WHERE workspace_id = ?
          AND strftime('%Y-%m', created_at) = ?
        """,
        (AIUsageStatus.FAILED.value, workspace_id, resolved_month),
    ).fetchone()
    credits_used = int(row["credits_used"] or 0)
    return AIUsageSummary(
        workspace_id=workspace_id,
        billing_month=resolved_month,
        monthly_credit_limit=resolved_limit,
        credits_used=credits_used,
        credits_remaining=max(resolved_limit - credits_used, 0),
        event_count=int(row["event_count"] or 0),
        failed_event_count=int(row["failed_event_count"] or 0),
        estimated_cost_usd=round(float(row["estimated_cost_usd"] or 0), 6),
    )


def _row_to_ai_usage_event(row: Any) -> AIUsageEvent:
    return AIUsageEvent(
        id=int(row["id"]),
        workspace_id=row["workspace_id"],
        user_id=row["user_id"],
        feature=AIUsageFeature(str(row["feature"])),
        model=str(row["model"]),
        input_tokens=int(row["input_tokens"]),
        cached_input_tokens=int(row["cached_input_tokens"]),
        output_tokens=int(row["output_tokens"]),
        total_tokens=int(row["total_tokens"]),
        estimated_cost_usd=float(row["estimated_cost_usd"]),
        credits_charged=int(row["credits_charged"]),
        status=AIUsageStatus(str(row["status"])),
        error_message=row["error_message"],
        metadata=json.loads(str(row["metadata_json"])),
        created_at=str(row["created_at"]),
    )
