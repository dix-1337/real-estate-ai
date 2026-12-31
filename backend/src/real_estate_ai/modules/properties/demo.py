"""Deterministic, fictional addresses and offers. Never overwrite operator edits."""

from datetime import UTC, datetime, timedelta
from functools import cache
from pathlib import Path
from random import Random
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from real_estate_ai.infrastructure.storage import S3Storage

from .public import COLUMNS, DEMO_MEDIA, PropertyFields, Status
from .writes import insert_property, replace_photos

STREETS = {
    "Центральный": ("ул. Тихая", "пр. Победителей", "ул. Гвардейская"),
    "Советский": ("ул. Веры Хоружей", "ул. Сурганова", "ул. Зелёный Луг"),
    "Первомайский": ("ул. Калиновского", "ул. Руссиянова", "ул. Купревича"),
    "Партизанский": ("ул. Захарова", "ул. Фроликова", "ул. Козлова"),
    "Заводской": ("ул. Ташкентская", "ул. Герасименко", "ул. Ангарская"),
    "Ленинский": ("ул. Маяковского", "ул. Денисовская", "ул. Плеханова"),
    "Октябрьский": ("ул. Чкалова", "ул. Аэродромная", "ул. Жуковского"),
    "Московский": ("пр. Газеты Правда", "ул. Есенина", "ул. Алибегова"),
    "Фрунзенский": ("ул. Притыцкого", "ул. Каменногорская", "ул. Одинцова"),
}
PHOTO_DIR = Path(__file__).with_name("photos")
COUNT = 200
ACTIVE = 188


def demo_id(index: int) -> UUID:
    return uuid5(NAMESPACE_URL, f"rea.local/listing/v1/{index}")


