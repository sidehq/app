from unittest.mock import AsyncMock

import pytest
from redis.exceptions import ConnectionError

from backend_common.cache.redis_cache import RedisCache
from backend_common.exceptions.cache import CacheMisconfiguredError


@pytest.fixture
def cache():
    client = RedisCache(url="redis://localhost:6379/0")
    client.client = AsyncMock()
    return client


async def test_get_json_returns_none_when_redis_fails(cache):
    cache.client.get.side_effect = ConnectionError("Redis down")

    assert await cache.get_json(key="k") is None


async def test_set_json_swallows_redis_failure(cache):
    cache.client.setex.side_effect = ConnectionError("Redis down")

    await cache.set_json(key="k", value={"lat": 1.0}, ttl=60)

    cache.client.setex.assert_awaited_once()


async def test_get_json_decodes_cached_value(cache):
    cache.client.get.return_value = '{"lat": 1.0}'

    assert await cache.get_json(key="k") == {"lat": 1.0}


@pytest.mark.parametrize("url", [None, ""])
def test_a_missing_url_is_a_misconfiguration(url):
    with pytest.raises(CacheMisconfiguredError):
        RedisCache(url=url)


async def test_mget_json_keeps_the_position_of_the_misses(cache):
    cache.client.mget.return_value = ['{"a": 1}', None]

    assert await cache.mget_json(keys=["hit", "miss"]) == [{"a": 1}, None]


async def test_mget_json_reads_as_all_misses_when_redis_fails(cache):
    cache.client.mget.side_effect = ConnectionError("Redis down")

    assert await cache.mget_json(keys=["a", "b"]) == [None, None]


@pytest.mark.parametrize(("reply", "acquired"), [(True, True), (None, False)])
async def test_set_nx_tells_whether_the_key_was_set(cache, reply, acquired):
    cache.client.set.return_value = reply

    assert await cache.set_nx(key="lock", value="1", ttl=30) is acquired


@pytest.mark.parametrize(("key", "deleted"), [("a", ("a",)), (["a", "b"], ("a", "b"))])
async def test_delete_takes_one_key_or_several(cache, key, deleted):
    await cache.delete(key=key)

    cache.client.delete.assert_awaited_once_with(*deleted)
