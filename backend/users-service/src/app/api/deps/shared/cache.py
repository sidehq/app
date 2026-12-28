import os
from functools import lru_cache

from app.services.shared.ports.cache import CachePort
from backend_common.cache.redis_cache import RedisCache


@lru_cache(maxsize=1)
def get_cache_port() -> CachePort:
    return RedisCache(url=os.getenv("REDIS_URL"))
