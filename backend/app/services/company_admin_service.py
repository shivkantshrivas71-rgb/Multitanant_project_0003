import logging
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlencode

from bson import ObjectId
from fastapi import HTTPException, status
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.config import settings
from app.core.permissions import ROLE_COMPANY_ADMIN, ROLE_USER, ensure_company_active
from app.core.security import generate_random_token, hash_password, hash_token
from app.database import database
from app.integrations.email.email_service import send_email
from app.services.ingestion_service import upsert_system_knowledge_document
from app.utils.response import success_response

logger = logging.getLogger(__name__)
INVITATION_TTL = timedelta(hours=24)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _invite_email_body(
    *,
    full_name: str,
    company_name: str,
    message: str,
    accept_url: str,
) -> str:
    personal_message = message.strip() or "No additional message was included."
    return f"""Hello {full_name},

You have been invited to join {company_name} as a Company Admin.

Message from the platform administrator:
{personal_message}

Accept the invitation and set your password using this link:
{accept_url}

This link expires in 24 hours and can only be used once.
If you were not expecting this invitation, you can ignore this email.
"""


async def invite_company_admin(data, current_user: dict):
    """Create a pending Company Admin invitation and send its email.

    The role is set on the backend and is never taken from the request body.
    """
    email = str(data.email).strip().lower()
    now = utc_now()

    # Matches the same MongoDB _id lookup used by the existing permission checks.
    company = await ensure_company_active(data.tenant_id, database)
    tenant_id = company["_id"]

    existing_user = await database.users.find_one({"email": email})
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email is already registered.",
        )

    invitations = database.company_admin_invitations

    # Mark older expired invitations so they do not block a new invitation.
    await invitations.update_many(
        {
            "email": email,
            "tenant_id": tenant_id,
            "status": "pending",
            "expires_at": {"$lte": now},
        },
        {"$set": {"status": "expired", "updated_at": now}},
    )

    pending_invitation = await invitations.find_one(
        {
            "email": email,
            "tenant_id": tenant_id,
            "status": "pending",
            "expires_at": {"$gt": now},
        }
    )
    if pending_invitation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An invitation is already pending for this email and company.",
        )

    raw_token = generate_random_token()
    expires_at = now + INVITATION_TTL
    full_name = (data.full_name or email.split("@", 1)[0]).strip()

    invitation_document = {
        "full_name": full_name,
        "email": email,
        "tenant_id": tenant_id,
        "role": ROLE_COMPANY_ADMIN,
        "token_hash": hash_token(raw_token),
        "message": data.message.strip(),
        "status": "pending",
        "invited_by": current_user.get("id"),
        "created_at": now,
        "expires_at": expires_at,
        "updated_at": now,
    }

    try:
        result = await invitations.insert_one(invitation_document)
    except DuplicateKeyError as exc:
        logger.exception("Could not create company admin invitation")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This invitation could not be created because it already exists.",
        ) from exc

    company_name = (
        company.get("company_name")
        or company.get("name")
        or company.get("company_id")
        or "your company"
    )
    frontend_url = str(settings.FRONTEND_URL).rstrip("/")
    query = urlencode({"token": raw_token, "email": email})
    accept_url = f"{frontend_url}/accept-invitation?{query}"

    try:
        await send_email(
            email,
            f"Invitation to manage {company_name}",
            _invite_email_body(
                full_name=full_name,
                company_name=company_name,
                message=data.message,
                accept_url=accept_url,
            ),
        )
    except Exception as exc:
        logger.exception("Could not email company admin invitation")
        await invitations.update_one(
            {"_id": result.inserted_id, "status": "pending"},
            {
                "$set": {
                    "status": "email_failed",
                    "updated_at": utc_now(),
                }
            },
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Invitation was created but the email could not be sent.",
        ) from exc

    return success_response(
        "Company Admin invitation sent successfully.",
        {
            "invitation_id": str(result.inserted_id),
            "email": email,
            "tenant_id": str(tenant_id),
            "company_name": company_name,
            "role": ROLE_COMPANY_ADMIN,
            "status": "pending",
            "expires_at": expires_at.isoformat(),
            "invite_link": accept_url,
        },
    )


