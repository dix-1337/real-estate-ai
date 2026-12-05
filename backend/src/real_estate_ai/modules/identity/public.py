from dataclasses import dataclass
from http import HTTPStatus
from typing import Literal
from uuid import UUID

from .schemas import Role


class IdentityError(Exception):
    def __init__(self, status: HTTPStatus, code: str, *, retry_after: int | None = None):
        super().__init__(code)
        self.status = status
        self.code = code
        self.retry_after = retry_after


@dataclass(frozen=True, slots=True)
class Actor:
    kind: Literal["guest", "account"]
    id: UUID
    session_id: UUID
    role: Role | None = None
    security_version: int | None = None


def require_role(actor: Actor, *roles: Role) -> None:
    if actor.kind != "account" or actor.role not in roles:
        raise IdentityError(HTTPStatus.FORBIDDEN, "ACCESS_DENIED")


def require_owned_or_assigned(actor: Actor, role: Role, resource_account_id: UUID) -> None:
    require_role(actor, role)
    if actor.id != resource_account_id:
        raise IdentityError(HTTPStatus.FORBIDDEN, "ACCESS_DENIED")
