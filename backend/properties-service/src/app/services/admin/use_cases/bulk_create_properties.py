import uuid
from datetime import datetime, timedelta, timezone
from functools import partial

from fastapi.concurrency import run_in_threadpool

from app.core.exceptions.listing import (
    BulkJobCreationError,
    BulkJobExpiredError,
    BulkJobNotFoundError,
    RetryOfRetryNotAllowedError,
)
from app.services.admin.ports.unit_of_work import AdminUnitOfWork
from app.services.admin.schemas.admin_schemas import BulkJobCreate
from backend_common.auth.principal import Principal
from backend_common.logging.logger import get_logger

logger = get_logger(__name__)


_RETRY_WINDOW = timedelta(days=60)


class BulkCreatePropertiesUseCase:
    def __init__(self, *, uow: AdminUnitOfWork) -> None:
        self.uow = uow

    async def execute(
        self,
        *,
        principal: Principal,
        storage_key: str,
        retry_job_id: uuid.UUID | None = None,
    ) -> uuid.UUID:
        if retry_job_id is not None:
            target_job = await run_in_threadpool(
                partial(self.uow.bulk_jobs.get_by_id, job_id=retry_job_id)
            )
            if target_job is None:
                raise BulkJobNotFoundError(job_id=retry_job_id)
            if target_job.retry_of_job_id is not None:
                raise RetryOfRetryNotAllowedError(job_id=retry_job_id)
            # The retry inherits the original's deadline instead of getting a
            # fresh one, so chaining retries can't extend the window forever.
            if datetime.now(timezone.utc) > target_job.expires_at:
                raise BulkJobExpiredError(job_id=retry_job_id)
            expiration = target_job.expires_at
        else:
            expiration = datetime.now(timezone.utc) + _RETRY_WINDOW

        batch_id = uuid.uuid4()
        data = BulkJobCreate(
            batch_id=batch_id,
            storage_key=storage_key,
            retry_of_job_id=retry_job_id,
            expiration=expiration,
            created_by=principal.sub,
        )

        try:
            await run_in_threadpool(partial(self.uow.bulk_jobs.add, data=data))
            await self.uow.commit()
        except Exception as exc:
            await self.uow.rollback()
            raise BulkJobCreationError(cause=exc, context={"batch_id": str(batch_id)}) from exc

        logger.info(
            "bulk_job_created",
            extra={"job_id": str(batch_id), "retry_of_job_id": str(retry_job_id) if retry_job_id else None},
        )

        return batch_id
