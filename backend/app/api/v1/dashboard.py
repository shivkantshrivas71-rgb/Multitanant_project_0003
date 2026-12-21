from fastapi import APIRouter, Depends, Query

from app.core.permissions import (
    ROLE_COMPANY_ADMIN,
    ROLE_SUPER_ADMIN,
    ROLE_USER,
)
from app.database import database
from app.dependencies import (
    get_current_user,
    require_company_access,
    require_roles,
)
from app.services.dashboard_service import (
    get_dashboard_activity,
    get_dashboard_stats,
    get_dashboard_usage,
)
from app.utils.response import success_response


router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"],
)


@router.get("/me")
async def my_dashboard(
    current_user=Depends(get_current_user),
):
    return success_response(
        "Authentication successful.",
        {"user": current_user},
    )


@router.get("/super-admin")
async def super_admin_dashboard(
    current_user=Depends(require_roles(ROLE_SUPER_ADMIN)),
):
    return success_response(
        "Welcome Super Admin.",
        {"user": current_user},
    )


@router.get("/stats")
async def dashboard_stats(
    _current_user=Depends(require_roles(ROLE_SUPER_ADMIN)),
):
    stats = await get_dashboard_stats(database)
    return success_response(
        "Dashboard statistics fetched successfully.",
        stats,
    )


@router.get("/activity")
async def dashboard_activity(
    limit: int = Query(default=10, ge=1, le=50),
    _current_user=Depends(require_roles(ROLE_SUPER_ADMIN)),
):
    activity = await get_dashboard_activity(database, limit=limit)
    return success_response(
        "Recent platform activity fetched successfully.",
        activity,
    )


@router.get("/usage")
async def dashboard_usage(
    period: str = Query(default="30D"),
    _current_user=Depends(require_roles(ROLE_SUPER_ADMIN)),
):
    usage = await get_dashboard_usage(database, period=period)
    return success_response(
        "AI usage and conversation statistics fetched successfully.",
        usage,
    )


@router.get("/company-admin")
async def company_admin_dashboard(
    current_user=Depends(require_roles(ROLE_COMPANY_ADMIN)),
):
    return success_response(
        "Welcome Company Admin.",
        {"user": current_user},
    )


@router.get("/companies/{company_id}")
async def company_tenant_dashboard(
    company_id: str,
    current_user=Depends(require_company_access),
):
    return success_response(
        "Company access granted.",
        {"company_id": company_id, "user": current_user},
    )


@router.get("/user")
async def user_dashboard(
    current_user=Depends(require_roles(ROLE_USER)),
):
    return success_response(
        "Welcome User.",
        {"user": current_user},
    )


@router.get("/chatbot")
async def user_chatbot_access(
    current_user=Depends(require_roles(ROLE_USER)),
):
    return success_response(
        "Chatbot access granted.",
        {"user": current_user},
    )
