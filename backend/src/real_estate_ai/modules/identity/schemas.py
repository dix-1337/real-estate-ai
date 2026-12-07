import re
import unicodedata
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


class ProfilePatch(EmptyBody):
    first_name: str | None = Field(default=None, json_schema_extra={"maxLength": 100})
    last_name: str | None = Field(default=None, json_schema_extra={"maxLength": 100})
    phone: str | None = Field(default=None, pattern=r"^\+[1-9][0-9]{7,14}$")

    @field_validator("first_name", "last_name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if any(unicodedata.category(char) in {"Cc", "Cs"} for char in value):
            raise ValueError("Invalid name")
        name = value.strip()
        if not 1 <= len(name) <= 100:
            raise ValueError("Invalid name length")
        return name

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        if value is not None and re.fullmatch(r"\+[1-9][0-9]{7,14}", value) is None:
            raise ValueError("Invalid phone")
        return value


class ChangePasswordBody(EmptyBody):
    current_password: SecretStr = Field(max_length=512)
    new_password: SecretStr = Field(max_length=512)


class ChangeEmailBody(EmptyBody):
    current_password: SecretStr = Field(max_length=512)
    new_email: str = Field(max_length=1024)


class ConfirmEmailBody(EmptyBody):
    token: SecretStr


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
