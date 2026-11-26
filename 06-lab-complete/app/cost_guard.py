"""Redis-backed daily LLM budget guard."""
import time

import redis
from fastapi import HTTPException
from starlette import status

from app.config import settings
from app.redis_client import r

PRICE_INPUT_PER_1K = 0.00015
PRICE_OUTPUT_PER_1K = 0.0006


def _budget_key() -> str:
    day = time.strftime("%Y-%m-%d", time.gmtime())
    return f"llm-cost:daily:{day}"


def check_budget() -> None:
    """Reject requests once the accumulated daily cost reaches its budget."""
    try:
        spent = float(r.get(_budget_key()) or 0.0)
    except redis.RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cost guard storage is unavailable",
        ) from exc

    if spent >= settings.daily_budget_usd:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Daily LLM budget exceeded",
        )


def record_cost(input_tokens: int, output_tokens: int) -> float:
    """Add estimated token cost to Redis and return the cost of this request."""
    cost = (
        max(0, input_tokens) / 1000 * PRICE_INPUT_PER_1K
        + max(0, output_tokens) / 1000 * PRICE_OUTPUT_PER_1K
    )
    try:
        key = _budget_key()
        r.incrbyfloat(key, cost)
        r.expire(key, 2 * 24 * 60 * 60)
    except redis.RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cost guard storage is unavailable",
        ) from exc
    return cost
