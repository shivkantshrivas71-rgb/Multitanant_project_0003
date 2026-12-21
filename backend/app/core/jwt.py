from datetime import datetime, timedelta, timezone

import jwt

from app.config import settings


def create_access_token(
    user_id: str,
    role: str | None = None,
    tenant_id: str | None = None,
    token_version: int = 0,
) -> str:
    now = datetime.now(timezone.utc)

    payload = {
        "token_type": "access",
        "sub": user_id,
        "user_id": user_id,
        "token_version": token_version,
        "iat": now,
        "exp": now + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        ),
    }

    if role is not None:
        payload["role"] = role
    if tenant_id is not None:
        payload["tenant_id"] = tenant_id

    return jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> dict:
    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
        options={"require": ["sub", "exp", "iat", "token_type"]},
    )

    if payload.get("token_type") != "access":
        raise jwt.InvalidTokenError("Invalid token type.")

    return payload
