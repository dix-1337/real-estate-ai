import asyncio
import os
import tempfile
from http import HTTPStatus
from pathlib import Path
from uuid import UUID

from .public import IdentityError


class MarkerConflict(Exception):
    pass


def sync_directory(path: Path) -> None:
    if not hasattr(os, "O_DIRECTORY"):
        raise OSError("Security markers require a Linux journal volume")
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def check_marker_directory(path: Path) -> None:
    sync_directory(path)
    with tempfile.TemporaryFile(dir=path) as probe:
        os.fsync(probe.fileno())


def publish_marker(directory: Path, account: UUID, change: UUID, previous: UUID | None) -> None:
    sync_directory(directory)
    import fcntl

    marker = directory / str(account)
    lock = directory / f"{account}.lock"
    payload = f"{account} {change}\n"
    with lock.open("a", encoding="ascii") as lock_file:
        fcntl.flock(lock_file, fcntl.LOCK_EX)
        if marker.exists():
            with marker.open("r", encoding="ascii") as current:
                content = current.read()
                if content == payload:
                    os.fsync(current.fileno())
                    sync_directory(directory)
                    return
            if previous is None or content != f"{account} {previous}\n":
                raise MarkerConflict("Security marker has a different change ID")
        elif previous is not None:
            raise MarkerConflict("Previous security marker is missing")

        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=directory, encoding="ascii", mode="w", delete=False
            ) as temp:
                temp_path = Path(temp.name)
                temp.write(payload)
                temp.flush()
                os.fsync(temp.fileno())
            os.replace(temp_path, marker)
            sync_directory(directory)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)


async def publish_security_change(
    directory: Path, account: UUID, change: UUID, previous: UUID | None
) -> None:
    try:
        await asyncio.to_thread(publish_marker, directory, account, change, previous)
    except (OSError, MarkerConflict, UnicodeError) as error:
        raise IdentityError(HTTPStatus.SERVICE_UNAVAILABLE, "SERVICE_UNAVAILABLE") from error