def _original(index: int) -> tuple[PropertyFields, Status]:
    """Keep the original fixture intact to identify untouched v1 galleries."""
    rng = Random(5012 + index)  # reproducible synthetic data
    district = list(STREETS)[index % 9]
    street = STREETS[district][index // 9 % 3]
    address = f"{street}, {index // 27 * 9 + index % 9 + 1}"
    kind = (
        "apartment",
        "house",
        "apartment",
        "room",
        "apartment",
        "apartment",
        "house",
        "apartment",
        "apartment",
        "room",
        "apartment",
    )[index % 11]
    deal = "rent" if index % 4 in (0, 3) or kind == "room" else "sale"
    floors = rng.choice([5, 9, 12, 16])
    floor = rng.randint(1, floors)
    if kind == "room":
        rooms = 1
        area = rng.randint(120, 232) / 10
        photos = [7, 3, 2]
        title = "Отдельная комната с рабочим местом"
        description = "Комната в квартире с общей кухней и раздельным санузлом. Окно во двор."
    elif kind == "house":
        rooms = rng.randint(3, 6)
        area = rooms * 24 + rng.randint(90, 430) / 10
        floor, floors = None, rng.choice([1, 2])
        photos = [4 if index % 2 else 5, 6, 8]
        title = rng.choice(["Семейный дом с садом", "Дом с террасой и участком"])
        description = "Отдельный вход, просторная гостиная и кухня-столовая. На участке сад."
    else:
        rooms = 2 if index == 0 else rng.randint(1, 4)
        area = rooms * 15 + rng.randint(156, 335) / 10
        photos = [[1, 3, 2], [9, 2, 8], [2, 8, 3], [3, 9, 2], [8, 2, 1]][index % 5]
        title = f"{rooms}-комнатная квартира " + rng.choice(
            ["с видом во двор", "в жилом квартале", "с большой кухней", "рядом со сквером"]
        )
        description = rng.choice(
            [
                "Светлая кухня, раздельный санузел и ниша под шкаф в прихожей.",
                "Большие окна, утеплённый фасад и место для хранения велосипедов в подъезде.",
                "Окна выходят на тихий двор. В прихожей предусмотрена гардеробная.",
            ]
        )
    if deal == "sale":
        price = round(area * rng.randint(3300, 5700) / 100) * 100
        description += " Срок передачи ключей обсуждается при встрече."
    else:
        price = 1450 if index == 0 else round((area * rng.randint(20, 32) + 200) / 10) * 10
        description += " Долгосрочная аренда. Коммунальные услуги оплачиваются отдельно."
    status: Status = "active"
    if index >= ACTIVE:
        status = ("draft", "inactive", "archived", "sold" if deal == "sale" else "rented")[
            index % 4
        ]
    return PropertyFields(
        title=title,
        description=description,
        district=district,
        address=address,
        kind=kind,
        deal=deal,
        price=price,
        rooms=rooms,
        area=area,
        floor=floor,
        floors=floors,
        furnished=rng.choice([True, True, None, False]) if kind != "room" else True,
        parking=rng.choice([True, None, False]),
        balcony=rng.choice([True, None, False]),
        pets=rng.choice([True, None, False]) if deal == "rent" else None,
        photos=photos,
    ), status


# Each tier has furnished living rooms, vacant rooms and kitchens, in small/large pairs.
INTERIORS = (
    ((10, 11, 18, 19), (14, 15), (12, 13, 16, 17, 20, 21)),
    ((22, 23, 30, 31), (26, 27), (24, 25, 28, 29, 32, 33)),
    ((34, 35, 42, 43), (38, 39), (36, 37, 40, 41)),
)
FACADES = {5: (60, 61, 62), 9: (63, 64, 65), 12: (66, 67), 16: (68, 69)}


def _tier(item: PropertyFields) -> int:
    # Match the fixture's unit prices, excluding the fixed part of monthly rent.
    if item.deal == "rent":
        rate = (item.price - 200) / item.area
        return 0 if rate < 24 else 1 if rate < 29 else 2
    rate = item.price / item.area
    return 0 if rate < 4100 else 1 if rate < 5000 else 2


def _neighbors(items: list[PropertyFields]) -> list[tuple[set[int], set[int]]]:
    # Earlier assignments one or two places away in each alternative public sort.
    neighbors: list[tuple[set[int], set[int]]] = [(set(), set()) for _ in items]
    ids = [demo_id(i) for i in range(ACTIVE)]
    for key in (lambda p: p.price, lambda p: -p.price, lambda p: -p.area):
        order = sorted(range(ACTIVE), key=lambda i: (key(items[i]), ids[i]))
        for gap in (1, 2):
            for a, b in zip(order[:-gap], order[gap:], strict=True):
                neighbors[max(a, b)][gap - 1].add(min(a, b))
    return neighbors


@cache
def _galleries() -> tuple[tuple[int, ...], ...]:
    """Allocate in stable catalogue order, independent of DB contents and call order."""
    items = [_original(i)[0] for i in range(COUNT)]
    neighbors = _neighbors(items)
    last_cover: dict[int, int] = {}
    last_seen: dict[int, int] = {}
    galleries: list[tuple[int, ...]] = []
    for index, item in enumerate(items):
        nearby = [{galleries[j][0] for j in group} for group in neighbors[index]]
        gallery = _gallery(item, index, nearby, last_cover, last_seen)
        galleries.append(gallery)
        last_cover[gallery[0]] = index
        last_seen.update(dict.fromkeys(gallery, index))
    return tuple(galleries)


def _gallery(
    item: PropertyFields,
    index: int,
    nearby: list[set[int]],
    last_cover: dict[int, int],
    last_seen: dict[int, int],
) -> tuple[int, ...]:
    tier = _tier(item)

    def repeat(n: int) -> tuple[bool, ...]:
        distance = index - last_cover.get(n, -100)
        return distance < 6, n in nearby[0], distance < 12, n in nearby[1]

    def oldest(pool: tuple[int, ...]) -> int:
        return min(pool, key=lambda n: last_seen.get(n, -100))

    if item.kind == "house":
        start = 50 if item.floors == 1 else 55
        preferred = start + tier * 2 + int(item.area >= 140 or item.rooms >= 5)
        cover = min(
            range(start, start + 5),
            key=lambda n: (repeat(n), abs(n - preferred), last_cover.get(n, -100)),
        )
        # Only garden views or interiors without a visible urban skyline.
        living = (70, 19) if tier == 0 else (23, 31)
        if item.furnished is False:
            living = (15, 71) if tier == 0 else (71,)
        kitchen = ((72, 17, 21), (73, 28, 72, 24), (73, 36))[tier]
        return cover, oldest(living), oldest(kitchen)

    facades = FACADES[item.floors]
    facade = min(
        facades,
        key=lambda n: (
            index - last_seen.get(n, -100) < 6,
            abs(n - facades[0] - tier),
            last_seen.get(n, -100),
        ),
    )
    if item.kind == "room":
        preferred = 44 + (item.area - 12) / 2.3
        cover = min(
            range(44, 50), key=lambda n: (repeat(n), abs(n - preferred), last_cover.get(n, -100))
        )
        return cover, oldest(INTERIORS[min(tier, 1)][2]), facade

    furnished, vacant, kitchens = INTERIORS[tier]
    if tier == 2 and item.floor is not None and item.floor <= 3:
        # A street-level flat cannot have a panoramic skyline view.
        furnished, vacant, kitchens = (42, 23), (26, 27), (36, 33)
    living = vacant if item.furnished is False else furnished
    if item.furnished is None:
        living += vacant
    large = item.rooms >= 3 or item.area >= 55
    big_kitchen = large or "большой кухней" in item.title
    # Prefer the room, rotating to a kitchen when a similar cover is nearby.
    cover = min(
        living + kitchens,
        key=lambda n: (
            repeat(n),
            n % 2 != (large if n in living else big_kitchen),
            n not in living,
            last_cover.get(n, -100),
        ),
    )
    other = kitchens[int(big_kitchen) :: 2] if cover in living else living[int(large) :: 2]
    return cover, oldest(other), facade


def listing(index: int) -> tuple[PropertyFields, Status]:
    data, status = _original(index)
    data.photos = list(_galleries()[index])
    return data, status


async def _upgrade_gallery(
    db: AsyncSession, index: int, created: datetime, photos: list[int]
) -> None:
    # Only the exact original seed may be upgraded. Lock against concurrent admin edits.
    original, status = _original(index)
    params = {"id": demo_id(index), "created": created, "status": status}
    result = await db.execute(
        text(f"""
            SELECT {COLUMNS} FROM properties p
            WHERE id=:id AND version=1 AND status=:status
              AND created_at=:created AND updated_at=:created
            FOR UPDATE OF p
        """),
        params,
    )
    row = result.mappings().one_or_none()
    if row is not None and PropertyFields.model_validate(dict(row), extra="ignore") == original:
        await replace_photos(db, demo_id(index), photos)
        await db.execute(
            text("UPDATE properties SET version=version+1, updated_at=now() WHERE id=:id"),
            {"id": params["id"]},
        )


async def seed_properties(sessions: async_sessionmaker[AsyncSession], storage: S3Storage) -> int:
    media = []
    for index in DEMO_MEDIA:
        key = f"prototype/{uuid5(NAMESPACE_URL, f'rea.local/photos/v1/{index}')}.webp"
        data = (PHOTO_DIR / f"{index}.webp").read_bytes()
        await storage.upload(key, data, content_type="image/webp")
        media.append({"id": index, "key": key})
    async with sessions.begin() as db:
        await db.execute(
            text("""
            INSERT INTO property_media (id, storage_key) VALUES (:id, :key)
            ON CONFLICT (id) DO NOTHING
        """),
            media,
        )
        added = 0
        for index in range(COUNT):
            data, status = listing(index)
            created = datetime(2026, 12, 1, tzinfo=UTC) - timedelta(hours=index * 3)
            if await insert_property(db, demo_id(index), data, status=status, created=created):
                added += 1
            else:
                await _upgrade_gallery(db, index, created, data.photos)
        return added
