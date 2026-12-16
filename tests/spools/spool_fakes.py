"""Hand-written fakes of the ports of the spools context."""

from collections.abc import Awaitable, Callable, Coroutine
from typing import Any

from app.spools.infrastructure.in_memory_spools import InMemorySpoolRepository


class CountingSpoolRepository(InMemorySpoolRepository):
    """The in-memory repository, and how often the list was read."""

    def __init__(self) -> None:
        super().__init__()
        self.listed = 0

    async def list_spools(self) -> list[dict[str, Any]]:
        self.listed += 1
        return await super().list_spools()


class FakeSpoolCache:
    def __init__(self) -> None:
        self.stored: dict[str, Any] = {}
        self.invalidated: list[str] = []
        self.invalidated_prefixes: list[str] = []

    async def get_or_set(self, key: str, fetch: Callable[[], Awaitable[Any]], ttl: int) -> Any:
        if key not in self.stored:
            self.stored[key] = await fetch()
        return self.stored[key]

    async def invalidate(self, *keys: str) -> None:
        self.invalidated.extend(keys)
        for key in keys:
            self.stored.pop(key, None)

    async def invalidate_prefix(self, prefix: str) -> None:
        self.invalidated_prefixes.append(prefix)


class RecordingSpawner:
    """Keeps the work that the service starts, so a test runs it when it wants to."""

    def __init__(self) -> None:
        self.started: list[tuple[str, Coroutine[Any, Any, Any]]] = []

    def __call__(self, name: str, work: Coroutine[Any, Any, Any]) -> None:
        self.started.append((name, work))

    async def finish_all(self) -> None:
        for _name, work in self.started:
            await work

    @property
    def names(self) -> list[str]:
        return [name for name, _work in self.started]
