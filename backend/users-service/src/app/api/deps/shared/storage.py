import os
from functools import lru_cache

from app.services.shared.ports.storage import StoragePort
from backend_common.exceptions.storage import StorageMisconfiguredError
from backend_common.storage.s3_storage import S3Storage


@lru_cache(maxsize=1)
def get_storage_port() -> StoragePort:
    return S3Storage(
        endpoint_url=os.getenv("MINIO_URL"),
        access_key=os.getenv("ACCESS_KEY"),
        secret_key=os.getenv("SECRET_KEY"),
    )


@lru_cache(maxsize=1)
def get_profile_photos_bucket() -> str:
    bucket = os.getenv("PROFILE_PHOTOS_BUCKET")
    if not bucket:
        raise StorageMisconfiguredError(
            context={"missing": "PROFILE_PHOTOS_BUCKET"}
        )
    return bucket


@lru_cache(maxsize=1)
def get_public_base_url() -> str:
    base_url = os.getenv("STORAGE_PUBLIC_BASE_URL")
    if not base_url:
        raise StorageMisconfiguredError(
            context={"missing": "STORAGE_PUBLIC_BASE_URL"}
        )
    return base_url
