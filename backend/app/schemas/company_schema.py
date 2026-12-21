
from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Literal
from datetime import datetime


# Base Company Model
class CompanyBase(BaseModel):

    company_name: str = Field(
        ...,
        min_length=2,
        max_length=100
    )

    status: Literal["active", "inactive"] = "active"


# Create Company
class CompanyCreate(CompanyBase):
    pass


# Update Company
class CompanyUpdate(BaseModel):

    company_name: Optional[str] = Field(
        None,
        min_length=2,
        max_length=100
    )

    status: Optional[Literal["active", "inactive"]] = None


# Company Response
class CompanyResponse(CompanyBase):

    id: str
    tenant_id: str
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )
