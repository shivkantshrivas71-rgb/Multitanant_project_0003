from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)



def _validate_non_blank_password(value: str) -> str:
    """Reject empty or whitespace-only passwords without arbitrary character rules."""
    if not value or not value.strip():
        raise ValueError("Password cannot be empty or whitespace-only.")
    return value



class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


    full_name: str = Field(
        validation_alias=AliasChoices("full_name", "name"),
        min_length=2,
        max_length=100,
    )
    email: EmailStr
    password: str
    # Optional invitation token from the email link. The role is decided on the
    # server from the stored invitation, never from the client.
    invite_token: str | None = Field(
        default=None,
        validation_alias=AliasChoices("invite_token", "inviteToken"),
        max_length=512,
    )


    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned


    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_non_blank_password(value)


    @field_validator("invite_token")
    @classmethod
    def validate_invite_token(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None



class CompanyAdminRegisterRequest(RegisterRequest):
    tenant_id: str = Field(min_length=1)


    @field_validator("tenant_id")
    @classmethod
    def validate_tenant_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("tenant_id is required for Company Admin registration.")
        return cleaned



class CreateCompanyAdminInvitationRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


    email: EmailStr
    company_id: str = Field(
        validation_alias=AliasChoices("company_id", "tenant_id"),
        min_length=1,
    )


    @field_validator("company_id")
    @classmethod
    def validate_company_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("company_id is required.")
        return cleaned



class AcceptInvitationRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


    invite_token: str = Field(
        validation_alias=AliasChoices("invite_token", "inviteToken", "token"),
        min_length=10,
        max_length=512,
    )


    @field_validator("invite_token")
    @classmethod
    def validate_invite_token(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("invite_token is required.")
        return cleaned



class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")


    email: EmailStr
    password: str


    @field_validator("password")
    @classmethod
    def validate_login_password(cls, value: str) -> str:
        return _validate_non_blank_password(value)



class SendEmailVerificationOTPRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")


    email: EmailStr



class ConfirmEmailVerificationRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")


    email: EmailStr
    otp: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")



class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")


    email: EmailStr



class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")


    email: EmailStr
    otp: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    new_password: str
    confirm_password: str | None = None


    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        return _validate_non_blank_password(value)


    @model_validator(mode="after")
    def validate_passwords_match(self):
        if (
            self.confirm_password is not None
            and self.new_password != self.confirm_password
        ):
            raise ValueError("New password and confirm_password do not match.")
        return self