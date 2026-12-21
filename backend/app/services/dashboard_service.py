from datetime import datetime, timedelta, timezone

PERIOD_DAYS_MAP = {
    "7D": 7,
    "30D": 30,
    "90D": 90,
    "1Y": 365,
}


def _iso_or_empty(value) -> str:
    if isinstance(value, datetime):
        return value.isoformat()
    if value is None:
        return ""
    return str(value)


async def get_dashboard_stats(database) -> dict:
    """Return platform-wide counts for companies, users, admins, and conversations."""
    total_companies = await database["companies"].count_documents({})
    total_users = await database["users"].count_documents({})
    total_admins = await database["users"].count_documents({
        "role": {"$in": ["super_admin", "company_admin"]}
    })
    total_conversations = await database["conversations"].count_documents({})

    return {
        "total_companies": total_companies,
        "total_users": total_users,
        "total_admins": total_admins,
        "total_conversations": total_conversations,
    }


async def get_dashboard_activity(database, limit: int = 10) -> dict:
    """Return recent platform activity from audit_logs, companies, and users."""
    activities = []

    audit_cursor = (
        database["audit_logs"]
        .find({})
        .sort("created_at", -1)
        .limit(limit)
    )
    async for log in audit_cursor:
        activities.append({
            "id": str(log.get("_id", "")),
            "title": log.get("action") or log.get("title") or "Audit Event",
            "description": log.get("description") or log.get("message") or "",
            "created_at": _iso_or_empty(log.get("created_at")),
            "icon": "🛡️",
        })

    if len(activities) < limit:
        remaining = limit - len(activities)
        company_cursor = (
            database["companies"]
            .find({})
            .sort("created_at", -1)
            .limit(remaining)
        )
        async for company in company_cursor:
            company_name = company.get("company_name") or company.get("name") or "Company"
            activities.append({
                "id": f"company-{company.get('_id', '')}",
                "title": "Company registered",
                "description": f"{company_name} added to platform",
                "created_at": _iso_or_empty(company.get("created_at")),
                "icon": "🏢",
            })

    if len(activities) < limit:
        remaining = limit - len(activities)
        user_cursor = (
            database["users"]
            .find({}, {"password_hash": 0, "otp_resend_timestamps": 0, "reset_otp_timestamps": 0})
            .sort("created_at", -1)
            .limit(remaining)
        )
        async for user in user_cursor:
            activities.append({
                "id": f"user-{user.get('_id', '')}",
                "title": "User account created",
                "description": f"{user.get('full_name', 'User')} ({user.get('role', 'user')})",
                "created_at": _iso_or_empty(user.get("created_at")),
                "icon": "👤",
            })

    activities.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return {"activities": activities[:limit]}


async def get_dashboard_usage(database, period: str = "30D") -> dict:
    """Return AI usage summary and conversation counts across the requested period."""
    days = PERIOD_DAYS_MAP.get(period.upper(), 30)
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=days)

    total_conversations = await database["conversations"].count_documents({})
    total_messages = await database["messages"].count_documents({})

    usage_docs = await (
        database["usage"]
        .find({"date": {"$gte": since}})
        .sort("date", 1)
        .to_list(length=366)
    )

    usage_series = []
    total_tokens = 0
    for doc in usage_docs:
        count = int(doc.get("conversations", doc.get("count", 0)) or 0)
        tokens = int(doc.get("tokens", 0) or 0)
        total_tokens += tokens
        raw_date = doc.get("date")
        date_str = raw_date.strftime("%Y-%m-%d") if isinstance(raw_date, datetime) else str(raw_date or "")
        label = raw_date.strftime("%d %b") if isinstance(raw_date, datetime) else date_str
        usage_series.append({
            "date": date_str,
            "label": label,
            "conversations": count,
            "value": count,
            "count": count,
            "tokens": tokens,
        })

    if not usage_series:
        recent_conversations = await database["conversations"].count_documents({
            "created_at": {"$gte": since}
        })
        usage_series = [
            {
                "date": (now - timedelta(days=days)).strftime("%Y-%m-%d"),
                "label": "Start",
                "conversations": 0,
                "value": 0,
                "count": 0,
                "tokens": 0,
            },
            {
                "date": now.strftime("%Y-%m-%d"),
                "label": "Today",
                "conversations": recent_conversations,
                "value": recent_conversations,
                "count": recent_conversations,
                "tokens": 0,
            },
        ]

    return {
        "period": period.upper(),
        "total_conversations": total_conversations,
        "total_messages": total_messages,
        "total_tokens": total_tokens,
        "usage": usage_series,
    }


async def list_companies_overview(database) -> dict:
    """Return companies with user counts and status for Super Admin overview."""
    companies = []
    cursor = database["companies"].find({}).sort("created_at", -1)
    async for company in cursor:
        company_id = company["_id"]
        company_tenant_id = company.get("tenant_id") or str(company_id)
        tenant_candidates = list({
            company_id,
            str(company_id),
            company_tenant_id,
        })
        user_count = await database["users"].count_documents({
            "tenant_id": {"$in": tenant_candidates}
        })
        is_active = (
            company.get("is_active") is not False
            and company.get("is_blocked") is not True
            and str(company.get("status", "active")).lower() == "active"
        )
        companies.append({
            "id": str(company_id),
            "company_id": company.get("company_id") or str(company_id),
            "company_name": company.get("company_name") or company.get("name") or "Unnamed Company",
            "name": company.get("name") or company.get("company_name") or "Unnamed Company",
            "tenant_id": company_tenant_id,
            "total_users": user_count,
            "status": "Active" if is_active else "Inactive",
            "created_at": _iso_or_empty(company.get("created_at")),
        })

    return {"companies": companies}
