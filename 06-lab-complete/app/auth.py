"""API key dependency for protected agent endpoints."""
import hmac

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader
from starlette import status

from app.config import settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_api_key(api_key: str | None = Security(api_key_header)) -> str:
    """Return the configured key or reject the request with HTTP 401."""
    configured_key = settings.agent_api_key
    if not configured_key or not api_key or not hmac.compare_digest(api_key, configured_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    return api_key
