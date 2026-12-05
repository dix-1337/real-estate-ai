import hmac
from dataclasses import dataclass
from datetime import datetime, timedelta
from http import HTTPStatus
from math import ceil

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from .public import IdentityError
from .repositories import audit, execute, one, server_time


@dataclass(frozen=True, slots=True)
class Bucket:
    scope: str
    subject: str
    limit: int
    seconds: int


@dataclass(frozen=True, slots=True)
class Reservation:
    scope: str
    key: bytes
    start: datetime


class RateLimits:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], secret: str):
        self.sessions = sessions
        self.secret = secret.encode("utf-8")

    async def consume(self, bucket: Bucket) -> Reservation:
        key = hmac.digest(self.secret, f"{bucket.scope}\0{bucket.subject}".encode(), "sha256")
        async with self.sessions.begin() as db:
            now = await server_time(db)
            start = datetime.fromtimestamp(
                int(now.timestamp()) // bucket.seconds * bucket.seconds, tz=now.tzinfo
            )
            end = start + timedelta(seconds=bucket.seconds)
            row = await one(
                db,
                """
                INSERT INTO rate_limits (scope, subject_key, window_start, window_end, count)
                VALUES (:scope, :key, :start, :end, 1)
                ON CONFLICT (scope, subject_key, window_start)
                DO UPDATE SET count = rate_limits.count + 1 WHERE rate_limits.count < :limit
                RETURNING count
                """,
                scope=bucket.scope,
                key=key,
                start=start,
                end=end,
                limit=bucket.limit,
            )
            if row is not None and row.count == bucket.limit and bucket.scope != "login.email":
                await audit(db, "rate_limit_threshold", "reached", None, None)
        if row is None:
            raise IdentityError(
                HTTPStatus.TOO_MANY_REQUESTS,
                "RATE_LIMIT_EXCEEDED",
                retry_after=ceil((end - now).total_seconds()),
            )
        return Reservation(bucket.scope, key, start)

    @staticmethod
    async def release(db: AsyncSession, reservation: Reservation) -> None:
        await execute(
            db,
            """
            UPDATE rate_limits SET count = count - 1
            WHERE scope = :scope AND subject_key = :key AND window_start = :start AND count > 0
            """,
            scope=reservation.scope,
            key=reservation.key,
            start=reservation.start,
        )
