import json
import logging
import re
from collections.abc import Awaitable, Callable
from typing import Any

import redis.asyncio as aioredis

log = logging.getLogger(__name__)


def escape_glob(text: str) -> str:
    return re.sub(r"([\\*?\[\]])", r"\\\1", text)


async def close_quietly(client: aioredis.Redis) -> None:
    try:
        await client.aclose()
    except Exception as exc:
        log.warning("cache: closing the failed client raised: %s", exc)


async def read_cached(client: aioredis.Redis | None, key: str) -> tuple[bool, Any]:
    """Return (hit, value); a missing client or a failing Redis is a miss."""
    if client is None:
        return False, None
    try:
        cached = await client.get(key)
        if cached is None:
            return False, None
        return True, json.loads(cached)
    except Exception as exc:
        log.warning("cache: get failed for %s: %s", key, exc)
        return False, None


async def write_cached(client: aioredis.Redis | None, key: str, value: Any, ttl: int) -> None:
    if client is None:
        return
    try:
        await client.set(key, json.dumps(value), ex=ttl)
    except Exception as exc:
        log.warning("cache: set failed for %s: %s", key, exc)


class RedisCache:
    """A cache in Redis. Without a client, or while Redis fails, every read is a miss and every write does nothing."""

    def __init__(self, client: aioredis.Redis | None = None) -> None:
        self.client = client

    async def connect(
        self,
        url: str,
        connect: Callable[..., aioredis.Redis] = aioredis.from_url,
    ) -> None:
        candidate: aioredis.Redis | None = None
        try:
            candidate = connect(url, decode_responses=True)
            await candidate.ping()
        except Exception as exc:
            log.warning("cache: Redis unavailable, caching disabled: %s", exc)
            if candidate is not None:
                await close_quietly(candidate)
            self.client = None
            return
        self.client = candidate
        log.info("cache: Redis connected at %s", url)

    async def close(self) -> None:
        if self.client is None:
            return
        await self.client.aclose()
        self.client = None

    async def get_or_set(self, key: str, load: Callable[[], Awaitable[Any]], ttl: int) -> Any:
        hit, cached = await read_cached(self.client, key)
        if hit:
            return cached
        result = await load()
        await write_cached(self.client, key, result, ttl)
        return result

    async def invalidate(self, *keys: str) -> None:
        if self.client is None or not keys:
            return
        try:
            await self.client.delete(*keys)
        except Exception as exc:
            log.warning("cache: invalidate failed for %s: %s", keys, exc)

    async def invalidate_prefix(self, prefix: str) -> None:
        if self.client is None:
            return
        try:
            keys = [key async for key in self.client.scan_iter(f"{escape_glob(prefix)}*")]
            if keys:
                await self.client.delete(*keys)
        except Exception as exc:
            log.warning("cache: invalidate_prefix failed for %s: %s", prefix, exc)
