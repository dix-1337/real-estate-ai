from typing import Annotated
from uuid import UUID

from fastapi import Depends, Response
from pydantic import BaseModel
from sqlalchemy import text

from real_estate_ai.modules.identity.access import Access, access, business_router
from real_estate_ai.modules.properties.public import Listing, active_by_ids, lock_active

router = business_router("/account/favorites")
Authorized = Annotated[Access, Depends(access)]


class Favorite(BaseModel):
    property_id: UUID
    listing: Listing | None


@router.get("")
async def favorites(auth: Authorized) -> list[Favorite]:
    async with auth.transaction("client") as db:
        ids = list(
            await db.scalars(
                text("""
            SELECT property_id FROM favorites WHERE account_id=:user
            ORDER BY created_at DESC, property_id
        """),
                {"user": auth.actor.id},
            )
        )
        listings = await active_by_ids(db, ids)
        return [Favorite(property_id=uid, listing=listings.get(uid)) for uid in ids]


@router.put("/{property_id}", status_code=204)
async def add(auth: Authorized, property_id: UUID) -> Response:
    async with auth.transaction("client") as db:
        await lock_active(db, property_id)
        await db.execute(
            text("""
            INSERT INTO favorites (account_id, property_id)
            VALUES (:user, :id) ON CONFLICT DO NOTHING
        """),
            {"user": auth.actor.id, "id": property_id},
        )
    return Response(status_code=204)


@router.delete("/{property_id}", status_code=204)
async def remove(auth: Authorized, property_id: UUID) -> Response:
    async with auth.transaction("client") as db:
        await db.execute(
            text("DELETE FROM favorites WHERE account_id=:user AND property_id=:id"),
            {"user": auth.actor.id, "id": property_id},
        )
    return Response(status_code=204)
