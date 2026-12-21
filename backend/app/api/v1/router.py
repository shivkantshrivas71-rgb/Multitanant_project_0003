from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.companies import router as companies_router
from app.api.v1.company_admins import router as company_admins_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.ai_chat import router as ai_chat_router
from app.api.v1 import knowledge   # CHECK: import style

 

api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(dashboard_router)
api_router.include_router(companies_router)
api_router.include_router(company_admins_router)
api_router.include_router(ai_chat_router)  # AI Chat (Gemini)

api_router.include_router(knowledge.router)   # CHECK: tumhara router variable ka naam