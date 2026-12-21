from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import Query, Request, Response
from sqlalchemy import text

from real_estate_ai.infrastructure.storage import StorageError
from real_estate_ai.modules.identity.access import business_router
from real_estate_ai.problems import ApplicationError

from .public import CatalogPage, CatalogQuery, Listing, active_by_ids, search

router = business_router("/properties")


@router.get("")
async def catalog(request: Request, query: Annotated[CatalogQuery, Query()]) -> CatalogPage:
    async with request.app.state.db_sessions() as db:
        return await search(db, query)


@router.get("/{property_id}")
async def details(request: Request, property_id: UUID) -> Listing:
    async with request.app.state.db_sessions() as db:
        listing = (await active_by_ids(db, [property_id])).get(property_id)
        if listing is None:
            raise ApplicationError(HTTPStatus.NOT_FOUND, "RESOURCE_NOT_FOUND")
        return listing


@router.get(
    "/{property_id}/photos/{media_id}",
    response_class=Response,
    responses={200: {"content": {"image/webp": {}}}},
)
async def photo(request: Request, property_id: UUID, media_id: int) -> Response:
    async with request.app.state.db_sessions() as db:
        key = await db.scalar(
            text("""
                SELECT m.storage_key FROM properties p
                JOIN property_photos f ON f.property_id = p.id
                JOIN property_media m ON m.id = f.media_id
                WHERE p.id = :id AND p.status = 'active' AND m.id = :media
            """),
            {"id": property_id, "media": media_id},
        )
    return await photo_response(request, key)


async def photo_response(request: Request, key: str | None) -> Response:
    if key is None:
        raise ApplicationError(HTTPStatus.NOT_FOUND, "RESOURCE_NOT_FOUND")
    try:
        data = await request.app.state.storage.download(key)
    except StorageError:
        raise ApplicationError(HTTPStatus.SERVICE_UNAVAILABLE, "PHOTO_UNAVAILABLE") from None
    return Response(
        data,
        media_type="image/webp",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )
