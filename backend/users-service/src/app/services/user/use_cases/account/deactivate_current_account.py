from datetime import datetime, timezone

from app.models.account import AccountActionActor, AccountDeactivationReason
from app.services.shared.ports.cache import CachePort
from app.services.user.helpers.cache_keys import account_cache_key, profile_cache_key
from app.services.user.ports.unit_of_work import UserUnitOfWork
from backend_common.auth.principal import Principal
from backend_common.logging.logger import get_logger

logger = get_logger(__name__)


class DeactivateCurrentAccountUseCase:
    def __init__(
        self,
        *,
        uow: UserUnitOfWork,
        cache_client: CachePort,
    ) -> None:
        self.uow = uow
        self.cache = cache_client

    async def execute(self, *, principal: Principal) -> None:
        account_id = principal.sub
        account = await self.uow.accounts.get_by_id(account_id=account_id)

        if not account.is_active:
            return

        account.is_active = False
        account.deactivated_at = datetime.now(timezone.utc)
        account.deactivated_by = AccountActionActor.user
        account.deactivation_reason = AccountDeactivationReason.user_request

        try:
            await self.uow.commit()
        except Exception:
            await self.uow.rollback()
            raise

        logger.info("account_deactivated", extra={"account_id": str(account_id)})

        try:
            await self.cache.delete(key=account_cache_key(account_id))
            await self.cache.delete(key=profile_cache_key(account_id))
        except Exception:
            logger.warning("account_cache_invalidation_failed", extra={"account_id": str(account_id)}, exc_info=True)
