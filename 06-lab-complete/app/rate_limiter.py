"""Redis-backed sliding-window rate limit shared by every API worker."""
import hashlib
import uuid

import redis
from fastapi import HTTPException
from starlette import status

from app.config import settings
from app.redis_client import r

WINDOW_SECONDS = 60

_SLIDING_WINDOW = """
local clock = redis.call('TIME')
local now = tonumber(clock[1]) + tonumber(clock[2]) / 1000000
local window = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
local count = redis.call('ZCARD', KEYS[1])
if count >= limit then
    local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
    local retry_after = math.max(1, math.ceil(window - (now - tonumber(oldest[2]))))
    return {0, retry_after}
end
redis.call('ZADD', KEYS[1], now, ARGV[3])
redis.call('EXPIRE', KEYS[1], window + 1)
return {1, 0}
"""


def check_rate_limit(key: str) -> None:
    """Allow at most the configured number of requests per API key per minute."""
    key_digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    redis_key = f"rate-limit:{key_digest}"
    try:
        allowed, retry_after = r.eval(
            _SLIDING_WINDOW,
            1,
            redis_key,
            WINDOW_SECONDS,
            settings.rate_limit_per_minute,
            uuid.uuid4().hex,
        )
    except redis.RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Rate limit storage is unavailable",
        ) from exc

    if not int(allowed):
        retry_after = max(1, int(retry_after))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(retry_after)},
        )
