"""The active catalogue is the single source for the public site, clients and AI."""

from datetime import datetime
from http import HTTPStatus
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from real_estate_ai.problems import ApplicationError

Deal = Literal["rent", "sale"]
Kind = Literal["apartment", "house", "room"]
District = Literal[
    "Центральный",
    "Советский",
    "Первомайский",
    "Партизанский",
    "Заводской",
    "Ленинский",
    "Октябрьский",
    "Московский",
    "Фрунзенский",
]
Status = Literal["draft", "active", "inactive", "sold", "rented", "archived"]
Price = Annotated[int, Field(ge=1, le=999_999_999)]
Area = Annotated[float, Field(ge=1, le=10_000, multiple_of=0.1)]
Rooms = Annotated[int, Field(ge=1, le=30)]
Feature = Literal["furnished", "pets", "balcony", "parking"]
DEMO_MEDIA = range(1, 74)  # 1–9 remain available for existing listings.


class PropertyFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)

    title: str = Field(min_length=3, max_length=140)
    description: str = Field(min_length=5, max_length=3000)
    deal: Deal
    kind: Kind
    district: District
    address: str = Field(min_length=3, max_length=200)
    price: Price
    rooms: Rooms
    area: Area
    floor: int | None = Field(default=None, ge=1, le=100)
    floors: int | None = Field(default=None, ge=1, le=100)
    furnished: bool | None = None
    pets: bool | None = None
    balcony: bool | None = None
    parking: bool | None = None
    photos: list[int] = Field(min_length=1, max_length=9)

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if self.floor and self.floors and self.floor > self.floors:
            raise ValueError("Invalid floor")
        if self.deal == "sale" and self.pets is not None:
            raise ValueError("Pets apply to rental listings only")
        if len(set(self.photos)) != len(self.photos) or any(
            p not in DEMO_MEDIA for p in self.photos
        ):
            raise ValueError("Choose distinct photos from the demo library")
        if any("\0" in s for s in (self.title, self.address, self.description)):
            raise ValueError("Invalid text")
        return self


class Listing(PropertyFields):
    id: UUID


class Criteria(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deal: Deal | None = None
    kind: Kind | None = None
    district: District | None = None
    price_min: Price | None = None
    price_max: Price | None = None
    rooms: Rooms | None = None
    area_min: Area | None = None
    area_max: Area | None = None
    furnished: bool | None = None
    pets: bool | None = None
    balcony: bool | None = None
    parking: bool | None = None

    @model_validator(mode="after")
    def ranges(self) -> Self:
        if self.price_min and self.price_max and self.price_min > self.price_max:
            raise ValueError("Invalid price range")
        if self.area_min and self.area_max and self.area_min > self.area_max:
            raise ValueError("Invalid area range")
        if self.deal == "sale" and self.pets is not None:
            raise ValueError("Pets apply to rental listings only")
        return self


class CatalogQuery(Criteria):
    sort: Literal["new", "price_asc", "price_desc", "area_desc"] = "new"
    page: int = Field(default=1, ge=1, le=10000)
    size: int = Field(default=12, ge=1, le=48)


class CatalogPage(BaseModel):
    items: list[Listing]
    total: int
    page: int
    size: int


COLUMNS = """
    p.id, p.title, p.description, p.deal, p.kind, p.district, p.address, p.price,
    p.rooms, p.area, p.floor, p.floors, p.furnished, p.pets, p.balcony, p.parking,
    ARRAY(SELECT media_id FROM property_photos WHERE property_id = p.id ORDER BY position) AS photos
"""
SORT = {
    "new": "p.created_at DESC",
    "price_asc": "p.price",
    "price_desc": "p.price DESC",
    "area_desc": "p.area DESC",
}
PREDICATES = {
    "deal": "p.deal = :deal",
    "kind": "p.kind = :kind",
    "district": "p.district = :district",
    "rooms": "p.rooms = :rooms",
    "price_min": "p.price >= :price_min",
    "price_max": "p.price <= :price_max",
    "area_min": "p.area >= :area_min",
    "area_max": "p.area <= :area_max",
    "furnished": "p.furnished = :furnished",
    "pets": "p.pets = :pets",
    "balcony": "p.balcony = :balcony",
    "parking": "p.parking = :parking",
}


async def search(
    db: AsyncSession, query: CatalogQuery, *, prefer: list[Feature] | None = None
) -> CatalogPage:
    params = query.model_dump(include=set(PREDICATES), exclude_none=True)
    where = " AND ".join(["p.status = 'active'", *(PREDICATES[k] for k in params)])
    order = SORT[query.sort]
    if prefer:
        allowed = {"furnished", "pets", "balcony", "parking"}
        terms = [f"(p.{key} IS TRUE)::int" for key in sorted(allowed.intersection(prefer))]
        if terms:
            order = "(" + " + ".join(terms) + ") DESC, " + order
    rows = (
        (
            await db.execute(
                text(f"""
            SELECT {COLUMNS}, count(*) OVER () AS total FROM properties p
            WHERE {where} ORDER BY {order}, p.id LIMIT :size OFFSET :offset
        """),
                params | {"size": query.size, "offset": (query.page - 1) * query.size},
            )
        )
        .mappings()
        .all()
    )
    total = rows[0].total if rows else 0
    if not rows and query.page > 1:
        total = await db.scalar(text(f"SELECT count(*) FROM properties p WHERE {where}"), params)
    return CatalogPage(
        items=[Listing.model_validate(dict(row), extra="ignore") for row in rows],
        total=total,
        page=query.page,
        size=query.size,
    )


async def active_snapshots(
    db: AsyncSession, ids: list[UUID]
) -> dict[UUID, tuple[Listing, datetime]]:
    if not ids:
        return {}
    rows = (
        await db.execute(
            text(f"""
            SELECT {COLUMNS}, p.updated_at FROM properties p
            WHERE p.id = ANY(:ids) AND p.status = 'active'
        """),
            {"ids": ids},
        )
    ).mappings()
    return {
        row.id: (Listing.model_validate(dict(row), extra="ignore"), row.updated_at) for row in rows
    }


async def active_by_ids(db: AsyncSession, ids: list[UUID]) -> dict[UUID, Listing]:
    return {uid: item for uid, (item, _) in (await active_snapshots(db, ids)).items()}


async def lock_active(db: AsyncSession, property_id: UUID) -> str:
    title = await db.scalar(
        text("SELECT title FROM properties WHERE id = :id AND status = 'active' FOR SHARE"),
        {"id": property_id},
    )
    if title is None:
        raise ApplicationError(HTTPStatus.CONFLICT, "PROPERTY_NOT_AVAILABLE")
    return title
