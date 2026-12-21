from dataclasses import dataclass
from http import HTTPStatus
from typing import Literal
from uuid import UUID

from real_estate_ai.problems import ApplicationError

from .schemas import Role
from .security import canonical_email as canonical_email


class IdentityError(ApplicationError):
    pass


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
