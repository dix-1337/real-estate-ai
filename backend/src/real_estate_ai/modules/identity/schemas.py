from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StrictBool, field_validator

Role = Literal["client", "agent", "admin"]


class EmptyBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginBody(EmptyBody):
    email: str = Field(max_length=1024)
    password: SecretStr = Field(json_schema_extra={"maxLength": 512})


class RegisterBody(LoginBody):
    consent_version: str = Field(min_length=1, max_length=64)
    consent_accepted: StrictBool = Field(json_schema_extra={"const": True})

    @field_validator("consent_accepted")
    @classmethod
    def require_consent(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Consent is required")
        return value


class ResendVerificationBody(EmptyBody):
    email: str = Field(max_length=1024)


class VerifyEmailBody(EmptyBody):
    token: SecretStr
    password: SecretStr = Field(json_schema_extra={"maxLength": 512})


class ForgotPasswordBody(EmptyBody):
    email: str = Field(max_length=1024)


class ResetPasswordBody(EmptyBody):
    token: SecretStr
    new_password: SecretStr = Field(max_length=512)


class Accepted(BaseModel):
    accepted: Literal[True] = True


class AccountProfile(BaseModel):
    id: UUID
    email: str
    email_verified: bool
    role: Role
    first_name: str | None
    last_name: str | None
    phone: str | None


class SessionContext(BaseModel):
    kind: Literal["guest", "account"]
    account: AccountProfile | None
    csrf_token: str
