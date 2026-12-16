"""What more than one context asks of the world."""

from collections.abc import Awaitable, Callable, Coroutine
from typing import Any, Protocol, runtime_checkable

Clock = Callable[[], float]
"""Seconds as a number. The caller decides whether they are wall clock or monotonic seconds."""

Sleep = Callable[[float], Awaitable[None]]

BackgroundSpawner = Callable[[str, Coroutine[Any, Any, Any]], object]
"""Starts a named coroutine that the caller does not wait for."""


@runtime_checkable
class Cache(Protocol):
    async def get_or_set(self, key: str, load: Callable[[], Awaitable[Any]], ttl: int) -> Any: ...

    async def invalidate(self, *keys: str) -> None: ...

    async def invalidate_prefix(self, prefix: str) -> None: ...


class EventPublisher(Protocol):
    async def broadcast(self, event: str, data: dict[str, Any]) -> None: ...
