from datetime import datetime
from http import HTTPStatus
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from real_estate_ai.problems import ApplicationError

from .public import PropertyFields, Status

FIELDS = tuple(k for k in PropertyFields.model_fields if k != "photos")
NAMES = ", ".join(FIELDS)
VALUES = ", ".join(f":{key}" for key in FIELDS)


async def replace_photos(db: AsyncSession, property_id: UUID, photos: list[int]) -> None:
    available = await db.scalar(
        text("SELECT count(*) FROM property_media WHERE id = ANY(:photos)"), {"photos": photos}
    )
    if available != len(photos):
        raise ApplicationError(HTTPStatus.CONFLICT, "DEMO_MEDIA_MISSING")
    await db.execute(
        text("DELETE FROM property_photos WHERE property_id = :id"), {"id": property_id}
    )
    await db.execute(
        text("""
            INSERT INTO property_photos (property_id, media_id, position)
            VALUES (:id, :media, :position)
        """),
        [{"id": property_id, "media": media, "position": i} for i, media in enumerate(photos)],
    )


async def insert_property(
    db: AsyncSession,
    property_id: UUID,
    data: PropertyFields,
    *,
    status: Status = "draft",
    created: datetime | None = None,
) -> bool:
    row = await db.scalar(
        text(f"""
        INSERT INTO properties (id, {NAMES}, status, created_at, updated_at)
        VALUES (:id, {VALUES}, :status, coalesce(:created, now()), coalesce(:created, now()))
        ON CONFLICT (id) DO NOTHING RETURNING id
    """),
        data.model_dump(exclude={"photos"})
        | {"id": property_id, "status": status, "created": created},
    )
    if row is not None:
        await replace_photos(db, property_id, data.photos)
        return True
    return False
