from datetime import datetime, timedelta, timezone
import math
from uuid import uuid4
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import DuplicateKeyError

from app.core.permissions import ROLE_SUPER_ADMIN
from app.database import database
from app.dependencies import require_roles
from app.schemas.company import CreateCompanyRequest, UpdatePlanRequest
from app.utils.response import success_response

router = APIRouter(
    prefix="/companies",
    tags=["Companies"],
)


def _get_company_query(company_id: str):
    """Helper to find company by Mongo _id, company_id, or tenant_id."""
    query_conditions = [
        {"company_id": company_id},
        {"tenant_id": company_id},
    ]
    if ObjectId.is_valid(company_id):
        query_conditions.append({"_id": ObjectId(company_id)})
    return {"$or": query_conditions}


def _as_utc(dt):
    if not isinstance(dt, datetime):
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@router.get("")
@router.get("/", include_in_schema=False)
async def list_companies(
    _current_user=Depends(require_roles(ROLE_SUPER_ADMIN)),
):
    """Sabhi companies fetch karna + users count + plan validity calculate karna."""
    cursor = database.companies.find({}).sort("created_at", -1)
    companies = []
    now = datetime.now(timezone.utc)

    async for doc in cursor:
        doc_oid = doc["_id"]
        doc_id = str(doc_oid)
        tenant_slug = doc.get("tenant_id") or doc_id
        company_uuid = doc.get("company_id", doc_id)

        tenant_candidates = list({doc_oid, doc_id, str(tenant_slug), str(company_uuid)})
        total_users = await database.users.count_documents({
            "tenant_id": {"$in": tenant_candidates}
        })

        plan_name = doc.get("plan_name", "Free Trial")
        plan_end_date = _as_utc(doc.get("plan_end_date"))

        if plan_end_date:
            remaining_seconds = (plan_end_date - now).total_seconds()
            days_left = max(0, math.ceil(remaining_seconds / 86400)) if remaining_seconds > 0 else 0
            is_expired = remaining_seconds <= 0
        else:
            days_left = 0
            is_expired = False if doc.get("has_active_plan") else True

        created_at = _as_utc(doc.get("created_at"))
        plan_start = _as_utc(doc.get("plan_start_date"))
        company_name = doc.get("company_name") or doc.get("name") or "Unnamed Company"

        companies.append({
            "id": doc_id,
            "company_id": company_uuid,
            "company_name": company_name,
            "name": company_name,
            "tenant_id": str(tenant_slug),
            "total_users": total_users,
            "status": doc.get("status", "active"),
            "plan_name": plan_name,
            "plan_start_date": plan_start.isoformat() if plan_start else None,
            "plan_end_date": plan_end_date.isoformat() if plan_end_date else None,
            "days_left": days_left,
            "is_expired": is_expired,
            "created_at": created_at.isoformat() if created_at else None,
        })

    return success_response("Companies fetched successfully.", {"companies": companies})


@router.post("", status_code=status.HTTP_201_CREATED)
@router.post("/", status_code=status.HTTP_201_CREATED, include_in_schema=False)
async def create_company(
    payload: CreateCompanyRequest,
    current_user: dict = Depends(require_roles(ROLE_SUPER_ADMIN)),
):
    company_name = payload.company_name.strip()
    tenant_id = payload.tenant_id.strip().lower()

    existing = await database.companies.find_one({"tenant_id": tenant_id})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Company or tenant ID already exists.",
        )

    now = datetime.now(timezone.utc)
    plan_days = payload.plan_days or 30
    plan_end = now + timedelta(days=plan_days)

    company = {
        "company_id": str(uuid4()),
        "company_name": company_name,
        "name": company_name,
        "tenant_id": tenant_id,
        "status": payload.status,
        "is_active": payload.status == "active",
        "is_blocked": False,
        "plan_name": payload.plan_name or "Free Trial",
        "plan_start_date": now,
        "plan_end_date": plan_end,
        "has_active_plan": True,
        "created_by": str(current_user.get("id", "")),
        "created_at": now,
        "updated_at": now,
    }

    try:
        result = await database.companies.insert_one(company)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Company or tenant ID already exists.",
        )

    company["id"] = str(result.inserted_id)
    company.pop("_id", None)

    return {
        "success": True,
        "message": "Company created successfully.",
        "data": {"company": company},
        "company": company,
    }


@router.patch("/{company_id}/plan")
async def update_company_plan(
    company_id: str,
    payload: UpdatePlanRequest,
    _current_user=Depends(require_roles(ROLE_SUPER_ADMIN)),
):
    """Three-dots menu: Plan badhana (Extend) ya Plan type badalna."""
    query = _get_company_query(company_id)
    company = await database.companies.find_one(query)
    if not company:
        raise HTTPException(status_code=404, detail="Company nahi mili.")

    now = datetime.now(timezone.utc)
    current_end = _as_utc(company.get("plan_end_date"))

    if current_end and current_end > now:
        new_end = current_end + timedelta(days=payload.extra_days)
    else:
        new_end = now + timedelta(days=payload.extra_days)

    update_fields = {
        "plan_end_date": new_end,
        "has_active_plan": True,
        "status": "active",
        "is_active": True,
        "is_blocked": False,
        "updated_at": now,
    }

    if payload.plan_name:
        update_fields["plan_name"] = payload.plan_name

    await database.companies.update_one(query, {"$set": update_fields})
    return success_response(
        f"Plan {payload.extra_days} din ke liye badha diya gaya!",
        {"new_end_date": new_end.isoformat(), "plan_name": update_fields.get("plan_name", company.get("plan_name"))},
    )


@router.patch("/{company_id}/toggle-status")
async def toggle_company_status(
    company_id: str,
    _current_user=Depends(require_roles(ROLE_SUPER_ADMIN)),
):
    """Three-dots menu: Company ko Suspend ya Activate karna."""
    query = _get_company_query(company_id)
    company = await database.companies.find_one(query)
    if not company:
        raise HTTPException(status_code=404, detail="Company nahi mili.")

    new_status = "suspended" if str(company.get("status", "active")).lower() == "active" else "active"
    now = datetime.now(timezone.utc)

    await database.companies.update_one(
        query,
        {
            "$set": {
                "status": new_status,
                "is_active": (new_status == "active"),
                "is_blocked": (new_status != "active"),
                "updated_at": now,
            }
        },
    )
    return success_response(
        f"Company status ab '{new_status}' ho gaya hai.",
        {"status": new_status},
    )
