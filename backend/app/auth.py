import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, field_validator

from app.database import verify_invite_code, create_token
from app.rate_limit import limiter

router = APIRouter(prefix="/api/auth", tags=["auth"])


class VerifyRequest(BaseModel):
    invite_code: str

    @field_validator("invite_code")
    @classmethod
    def validate_invite_code(cls, v: str) -> str:
        if len(v) > 50:
            raise ValueError("Invite code must be 50 characters or fewer")
        if not re.match(r"^[a-zA-Z0-9]+$", v):
            raise ValueError("Invite code must be alphanumeric")
        return v


@router.post("/verify")
@limiter.limit("5/minute")
async def verify(request: Request, body: VerifyRequest):
    if not await verify_invite_code(body.invite_code):
        raise HTTPException(status_code=401, detail="Invalid invite code")

    token_id = secrets.token_hex(32)  # 256-bit token
    expires_at = (
        datetime.now(timezone.utc) + timedelta(hours=24)
    ).isoformat()

    token_data = await create_token(token_id, body.invite_code, expires_at)

    return {"token": token_data["id"], "expires_at": token_data["expires_at"]}
