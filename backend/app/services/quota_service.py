from datetime import datetime, timezone
from fastapi import HTTPException
from pymongo import ReturnDocument


async def check_and_increment_ai_quota(database, company_id: str) -> dict:
    # 1. Fetch the company's configured daily limit (default to 50 if not set)
    company = await database.companies.find_one(
        {"company_id": company_id},
        {"daily_ai_limit": 1, "is_active": 1},
    )
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")

    if company.get("is_active") is False:
        raise HTTPException(status_code=403, detail="Company account is suspended")

    daily_limit = company.get("daily_ai_limit", 50)
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # 2. Check current usage before incrementing
    usage_doc = await database.company_ai_usage.find_one(
        {"company_id": company_id, "date": today_str}
    )
    current_count = usage_doc.get("count", 0) if usage_doc else 0

    if current_count >= daily_limit:
        raise HTTPException(
            status_code=429,
            detail=f"Daily AI query limit ({daily_limit}) reached for your company. Try again tomorrow.",
        )

    # 3. Atomically increment today's count
    updated = await database.company_ai_usage.find_one_and_update(
        {"company_id": company_id, "date": today_str},
        {
            "$inc": {"count": 1},
            "$set": {"updated_at": datetime.now(timezone.utc)},
            "$setOnInsert": {"created_at": datetime.now(timezone.utc)},
        },
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )

    return {
        "used": updated["count"],
        "limit": daily_limit,
        "remaining": max(0, daily_limit - updated["count"]),
    }
