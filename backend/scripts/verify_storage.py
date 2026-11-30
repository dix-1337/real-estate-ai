"""SPK-04 checks for the disposable local Compose project in docs/DEPLOYMENT.md."""

import argparse
import asyncio
from contextlib import closing
from http.client import HTTPConnection
from urllib.error import HTTPError
from urllib.request import urlopen

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.config import Config
from botocore.credentials import Credentials
from botocore.exceptions import ClientError

from real_estate_ai.config import Settings
from real_estate_ai.infrastructure.storage import ObjectNotFound, S3Storage, StorageError

BUCKET = "rea-objects"
KEY = "spk-04/kept.bin"
FAILED_KEY = "spk-04/interrupted.bin"
DATA = bytes(range(256)) * 22000
METADATA = {"purpose": "spk-04"}


async def assert_missing(storage: S3Storage, key: str) -> None:
    try:
        await storage.metadata(key)
    except ObjectNotFound:
        return
    raise AssertionError(f"Object should be absent: {key}")


def interrupt_upload(settings: Settings, credentials: Credentials) -> None:
    endpoint = settings.s3_endpoint
    path = f"/{BUCKET}/{FAILED_KEY}"
    request = AWSRequest(method="PUT", url=f"{str(endpoint).rstrip('/')}{path}")
    request.headers["Content-Length"] = str(len(DATA))
    request.headers["X-Amz-Content-SHA256"] = "UNSIGNED-PAYLOAD"
    SigV4Auth(credentials, "s3", "us-east-1").add_auth(request)

    with closing(HTTPConnection(endpoint.host, endpoint.port, timeout=5)) as connection:
        connection.putrequest("PUT", path)
        for name, value in request.headers.items():
            connection.putheader(name, value)
        connection.endheaders()
        connection.send(DATA[:-65536])
        # Close before sending the advertised body length.


def check_permissions(settings: Settings, credentials: Credentials) -> None:
    endpoint = str(settings.s3_endpoint).rstrip("/")
    try:
        urlopen(f"{endpoint}/{BUCKET}/{KEY}", timeout=5).close()
    except HTTPError as error:
        with closing(error):
            assert error.code == 403
    else:
        raise AssertionError("Anonymous S3 read was allowed")

    with closing(
        boto3.client(
            "s3",
            endpoint_url=endpoint,
            region_name="us-east-1",
            aws_access_key_id=credentials.access_key,
            aws_secret_access_key=credentials.secret_key,
            config=Config(s3={"addressing_style": "path"}),
        )
    ) as client:
        try:
            client.create_bucket(Bucket="spk-04-unauthorized")
        except ClientError as error:
            assert error.response["ResponseMetadata"]["HTTPStatusCode"] == 403
        else:
            raise AssertionError("Application credentials could create a bucket")


async def verify(phase: str) -> None:
    settings = Settings.from_environment()
    endpoint = settings.s3_endpoint
    if endpoint.scheme != "http" or endpoint.host != "127.0.0.1" or endpoint.port == 8333:
        raise SystemExit("Use the disposable Compose project on a separate loopback port")
    credentials = Credentials(
        settings.s3_access_key.get_secret_value(),
        settings.s3_secret_key.get_secret_value(),
    )
    with closing(S3Storage(settings)) as storage:
        if phase == "outage":
            try:
                await storage.download(KEY)
            except ObjectNotFound as error:
                raise AssertionError("Outage reported as a missing object") from error
            except StorageError:
                return
            raise AssertionError("Read unexpectedly succeeded during outage")

        if phase == "seed":
            await assert_missing(storage, KEY)
            await storage.upload(
                KEY, DATA, content_type="application/octet-stream", metadata=METADATA
            )
            interrupt_upload(settings, credentials)

        check_permissions(settings, credentials)
        assert await storage.download(KEY) == DATA
        assert await storage.metadata(KEY) == METADATA
        await assert_missing(storage, FAILED_KEY)

        if phase == "restore":
            await storage.delete(KEY)
            await storage.delete(KEY)
            await assert_missing(storage, KEY)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("seed", "outage", "restart", "restore"))
    phase = parser.parse_args().phase
    asyncio.run(verify(phase))
    print(f"SPK-04 {phase} passed")
