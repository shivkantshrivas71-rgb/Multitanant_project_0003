from datetime import datetime, timedelta, timezone


from bson import ObjectId
from fastapi import HTTPException, status
from pymongo.errors import DuplicateKeyError


from app.config import settings
from app.core.jwt import create_access_token
from app.core.permissions import (
    ROLE_COMPANY_ADMIN,
    ROLE_SUPER_ADMIN,
    ROLE_USER,
    ensure_company_active,
    get_redirect_path,
    normalize_role,
    validate_user_and_company,
)
from app.core.security import (
    generate_random_token,
    generate_six_digit_otp,
    hash_otp,
    hash_password,
    verify_otp_hash,
    verify_password,
)
from app.database import database
from app.integrations.email.email_service import (
    send_password_reset_otp_email,
    send_verification_otp_email,
)
from app.services.invitation_service import (
    get_valid_invitation,
    mark_invitation_accepted,
)
from app.utils.response import success_response


OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 60
OTP_RESEND_WINDOW_MINUTES = 15
OTP_RESEND_MAX_REQUESTS = 5


PURPOSE_EMAIL_VERIFICATION_OTP = "email_verification_otp"
PURPOSE_PASSWORD_RESET_OTP = "password_reset_otp"



def utc_now():
    return datetime.now(timezone.utc)



def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt



async def save_otp_record(
    user_id: ObjectId,
    purpose: str,
    expiry_minutes: int,
) -> str:
    """Invalidate prior OTPs for this purpose and store a newly salted 6-digit OTP hash."""
    await database.auth_tokens.delete_many({
        "user_id": user_id,
        "purpose": purpose,
    })


    otp = generate_six_digit_otp()
    salt = generate_random_token()
    now = utc_now()


    await database.auth_tokens.insert_one({
        "user_id": user_id,
        "salt": salt,
        "token_hash": hash_otp(otp, salt),
        "purpose": purpose,
        "attempts": 0,
        "max_attempts": OTP_MAX_ATTEMPTS,
        "expires_at": now + timedelta(minutes=expiry_minutes),
        "created_at": now,
    })


    return otp



async def _enforce_otp_rate_limit(
    user: dict,
    timestamp_field: str,
) -> list[datetime]:
    """Enforce resend cooldown and sliding-window rate limits."""
    now = utc_now()
    window_start = now - timedelta(minutes=OTP_RESEND_WINDOW_MINUTES)
    recent_timestamps = [
        _as_utc(ts)
        for ts in user.get(timestamp_field, [])
        if _as_utc(ts) > window_start
    ]


    if recent_timestamps:
        seconds_since_last = (now - max(recent_timestamps)).total_seconds()
        if seconds_since_last < OTP_RESEND_COOLDOWN_SECONDS:
            wait_seconds = int(OTP_RESEND_COOLDOWN_SECONDS - seconds_since_last) + 1
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Please wait {wait_seconds} seconds before requesting another OTP.",
            )


    if len(recent_timestamps) >= OTP_RESEND_MAX_REQUESTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many OTP requests. Please try again later.",
        )


    recent_timestamps.append(now)
    return recent_timestamps



async def _verify_otp_for_user(
    user: dict,
    otp: str,
    purpose: str,
) -> None:
    """Validate an OTP against expiry, attempt limit, and salted hash, then invalidate."""
    token_document = await database.auth_tokens.find_one({
        "user_id": user["_id"],
        "purpose": purpose,
        "expires_at": {"$gt": utc_now()},
    })


    if not token_document:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP is invalid or has expired. Please request a new OTP.",
        )


    attempts = token_document.get("attempts", 0)
    max_attempts = token_document.get("max_attempts", OTP_MAX_ATTEMPTS)
    if attempts >= max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Maximum OTP verification attempts exceeded. Please request a new OTP.",
        )


    is_valid = verify_otp_hash(
        otp.strip(),
        token_document.get("salt", ""),
        token_document["token_hash"],
    )
    if not is_valid:
        new_attempts = attempts + 1
        await database.auth_tokens.update_one(
            {"_id": token_document["_id"]},
            {"$set": {"attempts": new_attempts}},
        )
        if new_attempts >= max_attempts:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Maximum OTP verification attempts exceeded. Please request a new OTP.",
            )
        remaining = max_attempts - new_attempts
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid OTP. {remaining} attempt(s) remaining.",
        )


    await database.auth_tokens.delete_many({
        "user_id": user["_id"],
        "purpose": purpose,
    })



