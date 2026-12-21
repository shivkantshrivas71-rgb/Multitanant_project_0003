from fastapi import APIRouter, Depends, status

from app.core.permissions import ROLE_COMPANY_ADMIN, ROLE_SUPER_ADMIN
from app.dependencies import require_roles
from app.schemas.company_admin import (
    CompanyAdminInviteAccept,
    CompanyAdminInviteCreate,
    CompanyUserCreate,
)
from app.schemas.knowledge import (
    CompanyBusinessProfileRequest,
    MonthlyBusinessRecordRequest,
)
from app.services.company_admin_service import (
    accept_company_admin_invitation,
    create_company_user,
    delete_monthly_business_record,
    get_company_admin_dashboard_stats,
    get_company_business_data,
    invite_company_admin,
    list_company_users,
    save_company_business_profile,
    save_monthly_business_record,
)
from app.services.invitation_service import get_invitation_details
from app.utils.response import success_response

router = APIRouter(tags=["company-admin-invitations"])


@router.post(
    "/super-admin/invitations",
    status_code=status.HTTP_201_CREATED,
)
async def create_company_admin_invitation(
    data: CompanyAdminInviteCreate,
    current_user=Depends(require_roles(ROLE_SUPER_ADMIN)),
):
    """Super Admin creates an invitation; role is fixed by the service."""
    return await invite_company_admin(data, current_user)


@router.get("/invitations/verify")
async def verify_company_admin_invitation_route(token: str):
    """Public: inspect invitation details (company, email, role) before accepting."""
    details = await get_invitation_details(token)
    return success_response("Invitation is valid.", details)


@router.post(
    "/invitations/accept",
    status_code=status.HTTP_201_CREATED,
)
async def accept_company_admin_invitation_route(
    data: CompanyAdminInviteAccept,
):
    """Invitee accepts the one-time email token and chooses a password."""
    return await accept_company_admin_invitation(data)


@router.get("/company-admin/dashboard/stats")
async def company_admin_stats_route(
    current_user=Depends(require_roles(ROLE_COMPANY_ADMIN)),
):
    """Tenant-scoped stats for the logged-in Company Admin dashboard."""
    return await get_company_admin_dashboard_stats(current_user)


@router.get("/company-admin/users")
async def company_admin_users_list_route(
    current_user=Depends(require_roles(ROLE_COMPANY_ADMIN)),
):
    """List users belonging only to the logged-in Company Admin's company."""
    return await list_company_users(current_user)


@router.post(
    "/company-admin/users",
    status_code=status.HTTP_201_CREATED,
)
async def company_admin_users_create_route(
    data: CompanyUserCreate,
    current_user=Depends(require_roles(ROLE_COMPANY_ADMIN)),
):
    """Create a user belonging strictly to the logged-in Company Admin's company."""
    return await create_company_user(data, current_user)


@router.get("/company-admin/business-data")
async def company_admin_business_data_route(
    current_user=Depends(require_roles(ROLE_COMPANY_ADMIN)),
):
    """Get company profile, monthly sales/expenses/profit-loss records, and summary."""
    return await get_company_business_data(current_user)


@router.put("/company-admin/business-data/profile")
async def company_admin_save_profile_route(
    data: CompanyBusinessProfileRequest,
    current_user=Depends(require_roles(ROLE_COMPANY_ADMIN)),
):
    """Save company business details in MongoDB and sync to AI Knowledge Base (RAG)."""
    return await save_company_business_profile(data, current_user)


@router.post(
    "/company-admin/business-data/records",
    status_code=status.HTTP_201_CREATED,
)
async def company_admin_save_monthly_record_route(
    data: MonthlyBusinessRecordRequest,
    current_user=Depends(require_roles(ROLE_COMPANY_ADMIN)),
):
    """Save monthly sales/expenses/profit-loss record in MongoDB and sync RAG."""
    return await save_monthly_business_record(data, current_user)


@router.delete("/company-admin/business-data/records/{record_id}")
async def company_admin_delete_monthly_record_route(
    record_id: str,
    current_user=Depends(require_roles(ROLE_COMPANY_ADMIN)),
):
    """Delete a monthly record belonging to this Company Admin's company."""
    return await delete_monthly_business_record(record_id, current_user)
