
from bson import ObjectId
from bson.errors import InvalidId
import jwt

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.jwt import decode_access_token
from app.core.permissions import (
    ROLE_COMPANY_ADMIN,
    ROLE_SUPER_ADMIN,
    ensure_company_access,
    normalize_role,
    validate_user_and_company,
)
from app.database import database
from app.services.auth_service import public_user


bearer_scheme = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
):
    token = credentials.credentials

    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")

        if not user_id:
            raise ValueError("User ID missing")

        object_id = ObjectId(user_id)

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="JWT token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    except (jwt.InvalidTokenError, ValueError, InvalidId):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid JWT token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = await database.users.find_one({"_id": object_id})

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Check token version
    if payload.get("token_version", 0) != user.get("token_version", 0):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has expired or been revoked. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Validate account and company
    normalized_role = await validate_user_and_company(
        user,
        database,
    )

    # Return public user information
    current_user = public_user(user)

    # Always return the normalized role
    current_user["role"] = normalized_role

    return current_user


def require_roles(*allowed_roles):
    normalized_allowed_roles = {
        normalize_role(role) for role in allowed_roles
    }

    async def role_checker(
        current_user=Depends(get_current_user),
    ):
        current_role = normalize_role(current_user.get("role"))

        if current_role not in normalized_allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to access this resource.",
            )

        return current_user

    return role_checker


async def require_company_access(
    company_id: str,
    current_user=Depends(
        require_roles(
            ROLE_SUPER_ADMIN,
            ROLE_COMPANY_ADMIN,
        )
    ),
):
    ensure_company_access(company_id, current_user)

    return current_user
