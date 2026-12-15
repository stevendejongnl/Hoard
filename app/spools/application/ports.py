"""What the spool use cases need from the outside, in the words of the spools context."""

from collections.abc import Awaitable, Callable, Coroutine
from typing import Any, Protocol

SPOOL_LIST_KEY = "spools:list"
PRINT_HISTORY_PREFIX = "history:"


class SpoolRepository(Protocol):
    async def list_spools(self) -> list[dict[str, Any]]: ...

    async def find_spool_by_tag(self, tag_id: str) -> dict[str, Any] | None: ...

    async def create_spool(self, data: dict[str, Any]) -> dict[str, Any]: ...

    async def update_spool(self, spool_id: int, data: dict[str, Any]) -> dict[str, Any] | None: ...

    async def delete_spool(self, spool_id: int) -> bool: ...


class SpoolCache(Protocol):
    async def get_or_set(self, key: str, fetch: Callable[[], Awaitable[Any]], ttl: int) -> Any: ...

    async def invalidate(self, *keys: str) -> None: ...

    async def invalidate_prefix(self, prefix: str) -> None: ...


PriceRecalculator = Callable[[int], Coroutine[Any, Any, None]]
BackgroundSpawner = Callable[[str, Coroutine[Any, Any, Any]], object]
