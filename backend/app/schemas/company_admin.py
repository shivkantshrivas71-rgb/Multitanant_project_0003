from pydantic import BaseModel, EmailStr, Field, field_validator


class CompanyAdminInviteCreate(BaseModel):
    """Fields sent by the Super Admin invite form.

    The role is intentionally not accepted from the client; the backend fixes it.
    `tenant_id` can be the selected company's MongoDB _id or tenant_id slug.
    """

    email: EmailStr
    tenant_id: str = Field(min_length=1, max_length=100)
    full_name: str | None = Field(default=None, max_length=120)
    message: str = Field(default="", max_length=1000)


class CompanyAdminInviteAccept(BaseModel):
    """Fields sent by the invite acceptance page."""

    token: str = Field(min_length=10, max_length=512)
    password: str = Field(min_length=6, max_length=128)
    full_name: str | None = Field(default=None, max_length=120)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Password cannot be empty or whitespace-only.")
        return value


class CompanyUserCreate(BaseModel):
    """Fields sent by a Company Admin when adding a company user."""

    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Password cannot be empty or whitespace-only.")
        return value
