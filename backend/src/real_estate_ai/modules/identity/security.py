import asyncio
import base64
import binascii
import hashlib
import secrets
import unicodedata
from collections.abc import Awaitable, Callable
from functools import lru_cache
from gzip import open as gzip_open
from pathlib import Path

from argon2 import PasswordHasher, profiles
from argon2.exceptions import VerifyMismatchError
from email_validator import validate_email

HASHER = PasswordHasher.from_parameters(profiles.RFC_9106_LOW_MEMORY)


class KdfBusy(Exception):
    pass


def encode_token(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def decode_token(value: str | None) -> bytes | None:
    if value is None or len(value) != 43 or not value.isascii():
        return None
    try:
        raw = base64.b64decode(value + "=", altchars=b"-_", validate=True)
    except ValueError, binascii.Error:
        return None
    return raw if encode_token(raw) == value else None


def token_digest(value: str | None) -> bytes | None:
    raw = decode_token(value)
    return hashlib.sha256(raw).digest() if raw is not None else None


def canonical_email(value: str) -> str:
    result = validate_email(value.strip(), check_deliverability=False, allow_smtputf8=False)
    if result.ascii_email is None or len(result.ascii_email) > 254:
        raise ValueError("Invalid email")
    return result.ascii_email.lower()


def normalize_password(value: str) -> str:
    return unicodedata.normalize("NFC", value)


@lru_cache(maxsize=1)
def blocklist() -> frozenset[str]:
    path = Path(__file__).with_name("common-passwords.txt.gz")
    with gzip_open(path, "rt", encoding="utf-8") as source:
        return frozenset(normalize_password(line.rstrip("\r\n")).casefold() for line in source)


def new_password(value: str) -> str:
    password = normalize_password(value)
    if not 15 <= len(password) <= 128 or password.casefold() in blocklist():
        raise ValueError("Weak password")
    password.encode("utf-8")
    return password


def _verify(password_hash: str, password: bytes, *, rehash: bool) -> tuple[bool, str | None]:
    try:
        HASHER.verify(password_hash, password)
    except VerifyMismatchError:
        return False, None
    replacement = (
        HASHER.hash(password) if rehash and HASHER.check_needs_rehash(password_hash) else None
    )
    return True, replacement


class PasswordVerifier:
    def __init__(self) -> None:
        self._running = asyncio.Semaphore(2)
        self._admitted = 0

    async def start(self) -> None:
        self._dummy = await asyncio.to_thread(HASHER.hash, secrets.token_urlsafe(32))

    async def verify(self, stored: str | None, password: str) -> tuple[bool, str | None]:
        return await self._submit(self._verify_password, stored, password)

    async def hash(self, password: str) -> str:
        return await self._submit(self._hash_password, password)

    async def _submit[T, **P](
        self, work: Callable[P, Awaitable[T]], *args: P.args, **kwargs: P.kwargs
    ) -> T:
        if self._admitted >= 10:
            raise KdfBusy
        self._admitted += 1
        # The task owns its slot until the thread exits, including after client cancellation.
        task = asyncio.create_task(self._run(work, *args, **kwargs))
        return await asyncio.shield(task)

    async def _run[T, **P](
        self, work: Callable[P, Awaitable[T]], *args: P.args, **kwargs: P.kwargs
    ) -> T:
        try:
            async with self._running:
                return await work(*args, **kwargs)
        finally:
            self._admitted -= 1

    async def _verify_password(self, stored: str | None, password: str) -> tuple[bool, str | None]:
        try:
            encoded = password.encode("utf-8")
        except UnicodeEncodeError:
            stored = None
            encoded = b"invalid input"
        valid, updated = await asyncio.to_thread(
            _verify, stored or self._dummy, encoded, rehash=stored is not None
        )
        return valid and stored is not None, updated

    async def _hash_password(self, password: str) -> str:
        return await asyncio.to_thread(HASHER.hash, password)
