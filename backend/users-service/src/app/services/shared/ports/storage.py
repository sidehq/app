from typing import IO, Any, Protocol


class StoragePort(Protocol):
    async def upload_file(
        self,
        *,
        fileobj: IO[bytes],
        bucket: str,
        key: str,
        extra_args: dict[str, Any] | None = None,
    ) -> None: ...
