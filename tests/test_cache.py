import json

import pytest

from app.cache import RedisCache
from tests.cache_fakes import FakeRedis


class RecordingLoad:
    """A loader that gives a fixed value and counts how often it is asked."""

    def __init__(self, value) -> None:
        self.value = value
        self.count = 0

    async def __call__(self):
        self.count += 1
        return self.value


@pytest.mark.asyncio
async def test_get_or_set_miss_calls_fn_and_stores():
    """On cache miss, fn() is called and result stored in Redis."""
    redis = FakeRedis()
    load = RecordingLoad({"data": "value"})

    result = await RedisCache(client=redis).get_or_set("key:1", load, ttl=60)

    assert result == {"data": "value"}
    assert redis.stored == {"key:1": json.dumps({"data": "value"})}
    assert redis.expiries == {"key:1": 60}


@pytest.mark.asyncio
async def test_get_or_set_hit_returns_cached():
    """On cache hit, fn() is NOT called."""
    redis = FakeRedis({"key:1": json.dumps({"data": "cached"})})
    load = RecordingLoad({"data": "live"})

    result = await RedisCache(client=redis).get_or_set("key:1", load, ttl=60)

    assert result == {"data": "cached"}
    assert load.count == 0


@pytest.mark.asyncio
async def test_get_or_set_redis_error_falls_through():
    """If Redis raises, fn() is still called and result returned."""
    redis = FakeRedis(read_error=Exception("connection refused"))
    load = RecordingLoad({"data": "live"})

    result = await RedisCache(client=redis).get_or_set("key:1", load, ttl=60)

    assert result == {"data": "live"}
    assert load.count == 1


@pytest.mark.asyncio
async def test_invalidate_deletes_keys():
    redis = FakeRedis({"key:1": "1", "key:2": "2", "key:3": "3"})

    await RedisCache(client=redis).invalidate("key:1", "key:2")

    assert list(redis.stored) == ["key:3"]


@pytest.mark.asyncio
async def test_invalidate_prefix_deletes_matching_keys():
    redis = FakeRedis({"history:20:0": "a", "history:50:0": "b", "other:1": "c"})

    await RedisCache(client=redis).invalidate_prefix("history:")

    assert list(redis.stored) == ["other:1"]


@pytest.mark.asyncio
async def test_invalidate_prefix_noop_when_no_keys():
    redis = FakeRedis({"other:1": "c"})

    await RedisCache(client=redis).invalidate_prefix("history:")

    assert list(redis.stored) == ["other:1"]


@pytest.mark.asyncio
async def test_invalidate_noop_when_redis_none():
    """invalidate() is safe when Redis is not initialized."""
    await RedisCache().invalidate("key:1")  # must not raise


@pytest.mark.asyncio
async def test_get_or_set_still_answers_when_the_store_fails_but_the_read_works():
    redis = FakeRedis(write_error=ConnectionError("read only"))
    load = RecordingLoad("live")

    assert await RedisCache(client=redis).get_or_set("key:1", load, ttl=60) == "live"
    assert redis.set_attempts == ["key:1"]
    assert redis.stored == {}


@pytest.mark.asyncio
async def test_a_failing_invalidate_does_not_raise_and_leaves_the_keys():
    redis = FakeRedis({"key:1": "1"}, write_error=ConnectionError("down"))

    await RedisCache(client=redis).invalidate("key:1")

    assert redis.stored == {"key:1": "1"}


@pytest.mark.asyncio
async def test_a_failing_invalidate_prefix_does_not_raise_and_leaves_the_keys():
    redis = FakeRedis({"history:1": "1"}, write_error=ConnectionError("down"))

    await RedisCache(client=redis).invalidate_prefix("history:")

    assert redis.stored == {"history:1": "1"}


@pytest.mark.asyncio
async def test_get_or_set_without_any_client_still_produces_the_value():
    load = RecordingLoad("live")

    assert await RedisCache().get_or_set("key:1", load, ttl=60) == "live"
    assert load.count == 1
