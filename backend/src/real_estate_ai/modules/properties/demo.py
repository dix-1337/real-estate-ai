"""Deterministic, fictional addresses and offers. Never overwrite operator edits."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from random import Random
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from real_estate_ai.infrastructure.storage import S3Storage

from .public import PropertyFields, Status
from .writes import insert_property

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


def demo_id(index: int) -> UUID:
    return uuid5(NAMESPACE_URL, f"rea.local/listing/v1/{index}")


def listing(index: int) -> tuple[PropertyFields, Status]:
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
    if index >= 188:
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


async def seed_properties(sessions: async_sessionmaker[AsyncSession], storage: S3Storage) -> int:
    media = []
    for index in range(1, 10):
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
        for index in range(200):
            data, status = listing(index)
            added += await insert_property(
                db,
                demo_id(index),
                data,
                status=status,
                created=datetime(2026, 12, 1, tzinfo=UTC) - timedelta(hours=index * 3),
            )
        return added