def public_user(user: dict):
    role = normalize_role(user.get("role"))
    tenant_id = (
        None
        if role == ROLE_SUPER_ADMIN
        else (str(user["tenant_id"]) if user.get("tenant_id") else None)
    )
    return {
        "id": str(user["_id"]),
        "full_name": user["full_name"],
        "email": user["email"],
        "role": role,
        "tenant_id": tenant_id,
    }



async def _create_registered_user(
    full_name: str,
    email: str,
    password: str,
    role: str,
    tenant_id,
) -> dict:
    """Create a new user document in MongoDB with email unverified by default."""
    existing_user = await database.users.find_one({"email": email})
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )


    now = utc_now()
    try:
        user = {
            "full_name": full_name,
            "email": email,
            "password_hash": hash_password(password),
            "role": role,
            "tenant_id": tenant_id,
            "is_verified": False,
            "is_active": True,
            "token_version": 0,
            "otp_resend_timestamps": [],
            "created_at": now,
            "updated_at": now,
        }
        result = await database.users.insert_one(user)
        user["_id"] = result.inserted_id
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )


    return user



async def register_user(data):
    """Register a user.

    - Without invite_token: role is always 'user' and tenant_id=None.
    - With a valid invite_token: role/tenant come from the invitation stored in
      the database (never from the client), so the invited person becomes a
      Company Admin of that company.
    """
    email = data.email.lower().strip()
    invite_token = getattr(data, "invite_token", None)

    role = ROLE_USER
    tenant_id = None
    invitation = None

    if invite_token:
        # Invalid/expired/wrong-email token par error aayega, normal user nahi banega
        invitation = await get_valid_invitation(invite_token, email)
        role = ROLE_COMPANY_ADMIN
        tenant_id = invitation["company_id"]

    user = await _create_registered_user(
        full_name=data.full_name.strip(),
        email=email,
        password=data.password,
        role=role,
        tenant_id=tenant_id,
    )

    if invitation:
        await mark_invitation_accepted(invitation, user["_id"])
        # Invite link usi email par gaya tha, isliye email already verified maana jayega
        now = utc_now()
        await database.users.update_one(
            {"_id": user["_id"]},
            {"$set": {"is_verified": True, "verified_at": now, "updated_at": now}},
        )
        user["is_verified"] = True
        message = "Company Admin account created successfully. You can now log in."
    else:
        message = "Registration successful. You can now log in."

    return success_response(
        message,
        {
            "user": public_user(user),
            "is_verified": user.get("is_verified", False),
        },
    )



async def register_company_admin(data):
    """Register a Company Admin for an existing active company (authorized Super Admin only)."""
    company = await ensure_company_active(data.tenant_id, database)
    email = data.email.lower().strip()
    user = await _create_registered_user(
        full_name=data.full_name.strip(),
        email=email,
        password=data.password,
        role=ROLE_COMPANY_ADMIN,
        tenant_id=company["_id"],
    )


    return success_response(
        "Company Admin registered successfully.",
        {
            "user": public_user(user),
            "is_verified": False,
        },
    )



async def send_email_verification_otp(email: str):
    """Generate and email a 6-digit verification OTP to an unverified user."""
    normalized_email = email.lower().strip()
    user = await database.users.find_one({"email": normalized_email})
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No account found with this email.",
        )


    if user.get("is_verified", False):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already verified.",
        )


    recent_timestamps = await _enforce_otp_rate_limit(
        user,
        "otp_resend_timestamps",
    )


    otp = await save_otp_record(
        user["_id"],
        PURPOSE_EMAIL_VERIFICATION_OTP,
        settings.VERIFICATION_TOKEN_EXPIRE_MINUTES,
    )


    try:
        await send_verification_otp_email(normalized_email, otp)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not send verification OTP. Please try again later.",
        )


    await database.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "otp_resend_timestamps": recent_timestamps,
                "updated_at": utc_now(),
            }
        },
    )


    return success_response(
        "A 6-digit verification OTP has been sent to your email.",
        {
            "email": normalized_email,
            "expires_in_minutes": settings.VERIFICATION_TOKEN_EXPIRE_MINUTES,
        },
    )



