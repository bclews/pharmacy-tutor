from datetime import datetime, timezone

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.database import get_token

_bearer_scheme = HTTPBearer(auto_error=False)


async def require_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> dict:
    """FastAPI dependency that validates Bearer token auth.

    Returns the token row dict on success, raises 401 otherwise.
    """
    if credentials is None:
        raise HTTPException(status_code=401, detail="Missing authorization header")

    token_data = await get_token(credentials.credentials)
    if token_data is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    # Check expiry (Step 2's get_token doesn't filter by expiry)
    expires_at = datetime.fromisoformat(token_data["expires_at"])
    if expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    return token_data
