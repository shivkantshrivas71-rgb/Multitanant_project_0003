from fastapi import APIRouter, Depends


from app.core.permissions import ROLE_SUPER_ADMIN
from app.dependencies import get_current_user, require_roles
from app.schemas.auth import (
    AcceptInvitationRequest,
    CompanyAdminRegisterRequest,
    ConfirmEmailVerificationRequest,
    CreateCompanyAdminInvitationRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SendEmailVerificationOTPRequest,
)
from app.services.auth_service import (
    accept_invitation,
    confirm_email_verification,
    forgot_password,
    login_user,
    register_company_admin,
    register_user,
    reset_password,
    send_email_verification_otp,
)
from app.services.invitation_service import (
    create_company_admin_invitation,
    get_invitation_details,
)
from app.utils.response import success_response



router = APIRouter(prefix="/auth", tags=["Authentication"])



@router.post("/register")
async def register(data: RegisterRequest):
    return await register_user(data)



@router.post("/register/company-admin")
async def register_company_admin_api(
    data: CompanyAdminRegisterRequest,
    _current_user=Depends(require_roles(ROLE_SUPER_ADMIN)),
):
    return await register_company_admin(data)



@router.post("/email-verification/send-otp")
async def send_email_verification_otp_api(
    data: SendEmailVerificationOTPRequest,
):
    """Send or resend a 6-digit verification OTP to the user's email."""
    return await send_email_verification_otp(data.email)



@router.post("/email-verification/confirm")
async def confirm_email_verification_api(
    data: ConfirmEmailVerificationRequest,
):
    """Verify the 6-digit OTP and mark the user's email as verified."""
    return await confirm_email_verification(data.email, data.otp)



@router.post("/login")
async def login(data: LoginRequest):
    return await login_user(data)



@router.post("/forgot-password")
async def forgot_password_api(data: ForgotPasswordRequest):
    return await forgot_password(data.email)



@router.post("/reset-password")
async def reset_password_api(data: ResetPasswordRequest):
    return await reset_password(
        data.email,
        data.otp,
        data.new_password,
    )



@router.get("/me")
async def get_me(current_user=Depends(get_current_user)):
    return success_response(
        "User authenticated successfully.",
        {"user": current_user},
    )



# ---------------- INVITATIONS ----------------

@router.post("/invitations")
async def create_company_admin_invitation_api(
    data: CreateCompanyAdminInvitationRequest,
    current_user=Depends(require_roles(ROLE_SUPER_ADMIN)),
):
    """Super Admin: create a Company Admin invitation and get the invite link."""
    invitation = await create_company_admin_invitation(
        company_id=data.company_id,
        email=data.email,
        invited_by=current_user.get("id"),
    )
    # Raw token response me nahi bhejte, sirf link
    invitation.pop("token", None)
    return success_response("Invitation created successfully.", invitation)



@router.get("/invitations/verify")
async def verify_invitation_api(token: str):
    """Public: check an invitation link before registering."""
    details = await get_invitation_details(token)
    return success_response("Invitation is valid.", details)



@router.post("/invitations/accept")
async def accept_invitation_api(
    data: AcceptInvitationRequest,
    current_user=Depends(get_current_user),
):
    """Logged-in existing user accepts a Company Admin invitation."""
    return await accept_invitation(data.invite_token, current_user)