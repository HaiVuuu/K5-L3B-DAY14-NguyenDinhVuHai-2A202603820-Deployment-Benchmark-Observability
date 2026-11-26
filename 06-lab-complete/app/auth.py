"""
API Key authentication (tiêu chí 6).
"""
import hmac

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

from app.config import settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_api_key(api_key: str | None = Security(api_key_header)) -> str:
    """Kiểm tra header X-API-Key khớp với AGENT_API_KEY; thiếu/sai trả 401."""
    if not settings.agent_api_key or not api_key:
        raise HTTPException(status_code=401, detail="Missing or invalid API key")
    if not hmac.compare_digest(api_key, settings.agent_api_key):
        raise HTTPException(status_code=401, detail="Missing or invalid API key")
    return api_key
