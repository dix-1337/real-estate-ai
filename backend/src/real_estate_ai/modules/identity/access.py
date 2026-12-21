"""Session and CSRF boundary shared by business endpoints."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from http import HTTPStatus
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from real_estate_ai.problems import Problem

from .public import Actor, IdentityError, require_role
from .rate_limits import Bucket
from .router import MUTATIONS, IdentityRoute, cookies, csrf_header, error_responses, identity, peer
from .schemas import Role
from .services import SESSION_REQUIRED, resolve_actor, revalidate_actor


def business_router(prefix: str) -> APIRouter:
    responses = dict(error_responses)
    for code in (HTTPStatus.NOT_FOUND, HTTPStatus.CONFLICT):
        responses[code.value] = {
            "description": code.phrase,
            "content": {"application/problem+json": {"schema": Problem.model_json_schema()}},
        }
    return APIRouter(prefix="/api/v1" + prefix, route_class=IdentityRoute, responses=responses)


@dataclass(frozen=True)
class Access:
    sessions: async_sessionmaker[AsyncSession]
    actor: Actor
    trace_id: str

    async def audit(self, db: AsyncSession, action: str, kind: str, resource_id: UUID) -> None:
        await db.execute(
            text("""
            INSERT INTO security_audit (
                id, actor_kind, actor_account_id, action, resource_kind,
                resource_id, outcome, trace_id
            ) VALUES (:id, :actor, :account, :action, :kind, :resource, 'success', :trace)
        """),
            {
                "id": uuid4(),
                "actor": self.actor.kind,
                "account": self.actor.id if self.actor.kind == "account" else None,
                "action": action,
                "kind": kind,
                "resource": resource_id,
                "trace": self.trace_id,
            },
        )

    @asynccontextmanager
    async def transaction(self, *roles: Role, guests: bool = False) -> AsyncIterator[AsyncSession]:
        async with self.sessions.begin() as db:
            await revalidate_actor(db, self.actor)
            if self.actor.kind == "guest":
                if not guests:
                    raise IdentityError(*SESSION_REQUIRED)
            else:
                require_role(self.actor, *roles)
            yield db


async def access(request: Request) -> Access:
    auth = identity(request)
    await auth.rate.consume(Bucket("api.peer", peer(request), 600, 60))
    async with auth.sessions.begin() as db:
        current = await resolve_actor(db, cookies(request))
        if current is None:
            raise IdentityError(*SESSION_REQUIRED)
        if request.method in MUTATIONS:
            current.require_csrf(csrf_header(request))
    await auth.rate.consume(Bucket("api.session", str(current.actor.session_id), 120, 60))
    return Access(auth.sessions, current.actor, request.state.trace_id)


async def guest_limit(request: Request, actor: Actor, scope: str, limit: int, seconds: int) -> None:
    if actor.kind == "guest":
        await identity(request).rate.consume(Bucket(scope, peer(request), limit, seconds))
