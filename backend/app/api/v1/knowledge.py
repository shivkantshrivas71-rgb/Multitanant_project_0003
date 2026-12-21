from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile

from app.config import settings
from app.core.constants import KNOWLEDGE_ALLOWED_ROLES
from app.core.permissions import ROLE_COMPANY_ADMIN, ROLE_SUPER_ADMIN, ensure_company_active
from app.database import database
from app.dependencies import get_current_user, require_roles
from app.models.knowledge_document import build_knowledge_document
from app.repositories import knowledge_repository as repo
from app.schemas.knowledge import AskRequest, AskResponse, DocumentOut
from app.services import rag_service
from app.services.ingestion_service import ALLOWED_EXTENSIONS, process_document_job
from app.services.quota_service import check_and_increment_ai_quota

from pydantic import BaseModel, Field

router = APIRouter(prefix="/knowledge", tags=["Knowledge (CompanyBrain)"])


async def _resolve_user_company_oid(current_user: dict):
    tenant_ref = current_user.get("tenant_id")
    if not tenant_ref:
        raise HTTPException(status_code=403, detail="this is not our company link.")
    company = await ensure_company_active(tenant_ref, database)
    return company["_id"]


@router.post("/documents", response_model=DocumentOut, status_code=201)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str = Form(...),
    allowed_roles: str = Form("user,employee"),
    user=Depends(require_roles(ROLE_COMPANY_ADMIN)),
):
    if not file.filename or "." not in file.filename:
        raise HTTPException(400, "File extension missing")
    ext = file.filename.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, "Onleay allowed pdf, docx, txt, md, csv, json")

    data = await file.read()
    max_mb = int(getattr(settings, "KNOWLEDGE_MAX_FILE_MB", 10) or 10)
    if len(data) > max_mb * 1024 * 1024:
        raise HTTPException(413, "File bahut badi hai")

    roles = {r.strip().lower() for r in allowed_roles.split(",") if r.strip()} | {"company_admin"}
    invalid = roles - set(KNOWLEDGE_ALLOWED_ROLES)
    if invalid:
        raise HTTPException(400, f"Invalid roles: {', '.join(sorted(invalid))}")

    company_oid = await _resolve_user_company_oid(user)
    user_id = str(user.get("id", ""))

    doc_data = build_knowledge_document(
        company_id=company_oid,
        title=title.strip(),
        file_name=file.filename,
        allowed_roles=sorted(roles),
        uploaded_by=user_id,
        source_type="document",
        status="processing",
    )
    result = await database.knowledge_documents.insert_one(doc_data)
    doc_data["_id"] = result.inserted_id
    doc_id = str(result.inserted_id)

    background_tasks.add_task(process_document_job, doc_id, data)
    return repo.serialize_document(doc_data)


@router.get("/documents", response_model=list[DocumentOut])
async def list_documents(user=Depends(require_roles(ROLE_COMPANY_ADMIN))):
    company_oid = await _resolve_user_company_oid(user)
    return await repo.list_documents(database, company_oid)


@router.delete("/documents/{doc_id}", status_code=204)
async def delete_document(doc_id: str, user=Depends(require_roles(ROLE_COMPANY_ADMIN))):
    company_oid = await _resolve_user_company_oid(user)
    document = await repo.get_document(database, doc_id, company_oid)
    if not document:
        raise HTTPException(404, "Document nahi mila")
    await repo.delete_document_and_chunks(database, document["_id"], company_oid)


@router.post("/ask", response_model=AskResponse)
async def ask_company_ai(
    body: AskRequest,
    user=Depends(get_current_user),
):
    if not user.get("tenant_id"):
        if user.get("role") == ROLE_SUPER_ADMIN:
            raise HTTPException(403, "Super Admin kisi specific company se linked nahi hota. Company Admin ya Company User se poochhein.")
        raise HTTPException(403, "this is user not added company admin ok are you understand.")
    return await rag_service.answer_question(database, user, body.question)



@router.post("/ask", response_model=AskResponse)
async def ask_company_ai(
    body: AskRequest,
    user=Depends(get_current_user),
):
    company_id = user.get("company_id") if isinstance(user, dict) else user.company_id
    if company_id is None:
        raise HTTPException(status_code=403, detail="User is not linked to any company")

    # Enforce daily company AI limit before calling the LLM
    await check_and_increment_ai_quota(database, company_id)

    return await rag_service.answer_question(database, user, body.question)



 

class UpdateAILimitRequest(BaseModel):
    daily_ai_limit: int = Field(..., ge=0, le=100000)


# Super Admin endpoint: set a company's daily AI limit
@router.patch("/companies/{company_id}/ai-limit")
async def update_company_ai_limit(
    company_id: str,
    body: UpdateAILimitRequest,
    user=Depends(get_current_user),
):
    role = user.get("role") if isinstance(user, dict) else getattr(user, "role", None)
    if role != "super_admin":
        raise HTTPException(status_code=403, detail="Only super admin can update company AI limits")

    result = await database.companies.update_one(
        {"company_id": company_id},
        {"$set": {"daily_ai_limit": body.daily_ai_limit}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Company not found")

    return {"company_id": company_id, "daily_ai_limit": body.daily_ai_limit}


# Company Admin endpoint: check today's AI usage & remaining quota
@router.get("/quota/status")
def require_company_admin(user=Depends(get_current_user)):
    role = user.get("role") if isinstance(user, dict) else getattr(user, "role", None)
    if role != "company_admin":
        raise HTTPException(status_code=403, detail="Sirf company admin ye kar sakta hai")
    return user

async def get_company_quota_status(user=Depends(require_company_admin)):
    company_id = user.get("company_id") if isinstance(user, dict) else user.company_id
    company = await database.companies.find_one(
        {"company_id": company_id},
        {"daily_ai_limit": 1},
    )
    daily_limit = company.get("daily_ai_limit", 50) if company else 50
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    usage = await database.company_ai_usage.find_one(
        {"company_id": company_id, "date": today_str}
    )
    used = usage.get("count", 0) if usage else 0

    return {
        "company_id": company_id,
        "date": today_str,
        "daily_limit": daily_limit,
        "used": used,
        "remaining": max(0, daily_limit - used),
    }