async def confirm_email_verification(email: str, otp: str):
    """Verify the 6-digit OTP and mark the user's email as verified."""
    normalized_email = email.lower().strip()
    user = await database.users.find_one({"email": normalized_email})
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No account found with this email.",
        )


    if user.get("is_verified", False):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already verified.",
        )


    await _verify_otp_for_user(user, otp, PURPOSE_EMAIL_VERIFICATION_OTP)


    now = utc_now()
    await database.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "is_verified": True,
                "verified_at": now,
                "updated_at": now,
            }
        },
    )


    return success_response(
        "Email verified successfully.",
        {
            "email": normalized_email,
            "is_verified": True,
        },
    )



async def login_user(data):
    email = data.email.lower().strip()


    user = await database.users.find_one({"email": email})
    if not user or not user.get("password_hash") or not verify_password(
        data.password,
        user["password_hash"],
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )


    role = await validate_user_and_company(user, database)
    user_data = public_user(user)
    redirect_to = get_redirect_path(role)


    access_token = create_access_token(
        user_id=user_data["id"],
        role=role,
        tenant_id=user_data["tenant_id"],
        token_version=user.get("token_version", 0),
    )


    return success_response(
        "Login successful",
        {
            "access_token": access_token,
            "token_type": "bearer",
            "user": user_data,
            "redirect_to": redirect_to,
        },
    )



async def forgot_password(email: str):
    normalized_email = email.lower().strip()
    user = await database.users.find_one({"email": normalized_email})


    response = success_response(
        "If an account exists for this email, a 6-digit password reset OTP has been sent."
    )


    if not user or not user.get("is_active", False) or user.get("is_blocked", False):
        return response


    recent_timestamps = await _enforce_otp_rate_limit(
        user,
        "reset_otp_timestamps",
    )


    otp = await save_otp_record(
        user["_id"],
        PURPOSE_PASSWORD_RESET_OTP,
        settings.RESET_TOKEN_EXPIRE_MINUTES,
    )


    try:
        await send_password_reset_otp_email(normalized_email, otp)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not send the reset OTP email. Please try again later.",
        )


    await database.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "reset_otp_timestamps": recent_timestamps,
                "updated_at": utc_now(),
            }
        },
    )


    return response



async def reset_password(email: str, otp: str, new_password: str):
    normalized_email = email.lower().strip()
    user = await database.users.find_one({"email": normalized_email})
    if not user or not user.get("is_active", False) or user.get("is_blocked", False):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to reset password for this account.",
        )


    await _verify_otp_for_user(user, otp, PURPOSE_PASSWORD_RESET_OTP)


    now = utc_now()
    new_password_hash = hash_password(new_password)
    await database.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "password_hash": new_password_hash,
                "password_changed_at": now,
                "updated_at": now,
            },
            "$inc": {
                "token_version": 1,
            },
        },
    )


    return success_response(
        "Password reset successfully. Please log in with your new password."
    )



async def accept_invitation(invite_token: str, current_user: dict):
    """A logged-in existing user accepts a Company Admin invitation sent to their email."""
    user = await database.users.find_one({"_id": ObjectId(current_user["id"])})
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    # Token valid hona chahiye aur usi email ka hona chahiye
    invitation = await get_valid_invitation(invite_token, user["email"])
    current_role = normalize_role(user.get("role"))

    if current_role == ROLE_SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A Super Admin account cannot accept a Company Admin invitation.",
        )

    if (
        current_role == ROLE_COMPANY_ADMIN
        and user.get("tenant_id")
        and str(user["tenant_id"]) != str(invitation["company_id"])
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This account is already a Company Admin of another company.",
        )

    now = utc_now()
    await database.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "role": ROLE_COMPANY_ADMIN,
                "tenant_id": invitation["company_id"],
                "is_verified": True,
                "verified_at": user.get("verified_at") or now,
                "updated_at": now,
            }
        },
    )
    await mark_invitation_accepted(invitation, user["_id"])

    updated_user = await database.users.find_one({"_id": user["_id"]})
    role = await validate_user_and_company(updated_user, database)
    user_data = public_user(updated_user)

    # Naye role ke saath naya token (purana token bhi chalega, kyunki role DB se padha jata hai)
    access_token = create_access_token(
        user_id=user_data["id"],
        role=role,
        tenant_id=user_data["tenant_id"],
        token_version=updated_user.get("token_version", 0),
    )

    return success_response(
        "Invitation accepted. You are now a Company Admin.",
        {
            "access_token": access_token,
            "token_type": "bearer",
            "user": user_data,
            "redirect_to": get_redirect_path(role),
        },
    )