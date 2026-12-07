import asyncio
import logging
import secrets
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from email.policy import SMTP
from uuid import UUID, uuid4

from procrastinate import App, JobContext
from procrastinate.jobs import Job
from procrastinate.retry import BaseRetryStrategy, RetryDecision
from psycopg import OperationalError as PsycopgOperationalError
from sqlalchemy import RowMapping
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.exc import TimeoutError as DatabaseTimeout
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from real_estate_ai.config import Settings
from real_estate_ai.infrastructure.database import create_database_engine
from real_estate_ai.infrastructure.email import Delivery, send_local_email
from real_estate_ai.infrastructure.queue import (
    LOCK_OWNED_ATTEMPT,
    WorkerHeartbeatExpired,
)

from .repositories import execute, one, server_time
from .security import encode_token, token_digest
from .services import lock_accounts

logger = logging.getLogger(__name__)
VERIFY_TTL = timedelta(hours=24)
PURPOSE = "email_verification"
RESET_TTL = timedelta(minutes=30)
RESET_PURPOSE = "password_reset"
EMAIL_CHANGE_PURPOSE = "email_change"
RETRY_DELAYS = (30, 120)
SENDER = "identity@example.invalid"


class DeliveryRetry(Exception):
    pass


class MailRetryStrategy(BaseRetryStrategy):
    def get_retry_decision(self, *, exception: BaseException, job: Job) -> RetryDecision | None:
        retryable = (
            DeliveryRetry,
            WorkerHeartbeatExpired,
            TimeoutError,
            OperationalError,
            PsycopgOperationalError,
            DatabaseTimeout,
        )
        disconnected = isinstance(exception, DBAPIError) and exception.connection_invalidated
        if not (isinstance(exception, retryable) or disconnected) or job.attempts >= len(
            RETRY_DELAYS
        ):
            return None
        retry_at = datetime.now(UTC) + timedelta(seconds=RETRY_DELAYS[job.attempts])
        if retry_at >= datetime.fromisoformat(job.task_kwargs["deadline"]):
            return None
        return RetryDecision(retry_at=retry_at)


def eligible_pending(account: RowMapping | None, now: datetime) -> bool:
    return bool(
        account
        and account.role == "client"
        and account.status == "pending"
        and account.email_verified_at is None
        and account.applied_change_id is not None
        and now < account.pending_expires_at
    )


def current_verification(
    account: RowMapping | None, operation: RowMapping | None, now: datetime
) -> bool:
    return eligible_pending(account, now) and current_operation(account, operation, now, PURPOSE)


def eligible_recovery(account: RowMapping | None) -> bool:
    return bool(account and account.status == "active" and account.applied_change_id is not None)


def current_operation(
    account: RowMapping | None, operation: RowMapping | None, now: datetime, purpose: str
) -> bool:
    return bool(
        account
        and operation
        and operation.account_id == account.id
        and operation.purpose == purpose
        and operation.security_version == account.security_version
        and operation.used_at is None
        and operation.revoked_at is None
        and now < operation.operation_expires_at
    )


async def insert_token_operation(
    db: AsyncSession,
    account: RowMapping,
    purpose: str,
    now: datetime,
    deadline: datetime,
    *,
    target_email: str | None = None,
) -> UUID:
    operation = uuid4()
    await execute(
        db,
        """
        INSERT INTO account_tokens
            (id, account_id, purpose, security_version, created_at, operation_expires_at,
                target_email)
        VALUES (:id, :account, :purpose, :version, :now, :deadline, :target_email)
        """,
        id=operation,
        account=account.id,
        purpose=purpose,
        version=account.security_version,
        now=now,
        deadline=deadline,
        target_email=target_email,
    )
    return operation


async def revoke_token_operations(
    db: AsyncSession, account: UUID, now: datetime, *, purpose: str | None = None
) -> None:
    await execute(
        db,
        """
        UPDATE account_tokens SET revoked_at = :now, delivery_state = 'cancelled'
        WHERE account_id = :account AND used_at IS NULL AND revoked_at IS NULL
            AND (CAST(:purpose AS text) IS NULL OR purpose = :purpose)
        """,
        account=account,
        now=now,
        purpose=purpose,
    )


