"""Local administration of listings with optimistic concurrency and an audit trail."""

from http import HTTPStatus
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from real_estate_ai.modules.identity.access import (
    Access,
    access,
    admin_preview_access,
    business_router,
)
from real_estate_ai.problems import ApplicationError

from .public import COLUMNS, Listing, PropertyFields, Status
from .router import photo_response
from .writes import FIELDS, insert_property, replace_photos

router = business_router("/admin/properties")
Authorized = Annotated[Access, Depends(access)]
TRANSITIONS = {
    "draft": {"active"},
    "active": {"inactive", "sold", "rented"},
    "inactive": {"active", "archived"},
    "sold": {"archived"},
    "rented": {"archived"},
    "archived": set(),
}


class ManagedListing(Listing):
    status: Status
    version: int


class ManagedPage(BaseModel):
    items: list[ManagedListing]
    total: int


class Edit(PropertyFields):
    version: int = Field(ge=1)


class Transition(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    status: Status
    version: int = Field(ge=1)


async def get_listing(db: AsyncSession, property_id: UUID, *, lock: bool = False) -> ManagedListing:
    suffix = "FOR UPDATE OF p" if lock else ""
    row = (
        (
            await db.execute(
                text(f"""
        SELECT {COLUMNS}, p.status, p.version FROM properties p WHERE p.id=:id {suffix}
    """),
                {"id": property_id},
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise ApplicationError(HTTPStatus.NOT_FOUND, "RESOURCE_NOT_FOUND")
    return ManagedListing.model_validate(dict(row))


@router.get("")
async def list_properties(
    auth: Authorized, page: Annotated[int, Query(ge=1, le=10000)] = 1, status: Status | None = None
) -> ManagedPage:
    async with auth.transaction("admin") as db:
        where = "WHERE status = :status" if status else ""
        params = {"status": status, "offset": (page - 1) * 20}
        total = await db.scalar(text(f"SELECT count(*) FROM properties {where}"), params)
        rows = (
            await db.execute(
                text(f"""
            SELECT {COLUMNS}, p.status, p.version FROM properties p {where}
            ORDER BY updated_at DESC, id LIMIT 20 OFFSET :offset
        """),
                params,
            )
        ).mappings()
        return ManagedPage(
            items=[ManagedListing.model_validate(dict(row)) for row in rows], total=total
        )


@router.get(
    "/media/{media_id}", response_class=Response, responses={200: {"content": {"image/webp": {}}}}
)
async def preview(
    request: Request, auth: Annotated[Access, Depends(admin_preview_access)], media_id: int
) -> Response:
    async with auth.transaction("admin") as db:
        key = await db.scalar(
            text("SELECT storage_key FROM property_media WHERE id=:id"), {"id": media_id}
        )
    return await photo_response(request, key)


@router.post("", status_code=201)
async def create(auth: Authorized, body: PropertyFields) -> ManagedListing:
    async with auth.transaction("admin") as db:
        property_id = uuid4()
        await insert_property(db, property_id, body)
        await auth.audit(db, "property_created", "property", property_id)
        return await get_listing(db, property_id)


@router.put("/{property_id}")
async def edit(auth: Authorized, property_id: UUID, body: Edit) -> ManagedListing:
    async with auth.transaction("admin") as db:
        current = await get_listing(db, property_id, lock=True)
        if current.version != body.version or current.status not in {"draft", "active", "inactive"}:
            raise ApplicationError(HTTPStatus.CONFLICT, "STATE_CONFLICT")
        assignments = ", ".join(f"{key} = :{key}" for key in FIELDS)
        await db.execute(
            text(f"""
            UPDATE properties SET {assignments}, version = version + 1, updated_at = now()
            WHERE id=:id
        """),
            body.model_dump(include=set(FIELDS)) | {"id": property_id},
        )
        if body.photos != current.photos:
            await replace_photos(db, property_id, body.photos)
        await auth.audit(db, "property_edited", "property", property_id)
        return await get_listing(db, property_id)


@router.post("/{property_id}/status")
async def transition(auth: Authorized, property_id: UUID, body: Transition) -> ManagedListing:
    async with auth.transaction("admin") as db:
        current = await get_listing(db, property_id, lock=True)
        if (
            current.version != body.version
            or body.status not in TRANSITIONS[current.status]
            or body.status == "sold"
            and current.deal != "sale"
            or body.status == "rented"
            and current.deal != "rent"
        ):
            raise ApplicationError(HTTPStatus.CONFLICT, "STATE_CONFLICT")
        await db.execute(
            text("""
            UPDATE properties SET status=:status, version=version+1, updated_at=now() WHERE id=:id
        """),
            {"id": property_id, "status": body.status},
        )
        await auth.audit(db, f"property_{body.status}", "property", property_id)
        return await get_listing(db, property_id)