async def accept_company_admin_invitation(data):
    """Validate a one-time invitation token and create the Company Admin user."""
    now = utc_now()
    token_digest = hash_token(data.token.strip())

    invitations = database.company_admin_invitations
    invitation = await invitations.find_one({"token_hash": token_digest})
    if not invitation:
        invitations = database.invitations
        invitation = await invitations.find_one({"token_hash": token_digest})

    if not invitation:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invitation link is invalid.",
        )

    if invitation.get("status") == "accepted":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invitation has already been used.",
        )

    if invitation.get("status") != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invitation is not active.",
        )

    if _as_utc(invitation["expires_at"]) <= now:
        await invitations.update_one(
            {"_id": invitation["_id"], "status": "pending"},
            {"$set": {"status": "expired", "updated_at": now}},
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invitation link has expired. Ask the Super Admin to send a new one.",
        )

    # Re-check that the company is still active at acceptance time.
    target_company_ref = invitation.get("tenant_id") or invitation.get("company_id")
    company = await ensure_company_active(target_company_ref, database)
    email = invitation["email"].strip().lower()

    existing_user = await database.users.find_one({"email": email})
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    # Atomically claim the pending invitation so the same token cannot be
    # accepted twice at the same time.
    claimed_invitation = await invitations.find_one_and_update(
        {
            "_id": invitation["_id"],
            "status": "pending",
            "expires_at": {"$gt": now},
        },
        {
            "$set": {
                "status": "accepting",
                "accept_started_at": now,
                "updated_at": now,
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if not claimed_invitation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This invitation has expired or is already being accepted.",
        )

    requested_name = (getattr(data, "full_name", None) or "").strip()
    user_document = {
        "full_name": requested_name or invitation.get("full_name") or email.split("@", 1)[0],
        "email": email,
        "password_hash": hash_password(data.password),
        "role": ROLE_COMPANY_ADMIN,
        "tenant_id": company["_id"],
        "is_verified": True,
        "verified_at": now,
        "is_active": True,
        "is_blocked": False,
        "token_version": 0,
        "otp_resend_timestamps": [],
        "created_at": now,
        "updated_at": now,
    }

    try:
        user_result = await database.users.insert_one(user_document)
    except DuplicateKeyError as exc:
        await invitations.update_one(
            {"_id": invitation["_id"], "status": "accepting"},
            {
                "$set": {"status": "pending", "updated_at": utc_now()},
                "$unset": {"accept_started_at": ""},
            },
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc
    except Exception:
        await invitations.update_one(
            {"_id": invitation["_id"], "status": "accepting"},
            {
                "$set": {"status": "pending", "updated_at": utc_now()},
                "$unset": {"accept_started_at": ""},
            },
        )
        raise

    await invitations.update_one(
        {"_id": invitation["_id"], "status": "accepting"},
        {
            "$set": {
                "status": "accepted",
                "accepted_at": utc_now(),
                "user_id": user_result.inserted_id,
                "updated_at": utc_now(),
            },
            "$unset": {"token_hash": "", "accept_started_at": ""},
        },
    )

    company_name = (
        company.get("company_name")
        or company.get("name")
        or company.get("company_id")
        or "Your Company"
    )
    return success_response(
        "Invitation accepted. You can now sign in.",
        {
            "user": {
                "id": str(user_result.inserted_id),
                "full_name": user_document["full_name"],
                "email": email,
                "role": ROLE_COMPANY_ADMIN,
                "tenant_id": str(company["_id"]),
                "company_name": company_name,
            },
            "redirect_to": "/company-admin/dashboard",
        },
    )


async def _resolve_company_scope(current_user: dict):
    """Verify Company Admin tenant ownership and return (company, tenant_id_candidates)."""
    tenant_ref = current_user.get("tenant_id")
    if not tenant_ref:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing tenant for company admin account.",
        )

    company = await ensure_company_active(tenant_ref, database)
    candidates = [company["_id"], str(company["_id"])]
    if company.get("tenant_id"):
        candidates.append(str(company["tenant_id"]))
    if company.get("company_id"):
        candidates.append(str(company["company_id"]))

    deduped = []
    for item in candidates:
        if item not in deduped:
            deduped.append(item)
    return company, deduped


async def get_company_admin_dashboard_stats(current_user: dict):
    """Return tenant-scoped dashboard metrics for a Company Admin."""
    company, tenant_candidates = await _resolve_company_scope(current_user)
    tenant_filter = {"tenant_id": {"$in": tenant_candidates}}

    total_users = await database.users.count_documents(tenant_filter)
    active_users = await database.users.count_documents({
        "tenant_id": {"$in": tenant_candidates},
        "is_active": True,
    })
    total_conversations = await database.conversations.count_documents(tenant_filter)

    month_start = utc_now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    messages_this_month = await database.messages.count_documents({
        "tenant_id": {"$in": tenant_candidates},
        "created_at": {"$gte": month_start},
    })
    chatbot_doc = await database.chatbot_settings.find_one(tenant_filter)

    company_name = (
        company.get("company_name")
        or company.get("name")
        or company.get("company_id")
        or "Your Company"
    )
    return success_response(
        "Company dashboard statistics fetched successfully.",
        {
            "company_name": company_name,
            "tenant_id": company.get("tenant_id") or str(company["_id"]),
            "total_users": total_users,
            "active_users": active_users,
            "total_conversations": total_conversations,
            "messages_this_month": messages_this_month,
            "chatbot_configured": bool(chatbot_doc),
        },
    )


async def list_company_users(current_user: dict):
    """List users belonging only to the Company Admin's tenant."""
    company, tenant_candidates = await _resolve_company_scope(current_user)
    cursor = (
        database.users
        .find(
            {"tenant_id": {"$in": tenant_candidates}},
            {"password_hash": 0, "otp_resend_timestamps": 0, "reset_otp_timestamps": 0},
        )
        .sort("created_at", -1)
    )
    users = []
    async for user in cursor:
        created_at = user.get("created_at")
        users.append({
            "id": str(user["_id"]),
            "full_name": user.get("full_name", ""),
            "email": user.get("email", ""),
            "role": user.get("role", ROLE_USER),
            "tenant_id": str(user.get("tenant_id") or company["_id"]),
            "is_active": bool(user.get("is_active", True)),
            "is_verified": bool(user.get("is_verified", False)),
            "created_at": created_at.isoformat() if isinstance(created_at, datetime) else "",
        })

    company_name = company.get("company_name") or company.get("name") or "Your Company"
    return success_response(
        "Company users fetched successfully.",
        {"company_name": company_name, "users": users},
    )


async def create_company_user(data, current_user: dict):
    """Create a normal user strictly scoped to the Company Admin's company."""
    company, _ = await _resolve_company_scope(current_user)
    email = str(data.email).strip().lower()
    existing = await database.users.find_one({"email": email})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now = utc_now()
    user_document = {
        "full_name": data.full_name.strip(),
        "email": email,
        "password_hash": hash_password(data.password),
        "role": ROLE_USER,
        "tenant_id": company["_id"],
        "is_verified": True,
        "verified_at": now,
        "is_active": True,
        "is_blocked": False,
        "token_version": 0,
        "otp_resend_timestamps": [],
        "created_by": current_user.get("id"),
        "created_at": now,
        "updated_at": now,
    }
    try:
        result = await database.users.insert_one(user_document)
    except DuplicateKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc

    return success_response(
        "User created successfully.",
        {
            "user": {
                "id": str(result.inserted_id),
                "full_name": user_document["full_name"],
                "email": email,
                "role": ROLE_USER,
                "tenant_id": str(company["_id"]),
                "is_active": True,
                "is_verified": True,
            }
        },
    )


def _compute_outcome(profit_loss: float) -> str:
    if profit_loss > 0:
        return "Profit"
    if profit_loss < 0:
        return "Loss"
    return "Break-even"


async def _sync_business_profile_rag(company: dict, profile: dict, uploaded_by: str):
    company_name = profile.get("business_name") or company.get("company_name") or company.get("name") or "Company"
    lines = [
        f"Company Business Profile: {company_name}",
        f"Tenant ID: {company.get('tenant_id') or str(company['_id'])}",
        f"Industry / Business Type: {profile.get('industry') or 'Not specified'}",
        f"Owner / Head: {profile.get('owner_name') or 'Not specified'}",
        f"Contact Phone: {profile.get('contact_phone') or 'Not specified'}",
        f"Contact Email: {profile.get('contact_email') or 'Not specified'}",
        f"Address: {profile.get('address') or 'Not specified'}",
        f"Products & Services: {profile.get('products_services') or 'Not specified'}",
        f"Important Business Information & Policies: {profile.get('important_notes') or 'None'}",
    ]
    await upsert_system_knowledge_document(
        database,
        company_oid=company["_id"],
        title=f"{company_name} - Business Profile & Details",
        file_name="company_business_profile.txt",
        source_type="business_profile",
        text_content="\n".join(lines),
        allowed_roles=["company_admin", "user", "employee", "manager"],
        uploaded_by=uploaded_by,
    )


async def _sync_monthly_financials_rag(company: dict, uploaded_by: str):
    company_name = company.get("company_name") or company.get("name") or "Company"
    cursor = database["company_monthly_records"].find({"company_id": company["_id"]}).sort("month", -1)
    records = []
    async for rec in cursor:
        records.append(rec)

    if not records:
        # Remove stale monthly financial RAG doc if all records deleted
        existing = await database["knowledge_documents"].find_one({
            "company_id": company["_id"],
            "source_type": "monthly_financial",
        })
        if existing:
            await database["knowledge_documents"].delete_one({"_id": existing["_id"]})
            await database["knowledge_chunks"].delete_many({"document_id": existing["_id"]})
        return

    total_sales = sum(float(r.get("sales", 0) or 0) for r in records)
    total_expenses = sum(float(r.get("expenses", 0) or 0) for r in records)
    net_pl = round(total_sales - total_expenses, 2)
    lines = [
        f"Company Financial Summary (Sales, Expenses, Profit & Loss) for {company_name}:",
        f"Overall Total Sales: {total_sales:.2f}",
        f"Overall Total Expenses: {total_expenses:.2f}",
        f"Overall Net {_compute_outcome(net_pl)}: {net_pl:.2f}",
        "",
        "Monthly Breakdown:",
    ]
    for r in records:
        sales = float(r.get("sales", 0) or 0)
        expenses = float(r.get("expenses", 0) or 0)
        pl = round(sales - expenses, 2)
        outcome = _compute_outcome(pl)
        lines.append(
            f"- Month: {r.get('month')} | Sales: {sales:.2f} | Expenses: {expenses:.2f} | "
            f"{outcome}: {pl:.2f} | Top Product/Category: {r.get('top_product') or 'N/A'} | "
            f"Notes: {r.get('important_notes') or 'None'}"
        )

    await upsert_system_knowledge_document(
        database,
        company_oid=company["_id"],
        title=f"{company_name} - Monthly Sales, Expenses & Profit/Loss",
        file_name="company_monthly_financials.txt",
        source_type="monthly_financial",
        text_content="\n".join(lines),
        allowed_roles=["company_admin", "user", "employee", "manager"],
        uploaded_by=uploaded_by,
    )


async def get_company_business_data(current_user: dict):
    """Fetch company business details, monthly sales/expenses/P&L records, and totals."""
    company, _ = await _resolve_company_scope(current_user)
    company_name = company.get("company_name") or company.get("name") or "Your Company"

    profile_doc = await database["company_business_profiles"].find_one({"company_id": company["_id"]})
    profile = {
        "business_name": (profile_doc or {}).get("business_name") or company_name,
        "industry": (profile_doc or {}).get("industry") or "",
        "owner_name": (profile_doc or {}).get("owner_name") or "",
        "contact_phone": (profile_doc or {}).get("contact_phone") or "",
        "contact_email": (profile_doc or {}).get("contact_email") or "",
        "address": (profile_doc or {}).get("address") or "",
        "products_services": (profile_doc or {}).get("products_services") or "",
        "important_notes": (profile_doc or {}).get("important_notes") or "",
    }

    records_cursor = database["company_monthly_records"].find({"company_id": company["_id"]}).sort("month", -1)
    records = []
    total_sales = 0.0
    total_expenses = 0.0
    async for doc in records_cursor:
        sales = round(float(doc.get("sales", 0) or 0), 2)
        expenses = round(float(doc.get("expenses", 0) or 0), 2)
        pl = round(sales - expenses, 2)
        total_sales += sales
        total_expenses += expenses
        updated_at = doc.get("updated_at")
        records.append({
            "id": str(doc["_id"]),
            "month": doc.get("month", ""),
            "sales": sales,
            "expenses": expenses,
            "profit_loss": pl,
            "outcome": _compute_outcome(pl),
            "top_product": doc.get("top_product") or "",
            "important_notes": doc.get("important_notes") or "",
            "updated_at": updated_at.isoformat() if isinstance(updated_at, datetime) else "",
        })

    net_profit_loss = round(total_sales - total_expenses, 2)
    margin = round((net_profit_loss / total_sales) * 100, 2) if total_sales > 0 else 0.0

    return success_response(
        "Company business data fetched successfully.",
        {
            "company_name": company_name,
            "tenant_id": company.get("tenant_id") or str(company["_id"]),
            "profile": profile,
            "records": records,
            "summary": {
                "total_sales": round(total_sales, 2),
                "total_expenses": round(total_expenses, 2),
                "net_profit_loss": net_profit_loss,
                "outcome": _compute_outcome(net_profit_loss),
                "profit_margin_percent": margin,
                "record_count": len(records),
            },
        },
    )


async def save_company_business_profile(data, current_user: dict):
    """Save/update company business profile in MongoDB and sync to RAG."""
    company, _ = await _resolve_company_scope(current_user)
    now = utc_now()
    company_name = company.get("company_name") or company.get("name") or "Your Company"
    profile_fields = {
        "company_id": company["_id"],
        "business_name": (data.business_name or company_name).strip(),
        "industry": (data.industry or "").strip(),
        "owner_name": (data.owner_name or "").strip(),
        "contact_phone": (data.contact_phone or "").strip(),
        "contact_email": (data.contact_email or "").strip(),
        "address": (data.address or "").strip(),
        "products_services": (data.products_services or "").strip(),
        "important_notes": (data.important_notes or "").strip(),
        "updated_by": current_user.get("id", ""),
        "updated_at": now,
    }
    await database["company_business_profiles"].update_one(
        {"company_id": company["_id"]},
        {"$set": profile_fields, "$setOnInsert": {"created_at": now}},
        upsert=True,
    )
    await _sync_business_profile_rag(company, profile_fields, str(current_user.get("id", "")))
    return success_response("Company business details saved & synced to AI Knowledge Base.", {"profile": profile_fields | {"company_id": str(company["_id"])}})


async def save_monthly_business_record(data, current_user: dict):
    """Save/update a monthly sales, expense, and profit/loss entry in MongoDB and sync RAG."""
    company, _ = await _resolve_company_scope(current_user)
    now = utc_now()
    month_key = data.month.strip()
    sales = round(float(data.sales), 2)
    expenses = round(float(data.expenses), 2)
    profit_loss = round(sales - expenses, 2)

    record_fields = {
        "company_id": company["_id"],
        "month": month_key,
        "sales": sales,
        "expenses": expenses,
        "profit_loss": profit_loss,
        "outcome": _compute_outcome(profit_loss),
        "top_product": (data.top_product or "").strip(),
        "important_notes": (data.important_notes or "").strip(),
        "updated_by": current_user.get("id", ""),
        "updated_at": now,
    }

    existing = await database["company_monthly_records"].find_one({
        "company_id": company["_id"],
        "month": month_key,
    })
    if existing:
        await database["company_monthly_records"].update_one(
            {"_id": existing["_id"]},
            {"$set": record_fields},
        )
        record_id = str(existing["_id"])
    else:
        record_fields["created_at"] = now
        res = await database["company_monthly_records"].insert_one(record_fields)
        record_id = str(res.inserted_id)

    await _sync_monthly_financials_rag(company, str(current_user.get("id", "")))
    return success_response(
        "Monthly business record saved & synced to AI Knowledge Base.",
        {
            "record": {
                "id": record_id,
                "month": month_key,
                "sales": sales,
                "expenses": expenses,
                "profit_loss": profit_loss,
                "outcome": record_fields["outcome"],
                "top_product": record_fields["top_product"],
                "important_notes": record_fields["important_notes"],
            }
        },
    )


async def delete_monthly_business_record(record_id: str, current_user: dict):
    """Delete a monthly record belonging strictly to this Company Admin's company."""
    company, _ = await _resolve_company_scope(current_user)
    try:
        rec_oid = ObjectId(record_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found.")

    result = await database["company_monthly_records"].delete_one({
        "_id": rec_oid,
        "company_id": company["_id"],
    })
    if getattr(result, "deleted_count", 0) == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found.")

    await _sync_monthly_financials_rag(company, str(current_user.get("id", "")))
    return success_response("Monthly record deleted successfully.")
