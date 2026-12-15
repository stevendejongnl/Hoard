from collections.abc import AsyncIterator
from typing import Any


class FakeRedis:
    """A Redis that keeps its keys in a dict and can be told to fail on a read or on a write."""

    def __init__(
        self,
        stored: dict[str, str] | None = None,
        read_error: Exception | None = None,
        write_error: Exception | None = None,
    ) -> None:
        self.stored: dict[str, str] = dict(stored or {})
        self.expiries: dict[str, int] = {}
        self.read_error = read_error
        self.write_error = write_error
        self.set_attempts: list[str] = []

    async def get(self, key: str) -> str | None:
        if self.read_error is not None:
            raise self.read_error
        return self.stored.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.set_attempts.append(key)
        if self.write_error is not None:
            raise self.write_error
        self.stored[key] = value
        if ex is not None:
            self.expiries[key] = ex

    async def delete(self, *keys: str) -> None:
        if self.write_error is not None:
            raise self.write_error
        for key in keys:
            self.stored.pop(key, None)

    async def scan_iter(self, pattern: str) -> AsyncIterator[Any]:
        prefix = pattern.rstrip("*")
        for key in list(self.stored):
            if key.startswith(prefix):
                yield key
