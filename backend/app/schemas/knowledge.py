from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    file_name: str
    status: str
    source_type: str = "document"
    allowed_roles: list[str]
    chunk_count: int = 0
    error_message: Optional[str] = None
    created_at: datetime


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)


class SourceOut(BaseModel):
    document_id: str
    title: str


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceOut]


class CompanyBusinessProfileRequest(BaseModel):
    business_name: Optional[str] = Field(default="", max_length=150)
    industry: Optional[str] = Field(default="", max_length=120)
    owner_name: Optional[str] = Field(default="", max_length=120)
    contact_phone: Optional[str] = Field(default="", max_length=40)
    contact_email: Optional[str] = Field(default="", max_length=150)
    address: Optional[str] = Field(default="", max_length=300)
    products_services: Optional[str] = Field(default="", max_length=2000)
    important_notes: Optional[str] = Field(default="", max_length=4000)
    model_config = ConfigDict(str_strip_whitespace=True)


class MonthlyBusinessRecordRequest(BaseModel):
    month: str = Field(min_length=3, max_length=40, description="e.g. 2026-12 or December 2026")
    sales: float = Field(ge=0)
    expenses: float = Field(ge=0)
    top_product: Optional[str] = Field(default="", max_length=200)
    important_notes: Optional[str] = Field(default="", max_length=2000)
    model_config = ConfigDict(str_strip_whitespace=True)
