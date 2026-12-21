from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Literal

class CompanyCreate(BaseModel):
    company_name: str = Field(min_length=2, max_length=100)
    company_email: str = Field(min_length=5, max_length=150)
    company_phone: str = Field(min_length=10, max_length=15)
    company_address: str = Field(min_length=3, max_length=200)

class CompanyResponse(BaseModel):
    id: str
    company_name: str
    company_email: str
    company_phone: str
    company_address: str
    tenant_id: str
    status: str

class CreateCompanyRequest(BaseModel):
    company_name: str = Field(min_length=2, max_length=100)
    tenant_id: str = Field(min_length=3, max_length=50)
    status: Literal["active", "inactive"] = "active"
    plan_name: Optional[Literal["Free Trial", "Basic", "Pro", "Enterprise"]] = "Free Trial"
    plan_days: Optional[int] = 30  # Default 30 din ka plan milega

    model_config = ConfigDict(str_strip_whitespace=True)

# NAYA SCHEMA: Three dots (...) menu se plan update / extend karne ke liye
class UpdatePlanRequest(BaseModel):
    plan_name: Optional[str] = None
    extra_days: int = 30