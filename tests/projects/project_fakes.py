"""Hand-written fakes of the ports of the projects context."""

from collections.abc import Awaitable, Callable
from typing import Any


class FakeProjectCache:
    def __init__(self) -> None:
        self.invalidated: list[str] = []

    async def get_or_set(self, key: str, fetch: Callable[[], Awaitable[Any]], ttl: int) -> Any:
        return await fetch()

    async def invalidate(self, *keys: str) -> None:
        self.invalidated.extend(keys)

    async def invalidate_prefix(self, prefix: str) -> None:
        self.invalidated.append(prefix)


class FakeLinkReader:
    """Answers the metadata that is set for an address, or raises the error that is set."""

    def __init__(self, metadata: dict[str, Any] | None = None, error: Exception | None = None) -> None:
        self.metadata = metadata or {}
        self.error = error
        self.read: list[str] = []

    async def __call__(self, url: str) -> dict[str, Any]:
        self.read.append(url)
        if self.error is not None:
            raise self.error
        return self.metadata
