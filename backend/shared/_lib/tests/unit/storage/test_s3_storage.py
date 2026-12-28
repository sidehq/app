import io
from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError, EndpointConnectionError

from backend_common.exceptions.storage import (
    BucketNotFoundError,
    StorageAccessDeniedError,
    StorageMisconfiguredError,
    StoragePresignFailedError,
    StorageReadFailedError,
    StorageUnavailableError,
    StorageUploadFailedError,
)
from backend_common.storage.s3_storage import S3Storage

CONFIG = {"endpoint_url": "http://minio:9000", "access_key": "access", "secret_key": "secret"}


@pytest.fixture
def storage():
    storage = S3Storage(**CONFIG, chunk_size_bytes=4)
    storage._client = storage._presign_client = MagicMock()
    return storage


def client_error(code: str) -> ClientError:
    return ClientError({"Error": {"Code": code}}, "operation")


async def read(storage: S3Storage) -> list[bytes]:
    return [chunk async for chunk in storage.chunk_file(bucket="b", key="k")]


@pytest.mark.parametrize("name", CONFIG)
def test_missing_config_names_what_is_missing(name):
    with pytest.raises(StorageMisconfiguredError) as exc:
        S3Storage(**{**CONFIG, name: None})

    assert exc.value.context == {"missing": [name]}


async def test_presigned_urls_use_the_public_host():
    storage = S3Storage(**CONFIG, public_url="https://cdn.test/")

    url = await storage.generate_presigned_put_url(bucket="b", key="k", ttl=60)

    assert url.startswith("https://cdn.test/b/k?")


async def test_presigned_urls_fall_back_to_the_endpoint():
    url, _ = await S3Storage(**CONFIG).generate_presigned_put_urls(bucket="b", keys=["k1", "k2"], ttl=60)

    assert url.startswith("http://minio:9000/b/k1?")


async def test_upload_sends_the_file_from_the_start(storage):
    fileobj = io.BytesIO(b"photo")
    fileobj.read()

    await storage.upload_file(fileobj=fileobj, bucket="b", key="k", extra_args={"ContentType": "image/png"})

    storage._client.upload_fileobj.assert_called_once_with(
        Fileobj=fileobj, Bucket="b", Key="k", ExtraArgs={"ContentType": "image/png"}
    )
    assert fileobj.tell() == 0


async def test_chunk_file_yields_the_file_in_chunks(storage):
    storage._client.get_object.return_value = {"Body": io.BytesIO(b"abcdefghij")}

    assert await read(storage) == [b"abcd", b"efgh", b"ij"]


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (client_error("NoSuchBucket"), BucketNotFoundError),
        (client_error("AccessDenied"), StorageAccessDeniedError),
        (client_error("NoSuchKey"), StorageReadFailedError),
        (EndpointConnectionError(endpoint_url="http://minio:9000"), StorageUnavailableError),
    ],
)
async def test_read_errors_are_translated(storage, error, expected):
    storage._client.get_object.side_effect = error

    with pytest.raises(expected):
        await read(storage)


async def test_an_unknown_failure_names_its_operation(storage):
    storage._client.upload_fileobj.side_effect = client_error("SlowDown")
    storage._client.generate_presigned_url.side_effect = RuntimeError("boom")

    with pytest.raises(StorageUploadFailedError):
        await storage.upload_file(fileobj=io.BytesIO(b""), bucket="b", key="k")
    with pytest.raises(StoragePresignFailedError):
        await storage.generate_presigned_put_url(bucket="b", key="k", ttl=60)