def may_deliver(
    account: RowMapping | None, operation: RowMapping | None, now: datetime, purpose: str
) -> bool:
    if purpose in (RESET_PURPOSE, EMAIL_CHANGE_PURPOSE):
        return (
            eligible_recovery(account)
            and account.pending_change_id is None
            and current_operation(account, operation, now, purpose)
        )
    return current_verification(account, operation, now) and (
        account.pending_change_id is None
        or account.pending_verification_id not in (None, operation.id)
    )


async def acquire_job_attempt(db: AsyncSession, job: Job) -> bool:
    # SQLAlchemy owns this transaction. Use its Psycopg connection for the same
    # row lock used by queue recovery and fenced completion.
    connection = await db.connection()
    driver = (await connection.get_raw_connection()).driver_connection
    cursor = await driver.execute(LOCK_OWNED_ATTEMPT, (job.id, job.worker_id, job.attempts))
    return await cursor.fetchone() is not None


async def deliver(
    sessions: async_sessionmaker[AsyncSession],
    settings: Settings,
    job: Job,
    operation_id: UUID,
    purpose: str = PURPOSE,
) -> None:
    raw = encode_token(secrets.token_bytes(32))
    attempt_id = uuid4()
    async with sessions.begin() as db:
        if not await acquire_job_attempt(db, job):
            return
        owner = await one(
            db, "SELECT account_id FROM account_tokens WHERE id = :id", id=operation_id
        )
        if owner is None:
            return
        account = (await lock_accounts(db, owner.account_id)).get(owner.account_id)
        operation = await one(
            db, "SELECT * FROM account_tokens WHERE id = :id FOR UPDATE", id=operation_id
        )
        now = await server_time(db)
        if (
            not may_deliver(account, operation, now, purpose)
            or operation.delivery_attempt > job.attempts
            or operation.delivery_state == "sent"
        ):
            return
        attempt = job.attempts + 1
        await execute(
            db,
            """
            UPDATE account_tokens
            SET token_hash = :digest, issued_at = :now, expires_at = :deadline,
                delivery_attempt = :attempt, delivery_state = 'sending'
            WHERE id = :id
            """,
            id=operation_id,
            digest=token_digest(raw),
            now=now,
            deadline=operation.operation_expires_at,
            attempt=attempt,
        )
        await admit_smtp(db, attempt_id, account.id, now)
        recipient = operation.target_email if purpose == EMAIL_CHANGE_PURPOSE else account.email

    if purpose == RESET_PURPOSE:
        subject = "Восстановление пароля в Real Estate AI"
        link = f"{settings.identity_origin}/reset-password#{raw}"
        body = (
            f"Откройте ссылку, чтобы задать новый пароль:\n\n{link}\n\n"
            "Если вы не запрашивали восстановление, проигнорируйте это письмо.\n"
        )
    elif purpose == EMAIL_CHANGE_PURPOSE:
        subject = "Подтвердите новый Email в Real Estate AI"
        link = f"{settings.identity_origin}/confirm-email#{raw}"
        body = (
            f"Откройте ссылку и подтвердите смену Email в своём аккаунте:\n\n{link}\n\n"
            "Если вы не запрашивали смену Email, проигнорируйте это письмо.\n"
        )
    else:
        subject = "Подтвердите Email в Real Estate AI"
        link = f"{settings.identity_origin}/verify-email#{raw}"
        body = (
            f"Откройте ссылку и введите пароль, заданный при регистрации:\n\n{link}\n\n"
            "Если вы не регистрировались, проигнорируйте это письмо.\n"
        )
    result = await send_security_email(settings, recipient, subject, body)
    # If this transaction fails after SMTP acceptance, a retry can send another
    # message. The next admitted attempt replaces the token under the job fence.
    async with sessions.begin() as db:
        await close_smtp_attempt(db, attempt_id, result)
        if await acquire_job_attempt(db, job):
            await execute(
                db,
                """
                UPDATE account_tokens SET delivery_state = :state
                WHERE id = :id AND delivery_attempt = :attempt AND revoked_at IS NULL
                """,
                id=operation_id,
                attempt=attempt,
                state="sent" if result is Delivery.SENT else "failed",
            )

    check_delivery(result, job)


