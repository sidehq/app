import asyncio
from collections.abc import AsyncIterator
from typing import IO, Any

import boto3
from botocore.client import Config
from fastapi.concurrency import run_in_threadpool

from backend_common.exceptions.storage import StorageMisconfiguredError
from backend_common.storage.error_mapper import translate_storage_error

DEFAULT_CHUNK_SIZE_BYTES = 10_000_000


class S3Storage:
    """S3-compatible storage. boto3 blocks, so every call runs in the threadpool."""

    def __init__(
        self,
        *,
        endpoint_url: str | None,
        access_key: str | None,
        secret_key: str | None,
        public_url: str | None = None,
        chunk_size_bytes: int = DEFAULT_CHUNK_SIZE_BYTES,
    ) -> None:
        required = {"endpoint_url": endpoint_url, "access_key": access_key, "secret_key": secret_key}
        missing = [name for name, value in required.items() if not value]
        if missing:
            raise StorageMisconfiguredError(context={"missing": missing})

        session = boto3.Session(aws_access_key_id=access_key, aws_secret_access_key=secret_key)

        def client_for(url: str):
            return session.client(
                "s3",
                endpoint_url=url,
                region_name="us-east-1",
                config=Config(signature_version="s3v4"),
            )

        self._client = client_for(endpoint_url)
        # The signature covers the host, so a URL the browser will use is signed with the public one.
        self._presign_client = client_for(public_url.rstrip("/")) if public_url else self._client
        self._chunk_size_bytes = chunk_size_bytes

    async def upload_file(
        self,
        *,
        fileobj: IO[bytes],
        bucket: str,
        key: str,
        extra_args: dict[str, Any] | None = None,
    ) -> None:
        def upload() -> None:
            fileobj.seek(0)
            self._client.upload_fileobj(Fileobj=fileobj, Bucket=bucket, Key=key, ExtraArgs=extra_args or {})

        try:
            await run_in_threadpool(upload)
        except Exception as exc:
            translate_storage_error(error=exc, operation="upload", bucket=bucket, key=key)

    async def generate_presigned_put_url(self, *, bucket: str, key: str, ttl: int) -> str:
        try:
            return await run_in_threadpool(
                self._presign_client.generate_presigned_url,
                "put_object",
                Params={"Bucket": bucket, "Key": key},
                ExpiresIn=ttl,
            )
        except Exception as exc:
            translate_storage_error(error=exc, operation="presign", bucket=bucket, key=key)

    async def generate_presigned_put_urls(self, *, bucket: str, keys: list[str], ttl: int) -> list[str]:
        return await asyncio.gather(
            *[self.generate_presigned_put_url(bucket=bucket, key=key, ttl=ttl) for key in keys]
        )

    async def chunk_file(self, *, bucket: str, key: str) -> AsyncIterator[bytes]:
        try:
            response = await run_in_threadpool(self._client.get_object, Bucket=bucket, Key=key)
            body = response["Body"]
            while chunk := await run_in_threadpool(body.read, self._chunk_size_bytes):
                yield chunk
        except Exception as exc:
            translate_storage_error(error=exc, operation="get", bucket=bucket, key=key)
