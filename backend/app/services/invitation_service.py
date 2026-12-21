"""Company Admin invitations (MongoDB collection: `invitations`).

Security:
- Raw token sirf email link me jata hai. Database me sirf uska SHA-256 hash save hota hai.
- Role hamesha server par invitation se decide hota hai, client se kabhi nahi.
"""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from fastapi import HTTPException, status

from app.config import settings
from app.core.permissions import (
    ROLE_COMPANY_ADMIN,
    ROLE_SUPER_ADMIN,
    ensure_company_active,
    normalize_role,
)
from app.database import database

INVITATION_STATUS_PENDING = "pending"
INVITATION_STATUS_ACCEPTED = "accepted"
INVITATION_STATUS_REVOKED = "revoked"

DEFAULT_FRONTEND_URL = "http://localhost:5173"
DEFAULT_INVITATION_EXPIRE_HOURS = 72


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def hash_invite_token(token: str) -> str:
    return hashlib.sha256(token.strip().encode("utf-8")).hexdigest()


def build_invite_link(token: str, email: str) -> str:
    frontend_url = str(
        getattr(settings, "FRONTEND_URL", "") or DEFAULT_FRONTEND_URL
    ).rstrip("/")
    query = urlencode({"token": token, "email": email})
    return f"{frontend_url}/accept-invite?{query}"


def _company_name(company: dict) -> str:
    return (
        company.get("name")
        or company.get("company_name")
        or company.get("title")
        or "Your Company"
    )


async def create_company_admin_invitation(
    company_id: str,
    email: str,
    invited_by: str | None = None,
) -> dict:
    """Create a new Company Admin invitation and return the invite link.

    Same email + company ke purane pending invites revoke ho jate hain,
    taaki sirf latest link kaam kare.
    """
    company = await ensure_company_active(str(company_id), database)
    normalized_email = email.lower().strip()

    existing_user = await database.users.find_one({"email": normalized_email})
    if existing_user and normalize_role(existing_user.get("role")) == ROLE_SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A Super Admin account cannot be invited as a Company Admin.",
        )

    # create_index idempotent hai: index pehle se ho to kuch nahi karta
    await database.invitations.create_index("token_hash", unique=True)

    now = _utc_now()
    await database.invitations.update_many(
        {
            "email": normalized_email,
            "company_id": company["_id"],
            "status": INVITATION_STATUS_PENDING,
        },
        {"$set": {"status": INVITATION_STATUS_REVOKED, "updated_at": now}},
    )

    token = secrets.token_urlsafe(32)
    expire_hours = int(
        getattr(settings, "INVITATION_EXPIRE_HOURS", DEFAULT_INVITATION_EXPIRE_HOURS)
        or DEFAULT_INVITATION_EXPIRE_HOURS
    )
    expires_at = now + timedelta(hours=expire_hours)

    result = await database.invitations.insert_one({
        "email": normalized_email,
        "company_id": company["_id"],
        "role": ROLE_COMPANY_ADMIN,
        "token_hash": hash_invite_token(token),
        "status": INVITATION_STATUS_PENDING,
        "invited_by": invited_by,
        "expires_at": expires_at,
        "created_at": now,
        "updated_at": now,
    })

    return {
        "invitation_id": str(result.inserted_id),
        "email": normalized_email,
        "company_id": str(company["_id"]),
        "company_name": _company_name(company),
        "expires_at": expires_at.isoformat(),
        "invite_link": build_invite_link(token, normalized_email),
        # Raw token sirf email bhejne ke liye. API response me mat bhejna.
        "token": token,
    }


async def get_valid_invitation(token: str, email: str | None = None) -> dict:
    """Return a pending, unexpired invitation from either invitation collection."""
    if not token or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invitation token is missing.",
        )

    token_digest = hash_invite_token(token)
    source_collection = "invitations"
    invitation = await database.invitations.find_one({"token_hash": token_digest})
    if not invitation:
        invitation = await database.company_admin_invitations.find_one(
            {"token_hash": token_digest}
        )
        source_collection = "company_admin_invitations"

    if not invitation:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invitation link is invalid.",
        )

    invitation_status = invitation.get("status")
    if invitation_status == INVITATION_STATUS_ACCEPTED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invitation has already been used. Please sign in.",
        )
    if invitation_status != INVITATION_STATUS_PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invitation is no longer valid. Please ask for a new one.",
        )

    expires_at = invitation.get("expires_at")
    if expires_at and _as_utc(expires_at) < _utc_now():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invitation has expired. Please ask for a new one.",
        )

    if email and invitation["email"] != email.lower().strip():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"This invitation was sent to {invitation['email']}. "
                   "Please use that email address.",
        )

    target_company_ref = invitation.get("company_id") or invitation.get("tenant_id")
    company = await ensure_company_active(str(target_company_ref), database)
    invitation["company_id"] = company["_id"]
    invitation["_company"] = company
    invitation["_source_collection"] = source_collection
    return invitation


async def mark_invitation_accepted(invitation: dict, user_id) -> bool:
    """Mark invitation as accepted (only if it is still pending)."""
    now = _utc_now()
    collection_name = invitation.get("_source_collection") or "invitations"
    collection = database[collection_name]
    result = await collection.update_one(
        {"_id": invitation["_id"], "status": INVITATION_STATUS_PENDING},
        {
            "$set": {
                "status": INVITATION_STATUS_ACCEPTED,
                "accepted_user_id": user_id,
                "user_id": user_id,
                "accepted_at": now,
                "updated_at": now,
            }
        },
    )
    return result.modified_count == 1


async def get_invitation_details(token: str) -> dict:
    """Public info for the accept-invite page (no secrets)."""
    invitation = await get_valid_invitation(token)
    company = invitation["_company"]
    expires_at = invitation.get("expires_at")
    return {
        "email": invitation["email"],
        "full_name": invitation.get("full_name") or "",
        "company_id": str(invitation["company_id"]),
        "tenant_id": company.get("tenant_id") or str(company["_id"]),
        "company_name": _company_name(company),
        "role": ROLE_COMPANY_ADMIN,
        "expires_at": _as_utc(expires_at).isoformat() if expires_at else None,
    }