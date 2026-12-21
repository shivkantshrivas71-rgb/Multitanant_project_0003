from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException, status

ROLE_SUPER_ADMIN = "super_admin"
ROLE_COMPANY_ADMIN = "company_admin"
ROLE_USER = "user"

ALLOWED_ROLES = {
    ROLE_SUPER_ADMIN,
    ROLE_COMPANY_ADMIN,
    ROLE_USER,
}

ROLE_REDIRECT_MAP = {
    ROLE_SUPER_ADMIN: "/super-admin/dashboard",
    ROLE_COMPANY_ADMIN: "/company-admin/dashboard",
    ROLE_USER: "/chatbot",
}


ROLE_ALIASES = {
    "super_admin": ROLE_SUPER_ADMIN,
    "super admin": ROLE_SUPER_ADMIN,
    "super-admin": ROLE_SUPER_ADMIN,
    "superadmin": ROLE_SUPER_ADMIN,
    "company_admin": ROLE_COMPANY_ADMIN,
    "company admin": ROLE_COMPANY_ADMIN,
    "company-admin": ROLE_COMPANY_ADMIN,
    "companyadmin": ROLE_COMPANY_ADMIN,
    "user": ROLE_USER,
}   


def normalize_role(role: str | None) -> str | None:
    """Normalize role variants (e.g., 'super admin', 'Super Admin') to canonical role."""
    if not isinstance(role, str):
        return role
    cleaned = " ".join(role.strip().lower().split())
    return ROLE_ALIASES.get(cleaned, cleaned)


def get_redirect_path(role: str) -> str:
    """Return the authoritative post-login route for a database role."""
    normalized_role = normalize_role(role)
    redirect_to = ROLE_REDIRECT_MAP.get(normalized_role)
    if not redirect_to:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Unauthorized role.",
        )
    return redirect_to


def _build_company_lookup(tenant_id) -> dict:
    """Support ObjectId or string company identifiers in MongoDB."""
    if isinstance(tenant_id, ObjectId):
        return {"_id": tenant_id}
    try:
        return {"_id": ObjectId(str(tenant_id))}
    except (InvalidId, TypeError, ValueError):
        return {"_id": str(tenant_id)}


async def ensure_company_active(tenant_id, database) -> dict:
    """Verify the associated company exists and is active in MongoDB."""
    company = await database.companies.find_one(_build_company_lookup(tenant_id))
    if not company and tenant_id is not None:
        tenant_str = str(tenant_id).strip()
        if tenant_str:
            company = await database.companies.find_one({"tenant_id": tenant_str})
            if not company:
                company = await database.companies.find_one({"company_id": tenant_str})
    if not company:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Associated company not found.",
        )

    company_status = company.get("status")
    is_inactive = (
        company.get("is_active") is False
        or company.get("is_blocked") is True
        or (company_status is not None and str(company_status).lower() != "active")
    )
    if is_inactive:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your company account is inactive.",
        )

    return company


async def validate_user_and_company(user: dict, database) -> str:
    """Validate user active/blocked state, role, and company tenant."""
    if not user.get("is_active", False) or user.get("is_blocked", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive or blocked.",
        )

    role = normalize_role(user.get("role"))
    if role not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Unauthorized role.",
        )

    tenant_id = user.get("tenant_id")
    if role == ROLE_COMPANY_ADMIN:
        if not tenant_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Missing tenant for company admin account.",
            )
        await ensure_company_active(tenant_id, database)
    elif role == ROLE_USER and tenant_id:
        await ensure_company_active(tenant_id, database)

    return role

def ensure_company_access(company_id: str, current_user: dict) -> None:
    """Enforce multi-tenant isolation."""

    current_role = normalize_role(current_user.get("role"))

    if current_role == ROLE_SUPER_ADMIN:
        return

    if current_role != ROLE_COMPANY_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access company data.",
        )

    user_tenant_id = current_user.get("tenant_id")

    if not user_tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing tenant for this account.",
        )

    if str(user_tenant_id) != str(company_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access another company's data.",
        )
