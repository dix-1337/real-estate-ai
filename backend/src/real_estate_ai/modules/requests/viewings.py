"""Viewing requests. Unassigned properties route to the administrator inbox."""

from datetime import datetime
from http import HTTPStatus
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from real_estate_ai.modules.identity.access import Access, access, business_router, guest_limit
from real_estate_ai.modules.identity.public import canonical_email
from real_estate_ai.modules.properties.public import lock_active
from real_estate_ai.problems import ApplicationError

router = business_router("")
Authorized = Annotated[Access, Depends(access)]
RequestStatus = Literal["new", "in_progress", "completed", "cancelled"]
COLUMNS = """
    id, property_id, property_title, contact_name, email, phone, note, status, created_at
"""


class ViewingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    property_id: UUID
    idempotency_key: UUID
    contact_name: str = Field(min_length=1, max_length=100)
    email: str = Field(max_length=254)
    phone: str | None = Field(default=None, pattern=r"^\+[1-9][0-9]{7,14}$")
    note: str | None = Field(default=None, max_length=600)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return canonical_email(value)

    @field_validator("contact_name", "note")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        if value and not all(c.isprintable() or c in "\n\r" for c in value):
            raise ValueError("Invalid contact details")
        return value or None


class Viewing(BaseModel):
    id: UUID
    property_id: UUID
    property_title: str
    contact_name: str
    email: str
    phone: str | None
    note: str | None
    status: RequestStatus
    created_at: datetime


class ViewingPage(BaseModel):
    items: list[Viewing]
    total: int


class ViewingUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["in_progress", "completed", "cancelled"]


async def create_viewing(auth: Access, data: ViewingCreate) -> tuple[Viewing, bool]:
    async with auth.transaction("client", guests=True) as db:
        # Revalidation locks the owner account or guest session before the duplicate checks.
        guest = auth.actor.kind == "guest"
        owner = "guest_id" if guest else "account_id"
        params = data.model_dump() | {"owner": auth.actor.id}
        prior = (
            (
                await db.execute(
                    text(f"""
            SELECT {COLUMNS} FROM viewing_requests
            WHERE {owner}=:owner AND idempotency_key=:idempotency_key
        """),
                    params,
                )
            )
            .mappings()
            .one_or_none()
        )
        if prior is not None:
            if any(prior[k] != v for k, v in data.model_dump(exclude={"idempotency_key"}).items()):
                raise ApplicationError(HTTPStatus.CONFLICT, "IDEMPOTENCY_CONFLICT")
            return Viewing.model_validate(prior), False
        title = await lock_active(db, data.property_id)
        duplicate = await db.scalar(
            text(f"""
            SELECT id FROM viewing_requests WHERE {owner}=:owner AND property_id=:property_id
                AND status IN ('new', 'in_progress')
        """),
            params,
        )
        if duplicate:
            raise ApplicationError(HTTPStatus.CONFLICT, "VIEWING_EXISTS")
        if guest:
            retry_after = await db.scalar(
                text("""
                SELECT ceil(extract(epoch FROM min(created_at) + interval '1 hour' - now()))::int
                FROM viewing_requests
                WHERE guest_id=:owner AND created_at >= now() - interval '1 hour'
                HAVING count(*) >= 5
            """),
                params,
            )
            if retry_after is not None:
                raise ApplicationError(
                    HTTPStatus.TOO_MANY_REQUESTS,
                    "RATE_LIMIT_EXCEEDED",
                    retry_after=max(1, retry_after),
                )
        row = (
            (
                await db.execute(
                    text(f"""
            INSERT INTO viewing_requests
                (id, property_id, property_title, {owner}, idempotency_key,
                 contact_name, email, phone, note)
            VALUES (:id, :property_id, :title, :owner, :idempotency_key,
                    :contact_name, :email, :phone, :note)
            RETURNING {COLUMNS}
        """),
                    params | {"title": title, "id": uuid4()},
                )
            )
            .mappings()
            .one()
        )
        await auth.audit(db, "viewing_created", "viewing", row.id)
        return Viewing.model_validate(row), True


@router.post("/requests/viewings", status_code=201, responses={200: {"model": Viewing}})
async def submit(
    request: Request, response: Response, auth: Authorized, body: ViewingCreate
) -> Viewing:
    await guest_limit(request, auth.actor, "guest.viewing.peer", 60, 3600)
    result, created = await create_viewing(auth, body)
    if not created:
        response.status_code = 200
    return result


@router.get("/account/requests")
async def personal(auth: Authorized) -> list[Viewing]:
    async with auth.transaction("client") as db:
        rows = (
            await db.execute(
                text(f"""
            SELECT {COLUMNS} FROM viewing_requests WHERE account_id=:user
            ORDER BY created_at DESC, id
        """),
                {"user": auth.actor.id},
            )
        ).mappings()
        return [Viewing.model_validate(row) for row in rows]


@router.get("/admin/requests")
async def inbox(
    auth: Authorized,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    status: RequestStatus | None = None,
) -> ViewingPage:
    async with auth.transaction("admin") as db:
        where = "WHERE status=:status" if status else ""
        params = {"status": status, "offset": (page - 1) * 20}
        total = await db.scalar(text(f"SELECT count(*) FROM viewing_requests {where}"), params)
        rows = (
            await db.execute(
                text(f"""
            SELECT {COLUMNS} FROM viewing_requests {where}
            ORDER BY created_at DESC, id LIMIT 20 OFFSET :offset
        """),
                params,
            )
        ).mappings()
        return ViewingPage(items=[Viewing.model_validate(row) for row in rows], total=total)


async def change_status(
    db: AsyncSession, auth: Access, viewing_id: UUID, target: RequestStatus
) -> Viewing:
    params = {"id": viewing_id, "user": auth.actor.id, "status": target}
    owned = "AND account_id=:user" if auth.actor.role == "client" else ""
    current = await db.scalar(
        text(f"""
        SELECT status FROM viewing_requests WHERE id=:id {owned} FOR UPDATE
    """),
        params,
    )
    if current is None:
        raise ApplicationError(HTTPStatus.NOT_FOUND, "RESOURCE_NOT_FOUND")
    transitions = {"new": {"in_progress", "cancelled"}, "in_progress": {"completed", "cancelled"}}
    if target not in transitions.get(current, set()):
        raise ApplicationError(HTTPStatus.CONFLICT, "STATE_CONFLICT")
    row = (
        (
            await db.execute(
                text(f"""
        UPDATE viewing_requests SET status=:status, updated_at=clock_timestamp()
        WHERE id=:id RETURNING {COLUMNS}
    """),
                params,
            )
        )
        .mappings()
        .one()
    )
    await auth.audit(db, f"viewing_{target}", "viewing", viewing_id)
    return Viewing.model_validate(row)


@router.post("/account/requests/{viewing_id}/cancel")
async def cancel(auth: Authorized, viewing_id: UUID) -> Viewing:
    async with auth.transaction("client") as db:
        return await change_status(db, auth, viewing_id, "cancelled")


@router.post("/admin/requests/{viewing_id}/status")
async def process(auth: Authorized, viewing_id: UUID, body: ViewingUpdate) -> Viewing:
    async with auth.transaction("admin") as db:
        return await change_status(db, auth, viewing_id, body.status)