async def admit_smtp(db: AsyncSession, attempt: UUID, account: UUID, now: datetime) -> None:
    await execute(
        db,
        "INSERT INTO security_mail_attempts VALUES (:id, :account, :now)",
        id=attempt,
        account=account,
        now=now,
    )


async def close_smtp_attempt(db: AsyncSession, attempt: UUID, result: Delivery) -> None:
    if result is not Delivery.UNKNOWN:
        await execute(db, "DELETE FROM security_mail_attempts WHERE id = :id", id=attempt)


async def send_security_email(
    settings: Settings, recipient: str, subject: str, body: str
) -> Delivery:
    message = EmailMessage(policy=SMTP)
    message["From"] = SENDER
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body, cte="quoted-printable")
    return await asyncio.to_thread(
        send_local_email,
        settings.smtp_host,
        settings.smtp_port,
        SENDER,
        recipient,
        message.as_bytes(),
    )


def check_delivery(result: Delivery, job: Job) -> None:
    if result is not Delivery.SENT:
        logger.warning("Security email delivery %s for job %s", result.value, job.id)
    if result in (Delivery.RETRY, Delivery.UNKNOWN):
        raise DeliveryRetry from None


def register_verification_mail(app: App, settings: Settings):
    return _register_mail(app, settings, "identity.verification_mail", PURPOSE)


def register_recovery_mail(app: App, settings: Settings):
    return _register_mail(app, settings, "identity.recovery_mail", RESET_PURPOSE)


def register_email_change_mail(app: App, settings: Settings):
    return _register_mail(app, settings, "identity.email_change_mail", EMAIL_CHANGE_PURPOSE)


async def deliver_email_change_notice(
    sessions: async_sessionmaker[AsyncSession], settings: Settings, job: Job, operation_id: UUID
) -> None:
    attempt = uuid4()
    async with sessions.begin() as db:
        if not await acquire_job_attempt(db, job):
            return
        notice = await one(db, "SELECT * FROM email_change_notices WHERE id = :id", id=operation_id)
        if notice is None:
            return
        account = (await lock_accounts(db, notice.account_id)).get(notice.account_id)
        notice = await one(
            db, "SELECT * FROM email_change_notices WHERE id = :id FOR UPDATE", id=operation_id
        )
        now = await server_time(db)
        if (
            account is None
            or account.status == "deleting"
            or notice is None
            or now >= notice.expires_at
        ):
            return
        await admit_smtp(db, attempt, account.id, now)

    result = await send_security_email(
        settings,
        notice.recipient,
        "Email аккаунта Real Estate AI изменён",
        "Email вашего аккаунта изменён. Если вы не запрашивали смену, обратитесь в поддержку.\n",
    )
    async with sessions.begin() as db:
        await close_smtp_attempt(db, attempt, result)
        if await acquire_job_attempt(db, job) and result in (Delivery.SENT, Delivery.REJECTED):
            await execute(db, "DELETE FROM email_change_notices WHERE id = :id", id=operation_id)
    check_delivery(result, job)


def register_email_change_notice(app: App, settings: Settings):
    @app.task(
        name="identity.email_change_notice",
        queue="security_mail",
        pass_context=True,
        retry=MailRetryStrategy(),
    )
    async def send_notice(context: JobContext, operation_id: str, deadline: str) -> None:
        engine = create_database_engine(settings)
        try:
            await deliver_email_change_notice(
                async_sessionmaker(engine), settings, context.job, UUID(operation_id)
            )
        finally:
            await engine.dispose()

    return send_notice


def _register_mail(app: App, settings: Settings, name: str, purpose: str):
    @app.task(
        name=name,
        queue="security_mail",
        pass_context=True,
        retry=MailRetryStrategy(),
    )
    async def send_mail(context: JobContext, operation_id: str, deadline: str) -> None:
        engine = create_database_engine(settings)
        try:
            await deliver(
                async_sessionmaker(engine), settings, context.job, UUID(operation_id), purpose
            )
        finally:
            await engine.dispose()

    return send_mail
