from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr

Role = Literal["client", "agent", "admin"]


class EmptyBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginBody(EmptyBody):
    email: str = Field(max_length=1024)
    password: SecretStr = Field(json_schema_extra={"maxLength": 512})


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
