from __future__ import annotations

import asyncio
from collections.abc import Callable

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from real_estate_ai.config import Settings


class StorageError(Exception):
    """Object storage could not complete the request."""


class ObjectNotFound(StorageError):
    """The object does not exist."""


def _request[**P, T](operation: Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T:
    try:
        return operation(*args, **kwargs)
    except ClientError as error:
        if error.response["Error"]["Code"] in {"404", "NoSuchKey", "NotFound"}:
            raise ObjectNotFound("Object does not exist") from None
        raise StorageError("Object storage request failed") from None
    except BotoCoreError, OSError:
        raise StorageError("Object storage request failed") from None


class S3Storage:
    def __init__(self, settings: Settings) -> None:
        self._bucket = "rea-objects"
        self._client = boto3.client(
            "s3",
            endpoint_url=str(settings.s3_endpoint),
            region_name="us-east-1",
            aws_access_key_id=settings.s3_access_key.get_secret_value(),
            aws_secret_access_key=settings.s3_secret_key.get_secret_value(),
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                connect_timeout=2,
                read_timeout=10,
                retries={"mode": "standard", "total_max_attempts": 2},
            ),
        )

    def close(self) -> None:
        self._client.close()

    async def upload(
        self,
        key: str,
        data: bytes,
        *,
        content_type: str,
        metadata: dict[str, str] | None = None,
    ) -> None:
        # A single PUT leaves no multipart upload to abort after a failed transfer.
        await asyncio.to_thread(
            _request,
            self._client.put_object,
            Bucket=self._bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
            Metadata=metadata or {},
        )

    async def download(self, key: str) -> bytes:
        def read() -> bytes:
            with self._client.get_object(Bucket=self._bucket, Key=key)["Body"] as body:
                return body.read()

        return await asyncio.to_thread(_request, read)

    async def metadata(self, key: str) -> dict[str, str]:
        result = await asyncio.to_thread(
            _request, self._client.head_object, Bucket=self._bucket, Key=key
        )
        return result["Metadata"]

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(_request, self._client.delete_object, Bucket=self._bucket, Key=key)
